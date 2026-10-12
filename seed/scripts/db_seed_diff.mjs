// 시드 파일(zones/*/rounds/*/seed_data.json)과 운영 Supabase 의 시드 계정 행이 얼마나 다른지 센다. 읽기만 하고 아무것도 고치지 않는다.
// 비교: 게시물마다 시드 파일의 장소 목록과, 시드 계정 reels 행이 가리키는 캐시(reel_extraction_places)와 릴스 장소(reel_places)의 장소 목록,
// 캐시의 cacheable 과 pipeline_version. 시드 파일에 없는 시드 계정 게시물은 장소가 없어야 하고 캐시가 꺼져 있어야 한다.
// 군자 시드(zones/gunja)는 운영 DB 의 행을 지우지 않기로 했으므로(CLAUDE.md) 군자 게시물의 남는 연결은 차이로 세지 않는다.
// 사용 (seed/ 에서): set -a; source .env.local; set +a; export SUPABASE_URL=https://hbbrgudsbvnwuylxqlta.supabase.co
//   node scripts/db_seed_diff.mjs        → zones/_review/db_sync_diff.json 과 요약 출력
import { createClient } from "@supabase/supabase-js";
import { readFileSync, writeFileSync, readdirSync, existsSync } from "node:fs";

const url = process.env.SUPABASE_URL, key = process.env.SUPABASE_SERVICE_ROLE_KEY;
if (!url || !key) { console.error("SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY 필요"); process.exit(1); }
const ROOT = new URL("../", import.meta.url).pathname, SEED_USER = "2507752c-cfe6-4c3c-bf04-3cc4c473aa8d";
const sb = createClient(url, key);

// 1. 시드 파일: 게시물 → 장소 목록(회차를 합침), 장소 정보
const want = new Map(), zoneOf = new Map(), gunja = new Set(), filePlaces = new Map();
for (const zone of readdirSync(`${ROOT}zones`)) {
  const rd = `${ROOT}zones/${zone}/rounds`;
  if (!existsSync(rd)) continue;
  for (const round of readdirSync(rd)) {
    const f = `${rd}/${round}/seed_data.json`;
    if (!existsSync(f)) continue;
    const sd = JSON.parse(readFileSync(f));
    for (const p of sd.places) filePlaces.set(String(p.kakao_place_id), p);
    for (const r of sd.reels) {
      const ids = want.get(r.shortcode) ?? [];
      for (const k of r.kakao_place_ids) if (!ids.includes(String(k))) ids.push(String(k));
      want.set(r.shortcode, ids);
      if (!zoneOf.has(r.shortcode) || zone !== "gunja") zoneOf.set(r.shortcode, zone);
      if (zone === "gunja") gunja.add(r.shortcode);
    }
  }
}

// 2. 운영 DB: 시드 계정 게시물, 그 캐시, 연결
async function all(table, cols, filter) {
  const out = [];
  for (let from = 0; ; from += 1000) {
    let q = sb.from(table).select(cols).range(from, from + 999);
    q = filter(q);
    const { data, error } = await q;
    if (error) throw new Error(`${table}: ${error.message}`);
    out.push(...data);
    if (data.length < 1000) return out;
  }
}
async function byIds(table, cols, col, ids) {
  const out = [];
  for (let i = 0; i < ids.length; i += 150) {
    const { data, error } = await sb.from(table).select(cols).in(col, ids.slice(i, i + 150)).limit(5000);
    if (error) throw new Error(`${table}: ${error.message}`);
    out.push(...data);
  }
  return out;
}
const reels = await all("reels", "id, instagram_shortcode, extraction_id, place_id", (q) => q.eq("user_id", SEED_USER).order("id"));
const exts = await byIds("reel_extractions", "id, worker_reel_id, cacheable, pipeline_version, processing_status", "id", [...new Set(reels.map((r) => r.extraction_id).filter(Boolean))]);
const extById = new Map(exts.map((e) => [e.id, e]));
const rep = await byIds("reel_extraction_places", "extraction_id, place_id, position", "extraction_id", exts.map((e) => e.id));
const rp = await byIds("reel_places", "reel_id, place_id, position", "reel_id", reels.map((r) => r.id));
const placeIds = [...new Set([...rep, ...rp].map((x) => x.place_id))];
const places = await byIds("places", "id, kakao_place_id, thumbnail_url", "id", placeIds);
const kidOf = new Map(places.map((p) => [p.id, String(p.kakao_place_id)]));
const wantedKids = [...new Set([...want.values()].flat())];
const known = await byIds("places", "kakao_place_id", "kakao_place_id", wantedKids);
const inDb = new Set(known.map((p) => String(p.kakao_place_id)));

// 3. 비교
const group = (rows, keyCol) => { const m = new Map(); for (const x of rows) { const a = m.get(x[keyCol]) ?? []; a.push(x); m.set(x[keyCol], a); } return m; };
const repBy = group(rep, "extraction_id"), rpBy = group(rp, "reel_id");
const st = { file_reels: want.size, db_seed_reels: reels.length, file_reel_not_in_db: 0, same: 0, add_links: 0, drop_links: 0, reels_to_add: 0, reels_to_drop: 0,
  cache_should_turn_on: 0, cache_should_turn_off: 0, not_own_cache: 0, reel_places_mismatch: 0, places_missing_in_db: 0, pipeline: {} };
const rows = [], dbShort = new Set();
for (const r of reels) {
  dbShort.add(r.instagram_shortcode);
  const e = extById.get(r.extraction_id);
  if (e) st.pipeline[e.pipeline_version] = (st.pipeline[e.pipeline_version] ?? 0) + 1;
  const own = e && e.worker_reel_id === r.id;
  if (!own) { st.not_own_cache++; continue; }
  const have = (repBy.get(e.id) ?? []).sort((a, b) => a.position - b.position).map((x) => kidOf.get(x.place_id));
  const haveRp = (rpBy.get(r.id) ?? []).sort((a, b) => a.position - b.position).map((x) => kidOf.get(x.place_id));
  const wantIds = want.get(r.instagram_shortcode) ?? [];
  const add = wantIds.filter((k) => !have.includes(k));
  const drop = gunja.has(r.instagram_shortcode) ? [] : have.filter((k) => !wantIds.includes(k));
  const cacheOn = wantIds.length > 0;
  const rpOff = [...new Set(haveRp)].sort().join() !== [...new Set(have)].sort().join();
  if (rpOff) st.reel_places_mismatch++;
  if (!add.length && !drop.length && e.cacheable === cacheOn && !rpOff) { st.same++; continue; }
  st.add_links += add.length; st.drop_links += drop.length; if (add.length) st.reels_to_add++; if (drop.length) st.reels_to_drop++;
  if (cacheOn && !e.cacheable) st.cache_should_turn_on++;
  if (!cacheOn && e.cacheable) st.cache_should_turn_off++;
  rows.push({ shortcode: r.instagram_shortcode, zone: zoneOf.get(r.instagram_shortcode) ?? null, reel_id: r.id, extraction_id: e.id, cacheable: e.cacheable, pipeline_version: e.pipeline_version,
    in_file: want.has(r.instagram_shortcode), have, want: wantIds, add, drop, reel_places_mismatch: rpOff });
}
const notInDb = [...want.keys()].filter((s) => !dbShort.has(s));
st.file_reel_not_in_db = notInDb.length;
const missing = wantedKids.filter((k) => !inDb.has(k));
st.places_missing_in_db = missing.length;
writeFileSync(`${ROOT}zones/_review/db_sync_diff.json`, JSON.stringify({ generated: new Date().toISOString(), summary: st, reels: rows, file_reels_not_in_db: notInDb,
  places_missing_in_db: missing.map((k) => ({ kakao_place_id: k, name: filePlaces.get(k)?.name ?? null })) }, null, 1));
console.log(JSON.stringify(st));
const byZone = {};
for (const x of rows) byZone[x.zone ?? "파일에 없음"] = (byZone[x.zone ?? "파일에 없음"] ?? 0) + 1;
console.log("다른 게시물 zone 별", JSON.stringify(byZone));
