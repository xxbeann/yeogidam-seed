"""운영에 이미 있던 장소의 이름, 영업시간, 메뉴를 seed 의 지금 카카오맵 값으로 고치는 작은 고치기를 만든다(2026-11-22 placefix_20261122 를 도구로 옮김).

연결 고치기가 옳은 가게로 붙인 장소가 운영에 이미 있는데 카카오에서 이름이 바뀐 같은 가게라(덕수궁 연못 앞 카페 「사랑」이 「K헤리티지스토어 덕수궁」이 됨)
앱에 옛 이름이 보일 때, 작업자 확인 뒤 회차 넣기 다음에 넣는다. 주소, 좌표, 업종, 사진은 바꾸지 않는다.

사용(data-migration/에서):
  python3 batch/make_place_refresh.py --fix placefix_20261122 --place-id 17821 --kakao-id 1858702715 --old-name 사랑 \\
      --after-media 17688 --source ../seed/zones/_linkaudit/wrong_links_20261122.json
  python3 batch/make_ssm_bundle.py --name placefix_20261122 placefix_20261122

--source 는 그 장소의 지금 카카오맵 값이 든 seed 파일이다. wrong_links 의 items[].correct 나 adds[].place, seed_data.json 의 places 에서 카카오 ID 로 찾는다.
결과는 work/batch/<fix>/batch.sql 과 preflight.sql(START TRANSACTION 앞까지, 운영은 읽기만)이다. 원래 값은 작업용 DB 의 mg_fix_backup 에 남는다.
넣는 조건: 장소가 그 카카오 ID 이고 이름이 아직 옛 이름이며, --after-media 게시물에 그 장소가 이미 붙어 있을 때(연결 고치기가 들어간 뒤)만 바꾼다.
"""
import argparse
import json
import os
import subprocess

from make_batch import info_json, quote
import roundlib as rl


def find_place(source, kakao_id):
    data = json.load(open(source, encoding="utf-8"))
    found = []
    for it in data.get("items", []):
        if it.get("correct") and str(it["correct"].get("kakao_place_id")) == kakao_id:
            found.append(it["correct"])
    for a in data.get("adds", []):
        if a.get("place") and str(a["place"].get("kakao_place_id")) == kakao_id:
            found.append(a["place"])
    for p in data.get("places", []):
        if str(p.get("kakao_place_id")) == kakao_id:
            found.append(p)
    if not found:
        raise SystemExit(f"{source} 에 카카오 장소 {kakao_id} 가 없습니다.")
    return found[0]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--fix", required=True, help="고치기 이름(placefix_<날짜>)")
    p.add_argument("--place-id", type=int, required=True, help="운영 places.id")
    p.add_argument("--kakao-id", required=True)
    p.add_argument("--old-name", required=True, help="운영에 지금 있는 이름(이 이름일 때만 바꾼다)")
    p.add_argument("--after-media", type=int, required=True, help="이 장소가 이미 붙어 있어야 하는 게시물 id(연결 고치기가 붙인 게시물)")
    p.add_argument("--source", required=True)
    args = p.parse_args()
    place = find_place(args.source, args.kakao_id)
    hours, menus = info_json(place)
    commit = subprocess.run(["git", "-C", rl.DM, "log", "-1", "--format=%h", "--", os.path.abspath(args.source)], capture_output=True, text=True).stdout.strip()
    n_menus = len(json.loads(menus)) if menus else 0
    head = (f"-- {args.fix}: 운영 장소 {args.place_id}(카카오 {args.kakao_id})는 카카오맵에서 이름이 「{args.old_name}」에서 「{place['name']}」로 바뀐 같은 가게다.\n"
            f"-- 이름과 영업시간, 메뉴를 seed {commit or '?'}({os.path.relpath(args.source, rl.DM)})의 카카오맵 값으로 고친다. 주소, 좌표, 업종, 사진은 두고,\n"
            f"-- 원래 값은 작업용 DB 의 mg_fix_backup(fix {args.fix})에 남긴다. 회차 넣기 뒤에 돌린다(batch/make_place_refresh.py).\n"
            "SET NAMES utf8mb4 COLLATE utf8mb4_0900_ai_ci;\nSET time_zone = '+00:00';\nUSE yeogidam_migration;\n"
            f"SET @fix = {quote(args.fix)};\nSET @pid = {args.place_id};\nSET @kakao = {quote(args.kakao_id)};\nSET @old = {quote(args.old_name)};\n"
            f"SET @name = {quote(place['name'])};\nSET @hours = {quote(hours)};\nSET @menus = {quote(menus)};\n\n"
            "SELECT p.id, p.name, p.category, p.road_address, p.thumbnail_key IS NOT NULL AS photo, JSON_LENGTH(p.opening_hours) AS hour_days,\n"
            "  JSON_LENGTH(p.menus) AS menus, (SELECT GROUP_CONCAT(mp.media_id ORDER BY mp.media_id) FROM yeogidam.media_places mp WHERE mp.place_id = p.id) AS linked_media\n"
            "FROM yeogidam.places p WHERE p.id = @pid;\n"
            "SELECT IF(NOT EXISTS (SELECT 1 FROM mg_fix_backup WHERE fix = @fix), 'ok',\n"
            "          (SELECT 'stop' UNION SELECT 'fix already applied')) AS assert_fix_new;\n"
            "SELECT IF((SELECT COUNT(*) FROM yeogidam.places WHERE id = @pid AND map_provider = 'KAKAO' AND external_place_id = @kakao AND name = @old) = 1, 'ok',\n"
            "          (SELECT 'stop' UNION SELECT 'place is not the old row')) AS assert_place;\n"
            f"SELECT IF(EXISTS (SELECT 1 FROM yeogidam.media_places WHERE media_id = {args.after_media} AND place_id = @pid), 'ok',\n"
            "          (SELECT 'stop' UNION SELECT 'media is not linked to this place yet')) AS assert_relinked;\n"
            "SELECT IF((@hours IS NULL OR JSON_VALID(@hours)) AND (@menus IS NULL OR JSON_VALID(@menus))"
            + (f" AND JSON_LENGTH(@menus) = {n_menus}" if menus else "") + ", 'ok',\n"
            "          (SELECT 'stop' UNION SELECT 'new hours or menus are not valid')) AS assert_values;\n\n")
    body = ("START TRANSACTION;\n"
            "INSERT INTO mg_fix_backup (fix, table_name, row_id, action, payload)\n"
            "SELECT @fix, 'places', x.id, 'update', JSON_OBJECT('name', x.name, 'opening_hours', x.opening_hours, 'menus', x.menus)\n"
            "FROM yeogidam.places x WHERE x.id = @pid;\n"
            "UPDATE yeogidam.places SET name = @name, opening_hours = COALESCE(CAST(@hours AS JSON), opening_hours), menus = COALESCE(CAST(@menus AS JSON), menus)\n"
            "WHERE id = @pid AND name = @old;\n"
            "SELECT IF((SELECT COUNT(*) FROM yeogidam.places WHERE id = @pid AND name = @name) = 1\n"
            "          AND (SELECT COUNT(*) FROM mg_fix_backup WHERE fix = @fix) = 1, 'ok',\n"
            "          (SELECT 'stop' UNION SELECT 'place not updated')) AS assert_after;\n"
            "COMMIT;\n\n"
            "SELECT p.id, p.name, JSON_LENGTH(p.opening_hours) AS hour_days, JSON_LENGTH(p.menus) AS menus FROM yeogidam.places p WHERE p.id = @pid;\n"
            "SELECT fix, table_name, row_id, action, JSON_UNQUOTE(JSON_EXTRACT(payload, '$.name')) AS old_name, JSON_LENGTH(payload, '$.menus') AS old_menus\n"
            "FROM mg_fix_backup WHERE fix = @fix;\n")
    out = os.path.join(rl.DM, "work", "batch", args.fix)
    rl.write_private(os.path.join(out, "batch.sql"), head + body)
    rl.write_private(os.path.join(out, "preflight.sql"), head)
    print(f"{args.fix}: {args.place_id} 「{args.old_name}」 -> 「{place['name']}」, 영업시간 {len(json.loads(hours)) if hours else 0}일, 메뉴 {n_menus}개, seed {commit or '?'}")
    print(f"파일: {out}/batch.sql, preflight.sql. 묶음은 python3 batch/make_ssm_bundle.py --name {args.fix} {args.fix}")


if __name__ == "__main__":
    main()
