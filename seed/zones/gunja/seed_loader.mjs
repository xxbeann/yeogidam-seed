// 군자역 사전 적재 로더: seed_data.json → 스토리지 업로드 + places/reels/reel_places INSERT.
//
// 설계 근거: 사전 적재 데이터 계약 v1 + 검증 반영
//  - reels는 processing_version=9(배포본 PIPELINE_VERSION 실측)·COMPLETED로 넣어
//    타 사용자 공유 시 copyCompletedReel() 경로(AI 0회)를 타게 한다.
//  - places는 kakao_place_id 자연키 upsert, 기존 썸네일은 보존(coalesce 패턴).
//  - username은 파이프라인과 동일하게 소문자 정규화(검증 지적 반영).
//  - 시드 계정의 saved_places도 함께 넣어 파이프라인 불변식을 지킨다(검증 지적 반영).
//  - 썸네일은 backfill-photo-thumbnails.mjs와 동일 규격(긴 변 640, JPEG q78,
//    cacheControl 1년, upsert)으로 place-thumbnails 버킷에 올린다.
//  - 여러 번 실행해도 안전(멱등): reels는 (user_id, shortcode) 충돌 시 스킵,
//    reel_places·saved_places는 onConflict ignore, 스토리지는 upsert.
//
// 사용법:
//   npm install jimp@0.22.12 @supabase/supabase-js@2
//   SUPABASE_URL=https://hbbrgudsbvnwuylxqlta.supabase.co \
//   SUPABASE_SERVICE_ROLE_KEY=<service_role 키> \
//   node seed_loader.mjs [--dry-run] [--limit N]

import { createClient } from "@supabase/supabase-js";
import Jimp from "jimp";
import { readFileSync, existsSync } from "node:fs";
import { randomUUID } from "node:crypto";

const url = process.env.SUPABASE_URL;
const serviceKey = process.env.SUPABASE_SERVICE_ROLE_KEY;
if (!url || !serviceKey) {
  console.error("SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY 환경변수가 필요합니다.");
  process.exit(1);
}
const DRY = process.argv.includes("--dry-run");
const limitIdx = process.argv.indexOf("--limit");
const LIMIT = limitIdx >= 0 ? Number(process.argv[limitIdx + 1]) : Infinity;

const supabase = createClient(url, serviceKey);
const BUCKET = "place-thumbnails";
const MAX_DIMENSION = 640;
const JPEG_QUALITY = 78;
const PIPELINE_VERSION = 9; // 적재 직전 배포본 index.ts의 PIPELINE_VERSION과 일치 필수!

const seed = JSON.parse(readFileSync(new URL("./seed_data.json", import.meta.url)));
const { seed_user_id, places, reels } = seed;

// ---------- 유틸 ----------
async function resizeJpeg(path) {
  const img = await Jimp.read(path);
  const scale = MAX_DIMENSION / Math.max(img.getWidth(), img.getHeight());
  if (scale < 1) img.resize(Math.round(img.getWidth() * scale), Jimp.AUTO);
  return img.quality(JPEG_QUALITY).getBufferAsync(Jimp.MIME_JPEG);
}

async function uploadThumb(storagePath, localFile) {
  const buf = await resizeJpeg(localFile);
  if (DRY) return `${url}/storage/v1/object/public/${BUCKET}/${storagePath} (dry)`;
  const { error } = await supabase.storage.from(BUCKET).upload(storagePath, buf, {
    contentType: "image/jpeg",
    upsert: true,
    cacheControl: "31536000",
  });
  if (error) throw new Error(`storage upload ${storagePath}: ${error.message}`);
  return `${url}/storage/v1/object/public/${BUCKET}/${storagePath}`;
}

const normalizeUsername = (u) => {
  if (!u) return null;
  const lower = u.toLowerCase();
  return /^[a-z0-9._]{1,30}$/.test(lower) ? lower : null;
};

// ---------- 0. 시드 계정 실존 확인 ----------
{
  const { data, error } = await supabase
    .from("profiles").select("id, nickname").eq("id", seed_user_id).maybeSingle();
  if (error || !data) {
    console.error(`시드 계정 ${seed_user_id} 조회 실패 — 중단`, error?.message);
    process.exit(1);
  }
  console.log(`시드 계정 확인: ${data.nickname ?? "(닉네임 없음)"} ${data.id}`);
}

// ---------- 1. places upsert ----------
// placeKey(kakao_place_id) → DB uuid
const placeIdByKakao = new Map();
let pNew = 0, pKept = 0, pFail = 0;
for (const p of places) {
  try {
    // 기존 행 확인 (썸네일 보존 판단)
    const { data: existing } = await supabase
      .from("places").select("id, thumbnail_url").eq("kakao_place_id", p.kakao_place_id).maybeSingle();

    let thumbUrl = existing?.thumbnail_url ?? null;
    if (!thumbUrl && p.thumbnail_file && existsSync(p.thumbnail_file)) {
      // 검증 지적 반영: 기존 썸네일이 있으면 업로드 자체를 생략(고아 객체 방지)
      thumbUrl = await uploadThumb(`seed/${p.kakao_place_id}-manual.jpg`, p.thumbnail_file);
    }

    if (DRY) { placeIdByKakao.set(p.kakao_place_id, existing?.id ?? `dry-${p.kakao_place_id}`); existing ? pKept++ : pNew++; continue; }

    const { data, error } = await supabase
      .from("places")
      .upsert({
        kakao_place_id: p.kakao_place_id,
        name: p.name,
        category: p.category ?? null,
        road_address: p.road_address ?? null,
        address: p.address ?? null,
        latitude: p.latitude,
        longitude: p.longitude,
        kakao_place_url: `https://map.kakao.com/link/map/${p.kakao_place_id}`,
        telephone: p.telephone ?? null,
        source_address: p.source_address ?? null,
        ...(existing?.thumbnail_url
          ? {} // 기존 썸네일 보존 — 컬럼 자체를 건드리지 않음
          : { thumbnail_url: thumbUrl, thumbnail_source: thumbUrl ? "manual" : null }),
      }, { onConflict: "kakao_place_id" })
      .select("id").single();
    if (error) throw new Error(error.message);
    placeIdByKakao.set(p.kakao_place_id, data.id);
    existing ? pKept++ : pNew++;
  } catch (e) {
    pFail++;
    console.error(`place 실패 ${p.kakao_place_id} ${p.name}:`, e.message);
  }
}
console.log(`places: 신규 ${pNew}, 기존 ${pKept}, 실패 ${pFail}`);

// ---------- 2. reels + reel_places + saved_places ----------
let rDone = 0, rSkip = 0, rFail = 0;
for (const r of reels.slice(0, LIMIT)) {
  try {
    const placeIds = r.kakao_place_ids
      .map((k) => placeIdByKakao.get(k))
      .filter(Boolean);
    if (placeIds.length === 0) { rSkip++; console.warn(`장소 0곳 — 스킵: ${r.shortcode}`); continue; }

    const reelId = randomUUID();
    const thumbPath = `reels/${reelId}.jpg`;
    if (!existsSync(r.thumbnail_file)) { rSkip++; console.warn(`썸네일 파일 없음 — 스킵: ${r.shortcode}`); continue; }
    if (DRY) { rDone++; continue; }

    const thumbUrl = await uploadThumb(thumbPath, r.thumbnail_file);

    const { error: reelErr } = await supabase.from("reels").insert({
      id: reelId,
      user_id: seed_user_id,
      instagram_url: r.canonical_url,
      instagram_shortcode: r.shortcode,
      source: "url_input",
      processing_status: "COMPLETED",
      processing_version: PIPELINE_VERSION,
      failure_reason: null,
      instagram_description: r.description,
      instagram_author_username: normalizeUsername(r.author_username),
      instagram_thumbnail_url: thumbUrl,
      place_id: placeIds[0],
    });
    if (reelErr) {
      if (reelErr.code === "23505") { rSkip++; continue; } // 이미 시드됨(멱등)
      throw new Error(`reels: ${reelErr.message}`);
    }

    const links = placeIds.map((pid, i) => ({ reel_id: reelId, place_id: pid, position: i }));
    const { error: rpErr } = await supabase
      .from("reel_places").upsert(links, { onConflict: "reel_id,place_id", ignoreDuplicates: true });
    if (rpErr) throw new Error(`reel_places: ${rpErr.message}`);

    // 시드 계정 saved_places (파이프라인 불변식 유지 + 앱에서 검수 가능)
    const saves = [];
    for (const pid of placeIds) {
      const { data: pRow } = await supabase.from("places").select("thumbnail_url").eq("id", pid).maybeSingle();
      saves.push({ user_id: seed_user_id, place_id: pid, thumbnail_url: pRow?.thumbnail_url ?? null });
    }
    const { error: spErr } = await supabase
      .from("saved_places").upsert(saves, { onConflict: "user_id,place_id", ignoreDuplicates: true });
    if (spErr) throw new Error(`saved_places: ${spErr.message}`);

    rDone++;
    console.log(`OK ${r.shortcode} → reel ${reelId} (장소 ${placeIds.length}곳)`);
  } catch (e) {
    rFail++;
    console.error(`reel 실패 ${r.shortcode}:`, e.message);
  }
}
console.log(`reels: 완료 ${rDone}, 스킵 ${rSkip}, 실패 ${rFail}${DRY ? " (dry-run)" : ""}`);
