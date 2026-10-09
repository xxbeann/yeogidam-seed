// 이미 적재한 시드 게시물의 장소 연결을 고친다(apply_region_fix.py 가 만든 data/region_audit/changes.json 을 읽는다).
// 사용 (seed/ 에서): set -a; source .env.local; set +a; export SUPABASE_URL=https://hbbrgudsbvnwuylxqlta.supabase.co
//   node scripts/fix_place_links.mjs --zone gwangju --dry-run
//   node scripts/fix_place_links.mjs --zone gwangju
//   node scripts/fix_place_links.mjs --zone gwangju --changes unsure_changes.json --places unsure_new_places.json --log unsure_fix_log.json
// 고치는 범위: 시드 계정(seed_user_id)의 reels 행과, 그 행이 만든 캐시(reel_extractions.worker_reel_id 가 그 행)만 고친다. 실사용자 행은 건드리지 않는다.
//   replace: 캐시 장소(reel_extraction_places)와 릴스 장소(reel_places)의 옛 장소를 새 장소로 바꾸고, 새 장소를 시드 보관함(saved_places)에 넣는다.
//   drop:    두 테이블에서 옛 장소 연결을 지운다. 남은 장소가 없으면 캐시를 cacheable=false 로 내려 실사용 요청이 파이프라인을 타게 한다.
//   reels.place_id 가 옛 장소면 새 장소나 남은 첫 장소로 바꾼다. 새 장소가 places 에 없으면 좌표와 주소만 넣는다(썸네일은 비워 둔다).
// 바뀌기 전과 후는 data/region_audit/db_fix_log.json 에 남긴다.
import { createClient } from "@supabase/supabase-js";
import { readFileSync, writeFileSync } from "node:fs";

const url = process.env.SUPABASE_URL, key = process.env.SUPABASE_SERVICE_ROLE_KEY;
if (!url || !key) { console.error("SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY 필요"); process.exit(1); }
const argv = process.argv, DRY = argv.includes("--dry-run");
const zone = argv[argv.indexOf("--zone") + 1];
const ROOT = new URL("../", import.meta.url).pathname, AUD = `${ROOT}zones/${zone}/data/region_audit/`;
const seedUser = JSON.parse(readFileSync(`${ROOT}zones/${zone}/zone.json`)).seed_user_id;
const opt = (k, d) => argv.includes(k) ? argv[argv.indexOf(k) + 1] : d;   // --changes, --places, --log 로 다른 변경 목록을 줄 수 있다(보류 재판정 등)
const changes = JSON.parse(readFileSync(`${AUD}${opt("--changes", "changes.json")}`)), newPlaces = JSON.parse(readFileSync(`${AUD}${opt("--places", "new_places.json")}`));
const sb = createClient(url, key);
const st = { replace: 0, drop: 0, skip_no_reel: 0, skip_not_seed_cache: 0, skip_no_link: 0, uncached: 0, place_inserted: 0, real_user_reuse: 0 }, log = [];

async function placeId(kid, insert) {
  const { data } = await sb.from("places").select("id, thumbnail_url").eq("kakao_place_id", kid).maybeSingle();
  if (data || !insert) return data;
  const p = newPlaces[kid];
  if (DRY) return { id: `dry-${kid}`, thumbnail_url: null };
  const { data: ins, error } = await sb.from("places").insert({ kakao_place_id: p.kakao_place_id, name: p.name, category: p.category, road_address: p.road_address, address: p.address,
    latitude: p.latitude, longitude: p.longitude, kakao_place_url: `https://map.kakao.com/link/map/${p.kakao_place_id}`, telephone: p.telephone }).select("id, thumbnail_url").single();
  if (error) throw new Error(`places insert ${kid}: ${error.message}`);
  st.place_inserted++; return ins;
}
async function relink(table, col, ownerId, oldId, newId) {
  const { data: rows } = await sb.from(table).select("place_id, position").eq(col, ownerId);
  const before = (rows ?? []).map((r) => [r.place_id, r.position]);
  const hasOld = before.some(([p]) => p === oldId), hasNew = newId && before.some(([p]) => p === newId);
  if (!hasOld) return { before, changed: false };
  if (!DRY) {
    if (newId && !hasNew) { const { error } = await sb.from(table).update({ place_id: newId }).eq(col, ownerId).eq("place_id", oldId); if (error) throw new Error(`${table} update: ${error.message}`); }
    else { const { error } = await sb.from(table).delete().eq(col, ownerId).eq("place_id", oldId); if (error) throw new Error(`${table} delete: ${error.message}`); }
  }
  const after = before.filter(([p]) => p !== oldId).concat(newId && !hasNew ? [[newId, before.find(([p]) => p === oldId)[1]]] : []);
  return { before, after, changed: true };
}

for (const c of changes) {
  try {
    const { data: reel } = await sb.from("reels").select("id, extraction_id, place_id").eq("user_id", seedUser).eq("instagram_shortcode", c.shortcode).maybeSingle();
    if (!reel) { st.skip_no_reel++; continue; }
    const { data: ext } = await sb.from("reel_extractions").select("id, worker_reel_id, cacheable").eq("id", reel.extraction_id).maybeSingle();
    if (!ext || ext.worker_reel_id !== reel.id) { st.skip_not_seed_cache++; continue; }
    const oldP = await placeId(c.old_kakao_place_id, false);
    if (!oldP) { st.skip_no_link++; continue; }
    const newP = c.decision === "replace" ? await placeId(c.new_kakao_place_id, true) : null;
    const e1 = await relink("reel_extraction_places", "extraction_id", ext.id, oldP.id, newP?.id);
    const e2 = await relink("reel_places", "reel_id", reel.id, oldP.id, newP?.id);
    if (!e1.changed && !e2.changed) { st.skip_no_link++; continue; }
    const now = new Date().toISOString(), entry = { ...c, reel_id: reel.id, extraction_id: ext.id, old_place: oldP.id, new_place: newP?.id ?? null, extraction_places: e1, reel_places: e2, reel_place_id_before: reel.place_id };
    if (newP && !DRY) await sb.from("saved_places").upsert({ user_id: seedUser, place_id: newP.id, thumbnail_url: newP.thumbnail_url ?? null, last_saved_at: now }, { onConflict: "user_id,place_id", ignoreDuplicates: true });
    if (reel.place_id === oldP.id) {
      const first = (e2.after ?? []).sort((x, y) => x[1] - y[1])[0]?.[0] ?? null;
      entry.reel_place_id_after = first;
      if (!DRY) await sb.from("reels").update({ place_id: first }).eq("id", reel.id);
    }
    if ((e1.after ?? []).length === 0 && ext.cacheable) { entry.uncached = true; st.uncached++; if (!DRY) await sb.from("reel_extractions").update({ cacheable: false }).eq("id", ext.id); }
    const { count } = await sb.from("reels").select("id", { count: "exact", head: true }).eq("extraction_id", ext.id).neq("user_id", seedUser);
    if (count) { entry.real_user_reels = count; st.real_user_reuse += count; }
    st[c.decision]++; log.push(entry);
  } catch (e) { console.error(`실패 ${c.shortcode}:`, e.message); log.push({ ...c, error: e.message }); }
}
if (!DRY) writeFileSync(`${AUD}${opt("--log", "db_fix_log.json")}`, JSON.stringify(log, null, 1));
console.log(`${zone}${DRY ? " (dry-run)" : ""}: ${JSON.stringify(st)}`);
