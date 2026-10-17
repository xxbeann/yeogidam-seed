// 운영 RDS 보정 뒤 data-migration 이 만든 차이 목록(data-migration/work/supabase_sync/<시각>/)을 운영 Supabase 에 써서 두 DB 를 같게 맞춘다.
// 실사용자 공유와 보관함을 고치는 일이라 CLAUDE.md 운영 DB 규칙(실사용자 행은 건드리지 않는다)의 예외이고, 사용자 결정(2026-10-17)으로 드라이런 숫자를 사용자가 확인한 뒤에만 쓴다.
// 쓰는 순서: 장소(places, 카카오 id 로 없을 때만) → 연결(reel_places, SAVED, 기존 연결 뒤 순서) → 보관(saved_places) → 옛 윤숲 정리 → 공유 상태(reels, COMPLETED, 실패 사유 비움)
// → 대표 사진이 빈 공유에 S3 게시물 표지 주소 채우기(사용자 요청, 2026-10-17, S3 에 표지가 있을 때만).
// 보관을 공유 상태보다 먼저 쓰는 까닭은, extraction_id 가 빈 AUTO_SAVE 공유를 COMPLETED 로 바꾸면 트리거(finalize_auto_save_reel)가 연결된 장소를 모두 보관함에 넣기 때문이다.
// 다시 돌려도 결과가 같다(이미 있는 행은 건너뛰고, 공유 상태는 FAILED 이거나 30분 넘게 멈춘 PROCESSING 일 때만 바꾼다).
// 회원 id 는 화면에 찍지 않고, 로그는 TSV 폴더(work/ 안, 개인정보라 밖으로 옮기지 않는다)에만 쓴다.
// 사용 (seed/ 에서): set -a; source .env.local; set +a; export SUPABASE_URL=https://hbbrgudsbvnwuylxqlta.supabase.co
//   node scripts/supabase_sync_rds.mjs --dir ../data-migration/work/supabase_sync/<시각> --dry-run
//   node scripts/supabase_sync_rds.mjs --dir ../data-migration/work/supabase_sync/<시각>
//   node scripts/supabase_sync_rds.mjs --dir ../data-migration/work/supabase_sync/<시각> --verify   (쓰지 않고 검증만)
import { createClient } from "@supabase/supabase-js";
import { readFileSync, writeFileSync } from "node:fs";

const url = process.env.SUPABASE_URL, key = process.env.SUPABASE_SERVICE_ROLE_KEY;
if (!url || !key) { console.error("SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY 필요"); process.exit(1); }
const argv = process.argv, DRY = argv.includes("--dry-run"), VERIFY = argv.includes("--verify"), DIR = argv[argv.indexOf("--dir") + 1];   // --verify 는 쓰지 않고 쓴 뒤 검증만 다시 한다
if (!argv.includes("--dir")) { console.error("--dir 필요"); process.exit(1); }
const sb = createClient(url, key, { auth: { persistSession: false } });
const tsv = n => { const [h, ...ls] = readFileSync(`${DIR}/${n}`, "utf8").split("\n").filter(l => l.trim()); const k = h.split("\t"); return ls.map(l => Object.fromEntries(l.split("\t").map((v, i) => [k[i], v]))); };
const utc = s => /[zZ]|[+-]\d\d:?\d\d$/.test(s) ? s : `${s.replace(" ", "T")}Z`;   // TSV 시각은 UTC 이고 시간대 표시가 없다
const norm = s => {   // 시각을 UTC 초와 마이크로초로 바꿔 비교한다(Supabase 는 서울 시간 +09:00 으로 돌려준다)
  const m = String(s).trim().replace(" ", "T").match(/^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.(\d+))?(Z|[+-]\d\d:?\d\d)?$/);
  if (!m) return String(s);
  const tz = !m[3] || m[3] === "Z" ? "Z" : m[3].replace(/^([+-]\d\d):?(\d\d)$/, "$1:$2");
  return `${Date.parse(m[1] + tz) / 1000}.${(m[2] ?? "").padEnd(6, "0").slice(0, 6)}`;
};
const shares = tsv("shares.tsv"), links = tsv("links_add.tsv"), saved = tsv("saved_add.tsv"), alias = tsv("saved_alias.tsv"), placesAdd = tsv("places_add.tsv");
const chunk = (a, n) => Array.from({ length: Math.ceil(a.length / n) }, (_, i) => a.slice(i * n, i * n + n));
async function selectIn(table, cols, col, values, more = q => q) {   // IN 목록을 나누고, 한 번에 1,000행인 응답은 쪽을 넘겨 모두 받는다
  const out = [];
  for (const part of chunk([...new Set(values)], 80)) {
    for (let from = 0; ; from += 1000) {
      const { data, error } = await more(sb.from(table).select(cols).in(col, part)).range(from, from + 999);
      if (error) throw new Error(`${table} 읽기: ${error.message}`);
      out.push(...data); if (data.length < 1000) break;
    }
  }
  return out;
}
const st = {}, problems = [];
const bump = (k, n = 1) => { st[k] = (st[k] ?? 0) + n; };

// 1. 장소
const kids = [...new Set([...links.map(r => r.kakao_place_id), ...saved.map(r => r.kakao_place_id), ...alias.flatMap(r => [r.old_kakao_place_id, r.new_kakao_place_id]), ...placesAdd.map(r => r.kakao_place_id)])];
const PA = new Map(placesAdd.map(p => [p.kakao_place_id, p]));
const P = new Map((await selectIn("places", "id, kakao_place_id, thumbnail_url", "kakao_place_id", kids)).map(p => [p.kakao_place_id, p]));
const missing = kids.filter(k => !P.has(k));
st.places_referenced = kids.length; st.places_in_supabase = kids.length - missing.length; st.places_to_insert = missing.length;
for (const k of missing) if (!PA.has(k)) problems.push(`장소 ${k} 가 Supabase 에도 places_add 에도 없음`);
if (!DRY && !VERIFY && missing.length) {
  for (const part of chunk(missing.filter(k => PA.has(k)), 100)) {
    const rows = part.map(k => { const p = PA.get(k); return { kakao_place_id: k, name: p.name, category: p.category || null, address: p.land_lot_address || null, road_address: p.road_address || null,
      latitude: p.latitude ? Number(p.latitude) : null, longitude: p.longitude ? Number(p.longitude) : null, kakao_place_url: p.kakao_place_url || `https://place.map.kakao.com/${k}`,
      telephone: p.telephone || null, thumbnail_url: p.thumbnail_url || null, thumbnail_source: p.thumbnail_url ? p.thumbnail_source.toLowerCase() : null }; });
    const { error } = await sb.from("places").upsert(rows, { onConflict: "kakao_place_id", ignoreDuplicates: true });
    if (error) throw new Error(`places 쓰기: ${error.message}`);
  }
  for (const p of await selectIn("places", "id, kakao_place_id, thumbnail_url", "kakao_place_id", missing)) P.set(p.kakao_place_id, p);
  st.places_inserted = missing.filter(k => P.has(k)).length;
}
const pid = k => P.get(k)?.id ?? `new:${k}`;   // 드라이런에서 아직 없는 장소는 임시 키로 센다

// 2. 공유와 연결
const reelIds = [...new Set([...shares.map(r => r.reel_id), ...links.map(r => r.reel_id)])];
const R = new Map((await selectIn("reels", "id, user_id, instagram_shortcode, processing_status, failure_reason, save_mode, extraction_id, processing_token, instagram_thumbnail_url, updated_at", "id", reelIds)).map(r => [r.id, r]));
for (const r of [...shares, ...links]) {
  const x = R.get(r.reel_id);
  if (!x) problems.push(`공유 ${r.reel_id.slice(0, 8)} 가 Supabase 에 없음`);
  else if (x.user_id !== r.user_id || x.instagram_shortcode !== r.shortcode) problems.push(`공유 ${r.reel_id.slice(0, 8)} 의 회원이나 shortcode 가 TSV 와 다름`);
}
const existingLinks = await selectIn("reel_places", "reel_id, place_id, position", "reel_id", reelIds);   // 트리거 점검에 쓰려고 상태를 바꿀 공유의 연결까지 읽는다
const linkSet = new Set(existingLinks.map(l => `${l.reel_id}|${l.place_id}`)), maxPos = new Map();
for (const l of existingLinks) maxPos.set(l.reel_id, Math.max(maxPos.get(l.reel_id) ?? -1, l.position));
const linkRows = [];
for (const r of links) {
  const k = `${r.reel_id}|${pid(r.kakao_place_id)}`;
  if (linkSet.has(k)) { bump("links_already"); continue; }
  linkSet.add(k);
  const pos = (maxPos.get(r.reel_id) ?? -1) + 1; maxPos.set(r.reel_id, pos);
  const t = utc(r.created_at_utc);
  linkRows.push({ reel_id: r.reel_id, kakao: r.kakao_place_id, position: pos, created_at: t, review_status: "SAVED", reviewed_at: t, processing_token: R.get(r.reel_id)?.processing_token ?? null });
}
st.links_total = links.length; st.links_to_insert = linkRows.length;

// 3. 보관
const users = [...new Set([...saved.map(r => r.user_id), ...alias.map(r => r.user_id), ...shares.map(r => r.user_id), ...links.map(r => r.user_id)])];
const relevantPlaceIds = [...new Set(kids.map(k => P.get(k)?.id).filter(Boolean))];
const existingSaved = relevantPlaceIds.length ? await selectIn("saved_places", "user_id, place_id, last_saved_at", "user_id", users, q => q.in("place_id", relevantPlaceIds)) : [];
const savedSet = new Set(existingSaved.map(s => `${s.user_id}|${s.place_id}`));
const savedRows = [];
for (const r of saved) {
  const k = `${r.user_id}|${pid(r.kakao_place_id)}`;
  if (savedSet.has(k)) { bump("saved_already"); continue; }
  const t = utc(r.last_saved_at_utc);
  savedRows.push({ user_id: r.user_id, kakao: r.kakao_place_id, created_at: t, last_saved_at: t });
}
st.saved_total = saved.length; st.saved_to_insert = savedRows.length;

// 4. 옛 윤숲 정리
const aliasPlan = [];
for (const r of alias) {
  const hasOld = savedSet.has(`${r.user_id}|${pid(r.old_kakao_place_id)}`), hasNew = savedSet.has(`${r.user_id}|${pid(r.new_kakao_place_id)}`);
  const ok = r.action === "update" ? hasOld && !hasNew : r.action === "delete" ? hasOld && hasNew : false;
  if (!ok) { problems.push(`옛 윤숲 ${r.action}: 지금 상태가 예상과 다름(옛 보관 ${hasOld}, 새 보관 ${hasNew})`); continue; }
  aliasPlan.push(r); bump(`alias_${r.action}`);
}

// 5. 트리거 점검: extraction_id 가 빈 AUTO_SAVE 공유를 COMPLETED 로 바꾸면 연결된 장소가 모두 보관함에 들어간다
const finalSaved = new Set([...savedSet, ...savedRows.map(s => `${s.user_id}|${pid(s.kakao)}`), ...aliasPlan.filter(a => a.action === "update").map(a => `${a.user_id}|${pid(a.new_kakao_place_id)}`)]);
const triggerReels = shares.map(s => R.get(s.reel_id)).filter(x => x && !x.extraction_id && x.save_mode === "AUTO_SAVE");
st.shares_trigger_path = triggerReels.length;
let triggerExtra = 0;
for (const x of triggerReels) {
  const places = [...existingLinks.filter(l => l.reel_id === x.id).map(l => l.place_id), ...linkRows.filter(l => l.reel_id === x.id).map(l => pid(l.kakao))];
  triggerExtra += places.filter(p => !finalSaved.has(`${x.user_id}|${p}`)).length;
}
st.trigger_extra_saves = triggerExtra;
if (triggerExtra) problems.push(`트리거가 TSV 에 없는 보관 ${triggerExtra} 개를 만들 수 있음`);

// 6. 공유 상태
const now = Date.now(), stale = 30 * 60 * 1000;
const shareTargets = [];
for (const s of shares) {
  const x = R.get(s.reel_id); if (!x) continue;
  bump(`shares_now_${x.processing_status}`);
  if (x.processing_status === "COMPLETED" && !x.failure_reason) { bump("shares_already_completed"); continue; }
  if (x.processing_status === "PROCESSING" && now - Date.parse(x.updated_at) < stale) { problems.push(`공유 ${s.reel_id.slice(0, 8)} 가 30분 안에 분석 중으로 바뀌어 이번에는 건너뜀`); continue; }
  if (!["FAILED", "PROCESSING"].includes(x.processing_status)) { problems.push(`공유 ${s.reel_id.slice(0, 8)} 의 상태가 ${x.processing_status} 라 건너뜀`); continue; }
  shareTargets.push(x);
}
st.shares_total = shares.length; st.shares_to_complete = shareTargets.length;
st.shares_save_mode = shareTargets.reduce((m, x) => ({ ...m, [x.save_mode]: (m[x.save_mode] ?? 0) + 1 }), {});
const S3_COVER = "https://techcourse-project-2026.s3.ap-northeast-2.amazonaws.com/yeogidam/prod/instagram-thumbnails", thumbFill = [];
for (const x of shareTargets.filter(x => !x.instagram_thumbnail_url)) {   // 1.1.x 히스토리에서 사진 없이 보이지 않게 data-migration 이 올린 표지를 쓴다
  const u = `${S3_COVER}/${x.instagram_shortcode}.webp`, r = await fetch(u, { method: "HEAD" }).catch(() => null);
  if (r?.ok) thumbFill.push({ id: x.id, url: u }); else bump("shares_thumbnail_not_on_s3");
}
st.shares_without_thumbnail = shareTargets.filter(x => !x.instagram_thumbnail_url).length; st.shares_thumbnail_fill = thumbFill.length;

if (!DRY && !VERIFY) {
  if (problems.length) { console.error("문제가 있어 쓰지 않음:\n  " + problems.join("\n  ")); process.exit(2); }
  for (const part of chunk(linkRows, 200)) {
    const rows = part.map(({ kakao, ...l }) => ({ ...l, place_id: P.get(kakao).id }));
    const { error } = await sb.from("reel_places").upsert(rows, { onConflict: "reel_id,place_id", ignoreDuplicates: true });
    if (error) throw new Error(`reel_places 쓰기: ${error.message}`);
  }
  for (const part of chunk(savedRows, 200)) {
    const rows = part.map(({ kakao, ...s }) => ({ ...s, place_id: P.get(kakao).id, thumbnail_url: P.get(kakao).thumbnail_url ?? null }));
    const { error } = await sb.from("saved_places").upsert(rows, { onConflict: "user_id,place_id", ignoreDuplicates: true });
    if (error) throw new Error(`saved_places 쓰기: ${error.message}`);
  }
  for (const a of aliasPlan) {
    const o = P.get(a.old_kakao_place_id), n = P.get(a.new_kakao_place_id);
    const q = a.action === "update"
      ? sb.from("saved_places").update({ place_id: n.id, thumbnail_url: n.thumbnail_url ?? null, last_saved_at: utc(a.last_saved_at_utc) }).eq("user_id", a.user_id).eq("place_id", o.id)
      : sb.from("saved_places").delete().eq("user_id", a.user_id).eq("place_id", o.id);
    const { error } = await q; if (error) throw new Error(`옛 윤숲 ${a.action}: ${error.message}`);
  }
  for (const part of chunk(shareTargets.map(x => x.id), 80)) {
    const { error } = await sb.from("reels").update({ processing_status: "COMPLETED", failure_reason: null }).in("id", part).in("processing_status", ["FAILED", "PROCESSING"]);
    if (error) throw new Error(`reels 쓰기: ${error.message}`);
  }
  for (const t of thumbFill) {
    const { error } = await sb.from("reels").update({ instagram_thumbnail_url: t.url }).eq("id", t.id).is("instagram_thumbnail_url", null);
    if (error) throw new Error(`reels 사진 쓰기: ${error.message}`);
  }
}
if (!DRY) {   // 쓴 뒤 다시 세어 TSV 와 맞는지 본다
  const P2 = new Map((await selectIn("places", "id, kakao_place_id", "kakao_place_id", kids)).map(p => [p.kakao_place_id, p.id]));
  const L2 = new Set((await selectIn("reel_places", "reel_id, place_id", "reel_id", [...new Set(links.map(r => r.reel_id))])).map(l => `${l.reel_id}|${l.place_id}`));
  const S2 = new Map((await selectIn("saved_places", "user_id, place_id, last_saved_at", "user_id", users, q => q.in("place_id", [...P2.values()]))).map(s => [`${s.user_id}|${s.place_id}`, s.last_saved_at]));
  const R2 = await selectIn("reels", "id, processing_status, failure_reason, instagram_thumbnail_url", "id", shares.map(s => s.reel_id));
  st.verify = {
    places_missing: kids.filter(k => !P2.has(k)).length,
    links_missing: links.filter(r => !L2.has(`${r.reel_id}|${P2.get(r.kakao_place_id)}`)).length,
    saved_missing: saved.filter(r => !S2.has(`${r.user_id}|${P2.get(r.kakao_place_id)}`)).length,
    saved_time_differs: saved.filter(r => S2.has(`${r.user_id}|${P2.get(r.kakao_place_id)}`) && norm(S2.get(`${r.user_id}|${P2.get(r.kakao_place_id)}`)) !== norm(r.last_saved_at_utc)).length,
    alias_old_left: alias.filter(a => S2.has(`${a.user_id}|${P2.get(a.old_kakao_place_id)}`)).length,
    alias_new_missing: alias.filter(a => !S2.has(`${a.user_id}|${P2.get(a.new_kakao_place_id)}`)).length,
    shares_not_completed: R2.filter(x => x.processing_status !== "COMPLETED" || x.failure_reason).length,
    shares_without_thumbnail: R2.filter(x => !x.instagram_thumbnail_url).length,
  };
}
const summary = { at: new Date().toISOString(), dry_run: DRY, ...st, problems };
writeFileSync(`${DIR}/seeddata_sync_${DRY ? "dryrun" : VERIFY ? "verify" : "write"}_log.json`, JSON.stringify(summary, null, 1));
console.log(JSON.stringify(summary, null, 1));
