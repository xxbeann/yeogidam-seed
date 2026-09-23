"""152개 고유 장소를 카카오 로컬 API로 확정한다.
사용: KAKAO_REST_API_KEY=... python3 kakao_resolve.py
출력: kakao_resolved.json (확정/후보/실패), kakao_review.md (사람 검수용)
"""
import json, os, re, time, math, pathlib, urllib.request, urllib.parse

KEY = os.environ.get("KAKAO_REST_API_KEY")
assert KEY, "KAKAO_REST_API_KEY 환경변수 필요"
GUNJA = (37.55716, 127.07966)  # 군자역

registry = json.load(open('place_registry.json'))
places = {r['search_name']: {'search_name': r['search_name'], 'names': set([r['search_name']]),
                             'addresses': set(r['addresses']), 'hints': set(r['hints']), 'posts': []}
          for r in registry}

def kakao_search(query):
    q = urllib.parse.urlencode({'query': query, 'size': 15, 'sort': 'accuracy'})
    req = urllib.request.Request(f"https://dapi.kakao.com/v2/local/search/keyword.json?{q}",
                                 headers={'Authorization': f'KakaoAK {KEY}'})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.load(r).get('documents', [])

def dist_m(lat, lng):
    dy = (lat - GUNJA[0]) * 111320
    dx = (lng - GUNJA[1]) * 111320 * math.cos(math.radians(GUNJA[0]))
    return (dx*dx + dy*dy) ** 0.5

def street_token(addr):
    m = re.search(r'([가-힣A-Za-z0-9]+(?:로|길)\s*\d+(?:-\d+)?)', addr or '')
    return m.group(1).replace(' ', '') if m else None

def doc_view(d):
    return {'kakao_place_id': d['id'], 'name': d['place_name'], 'category': d.get('category_name'),
            'road_address': d.get('road_address_name') or None, 'address': d.get('address_name') or None,
            'latitude': float(d['y']), 'longitude': float(d['x']), 'telephone': d.get('phone') or None,
            'dist_m': round(dist_m(float(d['y']), float(d['x'])))}

resolved, review = {}, []
for k, e in places.items():
    docs = kakao_search(k)
    time.sleep(0.3)
    cands = [doc_view(d) for d in docs]
    pick, how = None, None
    # 1) 캡션 주소의 도로명+번지 토큰이 후보 주소에 그대로 있으면 확정
    tokens = [t for t in (street_token(a) for a in e['addresses']) if t]
    if tokens:
        m = [c for c in cands if any(t in (c['road_address'] or '').replace(' ','') + (c['address'] or '').replace(' ','') for t in tokens)]
        if len(m) == 1: pick, how = m[0], 'address_exact'
        elif len(m) > 1:
            m2 = sorted(m, key=lambda c: c['dist_m'])
            pick, how = m2[0], 'address_multi_nearest'
    # 2) 광진구 내 유일 후보면 확정
    if not pick:
        g = [c for c in cands if '광진구' in (c['address'] or '') + (c['road_address'] or '')]
        if len(g) == 1: pick, how = g[0], 'gwangjin_unique'
        elif len(g) > 1:
            near = [c for c in g if c['dist_m'] <= 900]
            if len(near) == 1: pick, how = near[0], 'gunja_radius_unique'
    # 3) 재검색: '군자 상호'
    if not pick and cands is not None:
        docs2 = kakao_search(f"군자 {k}")
        time.sleep(0.3)
        c2 = [doc_view(d) for d in docs2]
        g2 = [c for c in c2 if '광진구' in (c['address'] or '') + (c['road_address'] or '') and c['dist_m'] <= 1500]
        if len(g2) == 1: pick, how = g2[0], 'gunja_prefix_unique'
        cands = cands + [c for c in c2 if c['kakao_place_id'] not in {x['kakao_place_id'] for x in cands}]
    entry = {'search_name': k, 'names': sorted(e['names']), 'addresses': sorted(e['addresses']),
             'hints': sorted(e['hints']), 'posts': e['posts'], 'picked': pick, 'method': how,
             'candidates': sorted(cands, key=lambda c: c['dist_m'])[:6]}
    resolved[k] = entry
    if not pick: review.append(k)
    print(f"{'OK ' if pick else 'REV'} {k} -> {pick['name'] + ' ' + pick['kakao_place_id'] if pick else f'{len(cands)} candidates'}", flush=True)

json.dump(resolved, open('kakao_resolved.json','w'), ensure_ascii=False, indent=1)
with open('kakao_review.md','w') as f:
    f.write(f"# 검수 필요 {len(review)}건 / 전체 {len(resolved)}\n\n")
    for k in review:
        e = resolved[k]
        f.write(f"## {k}\n증거: {e['addresses']} {e['hints']}\n")
        for c in e['candidates']:
            f.write(f"- [{c['kakao_place_id']}] {c['name']} / {c['road_address'] or c['address']} / {c['dist_m']}m / {c['category']}\n")
        f.write('\n')
print(f"자동확정 {len(resolved)-len(review)} / 검수필요 {len(review)}")
