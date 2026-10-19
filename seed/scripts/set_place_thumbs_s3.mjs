// 회차 장소의 썸네일을 S3 카카오 사진(yeogidam/prod/place-thumbnails/{카카오ID}.webp, data-migration 이 올림)으로 먼저 넣는다.
// 적재 로더(seed_loader_v10.mjs)는 썸네일이 없는 장소에 게시물 표지를 같이 쓰는데, 게시물 사진이 AI 예시 이미지처럼 가게 사진이 아닐 때 이 스크립트를 로더보다 먼저 돌린다(2026-10-19).
// 장소가 없으면 회차 seed_data.json 값으로 넣고, 있으면 thumbnail_url 이 비어 있을 때만 채운다(기존 썸네일은 그대로). S3 에 사진이 없으면 건너뛴다.
// 사용 (seed/ 에서): set -a; source .env.local; set +a; export SUPABASE_URL=https://hbbrgudsbvnwuylxqlta.supabase.co
//   node scripts/set_place_thumbs_s3.mjs --zone seoul --round 02-yeogidamm-promo --dry-run
//   node scripts/set_place_thumbs_s3.mjs --zone seoul --round 02-yeogidamm-promo
import { createClient } from "@supabase/supabase-js";
import { readFileSync } from "node:fs";

const url = process.env.SUPABASE_URL, key = process.env.SUPABASE_SERVICE_ROLE_KEY;
if (!url || !key) { console.error("SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY 필요"); process.exit(1); }
const argv = process.argv, DRY = argv.includes("--dry-run"), arg = k => argv.includes(k) ? argv[argv.indexOf(k) + 1] : null;
const zone = arg("--zone"), round = arg("--round");
if (!zone || !round) { console.error("--zone 과 --round 필요"); process.exit(1); }
const ROOT = new URL("../", import.meta.url).pathname;
const { places } = JSON.parse(readFileSync(`${ROOT}zones/${zone}/rounds/${round}/seed_data.json`));
const S3 = "https://techcourse-project-2026.s3.ap-northeast-2.amazonaws.com/yeogidam/prod/place-thumbnails";
const sb = createClient(url, key, { auth: { persistSession: false } });
const st = { inserted: 0, filled: 0, kept: 0, no_s3_photo: 0, failed: 0 };
for (const p of places) {
  try {
    const photo = `${S3}/${p.kakao_place_id}.webp`;
    const ok = (await fetch(photo, { method: "HEAD" }).catch(() => null))?.ok;
    const { data: ex, error: e0 } = await sb.from("places").select("id, thumbnail_url").eq("kakao_place_id", p.kakao_place_id).maybeSingle();
    if (e0) throw new Error(e0.message);
    if (ex?.thumbnail_url) { st.kept++; continue; }
    if (!ok) { st.no_s3_photo++; console.warn(`S3 카카오 사진 없음 ${p.kakao_place_id} ${p.name}`); continue; }
    if (DRY) { ex ? st.filled++ : st.inserted++; continue; }
    if (ex) {
      const { error } = await sb.from("places").update({ thumbnail_url: photo, thumbnail_source: "kakao" }).eq("id", ex.id).is("thumbnail_url", null);
      if (error) throw new Error(error.message); st.filled++;
    } else {
      const { error } = await sb.from("places").insert({ kakao_place_id: p.kakao_place_id, name: p.name, category: p.category ?? null, road_address: p.road_address ?? null, address: p.address ?? null,
        latitude: p.latitude, longitude: p.longitude, kakao_place_url: `https://map.kakao.com/link/map/${p.kakao_place_id}`, telephone: p.telephone ?? null,
        source_address: p.source_address ?? null, thumbnail_url: photo, thumbnail_source: "kakao" });
      if (error) throw new Error(error.message); st.inserted++;
    }
  } catch (e) { st.failed++; console.error(`실패 ${p.kakao_place_id} ${p.name}:`, e.message); }
}
console.log(`${zone}/${round}${DRY ? " (dry-run)" : ""}: ${JSON.stringify(st)}`);
