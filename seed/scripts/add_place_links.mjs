// 카카오맵 웹 검색으로 되찾은 지점을 운영 DB 의 시드 게시물에 다시 붙인다(apply_web_recovery.py 가 만든 web_changes.json 을 읽는다).
// 사용 (seed/ 에서): set -a; source .env.local; set +a; export SUPABASE_URL=https://hbbrgudsbvnwuylxqlta.supabase.co
//   node scripts/add_place_links.mjs --zone gwangju --dry-run
//   node scripts/add_place_links.mjs --zone gwangju
// 시드 계정의 reels 행과 그 행이 만든 캐시만 고친다. 빠졌던 자리(position)에 캐시 장소와 릴스 장소를 넣고, 시드 보관함에 넣고,
// 지점 정정 때 장소가 다 빠져 cacheable=false 로 내렸던 캐시는 다시 true 로 올린다. 새 장소는 좌표와 주소만 넣는다(썸네일은 fill_place_thumbs.mjs).
import { createClient } from "@supabase/supabase-js";
import { readFileSync, writeFileSync } from "node:fs";

const url = process.env.SUPABASE_URL, key = process.env.SUPABASE_SERVICE_ROLE_KEY;
if (!url || !key) { console.error("SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY 필요"); process.exit(1); }
const argv = process.argv, DRY = argv.includes("--dry-run"), zone = argv[argv.indexOf("--zone") + 1];
const ROOT = new URL("../", import.meta.url).pathname, AUD = `${ROOT}zones/${zone}/data/region_audit/`;
const seedUser = JSON.parse(readFileSync(`${ROOT}zones/${zone}/zone.json`)).seed_user_id;
const changes = JSON.parse(readFileSync(`${AUD}web_changes.json`)), newPlaces = JSON.parse(readFileSync(`${AUD}web_new_places.json`));
const sb = createClient(url, key);
const st = { linked: 0, already: 0, recached: 0, place_inserted: 0, skip_no_reel: 0, skip_not_seed_cache: 0 }, log = [];
async function placeOf(kid) {
  const { data } = await sb.from("places").select("id, thumbnail_url").eq("kakao_place_id", kid).maybeSingle();
  if (data) return data;
  if (DRY) return { id: `dry-${kid}`, thumbnail_url: null };
  const p = newPlaces[kid];
  const { data: ins, error } = await sb.from("places").insert({ kakao_place_id: p.kakao_place_id, name: p.name, category: p.category, road_address: p.road_address, address: p.address,
    latitude: p.latitude, longitude: p.longitude, kakao_place_url: `https://map.kakao.com/link/map/${p.kakao_place_id}`, telephone: p.telephone }).select("id, thumbnail_url").single();
  if (error) throw new Error(`places insert ${kid}: ${error.message}`);
  st.place_inserted++; return ins;
}
for (const c of changes) {
  try {
    const { data: reel } = await sb.from("reels").select("id, extraction_id, place_id, processing_token").eq("user_id", seedUser).eq("instagram_shortcode", c.shortcode).maybeSingle();
    if (!reel) { st.skip_no_reel++; continue; }
    const { data: ext } = await sb.from("reel_extractions").select("id, worker_reel_id, cacheable").eq("id", reel.extraction_id).maybeSingle();
    if (!ext || ext.worker_reel_id !== reel.id) { st.skip_not_seed_cache++; continue; }
    const p = await placeOf(c.new_kakao_place_id);
    const { data: has } = await sb.from("reel_extraction_places").select("place_id").eq("extraction_id", ext.id).eq("place_id", p.id);
    if (has?.length) { st.already++; continue; }
    const now = new Date().toISOString(), entry = { ...c, reel_id: reel.id, extraction_id: ext.id, place: p.id };
    if (!DRY) {
      const { error: e1 } = await sb.from("reel_extraction_places").upsert({ extraction_id: ext.id, place_id: p.id, position: c.position }, { onConflict: "extraction_id,place_id", ignoreDuplicates: true });
      if (e1) throw new Error(`reel_extraction_places: ${e1.message}`);
      const { error: e2 } = await sb.from("reel_places").upsert({ reel_id: reel.id, place_id: p.id, position: c.position, review_status: "SAVED", reviewed_at: now, processing_token: reel.processing_token }, { onConflict: "reel_id,place_id", ignoreDuplicates: true });
      if (e2) throw new Error(`reel_places: ${e2.message}`);
      await sb.from("saved_places").upsert({ user_id: seedUser, place_id: p.id, thumbnail_url: p.thumbnail_url ?? null, last_saved_at: now }, { onConflict: "user_id,place_id", ignoreDuplicates: true });
      if (!reel.place_id) await sb.from("reels").update({ place_id: p.id }).eq("id", reel.id).eq("user_id", seedUser);
    }
    if (!ext.cacheable && c.uncached) { entry.recached = true; st.recached++; if (!DRY) await sb.from("reel_extractions").update({ cacheable: true }).eq("id", ext.id); }
    st.linked++; log.push(entry);
  } catch (e) { console.error(`실패 ${c.shortcode}:`, e.message); log.push({ ...c, error: e.message }); }
}
if (!DRY) writeFileSync(`${AUD}web_fix_log.json`, JSON.stringify(log, null, 1));
console.log(`${zone}${DRY ? " (dry-run)" : ""}: ${JSON.stringify(st)}`);
