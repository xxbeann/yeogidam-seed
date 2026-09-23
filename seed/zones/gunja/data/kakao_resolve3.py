"""3차: (a)확정된 장소와의 퍼지 매칭(오타 변형 흡수) (b)철자 교정 재검색 (c)게시물 연도로 폐업 추정 분류"""
import json, re, time, math, urllib.request, urllib.parse, os

KEY = os.environ["KAKAO_REST_API_KEY"]  # 키는 seed/.env.local 에 둔다(git 제외)
GUNJA = (37.55716, 127.07966)
resolved = json.load(open('kakao_resolved.json'))
merged = json.load(open('post_places_merged.json'))

def norm(s):
    s = s.lower().replace(' ', '')
    for a, b in [('슾','숲'),('후루츠','후르츠'),('오스트리아','오스테리아'),('랩포원','랩41'),('lab','랩'),('4','4')]:
        s = s.replace(a, b)
    return s

def bigrams(s):
    return {s[i:i+2] for i in range(len(s)-1)} if len(s) > 1 else {s}

def sim(a, b):
    A, B = bigrams(norm(a)), bigrams(norm(b))
    return len(A & B) / max(1, min(len(A), len(B)))

def api(path, **params):
    q = urllib.parse.urlencode(params)
    req = urllib.request.Request(f"https://dapi.kakao.com/v2/local/{path}?{q}",
                                 headers={'Authorization': f'KakaoAK {KEY}'})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.load(r).get('documents', [])

def dist_m(lat, lng):
    dy = (lat - GUNJA[0]) * 111320
    dx = (lng - GUNJA[1]) * 111320 * math.cos(math.radians(GUNJA[0]))
    return (dx*dx + dy*dy) ** 0.5

def doc_view(d):
    return {'kakao_place_id': d['id'], 'name': d['place_name'], 'category': d.get('category_name'),
            'road_address': d.get('road_address_name') or None, 'address': d.get('address_name') or None,
            'latitude': float(d['y']), 'longitude': float(d['x']), 'telephone': d.get('phone') or None,
            'dist_m': round(dist_m(float(d['y']), float(d['x'])))}

# 이름 → 최초 등장 게시물 shortcode 접두로 연도 추정 (B=2019-20, C=2021-23초, D=2023말-26)
first_post = {}
for sc, pls in merged.items():
    for pl in pls:
        k = pl['search_name']
        first_post.setdefault(k, set()).add(sc)

picked_names = {k: e for k, e in resolved.items() if e['picked']}
fuzzy, requery, dropped, flag = [], [], [], []
for k, e in resolved.items():
    if e['picked']: continue
    # (a) 확정 장소와 퍼지 매칭
    best, bs = None, 0
    for pk, pe in picked_names.items():
        s = max(sim(k, pk), sim(k, pe['picked']['name']))
        if s > bs: best, bs = pe, s
    if bs >= 0.75:
        e['picked'], e['method'] = dict(best['picked']), f'fuzzy:{best["search_name"]}:{bs:.2f}'
        fuzzy.append((k, best['picked']['name']))
        continue
    # (b) 철자 교정 후 군자 반경 재검색
    fixed = norm(k)
    if fixed != k.lower().replace(' ',''):
        docs = api('search/keyword.json', query=fixed, x=GUNJA[1], y=GUNJA[0], radius=1500, sort='distance', size=10)
        time.sleep(0.25)
        cands = [doc_view(d) for d in docs]
        if len(cands) >= 1 and sim(k, cands[0]['name']) >= 0.6:
            e['picked'], e['method'] = cands[0], f'respell:{fixed}'
            requery.append((k, cands[0]['name']))
            continue
    # (c) 연도 분류
    posts = first_post.get(k, set())
    old = all(sc[0] in 'BC' for sc in posts) if posts else False
    if old:
        e['method'] = 'dropped_probably_closed'
        dropped.append((k, sorted(posts)))
    else:
        e['method'] = 'needs_manual'
        flag.append((k, sorted(posts), [f"{c['kakao_place_id']} {c['name']} {c['road_address'] or c['address']} {c['dist_m']}m" for c in e['candidates'][:3]]))

json.dump(resolved, open('kakao_resolved.json','w'), ensure_ascii=False, indent=1)
print(f"퍼지 {len(fuzzy)} / 재철자 {len(requery)} / 폐업추정 드롭 {len(dropped)} / 수동검토 {len(flag)}")
print("\n[퍼지 매칭]"); [print(f"  {a} → {b}") for a, b in fuzzy]
print("\n[재철자]"); [print(f"  {a} → {b}") for a, b in requery]
print("\n[폐업 추정 드롭]"); [print(f"  {a} {p}") for a, p in dropped]
print("\n[수동 검토]"); 
for k, p, c in flag:
    print(f"  {k} posts={p}")
    for x in c: print(f"    - {x}")
