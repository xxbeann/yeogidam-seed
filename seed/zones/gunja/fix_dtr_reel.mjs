// DTr-J51EwRc 보정: 여기담 계정의 기존 v8 행을 시드로 승격한다.
// - processing_version 8 → 9 (재사용 조회 조건 충족)
// - v8 파이프라인이 놓친 윤숲 후르츠산도점 연결 추가 (position 8)
// - instagram_author_username 보충 (trendspot.mag — meta 실측값)
// 사용: SUPABASE_URL=... SUPABASE_SERVICE_ROLE_KEY=... node fix_dtr_reel.mjs
import { createClient } from "@supabase/supabase-js";

const sb = createClient(process.env.SUPABASE_URL, process.env.SUPABASE_SERVICE_ROLE_KEY);
const REEL = "cbebe28c-c73a-41f0-b55e-98cc38197a47"; // 여기담 계정의 DTr-J51EwRc v8 행

const { data: yun, error: yunErr } = await sb.from("places")
  .select("id, thumbnail_url").eq("kakao_place_id", "1775568752").single();
if (yunErr) throw yunErr;

const { error: rpErr } = await sb.from("reel_places").upsert(
  [{ reel_id: REEL, place_id: yun.id, position: 8 }],
  { onConflict: "reel_id,place_id", ignoreDuplicates: true });
if (rpErr) throw rpErr;

const { error: spErr } = await sb.from("saved_places").upsert(
  [{ user_id: "2507752c-cfe6-4c3c-bf04-3cc4c473aa8d", place_id: yun.id, thumbnail_url: yun.thumbnail_url }],
  { onConflict: "user_id,place_id", ignoreDuplicates: true });
if (spErr) throw spErr;

const { error: upErr } = await sb.from("reels")
  .update({ processing_version: 9, instagram_author_username: "trendspot.mag" })
  .eq("id", REEL);
if (upErr) throw upErr;

const { data: check } = await sb.from("reels")
  .select("processing_version, instagram_author_username").eq("id", REEL).single();
const { count } = await sb.from("reel_places")
  .select("*", { count: "exact", head: true }).eq("reel_id", REEL);
console.log("결과:", JSON.stringify(check), "/ 장소 연결:", count);
