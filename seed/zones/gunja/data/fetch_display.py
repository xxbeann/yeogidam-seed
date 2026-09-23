import re, json, time, pathlib, urllib.request

MOBILE_UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
mt = json.load(open('media_types.json'))
photos = mt['photo']
OUT = pathlib.Path('thumbs_display'); LOG = pathlib.Path('display_urls.json')
results = json.loads(LOG.read_text()) if LOG.exists() else {}

def fetch(url, binary=False, ua=MOBILE_UA):
    req = urllib.request.Request(url, headers={"User-Agent": ua})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = r.read()
        return data if binary else data.decode("utf-8", errors="replace")

for i, code in enumerate(photos):
    if code in results and (OUT / f"{code}.jpg").exists(): continue
    rec = {}
    try:
        html = fetch(f"https://www.instagram.com/p/{code}/embed/")
        m = re.search(r'display_url\\+"\s*:\s*\\+"(.+?)\\+"', html)
        if m:
            url = re.sub(r'\\+u([0-9a-fA-F]{4})', lambda x: chr(int(x.group(1),16)), m.group(1))
            url = re.sub(r'\\+/', '/', url)
            if url.startswith('https://'):
                rec['display_url'] = url
                img = fetch(url, binary=True)
                (OUT / f"{code}.jpg").write_bytes(img)
                rec['bytes'] = len(img)
            else:
                rec['err'] = 'bad url scheme'
        else:
            rec['err'] = 'no display_url in embed'
    except Exception as e:
        rec['err'] = str(e)
    results[code] = rec
    LOG.write_text(json.dumps(results, ensure_ascii=False, indent=1))
    print(f"[{i+1}/{len(photos)}] {code} {'OK '+str(rec.get('bytes','')) if 'display_url' in rec else rec.get('err')}", flush=True)
    time.sleep(2.0)

ok = sum(1 for r in results.values() if 'display_url' in r)
print(f"DISPLAY DONE: {ok}/{len(photos)} 성공")
