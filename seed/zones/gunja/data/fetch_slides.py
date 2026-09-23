"""이미지 모음 24건의 캐러셀 슬라이드 전체를 embed JSON에서 추출·다운로드."""
import re, json, time, pathlib, urllib.request
MOBILE_UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
targets = json.load(open('image_only_targets.json'))
OUT = pathlib.Path('slides'); OUT.mkdir(exist_ok=True)
log = {}
def fetch(url, binary=False):
    req = urllib.request.Request(url, headers={"User-Agent": MOBILE_UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        d = r.read()
        return d if binary else d.decode('utf-8', errors='replace')
def unesc(u):
    u = re.sub(r'\\+u([0-9a-fA-F]{4})', lambda m: chr(int(m.group(1),16)), u)
    return re.sub(r'\\+/', '/', u)
for i, code in enumerate(targets):
    rec = {'slides': 0}
    try:
        html = fetch(f"https://www.instagram.com/p/{code}/embed/")
        urls = []
        for m in re.finditer(r'display_url\\+"\s*:\s*\\+"(.+?)\\+"', html):
            u = unesc(m.group(1))
            if u.startswith('https://') and u not in urls: urls.append(u)
        rec['found'] = len(urls)
        for j, u in enumerate(urls[:12]):
            try:
                img = fetch(u, binary=True)
                (OUT / f"{code}_{j:02d}.jpg").write_bytes(img)
                rec['slides'] += 1
            except Exception as e:
                rec.setdefault('errs', []).append(f"{j}:{e}")
            time.sleep(0.5)
    except Exception as e:
        rec['err'] = str(e)
    log[code] = rec
    print(f"[{i+1}/{len(targets)}] {code} slides={rec['slides']}/{rec.get('found','?')}", flush=True)
    time.sleep(2.0)
json.dump(log, open('slides_log.json','w'))
print("SLIDES DONE:", sum(r['slides'] for r in log.values()))
