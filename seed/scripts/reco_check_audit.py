"""zones/_reco 감사 판정(data/audit/out_NNN.json)이 입력과 맞는지 검사한다.
사용 (seed/ 에서): python3 scripts/reco_check_audit.py NNN [NNN ...] | all
"""
from reco_env import KEYD, RR, RZ
import collections, glob, json, pathlib, sys
A = pathlib.Path(__file__).resolve().parent.parent / "zones" / RZ / "data" / "audit"
ids = [x for x in sys.argv[1:] if not x.startswith("--")]
if ids == ["all"]: ids = [pathlib.Path(f).stem[4:] for f in sorted(glob.glob(str(A / "out_*.json")))]
errs = 0; tot = collections.Counter()
for i in ids:
    if not (A / f"out_{i}.json").exists(): print("없음", i); errs += 1; continue
    src = {(x["code"], x["order"]): x for x in json.load(open(A / f"in_{i}.json"))}; out = json.load(open(A / f"out_{i}.json")); got = {(x.get("code"), x.get("order")): x for x in out}
    if set(src) != set(got) or len(out) != len(got): print(i, "오류: 칸이 다름, 빠짐", sorted(set(src) - set(got))[:6], "남음", sorted(set(got) - set(src), key=str)[:6]); errs += 1
    c = collections.Counter()
    for k, x in got.items():
        s = src.get(k); v = x.get("v")
        if not s: continue
        c[v] += 1; c[f"{v}:{x.get('sure')}"] += 1
        if s["auto"]: c["auto_" + str(v)] += 1
        if v not in ("ok", "replace", "none") or x.get("sure") not in ("high", "medium", "low"): print("오류", i, k, v, x.get("sure")); errs += 1
        if v == "ok" and not s["picked"]: print("오류", i, k, "제안이 없는데 ok"); errs += 1
        if v == "replace" and str(x.get("id")) not in map(str, s["ids"]): print("오류", i, k, "후보에 없는 번호", x.get("id")); errs += 1
        if not (v == "ok" and x.get("sure") == "high") and not x.get("why"): print("오류", i, k, "why 없음"); errs += 1
    tot.update(c)
print(f"오류 {errs} /", {k: v for k, v in sorted(tot.items())})
