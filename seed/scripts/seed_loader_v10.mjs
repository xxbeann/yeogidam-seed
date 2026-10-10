// v10 파이프라인 모양으로 시드를 넣는 로더 (reel_extractions 캐시 + 여기담 계정 요청 행).
// 재사용 판정: begin_reel_request가 reel_extractions(shortcode, pipeline_version) 활성 캐시(COMPLETED+cacheable)를 찾는다.
// 사용 (seed/ 디렉터리에서):
//   set -a; source .env.local; set +a; export SUPABASE_URL=https://hbbrgudsbvnwuylxqlta.supabase.co
//   node scripts/seed_loader_v10.mjs --pipeline-version 10 --zone gwangju --round 04-tierC --dry-run
//   node scripts/seed_loader_v10.mjs --pipeline-version 10 --zone gwangju --round 04-tierC --limit 3
//   node scripts/seed_loader_v10.mjs --pipeline-version 10 --zone gwangju --round 04-tierC
// --zone/--round 는 zones/<zone>/rounds/<round>/seed_data.json 을 읽고, 썸네일 경로는 zones/<zone>/ 기준으로 푼다.
// (예전 방식 --seed <path> 도 되며 그때는 --base <dir> 로 썸네일 기준 디렉터리를 준다.)
// 안전장치: --pipeline-version 없으면 거부. shortcode에 현재 버전 활성 캐시가 이미 있으면 건너뜀(실물 결과가 정본).
//           여기담 계정에 같은 shortcode 릴스가 있으면 건너뜀. 기존 행은 수정하거나 삭제하지 않음.
//           예외로, 이 로더가 넣다가 응답이 끊겨 캐시 없이 남은 이번 회차 시드 릴스는 2b 단계에서 마저 채운다.
import { createClient } from "@supabase/supabase-js";
import Jimp from "jimp";
import { readFileSync, existsSync } from "node:fs";
import { randomUUID } from "node:crypto";

const url = process.env.SUPABASE_URL, key = process.env.SUPABASE_SERVICE_ROLE_KEY;
if (!url || !key) { console.error("SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY 필요"); process.exit(1); }
const argv = process.argv;
const pvIdx = argv.indexOf("--pipeline-version");
if (pvIdx < 0) { console.error("--pipeline-version <N> 을 배포본 index.ts의 PIPELINE_VERSION과 맞춰 넘겨야 한다"); process.exit(1); }
const PV = Number(argv[pvIdx + 1]);
const DRY = argv.includes("--dry-run");
const LIMIT = argv.includes("--limit") ? Number(argv[argv.indexOf("--limit") + 1]) : Infinity;
const SEED_ROOT = new URL("../", import.meta.url).pathname;
const zoneArg = argv.includes("--zone") ? argv[argv.indexOf("--zone") + 1] : null;
const roundArg = argv.includes("--round") ? argv[argv.indexOf("--round") + 1] : null;
let seedPath, BASE;
if (zoneArg && roundArg) { seedPath = `${SEED_ROOT}zones/${zoneArg}/rounds/${roundArg}/seed_data.json`; BASE = `${SEED_ROOT}zones/${zoneArg}/`; }
else { seedPath = argv.includes("--seed") ? argv[argv.indexOf("--seed") + 1] : "./seed_data.json"; BASE = argv.includes("--base") ? argv[argv.indexOf("--base") + 1].replace(/\/?$/, "/") : `${process.cwd()}/`; }
if (!zoneArg && !argv.includes("--seed")) { console.error("--zone <id> --round <id> 또는 --seed <path> 가 필요하다"); process.exit(1); }
const abs = (p) => (p && !p.startsWith("/")) ? BASE + p : p;

const sb = createClient(url, key);
const BUCKET = "place-thumbnails", MAX = 640, Q = 78;
const seed = JSON.parse(readFileSync(new URL(seedPath, `file://${process.cwd()}/`)));
console.log(`seed: ${seedPath}`);
const { seed_user_id, places, reels } = seed;

async function resize(path) { const img = await Jimp.read(path); const s = MAX / Math.max(img.getWidth(), img.getHeight()); if (s < 1) img.resize(Math.round(img.getWidth() * s), Jimp.AUTO); return img.quality(Q).getBufferAsync(Jimp.MIME_JPEG); }
async function upload(p, file) { const buf = await resize(file); if (DRY) return `${url}/storage/v1/object/public/${BUCKET}/${p} (dry)`; const { error } = await sb.storage.from(BUCKET).upload(p, buf, { contentType: "image/jpeg", upsert: true, cacheControl: "31536000" }); if (error) throw new Error(`storage ${p}: ${error.message}`); return `${url}/storage/v1/object/public/${BUCKET}/${p}`; }
const normUser = (u) => { if (!u) return null; const l = u.toLowerCase(); return /^[a-z0-9._]{1,30}$/.test(l) ? l : null; };

// 0. 시드 계정
{ const { data, error } = await sb.from("profiles").select("id, nickname").eq("id", seed_user_id).maybeSingle(); if (error || !data) { console.error("시드 계정 조회 실패 — 중단", error?.message); process.exit(1); } console.log(`시드 계정: ${data.nickname ?? ""} ${data.id} / PIPELINE_VERSION=${PV} / ${DRY ? "DRY-RUN" : "LIVE"}`); }

// 1. places upsert (기존 썸네일 보존)
const placeId = new Map(), needThumb = new Set(); let pNew = 0, pKept = 0, pFail = 0;   // needThumb: 썸네일이 없는 장소(2단계에서 그 장소가 나온 릴스 썸네일 주소를 같이 쓴다)
for (const p of places) {
  try {
    const { data: ex } = await sb.from("places").select("id, thumbnail_url").eq("kakao_place_id", p.kakao_place_id).maybeSingle();
    if (DRY) { placeId.set(p.kakao_place_id, ex?.id ?? `dry-${p.kakao_place_id}`); ex ? pKept++ : pNew++; if ((pNew + pKept) % 200 === 0) console.log(`  places 진행 ${pNew + pKept}/${places.length}`); continue; }
    const thumb = ex?.thumbnail_url ?? null;   // 장소 썸네일을 따로 올리지 않는다(릴스 썸네일과 같은 이미지라 저장 공간만 두 배로 든다, 2026-10-10)
    const { data, error } = await sb.from("places").upsert({
      kakao_place_id: p.kakao_place_id, name: p.name, category: p.category ?? null, road_address: p.road_address ?? null, address: p.address ?? null,
      latitude: p.latitude, longitude: p.longitude, kakao_place_url: `https://map.kakao.com/link/map/${p.kakao_place_id}`, telephone: p.telephone ?? null,
      source_address: p.source_address ?? null, ...(ex?.thumbnail_url ? {} : { thumbnail_url: thumb, thumbnail_source: thumb ? "manual" : null }),
    }, { onConflict: "kakao_place_id" }).select("id").single();
    if (error) throw new Error(error.message);
    placeId.set(p.kakao_place_id, data.id); if (!thumb) needThumb.add(data.id); ex ? pKept++ : pNew++; if ((pNew + pKept) % 100 === 0) console.log(`  places 진행 ${pNew + pKept}/${places.length}`);
  } catch (e) { pFail++; console.error(`place 실패 ${p.kakao_place_id} ${p.name}:`, e.message); }
}
console.log(`places: 신규 ${pNew}, 기존 ${pKept}, 실패 ${pFail}`);

// 2. reels + reel_extractions + reel_extraction_places + reel_places + saved_places
let done = 0, skip = 0, fail = 0;
for (const r of reels.slice(0, LIMIT)) {
  try {
    const ids = r.kakao_place_ids.map((k) => placeId.get(k)).filter(Boolean);
    if (!ids.length) { skip++; console.warn(`장소 0곳 — 스킵 ${r.shortcode}`); continue; }
    if (!existsSync(abs(r.thumbnail_file))) { skip++; console.warn(`썸네일 없음 — 스킵 ${r.shortcode}`); continue; }
    // 활성 캐시가 이미 있으면(실사용자가 먼저 처리) 건너뜀
    const { data: act } = await sb.from("reel_extractions").select("id, processing_status, cacheable").eq("instagram_shortcode", r.shortcode).eq("pipeline_version", PV)
      .or("processing_status.in.(PENDING,PROCESSING),and(processing_status.eq.COMPLETED,cacheable.eq.true)").limit(1);
    if (act && act.length) { skip++; console.warn(`활성 캐시 존재 — 스킵 ${r.shortcode}`); continue; }
    const { data: mine } = await sb.from("reels").select("id").eq("user_id", seed_user_id).eq("instagram_shortcode", r.shortcode).limit(1);
    if (mine && mine.length) { skip++; continue; }
    if (DRY) { done++; if (done % 200 === 0) console.log(`  reels 진행 ${done}/${reels.length}`); continue; }

    const reelId = randomUUID(), token = randomUUID();
    const thumbUrl = await upload(`reels/${reelId}.jpg`, abs(r.thumbnail_file));
    await shareThumb(ids, thumbUrl);
    const author = normUser(r.author_username);
    const { error: e1 } = await sb.from("reels").insert({ id: reelId, user_id: seed_user_id, instagram_url: r.canonical_url, instagram_shortcode: r.shortcode, source: "url_input",
      processing_status: "COMPLETED", processing_version: PV, failure_reason: null, save_mode: "AUTO_SAVE", processing_token: token,
      instagram_description: r.description, instagram_author_username: author, instagram_thumbnail_url: thumbUrl, place_id: ids[0] });
    if (e1) { if (e1.code === "23505") { skip++; continue; } throw new Error(`reels: ${e1.message}`); }
    await finishReel(r, reelId, token, thumbUrl, ids);
    done++; if (done % 25 === 0 || done <= 5) console.log(`OK ${done}/${reels.length} ${r.shortcode} (장소 ${ids.length})`);
  } catch (e) { fail++; console.error(`reel 실패 ${r.shortcode}:`, e.message); }
}
console.log(`reels: 완료 ${done}, 스킵 ${skip}, 실패 ${fail}${DRY ? " (dry-run)" : ""} | 썸네일 없는 장소 ${needThumb.size}`);

// 썸네일이 없는 장소는 그 장소가 처음 나온 릴스의 썸네일 주소를 같이 쓴다(이미 썸네일이 있으면 두지 않는다)
async function shareThumb(ids, thumbUrl) {
  for (const pid of ids) {
    if (!needThumb.has(pid) || !thumbUrl) continue;
    const { error } = await sb.from("places").update({ thumbnail_url: thumbUrl, thumbnail_source: "manual" }).eq("id", pid).is("thumbnail_url", null);
    if (error) throw new Error(`places.thumbnail_url: ${error.message}`);
    needThumb.delete(pid);
  }
}

// reels 행 다음 단계: 캐시(reel_extractions) → extraction_id → 캐시 장소 → 릴스 장소 → 보관함
async function finishReel(r, reelId, token, thumbUrl, ids) {
  const author = normUser(r.author_username);
  const { data: ext, error: e2 } = await sb.from("reel_extractions").insert({ instagram_shortcode: r.shortcode, instagram_url: r.canonical_url, pipeline_version: PV, worker_reel_id: reelId,
    processing_status: "COMPLETED", failure_reason: null, processing_token: token, cacheable: true, instagram_title: null,
    instagram_description: r.description, instagram_author_username: author, instagram_thumbnail_url: thumbUrl }).select("id").single();
  if (e2) throw new Error(`reel_extractions: ${e2.message}`);
  const { error: e3 } = await sb.from("reels").update({ extraction_id: ext.id }).eq("id", reelId);
  if (e3) throw new Error(`reels.extraction_id: ${e3.message}`);
  const now = new Date().toISOString();
  const { error: e4 } = await sb.from("reel_extraction_places").upsert(ids.map((pid, i) => ({ extraction_id: ext.id, place_id: pid, position: i })), { onConflict: "extraction_id,place_id", ignoreDuplicates: true });
  if (e4) throw new Error(`reel_extraction_places: ${e4.message}`);
  const { error: e5 } = await sb.from("reel_places").upsert(ids.map((pid, i) => ({ reel_id: reelId, place_id: pid, position: i, review_status: "SAVED", reviewed_at: now, processing_token: token })), { onConflict: "reel_id,place_id", ignoreDuplicates: true });
  if (e5) throw new Error(`reel_places: ${e5.message}`);
  const saves = [];
  for (const pid of ids) { const { data: pr } = await sb.from("places").select("thumbnail_url").eq("id", pid).maybeSingle(); saves.push({ user_id: seed_user_id, place_id: pid, thumbnail_url: pr?.thumbnail_url ?? null, last_saved_at: now }); }
  const { error: e6 } = await sb.from("saved_places").upsert(saves, { onConflict: "user_id,place_id", ignoreDuplicates: true });
  if (e6) throw new Error(`saved_places: ${e6.message}`);
}

// 2b. 보수: reels 행만 들어가고 응답이 끊겨(fetch failed) 캐시가 없는 이번 회차 시드 릴스를 마저 채운다(멱등).
//     재실행 때 2단계는 같은 shortcode 행이 있어 건너뛰므로 여기서 처리한다. 다른 회차 행은 건드리지 않는다.
if (!DRY) {
  const bySc = new Map(reels.map((r) => [r.shortcode, r]));
  const { data: orphans } = await sb.from("reels").select("id, instagram_shortcode, processing_token, instagram_thumbnail_url").eq("user_id", seed_user_id).is("extraction_id", null);
  let finished = 0;
  for (const o of (orphans ?? []).filter((o) => bySc.has(o.instagram_shortcode))) {
    const r = bySc.get(o.instagram_shortcode);
    try {
      const { data: act } = await sb.from("reel_extractions").select("id").eq("instagram_shortcode", r.shortcode).eq("pipeline_version", PV)
        .or("processing_status.in.(PENDING,PROCESSING),and(processing_status.eq.COMPLETED,cacheable.eq.true)").limit(1);
      if (act && act.length) { console.warn(`활성 캐시 존재 — 마저 채우기 건너뜀 ${r.shortcode}`); continue; }
      const ids = r.kakao_place_ids.map((k) => placeId.get(k)).filter(Boolean);
      if (!ids.length) continue;
      await shareThumb(ids, o.instagram_thumbnail_url);
      await finishReel(r, o.id, o.processing_token, o.instagram_thumbnail_url, ids);
      finished++; console.log(`마저 채움 ${r.shortcode} (장소 ${ids.length})`);
    } catch (e) { console.error(`마저 채우기 실패 ${r.shortcode}:`, e.message); }
  }
  console.log(`마저 채우기: ${finished}건`);
}

// 3. 보수: 캐시는 들어갔는데 도중에 끊겨 reel_places/saved_places가 비어 있는 시드 릴스를 채운다(멱등)
if (!DRY) {
  const { data: mine } = await sb.from("reels").select("id, extraction_id, processing_token").eq("user_id", seed_user_id).not("extraction_id", "is", null);
  let repaired = 0;
  for (const r of mine ?? []) {
    const { count } = await sb.from("reel_places").select("*", { count: "exact", head: true }).eq("reel_id", r.id);
    if (count > 0) continue;
    const { data: eps } = await sb.from("reel_extraction_places").select("place_id, position").eq("extraction_id", r.extraction_id).order("position");
    if (!eps || !eps.length) continue;
    const now = new Date().toISOString();
    await sb.from("reel_places").upsert(eps.map((e) => ({ reel_id: r.id, place_id: e.place_id, position: e.position, review_status: "SAVED", reviewed_at: now, processing_token: r.processing_token })), { onConflict: "reel_id,place_id", ignoreDuplicates: true });
    const saves = [];
    for (const e of eps) { const { data: pr } = await sb.from("places").select("thumbnail_url").eq("id", e.place_id).maybeSingle(); saves.push({ user_id: seed_user_id, place_id: e.place_id, thumbnail_url: pr?.thumbnail_url ?? null, last_saved_at: now }); }
    await sb.from("saved_places").upsert(saves, { onConflict: "user_id,place_id", ignoreDuplicates: true });
    repaired++; console.log(`보수 ${r.id} (장소 ${eps.length})`);
  }
  console.log(`보수: ${repaired}건`);
}
