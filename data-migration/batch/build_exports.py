"""배치 작업 1단계 끝: 풀어 둔 읽기 결과(work/read/<읽기 폴더>/out/export.jsonl)를 seed 단계가 읽는 세 목록으로 나눈다.

사용(data-migration/에서):
  python3 batch/build_exports.py --round 2026-11-23

쓰는 파일(모두 주인만 읽는 파일, 캡션의 @계정은 @…로 가리고 회원 번호는 넣지 않는다)
  work/failed_<꼬리표>/failed.json                 기준 시각 뒤 새로 실패한 게시물(1. 실패 게시물 다시 뽑기)
  work/link_audit_<꼬리표>/media.json, checkpoint.json   지난 감사 뒤 앱이 장소를 붙인 성공 게시물(2. 성공 게시물 검사)
  work/place_details_<꼬리표>/places.json, media.json    영업시간이나 메뉴가 빈 앱 KAKAO 장소(3. 영업시간과 메뉴 채우기)
  work/read/<읽기 폴더>/login_caption.tsv          앱이 인스타 로그인 문구를 캡션으로 저장한 게시물(있을 때만 쓴다)
  work/read/<읽기 폴더>/summary.json               숫자 요약(새 제보, 실패 수, 다음 회차 기준값). 뒤 단계가 읽는다.
"""
import argparse
import collections
import csv
import datetime as dt
import json
import os
import re

import roundlib as rl

LOGIN_CAPTION = "Instagram을 다시 방문"  # 운영 서버가 인스타 로그인 페이지를 받았을 때 앱이 캡션으로 저장하는 문구(make_meta_fix.py와 같다)
ACCOUNTS = os.path.join(rl.DM, "user-report", "accounts.tsv")


def mask(s):
    return re.sub(r"@[A-Za-z0-9_.]+", "@…", s) if s else s


def z(u):
    return dt.datetime.strptime(u, "%Y-%m-%d %H:%M:%S").strftime("%Y-%m-%dT%H:%M:%SZ") if u else u


def kst(u):
    return (dt.datetime.strptime(u, "%Y-%m-%d %H:%M:%S") + dt.timedelta(hours=9)).strftime("%Y-%m-%dT%H:%M:%S+09:00")


def vertical(text, key):
    m = re.search(rf"^\s*{key}: (.*)$", text, re.M)
    return m.group(1).strip() if m else None


def reports(text):
    """counts.txt 의 제보 판정 블록(\\G)에서 제보 번호, 게시물, 판정만 꺼낸다(회원 번호는 읽지 않는다)."""
    out = []
    for block in re.split(r"\*{5,} \d+\. row \*{5,}", text):
        if not re.search(r"^\s*report_id: ", block, re.M):
            continue
        get = lambda k: vertical(block, k)
        out.append({"reportId": int(get("report_id")), "reportedAtUtc": get("reported_at"), "mediaId": int(get("media_id")),
                    "shortcode": get("shortcode"), "shareStatus": get("share_status"), "mediaStatus": get("media_status"),
                    "places": int(get("places")), "verdict": get("verdict")})
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--round", required=True)
    p.add_argument("--exclude-places", type=int, nargs="*", default=[], help="영업시간과 메뉴 대상에서 뺄 places.id")
    args = p.parse_args()
    rnd = rl.Round(args.round)
    params = rl.load_json(os.path.join(rnd.read_dir, "params.json"))
    prev_mp, prev_place, prev_checked = params["auditFrom"], params["placeFrom"], params["checkedUntil"]
    out_dir = os.path.join(rnd.read_dir, "out")
    rows = [json.loads(l) for l in open(os.path.join(out_dir, "export.jsonl"), encoding="utf-8") if l.startswith("{")]
    counts = open(os.path.join(out_dir, "counts.txt"), encoding="utf-8").read()
    acc = {r["member_id"]: r for r in csv.DictReader(open(ACCOUNTS, encoding="utf-8"), delimiter="\t")} if os.path.exists(ACCOUNTS) else {}
    now = dt.datetime.now(rl.KST).strftime("%Y-%m-%dT%H:%M:%S+09:00")
    links = collections.defaultdict(list)
    for r in rows:
        if r["kind"] == "link":
            links[r["mediaId"]].append(r)
    for v in links.values():
        v.sort(key=lambda x: x["linkId"])
    media = [r for r in rows if r["kind"] == "media"]

    # 2. 성공 게시물 검사(연결 감사)
    cp = dict(next(r for r in rows if r["kind"] == "checkpoint"))
    cp.pop("kind")
    cp["previousMaxMediaPlacesId"] = prev_mp
    cp["next"] = "다음 감사는 media_places.id가 maxMediaPlacesId보다 큰 EXTRACTED 성공 게시물의 연결 가운데 data-migration이 넣지 않은 연결만 보면 된다."
    amedia = []
    for r in media:
        if not r["audit"]:
            continue
        amedia.append({"mediaId": r["mediaId"], "shortcode": r["shortcode"], "sourceType": r["sourceType"], "createdAt": z(r["createdUtc"]), "extractionVersion": r["extractionVersion"],
                       "shares": r["shares"], "liveShares": r["liveShares"], "firstSharedAt": z(r["firstSharedUtc"]), "lastSharedAt": z(r["lastSharedUtc"]),
                       "caption": mask(r["caption"]),
                       "places": [{"order": i + 1, "linkId": l["linkId"], "placeId": l["placeId"], "kakaoPlaceId": l["kakaoPlaceId"],
                                   "mapProvider": l["mapProvider"], "externalPlaceId": l["externalPlaceId"], "countryCode": l["countryCode"],
                                   "name": l["name"], "category": l["category"], "landLotAddress": l["landLotAddress"], "roadAddress": l["roadAddress"],
                                   "newAppLink": bool(l["newLink"]) and not bool(l["byDataMigration"]), "byDataMigration": bool(l["byDataMigration"])}
                                  for i, l in enumerate(links[r["mediaId"]])]})
    audit = {"scope": f"운영 media 중 source_type EXTRACTED, extraction_status SUCCEEDED이고, 지난 감사(media_places.id {prev_mp}) 뒤 앱이 붙인 연결이 하나라도 있는 게시물(회원 공유에서 앱이 새로 뽑은 게시물). 새 제보가 온 성공 게시물은 시드(SEEDED)여도 함께 담는다",
             "note": "places는 media_places 순서(order)대로 담았다. newAppLink가 true인 연결이 이번 감사 대상이고, false인 연결은 지난 감사에서 봤거나 data-migration이 넣은 연결이다. 캡션의 @계정은 @…로 가렸다. 회원 번호와 이름은 넣지 않았다.",
             "checkpoint": cp, "count": len(amedia), "links": sum(len(m["places"]) for m in amedia),
             "newAppLinks": sum(p["newAppLink"] for m in amedia for p in m["places"]), "media": amedia}
    rl.dump_private_json(os.path.join(rnd.audit_dir, "media.json"), audit)
    rl.dump_private_json(os.path.join(rnd.audit_dir, "checkpoint.json"), cp)
    providers = collections.Counter(p["mapProvider"] for m in amedia for p in m["places"] if p["newAppLink"])

    # 3. 영업시간과 메뉴 채우기
    all_places = [r for r in rows if r["kind"] == "place"]
    dm_kakao = [r for r in all_places if r["insertedByDataMigration"]]
    places = [r for r in all_places if r["placeId"] not in set(args.exclude_places) and not r["insertedByDataMigration"]]
    target = {p["placeId"] for p in places}
    pmedia = [{"mediaId": r["mediaId"], "shortcode": r["shortcode"], "sourceType": r["sourceType"], "createdAt": kst(r["createdUtc"]),
               "caption": mask(r["caption"]),
               "places": [{"placeId": l["placeId"], "name": l["name"], "order": i + 1, "isTarget": l["placeId"] in target, "wrongLink": False}
                          for i, l in enumerate(links[r["mediaId"]])]}
              for r in media if r["pi"] and any(l["placeId"] in target for l in links[r["mediaId"]])]
    dm_note = f"data-migration이 넣은 KAKAO 장소 {len(dm_kakao)}곳은 넣을 때 카카오맵 값을 이미 봐서 뺐다" if dm_kakao else "이번에는 data-migration이 넣은 KAKAO 장소가 없다"
    scope = (f"운영 places 중 지난 회차 대상(id {prev_place}까지) 뒤의 KAKAO 장소로, 지우지 않은 추출 성공 공유가 붙어 있고 영업시간이나 메뉴가 NULL인 곳. "
             f"openingHoursMissing과 menusMissing이 true인 칸만 채우면 된다. Google 장소는 도구가 받지 않아 뺐다({dm_note})")
    note = ("media는 대상 장소에 연결된 게시물이고, places에는 그 게시물에 연결된 모든 장소를 media_places 순서로 담았다. "
            f"연결 감사(link_audit_{rnd.tag}) 결과가 나오기 전에 뽑아서 wrongLink는 모두 false다. createdAt은 운영 created_at(KST)이다. 캡션의 @계정은 @…로 가렸다.")
    plist = [{"placeId": p["placeId"], "kakaoPlaceId": p["kakaoPlaceId"], "name": p["name"], "roadAddress": p["roadAddress"],
              "landLotAddress": p["landLotAddress"], "category": p["category"], "createdAt": kst(p["createdUtc"]),
              "openingHoursMissing": bool(p["openingHoursMissing"]), "menusMissing": bool(p["menusMissing"]),
              "insertedByDataMigration": bool(p["insertedByDataMigration"]), "mediaIds": p["mediaIds"]} for p in places]
    rl.dump_private_json(os.path.join(rnd.pd_dir, "places.json"), {"exportedAt": now, "scope": scope, "note": note, "count": len(plist), "places": plist})
    rl.dump_private_json(os.path.join(rnd.pd_dir, "media.json"), {"exportedAt": now, "scope": scope, "note": note, "count": len(pmedia), "media": pmedia})
    lost = set(m for p in plist for m in p["mediaIds"]) - {m["mediaId"] for m in pmedia}

    # 1. 새 실패 게시물
    def shared_by(ids):
        ids = [x for x in (ids or "").split(",") if x]
        if not ids:
            return "공유 없음"  # 공유 행이 모두 없어진 실패 게시물(회원 탈퇴나 게시글 삭제)
        if ids[0].startswith("m"):
            return "모름"  # 클라우드 읽기는 서버가 회원 번호를 빼고 준다
        return "팀 계정" if ids and all(acc.get(x, {}).get("group") == "team" for x in ids) else "팀 밖 회원"
    failed = [{"mediaId": r["mediaId"], "shortcode": r["shortcode"], "failureReason": r["failureReason"], "sourceType": r["sourceType"],
               "extractionVersion": r["extractionVersion"], "hasThumbnail": bool(r["thumbnailKey"]), "createdAt": r["createdAt"],
               "shares": r["shares"], "members": len({x for x in (r["memberIds"] or "").split(",") if x}), "deletedShares": r["deletedShares"], "reports": r["reports"],
               "firstSharedAt": r["firstSharedAt"], "lastSharedAt": r["lastSharedAt"], "sharedBy": shared_by(r["memberIds"]), "caption": mask(r["caption"])}
              for r in rows if r["kind"] == "failed"]
    rl.dump_private_json(os.path.join(rnd.failed_dir, "failed.json"),
                         {"exportedAt": now, "scope": f"운영 media 중 extraction_status FAILED이고 마지막 공유가 seed checked_until({prev_checked} UTC) 뒤인 게시물",
                          "note": "시각은 모두 UTC다. members는 공유한 회원 수, sharedBy는 회원 구분표(user-report accounts.tsv)로 가른 값이고 회원 번호는 넣지 않았다. 캡션의 @계정은 @…로 가렸다.",
                          "count": len(failed), "media": failed})

    answered = [{k: v for k, v in r.items() if k != "kind"} for r in rows if r["kind"] == "answer"]
    if answered:
        rl.dump_private_json(rnd.answers_now, {"snapshotUtc": cp["snapshotUtc"], "media": answered})
    # 캡션이 로그인 문구인 게시물 목록. login_captions.py와 make_meta_fix.py가 읽고, 없으면 두 도구를 돌리지 않는다.
    login = sorted({(r["mediaId"], r["shortcode"], "T" if r["thumbnailKey"] else "N") for r in rows
                    if r["kind"] in ("failed", "media") and LOGIN_CAPTION in (r["caption"] or "")})
    login_path = os.path.join(rnd.read_dir, "login_caption.tsv")
    if login:
        rl.write_private(login_path, "media_id\tshortcode\tthumb\n" + "".join("\t".join(map(str, row)) + "\n" for row in login))
    elif os.path.exists(login_path):
        os.remove(login_path)

    # 숫자 요약(뒤 단계가 읽는다, 개인 정보 없음)
    ids = [int(x) for x in (vertical(counts, "failed_media_ids") or "").split(",") if x and x != "NULL"]   # 실패가 하나도 없으면 NULL 이다
    seed_ids = rl.rds_failed_ids()
    new_failed = sorted(set(ids) - set(seed_ids))
    missed = sorted(set(new_failed) - {f["mediaId"] for f in failed})   # 기준 시각 앞에 공유됐는데 그때 추출 중이라 지난 회차가 보지 못한 실패 게시물
    summary = {
        "round": rnd.name, "readName": rnd.read_name, "tag": rnd.tag, "snapshotUtc": cp["snapshotUtc"], "lastShareUtc": cp["lastShareUtc"],
        "checkedUntilBefore": prev_checked, "checkedUntilCandidate": cp["lastShareUtc"],
        "auditFrom": prev_mp, "nextAuditFrom": cp["maxMediaPlacesId"], "placeFrom": prev_place, "nextPlaceFrom": int(vertical(counts, "max_place_id")),
        "reportFrom": params["reportFrom"], "nextReportFrom": int(vertical(counts, "max_report_id") or params["reportFrom"]),
        "failedMedia": int(vertical(counts, "failed_media")), "failedShares": int(vertical(counts, "failed_shares")),
        "extractingShares": int(vertical(counts, "extracting_shares")), "placesWithHours": int(vertical(counts, "places_with_hours")),
        "placesWithMenus": int(vertical(counts, "places_with_menus")), "placesByProvider": cp.get("placesByProvider"),
        "seedFailedCount": len(seed_ids), "failedIdsNotInSeed": new_failed, "missedFailed": missed, "seedIdsNotFailed": sorted(set(seed_ids) - set(ids)),
        "newFailed": [{k: f[k] for k in ("mediaId", "shortcode", "failureReason", "hasThumbnail", "shares", "lastSharedAt", "sharedBy")} for f in failed],
        "reports": reports(counts),
        "audit": {"media": len(amedia), "links": audit["links"], "newAppLinks": audit["newAppLinks"], "byProvider": dict(providers),
                  "topMedia": sorted(((len(m["places"]), m["mediaId"]) for m in amedia), reverse=True)[:5]},
        "placeDetails": {"places": len(plist), "media": len(pmedia), "minPlaceId": min(target) if target else None, "maxPlaceId": max(target) if target else None,
                         "dataMigrationKakaoSkipped": len(dm_kakao)},
    }
    rl.dump_private_json(os.path.join(rnd.read_dir, "summary.json"), summary)

    print(f"새 제보 {len(summary['reports'])}건: " + ", ".join(f"{r['reportId']}번 {r['mediaId']} {r['shortcode']} {r['verdict']}" for r in summary["reports"]))
    print(f"새 실패 게시물 {len(failed)}개: " + ", ".join(f"{f['mediaId']} {f['failureReason']}{'' if f['hasThumbnail'] else ' 표지 없음'}" for f in failed))
    if login:
        print(f"캡션이 인스타 로그인 문구인 게시물 {len(login)}개를 login_caption.tsv에 적었습니다. login_captions.py를 먼저 돌립니다.")
    print(f"운영 실패 게시물 {summary['failedMedia']}, 실패 공유 {summary['failedShares']}, seed 실패 목록 {len(seed_ids)}, seed 밖 실패 {new_failed}, seed 에만 있는 것 {summary['seedIdsNotFailed']}")
    print(f"성공 게시물 검사 {len(amedia)}개, 연결 {audit['links']}건(앱이 새로 붙인 것 {audit['newAppLinks']}, {dict(providers)})")
    print(f"영업시간과 메뉴 대상 장소 {len(plist)}곳, 게시물 {len(pmedia)}개" + (f", 게시물을 못 찾은 media {sorted(lost)}" if lost else ""))
    print(f"새 기준값 후보: 실패 기준 시각 {cp['lastShareUtc']}, 연결 감사 id {cp['maxMediaPlacesId']}, 장소 id {summary['nextPlaceFrom']}, 제보 id {summary['nextReportFrom']}")
    if summary["extractingShares"]:
        print(f"주의: 추출 중인 공유가 {summary['extractingShares']}건 있습니다. 5분 뒤 다시 읽습니다(phase1-read.md 「추출 중인 공유」).")
    if missed:
        print(f"주의: 지난 회차가 놓친 실패 게시물이 있습니다 {missed}. 기준 시각을 앞으로 당겨 다시 읽습니다(phase1-read.md 「추출 중인 공유」).")


if __name__ == "__main__":
    main()
