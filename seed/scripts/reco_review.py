"""사용자가 볼 검토 권장 목록을 만든다: rounds/reco-1224/REVIEW_recommended.md. 감사 두 번이 같은 답을 냈지만 글의 주소나 이름이 카카오와 어긋나 사람이 한 번 보면 좋은 칸만 data/review_cells.json({"code:order": 어긋난 점})에 적어 둔다.
사용 (seed/ 에서): python3 scripts/reco_review.py"""
from reco_env import KEYD, RR, RZ
import json, pathlib
D = pathlib.Path(__file__).resolve().parent.parent / "zones" / RZ / "data"; R = D.parent / "rounds" / RR; F = json.load(open(D / "final.json")); cell = {f"{c}:{r['order']}": r for c, v in json.load(open(D / "resolved.json")).items() for r in v}
pl = {p["kakao_place_id"]: p for p in json.load(open(R / "seed_data.json"))["places"]}; C = json.load(open(D / "review_cells.json")); L = []
for k, w in C.items():
    p = pl.get(F[k]["id"])
    if p: r = cell.get(k) or {}; L.append(f"| [{r.get('name_as_written') or F[k].get('name')}](https://www.instagram.com/p/{k.split(':')[0]}/) | {r.get('address_raw') or r.get('hint') or ''} | [{p['name']}](https://place.map.kakao.com/{p['kakao_place_id']}) | {p.get('road_address') or p.get('address')} | {w} |")
(R / "REVIEW_recommended.md").write_text(f"# 검토를 마친 {len(L)}곳 ({RZ} / {RR})\n\n감사 두 번을 통과했지만 글과 카카오가 어긋나는 데가 있어 2026-12-25 에 구글 지도, 네이버, 원본 사진으로 다시 확인하고 그대로 둔 연결이다. 함께 본 4곳(레인리포트 경리단, SAAN 1, 사랑분식, 외옹치)은 바꿨고 까닭은 `data/final_overrides.json` 에 있다.\n\n| 글에 적힌 이름 | 글의 주소나 지역 | 붙인 카카오 장소 | 카카오 주소 | 확인한 결과 |\n|---|---|---|---|---|\n" + "\n".join(L) + "\n"); print(len(L))
