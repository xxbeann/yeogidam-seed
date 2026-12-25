"""표본 대조 판정(data/sample_out_N.json)의 major 고침을 파싱 결과에 반영한다. fix 가 사전이면 그 값(places, relevant, skip_reason, expected)으로 덮고, 글로 적힌 것은 FIX 에 손으로 옮긴다.
사용 (seed/ 에서): python3 scripts/reco_apply_sample.py
"""
from reco_env import KEYD, RR, RZ
import glob, json, pathlib
D = pathlib.Path(__file__).resolve().parent.parent / "zones" / RZ / "data"
FIX = {("DgRJ7p9RgYF", 1): {"search_name": "청해진"}, ("Dg7FOxBkRCP", 0): {"hint": "성동구 LECT 성수"}, ("DgeeQLyoxuw", 7): {"name_as_written": "에이투비 Cafe&Bar"},
       ("DguG7aKDxVP", 0): {"hint": "서울 청계천"}, ("DgsAPi8EknE", 0): {"hint": "청담동"}}
P = {}
for f in glob.glob(str(D / "parsed" / "chunk_*.json")):
    for e in json.load(open(f)): P[e["code"]] = f
def edit(code, fn):
    m = D / "parsed_media" / f"{code}.json"
    if m.exists(): e = json.load(open(m)); fn(e); json.dump(e, open(m, "w"), ensure_ascii=False, indent=1); return
    d = json.load(open(P[code])); [fn(e) for e in d if e["code"] == code]; json.dump(d, open(P[code], "w"), ensure_ascii=False, indent=1)
n = 0
for f in sorted(glob.glob(str(D / "sample_out_*.json"))):
    for x in json.load(open(f)):
        if x["verdict"] == "major" and isinstance(x["fix"], str) and x["fix"].lstrip().startswith("{"): x["fix"] = json.loads(x["fix"])
        if x["verdict"] == "major" and isinstance(x["fix"], dict): edit(x["code"], lambda e: e.update(x["fix"])); n += 1; print("major", x["code"])
        elif x["verdict"] == "major": print("손으로 볼 것", x["code"], str(x["fix"])[:300])
for (c, o), v in ((k, v) for k, v in FIX.items() if k[0] in P): edit(c, lambda e: [p.update(v) for p in e["places"] if p["order"] == o]); n += 1
print("고친 글", n)
