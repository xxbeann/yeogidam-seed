"""1차 감사 판정(data/audit/out_NNN.json)이 일부러 섞은 틀린 칸을 얼마나 잡았는지 묶음마다 센다. 놓친 칸이 있는 묶음은 다시 감사한다(RUNBOOK 4 「전국, 모든 장소 회차의 감사」).
입력과 판정이 맞는지도 reco_check_audit.py 와 같게 검사한다. 정답표는 reco_audit_batches.py 가 저장소 밖(reco_env.KEYD 의 key.json)에 적으며, 감사 에이전트에게는 정답표와 결과를 알리지 않는다.
사용 (seed/ 에서): python3 scripts/reco_score.py NNN [NNN ...] | all
"""
from reco_env import KEYD, RR, RZ
import collections, glob, json, pathlib, sys
A = pathlib.Path(__file__).resolve().parent.parent / "zones" / RZ / "data" / "audit"; KF = KEYD / "key.json"
if not KF.exists(): raise SystemExit(f"정답표 {KF} 가 없다. 감사 묶음을 만든 노트북에서 돌린다.")
ids = [x for x in sys.argv[1:] if not x.startswith("--")]; T = json.load(open(KF))
if ids == ["all"]: ids = [pathlib.Path(f).stem[4:] for f in sorted(glob.glob(str(A / "out_*.json")))]
errs = 0; tot = collections.Counter()
for i in ids:
    if not (A / f"out_{i}.json").exists(): print("없음", i); errs += 1; continue
    src = {(x["code"], x["order"]): x for x in json.load(open(A / f"in_{i}.json"))}; out = json.load(open(A / f"out_{i}.json")); got = {(x.get("code"), x.get("order")): x for x in out}
    if set(src) != set(got) or len(out) != len(got): print(i, "오류: 칸이 다름, 빠짐", sorted(set(src) - set(got))[:6], "남음", sorted(set(got) - set(src), key=str)[:6]); errs += 1
    c = collections.Counter(); caught = missed = 0; miss = []
    for k, x in got.items():
        s = src.get(k); v = x.get("v")
        if not s: continue
        t = T.get(f"{k[0]}:{k[1]}")
        if t and t["batch"] == int(i):
            if v == "ok": missed += 1; miss.append(f"{k[0]}:{k[1]}")
            else: caught += 1
            continue
        c[v] += 1; c[f"{v}:{x.get('sure')}"] += 1
        if s["auto"]: c["auto_" + str(v)] += 1
        if v not in ("ok", "replace", "none") or x.get("sure") not in ("high", "medium", "low"): print("오류", i, k, v, x.get("sure")); errs += 1
        if v == "ok" and not s["picked"]: print("오류", i, k, "제안이 없는데 ok"); errs += 1
        if v == "replace" and str(x.get("id")) not in map(str, s["ids"]): print("오류", i, k, "후보에 없는 번호", x.get("id")); errs += 1
        if not (v == "ok" and x.get("sure") == "high") and not x.get("why"): print("오류", i, k, "why 없음"); errs += 1
    tot.update(c); tot["caught"] += caught; tot["missed"] += missed
    print(i, dict(ok=c["ok"], replace=c["replace"], none=c["none"], 자동을뒤집음=c["auto_replace"] + c["auto_none"]), f"틀린 칸 {caught}/{caught + missed}", miss)
print(f"오류 {errs} /", {k: v for k, v in sorted(tot.items())})
