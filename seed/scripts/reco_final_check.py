"""회차 파일(rounds/reco-1224/seed_data.json)을 원본 글과 대조할 묶음을 만든다(RUNBOOK 5 「표본 원본 대조」). 앞선 감사 판정은 넣지 않는다.
data/final_check/in_rand_N.md: 무작위 게시물(기본 60개, 세 묶음)   in_fill.md: 마지막에 채우거나 되돌린 칸(목록 파일)   in_count.md: 글이 말한 곳 수보다 칸이 적은 글
in_over.md: Google 두 감사가 엇갈려 본 세션이 정한 칸(google/overrides.json)이 있는 글과, Google 장소가 붙은 무작위 게시물 10개(2026-12-26)
사용 (seed/ 에서): python3 scripts/reco_final_check.py <채운 칸 목록 tsv> [무작위 수]"""
from reco_env import KEYD, RR, RZ
import glob, json, pathlib, random, sys
D = pathlib.Path(__file__).resolve().parent.parent / "zones" / RZ / "data"; O = D / "final_check"; O.mkdir(exist_ok=True)
S = json.load(open(D.parent / "rounds" / RR / "seed_data.json")); pl = {p["kakao_place_id"]: p for p in S["places"]}; pl.update({g["google_place_id"]: {**g, "kakao_place_id": "Google " + g["google_place_id"]} for g in S.get("google_places") or []}); posts = {p["code"]: p for p in json.load(open(D / "posts" / "usershare.json"))}
F = json.load(open(D / "final.json")); cell = {f"{c}:{r['order']}": r for c, v in json.load(open(D / "resolved.json")).items() for r in v}; reel = {r["shortcode"]: r for r in S["reels"]}
line = lambda p: f"{p['kakao_place_id']} | {p['name']} | {p.get('road_address') or p.get('address')} | {p['category']} | {p.get('telephone') or ''}"
def head(c): p = posts[c]; m = D.parent / "media" / c; return f"\n# {c}  https://www.instagram.com/p/{c}/\n계정 {p['handle']} / 위치 태그 {(p.get('location') or {}).get('name')} / 태그한 계정 {p.get('usertags')} / 사진 {m.relative_to(D.parent.parent.parent)} ({', '.join(sorted(x.name for x in m.glob('*.jpg') if x.name.startswith(('sheet', 'cover'))))})\n캡션:\n{(p.get('caption') or '').strip()}\n"
ids = lambda c: [x.split(":", 1)[1] for x in reel[c].get("place_order") or []] or reel[c]["kakao_place_ids"] + (reel[c].get("google_place_ids") or [])
n = int(sys.argv[2]) if len(sys.argv) > 2 else 60; pick = random.Random(20261225).sample(sorted(reel), n)
for b in range(3):
    t = "".join(head(c) + "\n붙은 장소\n" + "\n".join(f"- {line(pl[i])}" for i in ids(c)) + ("\n비워 둔 칸: " + ", ".join(reel[c]["unresolved_places"]) if reel[c]["unresolved_places"] else "") + "\n" for c in pick[b::3]); (O / f"in_rand_{b}.md").write_text(t)
ks = [l.split() for l in open(sys.argv[1])]; t = ""
for c in dict.fromkeys(k.split(":")[0] for k, _ in ks): t += head(c) + "\n확인할 칸\n" + "\n".join(f"- 칸 {k.split(':')[1]} 「{cell[k]['name_as_written']}」 / 글의 주소 {cell[k].get('address_raw')} / 힌트 {cell[k].get('hint')} => {line(pl[i])}" for k, i in ks if k.split(":")[0] == c and i in pl) + "\n"
(O / "in_fill.md").write_text(t)
P = {e["code"]: e for f in sorted(glob.glob(str(D / "parsed" / "chunk_*.json"))) for e in json.load(open(f))}
for f in glob.glob(str(D / "parsed_media" / "*.json")): e = json.load(open(f)); P[e["code"]] = {**P.get(e["code"], {}), **e}
less = [c for c in reel if (P.get(c, {}).get("expected") or 0) >= 4 and len([k for k in F if k.startswith(c + ":")]) < P[c]["expected"]]
(O / "in_count.md").write_text("".join(head(c) + f"\n글이 말한 곳 수(추정) {P[c]['expected']}\n이미 뽑은 칸\n" + "\n".join(f"- {(cell.get(k) or {}).get('name_as_written') or F[k].get('name')} / {(cell.get(k) or {}).get('address_raw') or (cell.get(k) or {}).get('hint')}" for k in F if k.startswith(c + ":")) + "\n" for c in less))
OV = json.load(open(D / "google" / "overrides.json")) if (D / "google" / "overrides.json").exists() else {}; OC = {f"{e['code']}:{x['order']}": x for e in (json.load(open(D / "overseas.json")) if (D / "overseas.json").exists() else []) for x in e["places"]}
G = [c for c in reel if reel[c].get("google_place_ids")]; oc = list(dict.fromkeys(k.split(":")[0] for k in OV)); rnd = random.Random(20261226).sample([c for c in G if c not in oc], min(10, len([c for c in G if c not in oc])))
cn = lambda k: (OC.get(k) or cell.get(k) or {}).get("name_as_written") or k.split(":", 1)[1]
(O / "in_over.md").write_text("".join(head(c) + ("\n본 세션이 정한 칸\n" + "\n".join(f"- 칸 {k.split(':', 1)[1]} 「{cn(k)}」 => {line(pl[v['id']]) if v['id'] in pl else '비움'}" for k, v in OV.items() if k.split(":")[0] == c) if c in oc else "") + "\n붙은 장소\n" + ("\n".join(f"- {line(pl[i])}" for i in ids(c)) if c in reel else "(장소가 없어 시드에 넣지 않음)") + "\n" for c in oc + rnd))
print("무작위", n, "/ 채운 칸", len(ks), "/ 칸이 모자란 글", len(less), {f.name: f.stat().st_size for f in O.glob("in_*.md")})
