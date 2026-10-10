// 지점 정정(fix_place_links.mjs)으로 새로 넣은 장소의 썸네일을 채운다. 적재 로더와 같은 방식이다.
// 그 장소가 붙은 시드 릴스의 썸네일(place-thumbnails/reels/...) 주소를 같이 쓰고, 그런 릴스가 없을 때만 회차 seed_data.json 의
// thumbnail_file(연결된 게시물의 대표 이미지)을 640px 로 줄여 place-thumbnails/seed/{카카오ID}-manual.jpg 에 올린다(2026-10-10 부터, 같은 이미지를 두 번 올리지 않는다).
// places.thumbnail_url 이 비어 있을 때만 채운다. 시드 계정 보관함(saved_places)의 같은 장소 썸네일도 비어 있으면 채운다.
// 사용 (seed/ 에서): set -a; source .env.local; set +a; export SUPABASE_URL=https://hbbrgudsbvnwuylxqlta.supabase.co
//   node scripts/fill_place_thumbs.mjs --zone gwangju [--dry-run] [--ids 1848582878,...]
import { createClient } from "@supabase/supabase-js";
import Jimp from "jimp";
import { readFileSync, existsSync } from "node:fs";
import { globSync } from "node:fs";

const url = process.env.SUPABASE_URL, key = process.env.SUPABASE_SERVICE_ROLE_KEY;
if (!url || !key) { console.error("SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY 필요"); process.exit(1); }
const argv = process.argv, DRY = argv.includes("--dry-run"), zone = argv[argv.indexOf("--zone") + 1];
const ROOT = new URL("../", import.meta.url).pathname, Z = `${ROOT}zones/${zone}/`;
const seedUser = JSON.parse(readFileSync(`${Z}zone.json`)).seed_user_id;
const newIds = argv.includes("--ids") ? argv[argv.indexOf("--ids") + 1].split(",") : Object.keys(JSON.parse(readFileSync(`${Z}data/region_audit/new_places.json`)));   // --ids 로 카카오 ID 를 직접 줄 수도 있다
const thumbOf = {};   // 카카오 ID → 회차 seed_data 의 thumbnail_file
for (const f of globSync(`${Z}rounds/*/seed_data.json`)) for (const p of JSON.parse(readFileSync(f)).places) if (p.thumbnail_file && !thumbOf[p.kakao_place_id]) thumbOf[p.kakao_place_id] = p.thumbnail_file;
const sb = createClient(url, key), BUCKET = "place-thumbnails", MAX = 640, Q = 78;
async function resize(path) { const img = await Jimp.read(path); const s = MAX / Math.max(img.getWidth(), img.getHeight()); if (s < 1) img.resize(Math.round(img.getWidth() * s), Jimp.AUTO); return img.quality(Q).getBufferAsync(Jimp.MIME_JPEG); }
const st = { filled: 0, already: 0, not_in_db: 0, no_image: 0, saved_updated: 0, failed: 0 };
for (const kid of newIds) {
  try {
    const { data: p } = await sb.from("places").select("id, thumbnail_url").eq("kakao_place_id", kid).maybeSingle();
    if (!p) { st.not_in_db++; continue; }
    if (p.thumbnail_url) { st.already++; continue; }
    const { data: rp } = await sb.from("reel_places").select("reel_id").eq("place_id", p.id).limit(50);
    const { data: rr } = rp?.length ? await sb.from("reels").select("instagram_thumbnail_url").in("id", rp.map((x) => x.reel_id)).eq("user_id", seedUser)
      .like("instagram_thumbnail_url", `%/${BUCKET}/reels/%`).limit(1) : { data: [] };
    let thumb = rr?.[0]?.instagram_thumbnail_url ?? null;   // 같은 게시물 대표 이미지가 이미 릴스 썸네일로 올라가 있다
    if (thumb) st.shared = (st.shared ?? 0) + 1;
    else {
      const file = thumbOf[kid] && `${Z}${thumbOf[kid]}`;
      if (!file || !existsSync(file)) { st.no_image++; console.warn(`이미지 없음 ${kid}`); continue; }
      if (DRY) { st.filled++; continue; }
      const path = `seed/${kid}-manual.jpg`;
      const { error: e1 } = await sb.storage.from(BUCKET).upload(path, await resize(file), { contentType: "image/jpeg", upsert: true, cacheControl: "31536000" });
      if (e1) throw new Error(`storage ${path}: ${e1.message}`);
      thumb = `${url}/storage/v1/object/public/${BUCKET}/${path}`;
    }
    if (DRY) { st.filled++; continue; }
    const { error: e2 } = await sb.from("places").update({ thumbnail_url: thumb, thumbnail_source: "manual" }).eq("id", p.id).is("thumbnail_url", null);
    if (e2) throw new Error(`places: ${e2.message}`);
    const { data: sv } = await sb.from("saved_places").update({ thumbnail_url: thumb }).eq("user_id", seedUser).eq("place_id", p.id).is("thumbnail_url", null).select("place_id");
    st.saved_updated += sv?.length ?? 0; st.filled++;
  } catch (e) { st.failed++; console.error(`실패 ${kid}:`, e.message); }
}
console.log(`${zone}${DRY ? " (dry-run)" : ""}: 새 장소 ${newIds.length} ${JSON.stringify(st)}`);
