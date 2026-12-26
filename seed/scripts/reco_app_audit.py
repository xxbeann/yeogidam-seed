"""앱 기준으로 되살린 칸(data/app_cells.json)의 감사 묶음을 만든다: data/google/app_in_N.md. 이미 묶음에 든 칸은 넣지 않고, 비워서 Google 에서 다시 찾은 칸(again)은 한 번 더 넣는다. 지시문은 APPAUDIT.md.   사용 (seed/ 에서): python3 scripts/reco_app_audit.py [칸 수(묶음마다)]"""
from reco_env import KEYD, RR, RZ
import collections, glob, json, pathlib, re, sys
R = pathlib.Path(__file__).resolve().parent.parent / "zones" / RZ; D = R / "data"; G = D / "google"; C = json.load(open(D / "app_cells.json")); posts = {p["code"]: p for p in json.load(open(D / "posts" / "usershare.json"))}; per = int(sys.argv[1]) if len(sys.argv) > 1 else 75
used = collections.Counter(m for f in glob.glob(str(G / "app_in_*.md")) for m in re.findall(r"^칸 ([\w-]+:\d+) ", open(f).read(), re.M)); todo = [k for k in C if used[k] < (2 if C[k].get("again") else 1)]; codes = list(dict.fromkeys(k.split(":")[0] for k in todo)); n = len(glob.glob(str(G / "app_in_*.md"))); cur, size, made = "", 0, []
def flush():
    global cur, size, n
    if cur: (G / f"app_in_{n}.md").write_text(cur); made.append((n, size, len(cur))); n += 1; cur, size = "", 0
for c in codes:
    ks = [k for k in todo if k.startswith(c + ":")]
    if size and size + len(ks) > per: flush()
    p = posts[c]; cur += f"\n# {c}  https://www.instagram.com/p/{c}/\n계정 {p['handle']} / 위치 태그 {(p.get('location') or {}).get('name')} / 사진 zones/{RZ}/media/{c}/ (sheet_NN.jpg, 없으면 cover.jpg)\n장소를 뽑은 까닭: {(C[ks[0]].get('why') or '')[:300]}\n캡션:\n{(p.get('caption') or '').strip()[:1600]}\n"
    for k in ks:
        x = C[k]; cur += f"\n칸 {k} 「{x['name']}」 / 찾은 이름 {x['search']} / 주소 {x['addr']} / 지역 {x['hint']} / 뽑은 확신 {x['confidence']}{' / 해외' if x['overseas'] else ''}\n"
        cur += "".join(f"- K {y['kakao_place_id']} | {y['name']} | {y.get('road_address') or y.get('address')} | {y.get('category')} | {y.get('telephone') or ''}\n" for y in x.get("kakao") or []) + "".join(f"- G {y['id']} | {y['name']} | {y['address']} | {y['type']} | {'' if y['status'] == 'OPERATIONAL' else y['status']}\n" for y in (x["google"] or [])[:5 if not x["overseas"] else 8]); size += 1
flush(); print("새 칸", len(todo), "묶음(번호, 칸, 글자)", made)
