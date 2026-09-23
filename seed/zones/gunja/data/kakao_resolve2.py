"""2차 해석: 주소→좌표→반경 키워드 재검색(파이프라인의 searchKakaoPlacesNearAddress 방식)
+ 상호 변형 검색. 남는 건 미해결로 분류."""
import json, os, re, time, math, urllib.request, urllib.parse

KEY = os.environ["KAKAO_REST_API_KEY"]  # 키는 seed/.env.local 에 둔다(git 제외)
GUNJA = (37.55716, 127.07966)
resolved = json.load(open('kakao_resolved.json'))

def api(path, **params):
    q = urllib.parse.urlencode(params)
    req = urllib.request.Request(f"https://dapi.kakao.com/v2/local/{path}?{q}",
                                 headers={'Authorization': f'KakaoAK {KEY}'})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.load(r).get('documents', [])

def dist_m(lat, lng, ref=GUNJA):
    dy = (lat - ref[0]) * 111320
    dx = (lng - ref[1]) * 111320 * math.cos(math.radians(ref[0]))
    return (dx*dx + dy*dy) ** 0.5

def doc_view(d, ref=GUNJA):
    return {'kakao_place_id': d['id'], 'name': d['place_name'], 'category': d.get('category_name'),
            'road_address': d.get('road_address_name') or None, 'address': d.get('address_name') or None,
            'latitude': float(d['y']), 'longitude': float(d['x']), 'telephone': d.get('phone') or None,
            'dist_m': round(dist_m(float(d['y']), float(d['x']), ref))}

def addr_coords(addr):
    # 번지·층 표기 정리
    a = re.sub(r'\s*\d*층.*$', '', addr).strip()
    docs = api('search/address.json', query=a, size=1)
    time.sleep(0.25)
    if docs: return float(docs[0]['y']), float(docs[0]['x'])
    return None

def name_variants(k):
    v = [k]
    base = re.sub(r'\s*(서울)?군자(직영점|본점|점)?\s*', ' ', k).strip()
    if base and base != k: v.append(base)
    b2 = re.sub(r'\s*(본점|\d?호점|직영점)$', '', k).strip()
    if b2 not in v: v.append(b2)
    nospace = k.replace(' ', '')
    if nospace not in v: v.append(nospace)
    return [x for x in v if x]

second, still = {}, []
for k, e in resolved.items():
    if e['picked']: continue
    pick, how = None, None
    evidence_addrs = e['addresses']
    # 1) 주소 → 좌표 → 반경 300~500m 상호 재검색
    for addr in evidence_addrs:
        c = addr_coords(addr)
        if not c: continue
        for name in name_variants(k):
            for radius in (300, 500):
                docs = api('search/keyword.json', query=name, x=c[1], y=c[0], radius=radius, sort='distance', size=15)
                time.sleep(0.25)
                cands = [doc_view(d, c) for d in docs]
                near = [x for x in cands if x['dist_m'] <= radius]
                if len(near) >= 1:
                    pick, how = near[0], f'addr_radius_{radius}:{name}'
                    break
            if pick: break
        if pick: break
    # 2) 주소 없으면: 군자역 좌표 반경 1200m에서 변형 상호 검색
    if not pick:
        for name in name_variants(k):
            docs = api('search/keyword.json', query=name, x=GUNJA[1], y=GUNJA[0], radius=1200, sort='distance', size=15)
            time.sleep(0.25)
            cands = [doc_view(d) for d in docs]
            if len(cands) == 1:
                pick, how = cands[0], f'gunja1200_unique:{name}'
                break
            if len(cands) > 1:
                # 같은 이름 지점 여러 개면 가장 가까운 것 (증거가 '군자역'뿐일 때)
                exact = [x for x in cands if x['name'].replace(' ','').startswith(name.replace(' ',''))]
                if exact:
                    pick, how = sorted(exact, key=lambda x: x['dist_m'])[0], f'gunja1200_nearest:{name}'
                    break
    if pick:
        e['picked'], e['method'] = pick, how
        second[k] = (pick['name'], pick['kakao_place_id'], how)
        print(f"OK2 {k} -> {pick['name']} [{how}]", flush=True)
    else:
        still.append(k)
        print(f"DROP? {k}", flush=True)

json.dump(resolved, open('kakao_resolved.json','w'), ensure_ascii=False, indent=1)
print(f"\n2차 확정 {len(second)} / 미해결 {len(still)}")
print("미해결:", still)
