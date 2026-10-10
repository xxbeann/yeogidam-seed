// 장소 썸네일 복사본을 정리한다. 시드 적재가 장소마다 게시물 대표 이미지를 seed/{카카오ID}-manual.jpg 로 한 번 더 올려서,
// 같은 내용(eTag 가 같은)의 릴스 썸네일 reels/{id}.jpg 가 이미 있는 경우가 많다(2026-10-10 기준 9,071개, 약 0.71GB).
// 장소(places)와 시드 계정 보관함(saved_places)의 썸네일 주소를 같은 내용의 릴스 썸네일 주소로 바꾼 뒤, 아무도 안 쓰게 된 seed/ 파일을 지운다.
// 실사용자 보관함 행이 쓰는 파일은 그 행을 고치지 않고 파일도 남긴다. 바꾸기 전후 주소는 data/thumb_dedup_log.json 에 남긴다(되돌릴 때 쓴다).
// 사용 (seed/ 에서): set -a; source .env.local; set +a; export SUPABASE_URL=https://hbbrgudsbvnwuylxqlta.supabase.co
//   node scripts/dedup_place_thumbs.mjs --dry-run      (바꿀 장소 수와 지울 파일 수, 줄어들 용량만 센다)
//   node scripts/dedup_place_thumbs.mjs                (주소를 바꾸고 파일을 지운다)
import { createClient } from "@supabase/supabase-js";
import { writeFileSync } from "node:fs";

const url = process.env.SUPABASE_URL, key = process.env.SUPABASE_SERVICE_ROLE_KEY;
if (!url || !key) { console.error("SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY 필요"); process.exit(1); }
const DRY = process.argv.includes("--dry-run"), BUCKET = "place-thumbnails", SEED_USER = "2507752c-cfe6-4c3c-bf04-3cc4c473aa8d";
const ROOT = new URL("../", import.meta.url).pathname;
const sb = createClient(url, key), pub = (path) => `${url}/storage/v1/object/public/${BUCKET}/${path}`;

async function listAll(prefix) {   // 버킷 폴더의 파일 전부(이름, eTag, 크기)
  const out = [];
  for (let offset = 0; ; offset += 1000) {
    const { data, error } = await sb.storage.from(BUCKET).list(prefix, { limit: 1000, offset, sortBy: { column: "name", order: "asc" } });
    if (error) throw new Error(`list ${prefix}: ${error.message}`);
    out.push(...data.filter((f) => f.id).map((f) => ({ path: `${prefix}/${f.name}`, etag: f.metadata?.eTag, size: f.metadata?.size ?? 0 })));
    if (data.length < 1000) return out;
  }
}
async function rowsUsing(table, col, value, extra) {
  let q = sb.from(table).select(table === "places" ? "id" : "user_id, place_id").eq(col, value);
  if (extra) q = extra(q);
  const { data, error } = await q; if (error) throw new Error(`${table}: ${error.message}`); return data ?? [];
}

const reels = await listAll("reels"), seeds = await listAll("seed");
const byEtag = new Map(); for (const r of reels) if (r.etag && !byEtag.has(r.etag)) byEtag.set(r.etag, r.path);
const st = { seed_files: seeds.length, same_as_reel: 0, places_repointed: 0, seed_saved_repointed: 0, kept_for_real_users: 0, deleted: 0, freed_bytes: 0 }, log = [], toDelete = [];
for (const f of seeds) {
  const twin = f.etag && byEtag.get(f.etag);
  if (!twin) continue;
  st.same_as_reel++;
  const oldUrl = pub(f.path), newUrl = pub(twin);
  const realRows = await rowsUsing("saved_places", "thumbnail_url", oldUrl, (q) => q.neq("user_id", SEED_USER));
  if (realRows.length) { st.kept_for_real_users++; continue; }   // 실사용자 행은 고치지 않는다
  const placeRows = await rowsUsing("places", "thumbnail_url", oldUrl);
  const seedRows = await rowsUsing("saved_places", "thumbnail_url", oldUrl, (q) => q.eq("user_id", SEED_USER));
  if (!DRY) {
    if (placeRows.length) { const { error } = await sb.from("places").update({ thumbnail_url: newUrl }).eq("thumbnail_url", oldUrl); if (error) throw new Error(`places update: ${error.message}`); }
    if (seedRows.length) { const { error } = await sb.from("saved_places").update({ thumbnail_url: newUrl }).eq("user_id", SEED_USER).eq("thumbnail_url", oldUrl); if (error) throw new Error(`saved_places update: ${error.message}`); }
  }
  st.places_repointed += placeRows.length; st.seed_saved_repointed += seedRows.length;
  log.push({ file: f.path, old_url: oldUrl, new_url: newUrl, places: placeRows.map((r) => r.id), seed_saved: seedRows.map((r) => r.place_id) });
  toDelete.push(f);
}
// 지우기 전에 남은 참조가 없는지 다시 본다(장소, 보관함 어디에서도 안 쓰는 파일만 지운다)
for (let i = 0; i < toDelete.length; i += 100) {
  const part = [];
  for (const f of toDelete.slice(i, i + 100)) {
    const left = (await rowsUsing("places", "thumbnail_url", pub(f.path))).length + (await rowsUsing("saved_places", "thumbnail_url", pub(f.path))).length;
    if (!left || DRY) part.push(f);
  }
  if (!DRY && part.length) { const { error } = await sb.storage.from(BUCKET).remove(part.map((f) => f.path)); if (error) throw new Error(`remove: ${error.message}`); }
  st.deleted += part.length; st.freed_bytes += part.reduce((a, f) => a + f.size, 0);
}
if (!DRY) writeFileSync(`${ROOT}data/thumb_dedup_log.json`, JSON.stringify(log, null, 1));
console.log(`${DRY ? "(dry-run) " : ""}${JSON.stringify({ ...st, freed_mb: Math.round(st.freed_bytes / 1e6) })}`);
