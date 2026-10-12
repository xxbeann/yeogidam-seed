// 시드 캐시의 분석 버전(reel_extractions.pipeline_version)을 앱이 지금 쓰는 버전으로 올린다.
// 앱(save-instagram-reel)은 같은 shortcode 와 같은 버전의 캐시만 다시 쓰므로, 배포본 PIPELINE_VERSION 이 바뀌면 시드 캐시도 따라 올려야 한다.
// 2026-10-10 04:37 KST 에 PIPELINE_VERSION 이 11 로 재배포된 뒤 v10 시드 캐시가 한 번도 쓰이지 않았다(2026-10-12 확인).
// 캐시 행의 모양(열과 값 형식)이 바뀌지 않았다는 확인을 배포한 사람에게 받은 뒤에만 쓴다(v11 은 러키가 배포, 모양 같음, 2026-10-12 사용자 확인).
// 고치는 범위: 시드 계정 reels 행이 만든 캐시(worker_reel_id 가 그 행)이면서 --from 버전인 것만. 실사용자 캐시는 건드리지 않는다.
// 같은 shortcode 에 --to 버전의 활성 캐시(진행 중이거나, 완료되고 cacheable)가 이미 있으면 유일 인덱스(reel_extractions_active_cache_key)에 걸리므로,
// 켜진 시드 캐시는 올리지 않고 기록만 한다. --turn-on 을 주면, 시드 파일에 장소가 있는데 옛 버전의 다른 캐시와 겹쳐 꺼 두었던 시드 캐시를 새 버전에서 켠다.
// 사용 (seed/ 에서): set -a; source .env.local; set +a; export SUPABASE_URL=https://hbbrgudsbvnwuylxqlta.supabase.co
//   node scripts/bump_seed_pipeline.mjs --from 10 --to 11 --turn-on --dry-run
//   node scripts/bump_seed_pipeline.mjs --from 10 --to 11 --turn-on          → zones/_review/pipeline_bump_log.json
import { createClient } from "@supabase/supabase-js";
import { readFileSync, writeFileSync, readdirSync, existsSync } from "node:fs";

const url = process.env.SUPABASE_URL, key = process.env.SUPABASE_SERVICE_ROLE_KEY;
if (!url || !key) { console.error("SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY 필요"); process.exit(1); }
const argv = process.argv, DRY = argv.includes("--dry-run"), TURN_ON = argv.includes("--turn-on");
const FROM = Number(argv[argv.indexOf("--from") + 1]), TO = Number(argv[argv.indexOf("--to") + 1]);
if (!(FROM > 0 && TO > FROM)) { console.error("--from <옛 버전> --to <새 버전> 필요"); process.exit(1); }
const ROOT = new URL("../", import.meta.url).pathname, SEED_USER = "2507752c-cfe6-4c3c-bf04-3cc4c473aa8d";
const sb = createClient(url, key);

const inFile = new Set();   // 시드 파일에 장소가 있는 게시물
for (const zone of readdirSync(`${ROOT}zones`)) {
  const rd = `${ROOT}zones/${zone}/rounds`;
  if (!existsSync(rd)) continue;
  for (const round of readdirSync(rd)) {
    const f = `${rd}/${round}/seed_data.json`;
    if (existsSync(f)) for (const r of JSON.parse(readFileSync(f)).reels) if (r.kakao_place_ids.length) inFile.add(r.shortcode);
  }
}
async function all(table, cols, filter) {
  const out = [];
  for (let from = 0; ; from += 1000) {
    const { data, error } = await filter(sb.from(table).select(cols).range(from, from + 999));
    if (error) throw new Error(`${table}: ${error.message}`);
    out.push(...data);
    if (data.length < 1000) return out;
  }
}
async function byIds(table, cols, col, ids, extra = (q) => q) {
  const out = [];
  for (let i = 0; i < ids.length; i += 150) {
    const { data, error } = await extra(sb.from(table).select(cols).in(col, ids.slice(i, i + 150)).limit(5000));
    if (error) throw new Error(`${table}: ${error.message}`);
    out.push(...data);
  }
  return out;
}
const reels = await all("reels", "id, instagram_shortcode, extraction_id", (q) => q.eq("user_id", SEED_USER).order("id"));
const reelById = new Map(reels.map((r) => [r.id, r]));
const exts = (await byIds("reel_extractions", "id, instagram_shortcode, worker_reel_id, pipeline_version, processing_status, cacheable", "id", [...new Set(reels.map((r) => r.extraction_id).filter(Boolean))]))
  .filter((e) => reelById.has(e.worker_reel_id) && reelById.get(e.worker_reel_id).extraction_id === e.id && e.pipeline_version === FROM);
const shorts = [...new Set(exts.map((e) => e.instagram_shortcode))];
const active = (await byIds("reel_extractions", "id, instagram_shortcode, processing_status, cacheable", "instagram_shortcode", shorts, (q) => q.eq("pipeline_version", TO)))
  .filter((e) => ["PENDING", "PROCESSING"].includes(e.processing_status) || (e.processing_status === "COMPLETED" && e.cacheable));
const taken = new Set(active.map((e) => e.instagram_shortcode));
const placeCount = new Map();
for (const x of await byIds("reel_extraction_places", "extraction_id", "extraction_id", exts.map((e) => e.id))) placeCount.set(x.extraction_id, (placeCount.get(x.extraction_id) ?? 0) + 1);

const bump = [], skipped = [], turnOn = [];
const seen = new Map();
for (const e of exts) {
  const on = e.processing_status === "COMPLETED" && e.cacheable;
  if (on && taken.has(e.instagram_shortcode)) { skipped.push({ ...e, why: `같은 shortcode 에 v${TO} 활성 캐시가 이미 있다` }); continue; }
  if (on && seen.has(e.instagram_shortcode)) { skipped.push({ ...e, why: "같은 shortcode 의 켜진 시드 캐시가 둘이다" }); continue; }
  if (on) seen.set(e.instagram_shortcode, e.id);
  bump.push(e);
  if (TURN_ON && !e.cacheable && e.processing_status === "COMPLETED" && inFile.has(e.instagram_shortcode) && (placeCount.get(e.id) ?? 0) > 0
      && !taken.has(e.instagram_shortcode) && !seen.has(e.instagram_shortcode)) { turnOn.push(e); seen.set(e.instagram_shortcode, e.id); }
}
const st = { seed_caches_at_from: exts.length, bump: bump.length, skipped: skipped.length, turn_on: turnOn.length, updated: 0, turned_on: 0, errors: 0 };
if (!DRY) {
  for (let i = 0; i < bump.length; i += 200) {
    const ids = bump.slice(i, i + 200).map((e) => e.id);
    const { data, error } = await sb.from("reel_extractions").update({ pipeline_version: TO }).in("id", ids).eq("pipeline_version", FROM).select("id");
    if (error) { st.errors++; console.error(`올리기 실패(${i}~):`, error.message); continue; }
    st.updated += data.length;
  }
  for (const e of turnOn) {
    const { error } = await sb.from("reel_extractions").update({ cacheable: true }).eq("id", e.id).eq("pipeline_version", TO);
    if (error) { st.errors++; e.error = error.message; } else st.turned_on++;
  }
  writeFileSync(`${ROOT}zones/_review/pipeline_bump_log.json`, JSON.stringify({ at: new Date().toISOString(), from: FROM, to: TO, summary: st,
    bumped_ids: bump.map((e) => e.id), skipped, turned_on: turnOn.map((e) => ({ id: e.id, shortcode: e.instagram_shortcode, error: e.error ?? null })) }, null, 1));
}
console.log(`${DRY ? "(dry-run) " : ""}${JSON.stringify(st)}`);
if (skipped.length) console.log("올리지 않은 캐시:", skipped.slice(0, 10).map((e) => `${e.instagram_shortcode}(${e.why})`).join(", "));
if (turnOn.length) console.log("켤 캐시:", turnOn.map((e) => e.instagram_shortcode).join(", "));
