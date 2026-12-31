"""실패 게시물 다시 뽑기(seed zones/_rdsfailed)를 이번 회차 게시물만으로 돌린다.

seed 의 usershare_chunks.py, usershare_resolve.py, usershare_build.py 는 zone 의 모든 게시물을 처음부터 다시 만든다. 그런데 그 입력 가운데
data/posts/usershare.json(서명 주소가 있어 git 제외), data/kakao_api_cache.json, media/ 는 회차를 돌린 사람의 노트북에만 있어서,
다른 사람이 처음부터 다시 만들면 지난 회차 결과가 바뀌거나 멈춘다. 그래서 이 도구는 seed 스크립트를 고치지 않고 이번 회차 게시물만 넣어 돌린 뒤,
결과를 커밋된 파일에 이어 붙인다(지난 회차 줄은 한 글자도 바꾸지 않는다).

사용(저장소 뿌리에서, seed/.env.local 에 KAKAO_REST_API_KEY 가 있어야 한다):
  python3 .claude/skills/data-cleansing/scripts/rds_round.py chunk --round 2026-11-23     # 이번 회차 게시물로 새 청크 하나(data/chunks/chunk_NN.json)
  python3 .claude/skills/data-cleansing/scripts/rds_round.py resolve --round 2026-11-23   # 이번 회차 장소만 카카오로 확정해 resolved.json 에 더함
  python3 .claude/skills/data-cleansing/scripts/rds_round.py build --round 2026-11-23     # 이번 회차 결과를 seed_data.json, excluded.json 에 이어 붙임
  python3 .claude/skills/data-cleansing/scripts/rds_round.py failed --round 2026-11-23 --operator 러키   # 실패로 남긴 게시물과 기준 시각, FAILED_POSTS.md
순서와 사이의 판독, 감사는 references/phase2a-failed-posts.md 에 있다.
판정 파일 이름 끝에는 해를 넣은 회차 날짜를 쓴다(data/review_decisions_20270103.json, 같은 날 두 번째 회차는 20270103-2). 읽는 차례는 seed/scripts/decision_files.py 에 있고,
다시 공유된 게시물은 이번 회차 판정만 쓴다(2026-12-26 에 고침).
"""
import argparse
import datetime
import glob
import json
import os
import re
import subprocess
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
ROOT = SKILL.parent.parent.parent
sys.path.insert(0, str(ROOT / "data-migration" / "batch"))
import roundlib as rl  # noqa: E402
SEED = ROOT / "seed"
ZONE = SEED / "zones" / "_rdsfailed"
DATA = ZONE / "data"


def env():
    e = dict(os.environ, USERSHARE_ZONE="_rdsfailed", USERSHARE_ALL_TYPES="1")
    local = SEED / ".env.local"
    if local.exists():
        for line in local.read_text(encoding="utf-8").splitlines():
            m = re.match(r"^\s*([A-Z_][A-Z0-9_]*)\s*=\s*(.*)$", line)
            if m and m.group(1) not in e:
                e[m.group(1)] = m.group(2).strip().strip('"').strip("'")
    return e


def round_rows(round_name):
    lines = (ZONE / "targets.tsv").read_text(encoding="utf-8").splitlines()
    head = lines[0].split("\t")
    rows = [l.split("\t") for l in lines[1:] if l.strip() and l.split("\t")[head.index("round")] == round_name]
    if not rows:
        raise SystemExit(f"seed zones/_rdsfailed/targets.tsv 에 회차 {round_name} 줄이 없습니다(new_round.py 가 적습니다).")
    return lines[0], rows


def suffix(round_name):
    """판정 파일 이름의 끝. 본보기 roundcfg.py 의 RDS_SUFFIX 와 같다."""
    r = rl.Round(round_name)
    return r.ymd + (f"-{r.seq}" if r.seq > 1 else "")


def cmd_chunk(args):
    _, rows = round_rows(args.round)
    posts = {p["code"]: p for p in json.load(open(DATA / "posts" / "usershare.json", encoding="utf-8"))}
    used = [int(m.group(1)) for f in glob.glob(str(DATA / "parsed" / "chunk_*.json")) + glob.glob(str(DATA / "chunks" / "chunk_*.json"))
            if (m := re.search(r"chunk_(\d+)\.json$", f))]
    n = max(used, default=-1) + 1
    sys.path.insert(0, str(SEED / "scripts"))
    import frame_state
    out, gone = [], []
    for code, status, reason, *_ in rows:   # usershare_chunks.py 와 같은 꼴에 frames_missing(끝까지 보지 못한 영상과 까닭)을 더한다
        p = posts.get(code)
        if not p or p.get("caption") is None and not p.get("image_url"):
            gone.append({"shortcode": code, "status": status, "failure_reason": reason or None, "why": "인스타 공개 페이지에서 열리지 않음(지워졌거나 비공개)"})
            continue
        out.append({"code": code, "handle": p.get("handle"), "date": datetime.date.fromtimestamp(p["taken_at"]).isoformat() if p.get("taken_at") else None,
                    "media_type": p["media_type"], "carousel_count": len(p.get("carousel") or []), "caption": p.get("caption"), "location": p.get("location"),
                    "usertags": p.get("usertags"), "coauthors": p.get("coauthors"), "app_failure_reason": reason or status,
                    "frames_missing": frame_state.missing(p, ZONE / "media" / code)})
    (DATA / "chunks").mkdir(parents=True, exist_ok=True)
    path = DATA / "chunks" / f"chunk_{n:02d}.json"
    json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    unav = json.load(open(DATA / "unavailable.json", encoding="utf-8"))
    read = {p["code"] for p in out}
    back = [u["shortcode"] for u in unav if u["shortcode"] in read]   # 전에는 열리지 않았지만 이번에 읽은 게시물. 목록에 남기면 장소를 찾아도 build 가 뺀다
    new = [u for u in unav if u["shortcode"] not in read]
    if not args.no_unavailable:
        new += [g for g in gone if g["shortcode"] not in {u["shortcode"] for u in new}]
    if new != unav:
        json.dump(new, open(DATA / "unavailable.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"청크 {path.relative_to(SEED)}: 게시물 {len(out)}개, 공개 페이지에서 열리지 않음 {[g['shortcode'] for g in gone]}"
          + (" (unavailable.json 에 더함)" if gone and not args.no_unavailable else "")
          + (f", 이번에는 열려서 unavailable.json 에서 뺌 {back}" if back else ""))
    if short := {p["code"]: p["frames_missing"] for p in out if p["frames_missing"]}:
        print(f"영상을 끝까지 보지 못한 글: {short} (phase2a-failed-posts.md 2번)")
    print(f"판독 결과는 data/parsed/chunk_{n:02d}.json 으로 쓰고, round.json rdsfailed.parsed_chunks 에 \"chunk_{n:02d}\" 를 적습니다.")


def cmd_resolve(args):
    _, rows = round_rows(args.round)
    codes = {r[0] for r in rows}
    os.environ.update({k: v for k, v in env().items() if k in ("USERSHARE_ZONE", "USERSHARE_ALL_TYPES", "KAKAO_REST_API_KEY")})
    if not os.environ.get("KAKAO_REST_API_KEY"):
        raise SystemExit("KAKAO_REST_API_KEY 가 없습니다(seed/.env.local). 키 값은 출력하지 않습니다.")
    sys.path.insert(0, str(SEED / "scripts"))
    os.chdir(SEED)
    import usershare_resolve as ur   # 모듈 맨 위 설정만 돌고, 확정은 아래에서 이번 회차 게시물만 한다
    ur.web_search = lambda q: []   # 카카오맵 웹 검색은 2026-12-25 부터 막혔다. 부르면 오류가 나서 검색 API 로 찾은 후보까지 버리므로 끈다(seed reco_resolve.py 와 같음). 남은 칸은 크롬 화면으로 찾는다
    posts = {p["code"]: p for p in json.load(open(DATA / "posts" / "usershare.json", encoding="utf-8"))}
    parsed = {c: e for c, e in ur.load_parsed().items() if c in codes}
    resolved = json.load(open(DATA / "resolved.json", encoding="utf-8"))
    review, audit, mine = [], [], {}
    for code, e in parsed.items():   # usershare_resolve.py 의 본문과 같은 순서와 규칙
        if not e.get("relevant") or not e.get("places"):
            continue
        out_rows = []
        for p in sorted(e["places"], key=lambda x: x.get("order", 0)):
            if not p.get("search_name"):
                continue
            try:
                r = ur.resolve(p, posts.get(code, {}))
            except Exception as ex:
                r = {"picked": None, "method": f"error:{ex}", "auto": False, "candidates": []}
            why = ur.inside_doubt(p["search_name"], r["picked"]) if not ur.FOOD_ONLY and r.get("auto") and r.get("picked") else None
            if why:
                r = {**r, "auto": False, "method": f"{r['method']}+{why}"}
            r["candidates"] = sorted(r["candidates"], key=lambda c: (not c.get("name_match"), min((c.get("dist_m") or {}).values() or [10**8])))[:8]
            row = {"order": p.get("order", 0), "name_as_written": p.get("name_as_written"), "search_name": p["search_name"], "address_raw": p.get("address_raw"),
                   "hint": p.get("hint"), "phone": p.get("phone"), "from": p.get("from"), "confidence": p.get("confidence"), **r}
            out_rows.append(row)
            pk = row["picked"]
            print(("OK  " if row["auto"] else "REV ") + f"{code} {p['search_name']} -> " + (f"{pk['name']} [{row['method']}]" if pk else f"[{row['method']}]"))
            item = {"code": code, "order": row["order"], "url": f"https://www.instagram.com/p/{code}/", "caption": (posts.get(code, {}).get("caption") or "")[:1500],
                    "location_tag": posts.get(code, {}).get("location"), "place": {k: row[k] for k in ("name_as_written", "search_name", "address_raw", "hint", "phone", "from", "confidence")},
                    "proposed": row["picked"], "method": row["method"], "candidates": row["candidates"], "anchors": row.get("anchors")}
            (audit if row["auto"] else review).append(item)
        mine[code] = out_rows
    json.dump(ur._cache, open(ur.CACHE_F, "w"), ensure_ascii=False)
    ur.addrlib.save_cache()
    for code in codes:
        resolved.pop(code, None)
    resolved.update(mine)
    json.dump(resolved, open(DATA / "resolved.json", "w"), ensure_ascii=False, indent=1)
    work = Path(rl.private_dir(os.path.join(rl.DM, "work", "seedwork", args.round, "rdsfailed")))
    rl.dump_private_json(str(work / "review_batch.json"), review)   # 캡션이 들어 있어 주인만 읽는 파일로 쓴다
    rl.dump_private_json(str(work / "audit_auto.json"), audit)
    n = sum(len(v) for v in mine.values())
    auto = sum(1 for v in mine.values() for r in v if r["auto"])
    print(f"이번 회차 게시물 {len(mine)} / 장소 {n} / 바로 확정 {auto} / 감사 {len(review)} → 감사 입력 {work}/review_batch.json(감사할 것), audit_auto.json(바로 확정, 전수로 다시 봄)")
    print(f"판정은 seed/zones/_rdsfailed/data/ 의 review_decisions_{suffix(args.round)}.json 과 review_decisions_auto_{suffix(args.round)}.json 에 적습니다.")


def cmd_build(args):
    head, rows = round_rows(args.round)
    codes = {r[0] for r in rows}
    sd_path, ex_path, tg_path = ZONE / "seed_data.json", ZONE / "excluded.json", ZONE / "targets.tsv"
    keep = {p: p.read_bytes() for p in (sd_path, ex_path, tg_path)}
    try:   # 이번 회차 줄만 남긴 targets.tsv 로 build 를 돌리고, 결과에서 이번 회차 몫만 꺼낸다
        tg_path.write_text(head + "\n" + "\n".join("\t".join(r) for r in rows) + "\n", encoding="utf-8")
        # 이번 회차 게시물만 조립하므로 seed_guard.py 의 「글이 크게 줄면 멈춤」을 이 실행에서만 끈다. 지난 회차 글은 아래에서 원래 파일의 것을 그대로 쓴다(2026-12-26)
        res = subprocess.run(["python3", "scripts/usershare_build.py"], cwd=SEED, env=dict(env(), SEED_ALLOW_SHRINK="1"), capture_output=True, text=True)
        print(res.stdout.strip()[-800:])
        if res.returncode:
            print(res.stderr[-2000:])
            raise SystemExit("usershare_build.py 가 멈췄습니다. 위 오류를 고친 뒤 다시 돌립니다.")
        new_sd = json.loads(sd_path.read_text(encoding="utf-8"))
        new_ex = json.loads(ex_path.read_text(encoding="utf-8"))
    finally:
        for p, data in keep.items():
            p.write_bytes(data)
    sd = json.loads(keep[sd_path])
    ex = json.loads(keep[ex_path])
    old_reels = [r for r in sd["reels"] if r["shortcode"] not in codes]
    places = {str(p["kakao_place_id"]): p for p in sd["places"]}
    for p in new_sd["places"]:   # 이미 있던 장소는 그대로 두고, 비어 있던 영업시간과 메뉴만 이번 값으로 채운다(전체 build 와 같은 규칙)
        pid = str(p["kakao_place_id"])
        if pid not in places:
            places[pid] = p
        else:
            for k in ("opening_hours", "menus"):
                if places[pid].get(k) is None and p.get(k) is not None:
                    places[pid][k] = p[k]
    gplaces = {g["google_place_id"]: g for g in sd.get("google_places", [])}
    for g in new_sd.get("google_places", []):
        gplaces.setdefault(g["google_place_id"], g)
    used = {str(i) for r in old_reels + new_sd["reels"] for i in r.get("kakao_place_ids") or []}
    out = ({"google_places": list(gplaces.values())} if gplaces else {}) | {k: sd[k] for k in ("seed_user_id", "zone", "round", "note")}
    out["places"] = [p for pid, p in places.items() if pid in used]
    out["reels"] = old_reels + new_sd["reels"]
    ex_out = [e for e in ex if e["shortcode"] not in codes] + new_ex
    sd_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    ex_path.write_text(json.dumps(ex_out, ensure_ascii=False, indent=1), encoding="utf-8")
    added = [p for p in out["places"] if str(p["kakao_place_id"]) not in {str(x["kakao_place_id"]) for x in sd["places"]}]
    print(f"이번 회차: 성공 {len(new_sd['reels'])}개({', '.join(r['shortcode'] for r in new_sd['reels'])}), 제외 {len(new_ex)}개, 새 카카오 장소 {len(added)}곳, "
          f"모두 게시물 {len(out['reels'])}개, 카카오 장소 {len(out['places'])}곳, 제외 {len(ex_out)}개")
    print("지난 회차 줄은 바꾸지 않았습니다. git diff seed/zones/_rdsfailed 로 이번 회차 줄만 늘었는지 봅니다.")


def cmd_failed(args):
    """이번 회차에서 실패로 남긴 게시물을 rds_failed.tsv 에 더하고 찾은 게시물의 줄은 지운 뒤, 기준 시각을 옮기고 FAILED_POSTS.md 를 다시 만든다."""
    rnd = rl.Round(args.round)
    read = rl.load_json(os.path.join(rnd.read_dir, "summary.json"), default={"none": True})
    if read.get("missedFailed"):
        raise SystemExit(f"지난 회차가 놓친 실패 게시물이 있습니다: {read['missedFailed']}. 기준 시각을 앞으로 당겨 다시 읽습니다(phase1-read.md 「추출 중인 공유」).")
    if read.get("extractingShares") and not args.allow_extracting:
        raise SystemExit(f"읽을 때 추출 중인 공유가 {read['extractingShares']}건 있었습니다. 기준 시각을 옮기면 나중에 실패해도 다음 회차가 보지 못합니다. "
                         "5분 뒤 다시 읽고, 두 번 다시 읽어도 같은 수면 멈춘 추출이니 --allow-extracting 을 붙입니다.")
    if rl.load_json(os.path.join(rnd.failed_dir, "failed.json"), default={}).get("media") == []:   # 1단계 읽기에 새 실패 게시물이 없었던 회차는 기준 시각만 옮긴다
        rows = []
    else:
        _, rows = round_rows(args.round)
    by_code = {r[0]: r for r in rows}
    ex = [e for e in json.load(open(ZONE / "excluded.json", encoding="utf-8")) if e["shortcode"] in by_code]
    review = SEED / "zones" / "_review"
    ok = {r["shortcode"] for r in json.load(open(ZONE / "seed_data.json", encoding="utf-8"))["reels"]} & set(by_code)
    unknown = set(by_code) - ok - {e["shortcode"] for e in ex}
    if unknown:
        raise SystemExit(f"성공인지 실패인지 정해지지 않은 게시물이 있습니다. build 를 먼저 돌립니다: {sorted(unknown)}")
    tsv = (review / "rds_failed.tsv").read_text(encoding="utf-8").splitlines()
    gone = [l.split("\t")[0] for l in tsv[1:] if l.strip() and l.split("\t")[1] in ok]   # 실패로 두었다가 다시 공유되어 이번에 찾은 게시물
    tsv = [tsv[0]] + [l for l in tsv[1:] if not l.strip() or l.split("\t")[1] not in ok]
    have = {l.split("\t")[1] for l in tsv[1:] if l.strip()}
    add = sorted(((int(by_code[e["shortcode"]][3]), e["shortcode"], by_code[e["shortcode"]][2]) for e in ex if e["shortcode"] not in have), reverse=True)
    (review / "rds_failed.tsv").write_text("\n".join([tsv[0]] + [f"{m}\t{c}\t{r}" for m, c, r in add] + tsv[1:]) + "\n", encoding="utf-8")
    total = len(tsv) - 1 + len(add)
    summary = rl.load_json(os.path.join(rnd.read_dir, "summary.json"), default={})
    new_cp = args.checked_until or summary.get("checkedUntilCandidate")
    if not new_cp:
        raise SystemExit("새 기준 시각을 모릅니다(--checked-until 이나 1단계 summary.json).")
    old = json.load(open(review / "failed_posts_checked.json", encoding="utf-8"))
    found = len(rows) - len(ex)
    kept = sorted((int(by_code[e["shortcode"]][3]) for e in ex if e["shortcode"] in have), reverse=True)   # 이미 목록에 있던 게시물(다시 공유됨)
    if old["checked_until"] == new_cp:   # 같은 회차를 다시 돌리면 note 의 더한 목록과 이전 값을 지키려고 기준 시각 파일은 그대로 둔다(2026-11-30-2)
        print("기준 시각이 이미 옮겨져 있어 failed_posts_checked.json 은 그대로 두고 FAILED_POSTS.md 만 다시 만듭니다.")
    else:
        note = (f"{args.round} 배치 작업({args.operator})의 후보 값({summary.get('snapshotUtc', '')[:16]} UTC 읽기 조회). 조회 때 운영의 마지막 공유 시각이다. "
                + (f"이 회차에 새로 실패한 게시물은 없어 rds_failed.tsv 는 {total}개 그대로다. " if not rows else
                   f"이 회차의 실패 게시물 {len(rows)}개 가운데 {found}개에 장소를 붙이고, {len(add)}개({', '.join(str(m) for m, _, _ in add)})를 rds_failed.tsv 에 더해 {total}개다. ")
                + (f"{', '.join(map(str, kept))} 은 이미 목록에 있던 게시물을 다시 본 것이라 그대로 두었다. " if kept else "")
                + (f"{', '.join(gone)} 은 목록에 있던 게시물을 이번에 찾아 뺐다. " if gone else "")
                + (f"같은 조회의 운영 실패 게시물은 {summary['failedMedia']}개, 실패 공유는 {summary['failedShares']}건이었다. " if summary.get("failedMedia") is not None else "")
                + f"이전 값은 {old['checked_until']} 이다.")
        (review / "failed_posts_checked.json").write_text(json.dumps({"checked_until": new_cp, "note": note}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    res = subprocess.run(["python3", "scripts/failed_posts.py"], cwd=SEED, capture_output=True, text=True)
    print(res.stdout.strip()[-600:] or res.stderr.strip()[-600:])
    print(f"rds_failed.tsv 에 {len(add)}개를 더하고 이번에 찾은 {len(gone)}개를 빼서 {total}개, 기준 시각 {old['checked_until']} -> {new_cp}")


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("chunk", "resolve", "build", "failed"):
        s = sub.add_parser(name)
        s.add_argument("--round", required=True)
        if name == "chunk":
            s.add_argument("--no-unavailable", action="store_true", help="열리지 않은 게시물을 unavailable.json 에 더하지 않는다(로그인한 크롬으로 읽을 때)")
        if name == "failed":
            s.add_argument("--operator", required=True)
            s.add_argument("--allow-extracting", action="store_true", help="두 번 다시 읽어도 추출 중인 공유가 남아 멈춘 추출로 볼 때")
            s.add_argument("--checked-until", help="새 기준 시각(없으면 1단계 summary.json 의 후보 값)")
    args = p.parse_args()
    {"chunk": cmd_chunk, "resolve": cmd_resolve, "build": cmd_build, "failed": cmd_failed}[args.cmd](args)


if __name__ == "__main__":
    main()
