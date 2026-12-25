"""zones/_reco 의 감사가 끝난 최종 수를 센다(data/final.json). 폐업 목록과 상세(details.jsonl)에서 없어진 곳을 뺀다. 사용 (seed/ 에서): python3 scripts/reco_count.py"""
from reco_env import KEYD, RR, RZ
import collections, glob, json, pathlib, re
Z = pathlib.Path(__file__).resolve().parent.parent / "zones"; D = Z / RZ / "data"
F = json.load(open(D / "final.json")); full = json.load(open(D / "feed-bundle-1224.json")); sk = collections.Counter(s["why"] for s in json.load(open(D / "skipped.json")))
P = {e["code"]: e for f in sorted(glob.glob(str(D / "parsed" / "chunk_*.json"))) for e in json.load(open(f))}
for f in glob.glob(str(D / "parsed_media" / "*.json")): e = json.load(open(f)); P[e["code"]] = {**P.get(e["code"], {}), **e}
closed = set()
for f in glob.glob(str(Z / "*" / "data" / "closed_place_ids.json")): c = json.load(open(f)); closed |= {str(x["kakao_place_id"] if isinstance(x, dict) else x) for x in (c if isinstance(c, list) else c.get("ids") or list(c))}
det = {}
for l in open(D / "details.jsonl"): x = json.loads(l); det[x["kakao_place_id"]] = x
gone = {i for i, x in det.items() if not x["found"] or x.get("kakao_status") not in ("Y", None)}
use = {k: v["id"] for k, v in F.items() if v["id"] and v["id"] not in closed and v["id"] not in gone}
ids = set(use.values()); posts = {k.split(":")[0] for k in use}
seed = {str(x["kakao_place_id"]) for f in glob.glob(str(Z / "*" / "rounds" / "*" / "seed_data.json")) + glob.glob(str(Z / "_*" / "seed_data.json")) if f"/{RZ}/" not in f for x in json.load(open(f))["places"]}
ok = [e for e in P.values() if e["relevant"]]; ov = [e for e in ok if e["overseas"]]; dom = {e["code"] for e in ok} - {e["code"] for e in ov}
print(f"계정 {len(full)} / 받은 글 {sum(map(len, full.values()))} / 겹치거나 이미 있음 {sum(sk.values())} {dict(sk)} / 장소 없는 글 {len(P) - len(ok)} / 해외 {len(ov)} / 국내 장소 글 {len(dom)}")
print(f"최종 게시물 {len(posts)} / 서로 다른 장소 {len(ids)}(새 장소 {len(ids - seed)}, 이미 시드에 있음 {len(ids & seed)}) / 연결 {len({(k.split(':')[0], i) for k, i in use.items()})}")
print(f"감사한 칸 {len(F)} / 붙인 칸 {len(use)} / 비운 칸 {len(F) - len(use)} / 폐업 목록에 걸림 {len({v['id'] for v in F.values() if v['id'] in closed})} / 상세에서 없어짐 {len({v['id'] for v in F.values()} & gone)}")
print(f"장소가 하나도 안 붙은 국내 글 {len(dom - posts)} / 국내가 아닌데 붙은 글 {len(posts - dom)} / 상세를 아직 안 읽은 장소 {len(ids - set(det))}")
(D / "detail_ids_3.txt").write_text("\n".join(sorted(ids - set(det))) + "\n")
