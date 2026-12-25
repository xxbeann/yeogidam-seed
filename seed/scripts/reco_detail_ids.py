"""상세를 읽을 카카오 장소 번호 목록을 만든다. 앞선 회차(zones/_reco)에서 이미 읽은 상세(details.jsonl, panel3)는 옮겨 와 다시 읽지 않는다.
사용 (seed/ 에서): python3 scripts/reco_detail_ids.py auto|final   → data/detail_ids_<이름>.txt (auto: 자동으로 확정된 칸, final: final.json 과 google_final.json, app_extra.json 의 카카오 번호)"""
from reco_env import KEYD, RR, RZ
import json, pathlib, shutil, sys
Z = pathlib.Path(__file__).resolve().parent.parent / "zones"; D = Z / RZ / "data"; O = Z / "_reco" / "data"; (D / "panel3").mkdir(exist_ok=True); mode = sys.argv[1]
if mode == "auto":
    last = {}
    for l in open(D / "resolve_cache.jsonl"): k, s, r = json.loads(l); last[k] = r
    ids = [r["picked"]["kakao_place_id"] for r in last.values() if r.get("picked") and r.get("auto")]
else: ids = [str(v["id"]) for n in ("final.json", "google_final.json", "app_extra.json") if (D / n).exists() for v in json.load(open(D / n)).values() if v["id"] and str(v["id"]).isdigit()]
ids = list(dict.fromkeys(ids)); P = D / "details.jsonl"; have = {json.loads(l)["kakao_place_id"] for l in open(P)} if P.exists() else set(); n = 0
if RZ != "_reco":
    with open(P, "a") as f:
        for l in open(O / "details.jsonl"):
            i = json.loads(l)["kakao_place_id"]
            if i in ids and i not in have:
                f.write(l if l.endswith("\n") else l + "\n"); have.add(i); n += 1
                if (O / "panel3" / f"{i}.json").exists() and not (D / "panel3" / f"{i}.json").exists(): shutil.copy(O / "panel3" / f"{i}.json", D / "panel3" / f"{i}.json")
todo = [i for i in ids if i not in have]; (D / f"detail_ids_{mode}.txt").write_text("\n".join(todo)); print("장소", len(ids), "/ 앞 회차에서 옮김", n, "/ 읽을 것", len(todo))
