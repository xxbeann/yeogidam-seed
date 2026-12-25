"""사진 훑기(data/appimg/out_NN.json)에서 이름이 보인 글을 Opus 가 정할 묶음으로 만든다(APPCHECK.md 의 기준, 출력은 data/appimg/dec_NN.json). 이미 묶음에 든 글은 넣지 않는다.
시트를 다 열지 않은 글(sheets 가 입력보다 적음)과 결과에 빠진 글을 알려 준다.   사용 (seed/ 에서): python3 scripts/reco_app_dec.py [--per 45]"""
from reco_env import KEYD, RR, RZ
import argparse, glob, json, pathlib, re
D = pathlib.Path(__file__).resolve().parent.parent / "zones" / RZ / "data"; I = D / "appimg"; ap = argparse.ArgumentParser(); ap.add_argument("--per", type=int, default=45); a = ap.parse_args()
posts = {p["code"]: p for p in json.load(open(D / "posts" / "usershare.json"))}; A = {x["code"]: x for f in glob.glob(str(D / "appcheck" / "out_*.json")) for x in json.load(open(f))}
want = {}
for f in glob.glob(str(I / "in_*.md")): want.update({m[0]: (int(m[1]), pathlib.Path(f).stem[3:]) for m in re.findall(r"# ([\w-]{8,14})\n시트 (\d+)장", open(f).read())})
O = {x["code"]: x for f in sorted(glob.glob(str(I / "out_*.json"))) for x in json.load(open(f))}; done = {pathlib.Path(f).stem[4:] for f in glob.glob(str(I / "out_*.json"))}
print("훑을 글", len(want), "/ 본 글", len(O), "/ 끝난 묶음인데 빠진 글", [c for c, (n, b) in want.items() if b in done and c not in O], "/ 시트를 덜 연 글", [(c, O[c]["sheets"], n) for c, (n, b) in want.items() if c in O and O[c]["sheets"] < n])
used = {l[2:].strip() for f in glob.glob(str(I / "decin_*.md")) for l in open(f) if re.match(r"# [\w-]{8,14}$", l)}; todo = [c for c, x in O.items() if x["seen"] and c not in used]
n = len(glob.glob(str(I / "decin_*.md")))
for i in range(0, len(todo), a.per):
    t = ""
    for c in todo[i:i + a.per]:
        p = posts[c]; x = A[c]; t += f"\n# {c}\n계정 {p['handle']} / 위치 태그 {(p.get('location') or {}).get('name')} / 사진 zones/{RZ}/media/{c}/ (sheet_NN.jpg)\n앞서 뽑은 장소: {[y['name_as_written'] for y in x['places']] or '없음'} / 앞선 까닭: {x['why']}\n사진에서 보인 이름: " + "; ".join(f"{s['name']} ({s.get('address') or '-'}, {s.get('where')})" for s in O[c]["seen"][:30]) + f"\n캡션:\n{(p.get('caption') or '').strip()[:1500]}\n"
    (I / f"decin_{n:02d}.md").write_text(t); print(f"decin_{n:02d}", len(todo[i:i + a.per]), len(t)); n += 1
