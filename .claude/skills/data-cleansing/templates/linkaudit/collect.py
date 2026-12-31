"""성공 게시물 검사 2단계: Sonnet 판단(out/chunk_*.json)을 모아 빠짐, 겹침, 캡션 인용을 검사하고, 사진까지 볼 게시물을 Opus 입력(op_in/op_NN.json)으로 묶는다.
사진까지 볼 게시물: 같음이 아닌 연결(different, branch_unclear, not_in_caption)이나 Sonnet 이 알린 연결이 있거나, 캡션에서 빠진 장소가 나왔거나, 장소 목록이 사진에 있는 게시물."""
import collections, json, re, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import roundcfg as rc
SEED = rc.SEED
sys.path.insert(0, str(SEED / "scripts"))
import frame_state
d = rc.load_media(rc.WORK_AUDIT / "media.json")
M = {m["mediaId"]: m for m in d["media"]}
auto = set(json.load(open(HERE / "auto_same.json"))["auto_same"])
LA = rc.CFG.get("linkaudit", {})
REPORT = set(LA.get("report_media", []))   # 새 제보 게시물: Sonnet 판단과 상관없이 모든 연결을 사진까지 본다
# Sonnet 은 같다고 봤지만 사진과 카카오까지 다시 볼 연결(round.json linkaudit.seed_check, 본 세션이 고름. Google 연결은 new_round.py 가 미리 채움)
SEED_CHECK = {int(k): v for k, v in LA.get("seed_check", {}).items()}
chunks = {int(f.stem[-2:]): json.load(open(f)) for f in sorted((HERE / "chunks").glob("chunk_*.json"))}
want = {p["linkId"]: x["mediaId"] for c in chunks.values() for x in c["items"] for p in x["places"] if p["check"]}
rows, posts, problems = {}, {}, []
def quoted(s): return [q for q in re.findall(r"「([^」]{2,})」", s or "")]
def norm(s): return re.sub(r"\s+", "", s or "")
for f in sorted((HERE / "out").glob("chunk_*.json")):
    o = json.load(open(f)); n = int(f.stem[-2:])
    ids = {x["mediaId"] for x in chunks[n]["items"]}
    for r in o["rows"]:
        if r["linkId"] not in want: problems.append(f"{f.name}: 입력에 없는 연결 {r['linkId']}"); continue
        if r["linkId"] in rows: problems.append(f"{f.name}: 겹친 연결 {r['linkId']}"); continue
        if r.get("verdict") not in ("same", "different", "branch_unclear", "not_in_caption"): problems.append(f"{f.name}: 판단 값 {r.get('verdict')}"); continue
        cap = norm(M[want[r["linkId"]]]["caption"])
        for q in quoted(r.get("reason")):
            if norm(q) not in cap: problems.append(f"{f.name}: 연결 {r['linkId']} 근거 인용이 캡션에 없음 「{q[:30]}」")
        rows[r["linkId"]] = r
    for p in o["posts"]:
        if p["mediaId"] not in ids: problems.append(f"{f.name}: 입력에 없는 게시물 {p['mediaId']}"); continue
        cap = norm(M[p["mediaId"]]["caption"])
        for x in p.get("missing") or []:
            if x.get("quote") and norm(x["quote"]) not in cap: problems.append(f"{f.name}: 게시물 {p['mediaId']} 빠진 장소 인용이 캡션에 없음 「{x['quote'][:30]}」")
        posts[p["mediaId"]] = p
    miss_posts = ids - {p["mediaId"] for p in o["posts"]}
    if miss_posts: problems.append(f"{f.name}: 게시물 줄 빠짐 {sorted(miss_posts)}")
missing = sorted(set(want) - set(rows))
print("checked links", len(want), "| rows", len(rows), "| missing", len(missing), "| posts", len(posts), "/", len(M))
print("problems", len(problems)); [print(" ", p) for p in problems]
print("verdicts", collections.Counter(r["verdict"] for r in rows.values()))
print("posts overseas", [k for k, p in posts.items() if p.get("overseas")], "| dm_hidden", [k for k, p in posts.items() if p.get("dm_hidden")],
      "| photo_list", sum(1 for p in posts.values() if p.get("photo_list")), "| caption missing", sum(len(p.get("missing") or []) for p in posts.values()),
      "| flags", sum(len(p.get("flags") or []) for p in posts.values()))
json.dump({"rows": rows, "posts": posts}, open(HERE / "sonnet_all.json", "w"), ensure_ascii=False, indent=1)
if missing or problems and "--force" not in sys.argv: raise SystemExit("빠짐이나 문제가 있어 Opus 입력을 만들지 않음")
# Opus 입력
ush_path = SEED / "zones/_linkaudit/data/posts/usershare.json"
ush = {p["code"]: p for p in json.load(open(ush_path))} if ush_path.exists() else {}
items = []
for mid in sorted(M):
    m = M[mid]; p = posts[mid]
    flags = {f["linkId"]: f.get("note") or f.get("reason") for f in p.get("flags") or []}
    targets = [{"link_id": x["linkId"], "wrong_place_id": x["placeId"], "kind": rows[x["linkId"]]["verdict"], "sonnet": {k: rows[x["linkId"]].get(k) for k in ("caption_item", "caption_clues", "reason")}}
               for x in m["places"] if x["linkId"] in rows and rows[x["linkId"]]["verdict"] != "same"]
    targets += [{"link_id": lid, "wrong_place_id": next(x["placeId"] for x in m["places"] if x["linkId"] == lid), "kind": "flagged", "sonnet": {"reason": note}}
                for lid, note in flags.items() if lid not in {t["link_id"] for t in targets}]
    targets += [{"link_id": x["linkId"], "wrong_place_id": x["placeId"], "kind": "seed_check", "sonnet": {"verdict": (rows.get(x["linkId"]) or {}).get("verdict"), "reason": SEED_CHECK[x["linkId"]]}}
                for x in m["places"] if x["linkId"] in SEED_CHECK and x["linkId"] not in {t["link_id"] for t in targets}]
    if mid in REPORT:   # 제보 게시물은 Sonnet 판단과 상관없이 모든 연결을 사진까지 본다
        targets += [{"link_id": x["linkId"], "wrong_place_id": x["placeId"], "kind": "report", "sonnet": {k: (rows.get(x["linkId"]) or {}).get(k) for k in ("verdict", "reason")}}
                    for x in m["places"] if x["linkId"] not in {t["link_id"] for t in targets}]
    if not targets and not p.get("missing") and not p.get("photo_list"): continue
    code = m["shortcode"]; mdir = SEED / "zones/_linkaudit/media" / code
    files = sorted(f.name for f in mdir.glob("*") if f.suffix.lower() in (".jpg", ".jpeg", ".png")) if mdir.exists() else []
    items.append({"mediaId": mid, "shortcode": code, "caption": m["caption"], "location": (ush.get(code) or {}).get("location"), "media_dir": str(mdir), "files": files, "frames_missing": frame_state.missing(ush.get(code), mdir),
                  "fetched": code in ush, "overseas": p.get("overseas"), "dm_hidden": p.get("dm_hidden"), "photo_list": p.get("photo_list"),
                  "linked_places": [{"link_id": x["linkId"], "place_id": x["placeId"], "kakao_place_id": x["kakaoPlaceId"], "map_provider": x.get("mapProvider"), "country_code": x.get("countryCode"), "external_place_id": x.get("externalPlaceId"), "name": x["name"], "order": x["order"],
                                     "category": x.get("category"), "roadAddress": x.get("roadAddress"), "landLotAddress": x.get("landLotAddress"),
                                     "code_same": x["linkId"] in auto, "sonnet": (rows.get(x["linkId"]) or {}).get("verdict")} for x in m["places"]],
                  "targets": targets, "caption_missing": p.get("missing") or []})
print("posts to Opus", len(items), "| targets", sum(len(i["targets"]) for i in items), "| caption missing", sum(len(i["caption_missing"]) for i in items),
      "| images", sum(len(i["files"]) for i in items), "| not fetched", [i["shortcode"] for i in items if not i["fetched"] or not i["files"]],
      "| frames missing", {i["shortcode"]: i["frames_missing"] for i in items if i["frames_missing"]})
N = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 0
if N:
    w = [len(i["files"]) * 3 + len(i["targets"]) * 2 + len(i["caption_missing"]) * 4 + len(i["linked_places"]) for i in items]
    (HERE / "op_in").mkdir(exist_ok=True); (HERE / "op_out").mkdir(exist_ok=True)
    for f in (HERE / "op_in").glob("*.json"): f.unlink()
    groups = [[] for _ in range(N)]
    for it, wi in sorted(zip(items, w), key=lambda x: -x[1]):   # 큰 게시물부터 가장 가벼운 묶음에 넣는다
        min(groups, key=lambda g: sum(x[1] for x in g)).append((it, wi))
    for i, g in enumerate(groups, 1):
        json.dump({"batch": i, "items": [it for it, _ in sorted(g, key=lambda x: x[0]["mediaId"])]}, open(HERE / "op_in" / f"op_{i:02d}.json", "w"), ensure_ascii=False, indent=1)
        print(f"op_{i:02d}: posts {len(g)}, targets {sum(len(it['targets']) for it, _ in g)}, caption missing {sum(len(it['caption_missing']) for it, _ in g)}, images {sum(len(it['files']) for it, _ in g)}, weight {sum(x for _, x in g)}")
