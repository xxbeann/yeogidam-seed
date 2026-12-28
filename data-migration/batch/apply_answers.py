"""배치 작업: 디스코드에서 받은 답을 이번 회차의 seed 결과 파일에 합친다. 운영 DB 에는 접속하지 않는다.

사용(data-migration/에서, seed 단계의 linkaudit/final.py 와 rds_round.py build, failed 뒤, 넣기 SQL 을 만들기 전):
  python3 batch/apply_answers.py --round 2026-12-25 --dry-run   # 맞춰 보기만 한다
  python3 batch/apply_answers.py --round 2026-12-25

앞 순서: ask_discord.py read, take --round → make_read.py(답한 게시물의 지금 연결도 읽음) → build_exports.py → seed 단계 → 이 도구
읽는 파일: work/answers_<꼬리표>/answers.json(답), current.json(운영의 지금 연결)
쓰는 파일
  연결 바꾸기와 빼기, 빠진 칸   seed zones/_linkaudit/wrong_links_<날짜>.json 의 items, adds, lists(지금 연결 번호로 채움)
  실패 게시물                   seed zones/_rdsfailed/seed_data.json 에 이번 회차 게시물로 더하고, excluded.json 과 rds_failed.tsv 에서 뺀 뒤 FAILED_POSTS.md 를 다시 만듦
그 뒤는 평소 회차와 같다(make_batch.py, make_relink.py, make_round_bundle.py).

그 사이 운영이 바뀌었으면(연결이 없어짐, 칸 구성이 다름, 게시물 상태가 다름) 아무것도 쓰지 않고 멈춘다. 그 질문은 ask_discord.py drop 으로 빼고 다시 묻는다.
영업시간과 메뉴는 카카오맵 상세에서 읽는다(seed scripts/kakaomap_place_info.py 와 같은 규칙). 폐업했거나 없는 장소면 멈춘다.
"""
import argparse
import datetime as dt
import json
import os
import subprocess
import sys

import roundlib as rl

sys.path.insert(0, os.path.join(rl.SEED, "scripts"))
import kakao_form  # noqa: E402
import kakaomap_place_info as kpi  # noqa: E402

ZONE = os.path.join(rl.SEED, "zones", "_rdsfailed")


def check(answers, current):
    """답마다 운영의 지금 상태가 물을 때와 같은지 보고, 어긋난 질문 번호와 이유를 돌려준다."""
    now, bad = {m["shortcode"]: m for m in current}, []
    for kind, status in (("items", "SUCCEEDED"), ("adds", "SUCCEEDED"), ("failed", "FAILED")):
        for x in answers[kind]:
            m = now.get(x["shortcode"])
            links = (m or {}).get("links") or []
            why = None
            if m is None:
                why = "운영에 게시물이 없음"
            elif m["status"] != status:
                why = f"게시물 상태가 {m['status']}"
            elif x.get("media_id") and x["media_id"] != m["mediaId"]:
                why = f"media_id 가 {m['mediaId']}"
            elif kind == "items" and x["wrong_place_id"] not in {l["placeId"] for l in links}:
                why = "묻던 연결이 이미 없음"
            elif kind == "adds":
                if sorted(s["key"] for s in x["slots"]) != sorted(l["key"] for l in links):
                    why = "물을 때와 붙은 장소가 다름"
                elif place_key(x) in {l["key"] for l in links}:
                    why = "고른 장소가 이미 붙어 있음"
            if why:
                bad.append(f"{x['question_id']} {x['shortcode']}: {why}")
    return bad


def place_key(x):
    return f"KAKAO:{x['place']['kakao_place_id']}" if x.get("place") else f"GOOGLE:{x['google']['google_place_id']}"


def with_info(place, raw_dir):
    """카카오맵 상세의 영업시간과 메뉴를 붙인다. 이미 값이 있으면 그대로 둔다."""
    if not place:
        return place
    place = kakao_form.api_form(dict(place))   # 카카오맵 웹에서 온 주소에는 시도가 없고 층이 붙어 있다
    if "opening_hours" in place and "menus" in place:
        return place
    info = kpi.place_info(kpi.fetch(str(place["kakao_place_id"]), raw_dir))
    if info["status"] != "ok":
        raise SystemExit(f"카카오맵에서 {place['name']}({place['kakao_place_id']}) 를 읽지 못했습니다({info['status']}). 폐업했는지 보고 다시 물어 주세요.")
    url = f"https://place.map.kakao.com/{place['kakao_place_id']}"
    return {**place, "opening_hours": info["opening_hours"], "menus": info["menus"],
            "evidence": {"opening_hours": url if info["opening_hours"] else None, "menus": url if info["menus"] else None}}


def merge_links(data, answers, current):
    now = {m["shortcode"]: m for m in current}
    have = {(i["shortcode"], i["wrong_place_id"]) for i in data["items"]}
    listed = {x["shortcode"] for x in data["lists"]}
    for x in answers["items"]:
        if (x["shortcode"], x["wrong_place_id"]) in have:
            raise SystemExit(f"{x['question_id']}: 이번 감사도 같은 연결을 고칩니다. 하나로 정해 주세요.")
        m = now[x["shortcode"]]
        link = next(l for l in m["links"] if l["placeId"] == x["wrong_place_id"])
        data["items"].append({"link_id": link["linkId"], **x, "media_id": m["mediaId"], "map_provider": link["key"].split(":")[0]})
    codes = sorted({x["shortcode"] for x in answers["adds"]})
    for code in codes:
        if code in listed:
            raise SystemExit(f"{code}: 이번 감사도 이 게시물에 칸을 붙입니다. lists 를 손으로 합쳐 주세요.")
        mine, m = [x for x in answers["adds"] if x["shortcode"] == code], now[code]
        ids = {l["key"]: l["linkId"] for l in m["links"]}
        rows = [{"position": s["position"], "link_id": ids[s["key"]], "add_kakao_id": None} for s in mine[0]["slots"]]
        for x in mine:
            row = {"position": x["order"], "name": x["name_in_post"], "link_id": None}
            row["add_kakao_id" if x.get("place") else "add_google_id"] = place_key(x).split(":", 1)[1]
            rows.append(row)
        rows.sort(key=lambda r: r["position"])
        if len({r["position"] for r in rows}) != len(rows):
            raise SystemExit(f"{code}: 칸 번호가 겹칩니다.")
        data["adds"] += [{k: v for k, v in x.items() if k != "slots"} | {"media_id": m["mediaId"]} for x in mine]
        data["lists"].append({"shortcode": code, "media_id": m["mediaId"], "list_total": len(rows), "list": rows})


def reel_keys(reel):
    return list(reel.get("place_order") or [f"KAKAO:{i}" for i in reel.get("kakao_place_ids") or []] + [f"GOOGLE:{i}" for i in reel.get("google_place_ids") or []])


def set_keys(reel, keys):
    reel["kakao_place_ids"] = [k[6:] for k in keys if k.startswith("KAKAO:")]
    found = [k[7:] for k in keys if k.startswith("GOOGLE:")]
    if found:
        reel.update(google_place_ids=found, place_order=keys)
    else:
        reel.pop("google_place_ids", None)
        reel.pop("place_order", None)


def merge_failed(rows, rnd, adds=(), items=()):
    """실패 게시물을 이번 회차 reel 로 더한다. 돌려주는 것은 (경로, 내용) 목록이다. 앞 회차에서 채운 게시물의 빠진 칸(adds)과
    바뀐 연결(items)은 그 reel 의 장소 목록만 고쳐 seed 와 운영을 맞춘다(회차는 그대로라 다시 넣지 않는다)."""
    paths = {n: os.path.join(ZONE, n) for n in ("seed_data.json", "excluded.json")}
    sd, ex = rl.load_json(paths["seed_data.json"]), rl.load_json(paths["excluded.json"])
    posts = {p["code"]: p for p in rl.load_json(os.path.join(ZONE, "data", "posts", "usershare.json"), default=[{"code": None}])}
    places = {str(p["kakao_place_id"]): p for p in sd["places"]}
    google = {g["google_place_id"]: g for g in sd.get("google_places", [])}

    def remember(x):
        if x.get("place"):
            places.setdefault(str(x["place"]["kakao_place_id"]), {k: v for k, v in x["place"].items() if k != "evidence"})
        elif x.get("google"):
            google.setdefault(x["google"]["google_place_id"], x["google"])

    done = {}
    for x in sorted(rows, key=lambda x: (x["shortcode"], x["order"])):
        done.setdefault(x["shortcode"], []).append(x)
    reels = {r["shortcode"]: r for r in sd["reels"]}
    for x in adds:
        reel = reels.get(x["shortcode"])
        if reel is None:
            continue
        remember(x)
        at = {s["key"]: s["position"] for s in x["slots"]} | {place_key(y): y["order"] for y in adds if y["shortcode"] == x["shortcode"]}
        set_keys(reel, sorted(dict.fromkeys(reel_keys(reel) + [place_key(x)]), key=lambda k: at.get(k, 999)))
        reel.setdefault("answered", []).append(f"{x['question_id']} {x['reason']}")
    for x in items:
        reel = reels.get(x["shortcode"])
        if reel is None:
            continue
        right = {"place": x.get("correct"), "google": x.get("correct_google")}
        new = [place_key(right)] if right["place"] or right["google"] else []
        remember(right)
        # seed 에 그 장소가 없으면 앞 회차의 감사가 운영만 고친 것이라 seed 목록은 그대로 둔다.
        keys = list(dict.fromkeys(k for old in reel_keys(reel) for k in (new if old == x["wrong_key"] else [old])))
        if not keys:
            raise SystemExit(f"{x['question_id']} {x['shortcode']}: 빼면 seed 게시물의 장소가 하나도 남지 않습니다. ask_discord.py drop 으로 빼고 사람이 처리해 주세요.")
        set_keys(reel, keys)
        reel.setdefault("answered", []).append(f"{x['question_id']} {x['reason']}")
    for code, mine in done.items():
        if any(r["shortcode"] == code for r in sd["reels"]):
            raise SystemExit(f"{code} 는 이미 seed_data.json 에 있습니다.")
        old, post = next((e for e in ex if e["shortcode"] == code), {}), posts.get(code, {})
        for x in mine:
            if x.get("place"):
                place = {k: v for k, v in x["place"].items() if k != "evidence"}
                known = places.setdefault(str(place["kakao_place_id"]), place)
                for k in ("opening_hours", "menus"):
                    if known.get(k) is None and place.get(k) is not None:
                        known[k] = place[k]
            else:
                google.setdefault(x["google"]["google_place_id"], x["google"])
        keys = list(dict.fromkeys(place_key(x) for x in mine))
        reel = {"shortcode": code, "canonical_url": f"https://www.instagram.com/{'reel' if post.get('media_type') == 2 else 'p'}/{code}/",
                "author_username": post.get("handle"), "description": post.get("caption"), "thumbnail_file": None,
                "kakao_place_ids": [k[6:] for k in keys if k.startswith("KAKAO:")], "taken_at": post.get("taken_at"), "media_type": post.get("media_type"),
                "app_failure_reason": old.get("failure_reason"), "unresolved_places": [], "rds_media_id": mine[0]["media_id"], "group": old.get("group"),
                "round": rnd.name, "answered": [f"{x['question_id']} {x['reason']}" for x in mine]}
        if any(k.startswith("GOOGLE:") for k in keys):
            reel["google_place_ids"] = [k[7:] for k in keys if k.startswith("GOOGLE:")]
            reel["place_order"] = keys
        sd["reels"].append(reel)
    sd["places"] = list(places.values())
    if google:
        sd["google_places"] = list(google.values())
    with open(rl.RDS_FAILED, encoding="utf-8") as f:
        lines = f.read().splitlines()
    text = lambda obj: json.dumps(obj, ensure_ascii=False, indent=1)
    return [(paths["seed_data.json"], text(sd)), (paths["excluded.json"], text([e for e in ex if e["shortcode"] not in done])),
            (rl.RDS_FAILED, "\n".join(l for l in lines if l.split("\t")[1:2] == [] or l.split("\t")[1] not in done) + "\n")]


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--round", required=True)
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    rnd = rl.Round(args.round)
    answers = rl.load_json(rnd.answers)
    if not any(answers[k] for k in ("items", "adds", "failed")):
        print("바꿀 답이 없습니다(모두 그대로 두기). 바로 ask_discord.py done 을 돌리면 됩니다.")
        return
    current = rl.load_json(rnd.answers_now)["media"]
    bad = check(answers, current)
    if bad:
        raise SystemExit("물은 뒤 운영이 바뀌어 넣지 않습니다. ask_discord.py drop --round {} --id <번호> 로 빼 주세요.\n  ".format(rnd.name) + "\n  ".join(bad))
    if answers.get("applied"):
        raise SystemExit("이 답은 이미 seed 파일에 합쳤습니다.")
    print(f"답 확인: 연결 {len(answers['items'])}, 빠진 칸 {len(answers['adds'])}, 실패 게시물 칸 {len(answers['failed'])}. 운영의 지금 상태와 맞습니다.")
    if args.dry_run:
        return
    raw = os.path.join(os.path.dirname(rnd.answers), "kakao_raw")
    for x in answers["items"]:
        x["correct"] = with_info(x.get("correct"), raw)
    for x in answers["adds"] + answers["failed"]:
        x["place"] = with_info(x.get("place"), raw)

    # 모두 만든 뒤에 한꺼번에 쓴다. 앞에서 멈추면 seed 파일은 그대로다.
    writes = []
    if answers["items"] or answers["adds"]:
        data = rl.load_json(rnd.wrong_links, default={"version": 1, "createdAt": dt.datetime.now(rl.KST).isoformat(timespec="seconds"),
                                                      "scope": "디스코드에서 받은 답", "rules": [], "items": [], "adds": [], "lists": [], "overseas_only": []})
        merge_links(data, answers, current)
        writes.append((rnd.wrong_links, json.dumps(data, ensure_ascii=False, indent=1) + "\n"))
    keys = {(m["shortcode"], l["placeId"]): l["key"] for m in current for l in (m["links"] or [])}
    for x in answers["items"]:
        x["wrong_key"] = keys[x["shortcode"], x["wrong_place_id"]]
    writes += merge_failed(answers["failed"], rnd, answers["adds"], answers["items"])
    for path, text in writes:
        with open(path + ".tmp", "w", encoding="utf-8") as f:
            f.write(text)
    for path, _ in writes:
        os.replace(path + ".tmp", path)
        print("썼습니다:", os.path.relpath(path, rl.REPO))
    rl.dump_private_json(rnd.answers, {**answers, "applied": True})
    if answers["failed"]:
        subprocess.run([sys.executable, "scripts/failed_posts.py"], cwd=rl.SEED, check=True, stdout=subprocess.DEVNULL)


if __name__ == "__main__":
    main()
