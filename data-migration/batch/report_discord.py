"""배치 작업 결과를 디스코드에 알린다. 어떤 글을 왜 어떻게 고쳤는지, Claude 가 판단한 것과 디스코드 답으로 정한 것을 한 글에 담는다(2026-12-28 사용자 요청).

사용(data-migration/에서, 넣은 뒤 확인이 맞아 make_records.py --write-state 로 회차를 닫은 뒤, ask_discord.py send 앞):
  python3 batch/report_discord.py --round 2026-12-28 --draft     # seed 결과에서 초안 work/report_<꼬리표>.json 을 만든다
  python3 batch/report_discord.py --round 2026-12-28 --dry-run   # 올릴 글을 찍어 본다
  python3 batch/report_discord.py --round 2026-12-28             # 올린다. 회차마다 한 번만 올라간다

초안에서 고치는 것은 세 가지뿐이다. 고친 장소와 링크는 seed 결과에서 다시 읽으므로 빠지거나 달라지지 않는다.
  titles    글마다 짧은 이름(「천안 글」)
  reasons   이유를 쉬운 한국어 존댓말로 한두 문장. 디스코드 답으로 정한 것은 저절로 적히고 초안에 나오지 않는다
  left      이번에 넣지 못한 것. 가게나 글의 수와 까닭, 다음에 할 일을 한 줄씩. 새로 실패한 글도 여기에 적는다
고친 것도 답도 없는 회차는 아무것도 올리지 않는다. 새 질문을 이어서 올릴 회차면 알림 없이 올린다(알림은 회차마다 한 번).
회원 번호, 제보 내용, 캡션, 인스타 서명 주소는 적지 않는다.
"""
import argparse
import hashlib
import os
import sys

import ask_discord as ad
import roundlib as rl

MARK = {"replace": "🔄 바꿈", "remove": "➖ 뺌", "add": "➕ 붙임", "keep": "⏸️ 그대로 둠", "skip": "⏸️ 비워 둠"}
REASON_MAX = 300


def shop(place):
    if place.get("google_place_id"):
        return f"[{place.get('name') or '구글 지도 장소'}](<https://www.google.com/maps/place/?q=place_id:{place['google_place_id']}>)"
    return f"[{place['name']}](<https://place.map.kakao.com/{place['kakao_place_id']}>)"


def collect(rnd, queue):
    """이번 회차에 고친 것을 seed 결과에서 모은다. (고친 것 목록, 영업시간과 메뉴를 채운 장소 수, 비워 둔 칸)을 돌려준다."""
    people = {q["id"]: q["answer"]["by"] for q in queue["questions"] if q.get("answer")}
    links = rl.load_json(rnd.wrong_links, default={"items": [], "adds": []})
    rows, blank = [], []

    def put(code, action, text, reason, qids=(), failed=False):
        if qids:
            who = "·".join(dict.fromkeys(people.get(i, "작업자") for i in qids))
            reason = f"{who} 님이 디스코드에서 정해 주셨어요. ({', '.join(qids)})"
        rows.append({"key": f"{code} {action} {text}", "shortcode": code, "action": action, "text": text, "reason": reason, "answered": bool(qids), "failed": failed})

    for x in links.get("items") or []:
        new = x.get("correct") or x.get("correct_google")
        qids = [x["question_id"]] if x.get("question_id") else []
        put(x["shortcode"], "replace" if new else "remove", x["wrong_place_name"] + (f" → {shop(new)}" if new else ""), x["reason"], qids)
    for x in links.get("adds") or []:
        new = x.get("place") or x.get("google")
        if new:
            put(x["shortcode"], "add", shop(new), x["reason"], [x["question_id"]] if x.get("question_id") else [])
        else:
            blank.append(f"{x['name_in_post']}: {x['reason']}")
    seed = rl.load_json(os.path.join(rl.SEED, "zones", "_rdsfailed", "seed_data.json"), default={"reels": []})
    places = {f"KAKAO:{p['kakao_place_id']}": p for p in seed.get("places") or []} | {f"GOOGLE:{p['google_place_id']}": p for p in seed.get("google_places") or []}
    for reel in seed["reels"]:
        if reel.get("round") != rnd.name:
            continue
        keys = [f"KAKAO:{i}" for i in reel.get("kakao_place_ids") or []] + [f"GOOGLE:{i}" for i in reel.get("google_place_ids") or []]
        qids = [str(t).split(" ", 1)[0] for t in reel.get("answered") or []]
        put(reel["shortcode"], "add", ", ".join(shop(places[k]) for k in reel.get("place_order") or keys), "글에 소개된 가게를 카카오맵에서 찾았어요.", qids, True)
    for q in queue["questions"]:   # 답은 받았지만 바뀐 것이 없는 질문
        if q["status"] == "done" and q.get("taken_round") == rnd.name:
            action = q["options"][q["answer"]["number"] - 1]["action"]
            if action in ("keep", "skip"):
                put(q["shortcode"], action, q["title"], None, [q["id"]])
    info = rl.load_json(rnd.place_info, default={"places": []})
    return rows, sum(bool(p.get("opening_hours") or p.get("menus")) for p in info["places"]), blank   # 카카오맵에도 값이 없던 장소는 세지 않는다


def draft(rows, blank):
    return {"titles": {c: "" for c in dict.fromkeys(r["shortcode"] for r in rows)},
            "reasons": {r["key"]: r["reason"] for r in rows if not r["answered"]}, "left": blank}


def polish(rows, words):
    """초안에서 고친 이름과 이유를 붙인다. 빠지거나 남는 것이 있으면 멈춘다."""
    want = draft(rows, [])
    for name in ("titles", "reasons"):
        got = words.get(name) or {}
        if set(got) != set(want[name]):
            raise SystemExit(f"초안의 {name} 이 seed 결과와 다릅니다: {sorted(set(got) ^ set(want[name]))}. --draft 로 다시 만들어 주세요.")
        for key, text in got.items():
            if not isinstance(text, str) or not text.strip() or len(text) > (REASON_MAX if name == "reasons" else 40):
                raise SystemExit(f"{name} 의 「{key}」 를 {REASON_MAX if name == 'reasons' else 40}자 이하로 적어 주세요.")
    return [{**r, "reason": r["reason"] if r["answered"] else words["reasons"][r["key"]].strip()} for r in rows]


def compose(rnd, rows, n_info, words):
    """글을 덩어리로 만들어 2,000자씩 묶는다. 한 덩어리가 길면 줄에서 나눈다."""
    codes = list(dict.fromkeys(r["shortcode"] for r in rows))
    changed = len({r["shortcode"] for r in rows if r["action"] in ("replace", "remove", "add")})
    did = ([f"글 {changed}개를 고쳤어요."] if changed else []) + ([f"장소 {n_info}곳의 빈 영업시간과 메뉴를 채웠어요."] if n_info else [])
    blocks = [f"**여기담 배치 작업 결과 ({rnd.kst_label()}{f' {rnd.seq}번째' if rnd.seq > 1 else ''})**\n" + (" ".join(did) or "답해 주신 대로 두었고, 바꾼 것은 없어요.")]
    for n, code in enumerate(codes, 1):
        mine = [r for r in rows if r["shortcode"] == code]
        lines = [f"**{n}. {words['titles'][code].strip()}** <https://www.instagram.com/p/{code}/>" + (" (장소를 못 찾아 실패했던 글)" if any(r["failed"] for r in mine) else "")]
        for i, r in enumerate(mine):
            lines.append(f"{MARK[r['action']]}: {r['text']}")
            if i + 1 == len(mine) or mine[i + 1]["reason"] != r["reason"]:   # 이유가 같은 것이 이어지면 한 번만 적는다
                lines.append(f"이유: {r['reason']}")
        blocks.append("\n".join(lines))
    left = [" ".join(x.split()) for x in words.get("left") or []]
    if left:
        blocks.append("**이번에 넣지 못한 것**\n" + "\n".join(f"- {x}" for x in left))
    found = ad.FORBIDDEN.search("\n".join(blocks))
    if found:
        raise SystemExit(f"올리면 안 되는 값이 있습니다({found.group(0)}).")
    out = [""]
    for block in blocks:
        for i, line in enumerate(block.split("\n")):
            if len(line) > ad.LIMIT:
                raise SystemExit(f"한 줄이 {ad.LIMIT:,}자를 넘습니다: {line[:60]}")
            gap = "\n" if i else "\n\n"
            whole = i == 0 and len(block) <= ad.LIMIT and len(out[-1]) + 2 + len(block) > ad.LIMIT   # 글 하나의 내용은 되도록 나누지 않는다
            if not out[-1]:
                out[-1] = line
            elif whole or len(out[-1]) + len(gap) + len(line) > ad.LIMIT:
                out.append(line)
            else:
                out[-1] += gap + line
    return out


def closed(rnd, state):
    """운영에 넣고 확인까지 맞아 닫은 회차만 알린다. 넣지 않은 것을 넣었다고 알리지 않게 한다."""
    if state.get("lastRound") != rnd.name or state.get("inProgress"):
        raise SystemExit(f"회차 {rnd.name} 이 아직 닫히지 않았습니다. 넣은 뒤 확인이 맞으면 make_records.py --write-state 를 먼저 돌려 주세요.")


def post(queue, api, rnd, texts):
    quiet = any(q["status"] == "new" for q in queue["questions"])   # 바로 뒤에 올릴 질문 글이 알림을 울린다
    for n, text in enumerate(texts):
        api.post(text, nonce=hashlib.sha256(f"report-{rnd.name}-{n}".encode()).hexdigest()[:24], silent=quiet or n > 0)
    queue["reported"] = (queue.get("reported") or [])[-29:] + [rnd.name]
    ad.save(queue)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--round", required=True)
    p.add_argument("--draft", action="store_true", help="초안을 만든다")
    p.add_argument("--dry-run", action="store_true", help="올리지 않고 글만 찍는다")
    args = p.parse_args()
    rnd = rl.Round(args.round)
    path = os.path.join(rl.WORK, f"report_{rnd.tag}.json")
    with ad.locked():
        queue = ad.load()
        rows, n_info, blank = collect(rnd, queue)
        if not rows and not n_info:
            print("고친 것도 답도 없어 올리지 않습니다.")
            return
        if args.draft:
            if os.path.exists(path):
                raise SystemExit(f"초안이 이미 있습니다: {path}. 새로 만들려면 지우고 다시 돌려 주세요.")
            rl.dump_private_json(path, draft(rows, blank))
            print(f"초안을 만들었습니다: {path}\ntitles 를 채우고 reasons 와 left 를 쉬운 한국어로 고친 뒤 --dry-run 으로 봅니다.")
            return
        words = rl.load_json(path)
        texts = compose(rnd, polish(rows, words), n_info, words)
        if args.dry_run:
            print("\n\n==========\n\n".join(texts))
            return
        closed(rnd, rl.load_state())
        if rnd.name in (queue.get("reported") or []):
            raise SystemExit(f"회차 {rnd.name} 의 결과는 이미 올렸습니다.")
        token, channel, _ = ad.settings()
        post(queue, ad.Discord(token, channel), rnd, texts)
        print(f"결과를 글 {len(texts)}개로 올렸습니다.")


if __name__ == "__main__":
    sys.exit(main())
