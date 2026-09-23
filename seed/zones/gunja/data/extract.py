import re, json, time, html as htmllib, pathlib, urllib.request

UA = {"User-Agent": "Twitterbot/1.0", "Accept-Language": "ko,en;q=0.9"}
META_DIR = pathlib.Path("meta"); THUMB_DIR = pathlib.Path("thumbs_raw")

def fetch(url, binary=False):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        data = r.read()
        return data if binary else data.decode("utf-8", errors="replace")

def meta_content(html, pairs):
    tags = re.findall(r'<meta\b[^>]*>', html, re.I | re.S)
    for attr, val in pairs:
        for tag in tags:
            m = re.search(rf'\b{attr}\s*=\s*(["\'])(.*?)\1', tag, re.I | re.S)
            if m and m.group(2).lower() == val.lower():
                c = re.search(r'\bcontent\s*=\s*(["\'])(.*?)\1', tag, re.I | re.S)
                if c:
                    return htmllib.unescape(c.group(2)).strip()
    return None

USERNAME = r"[A-Za-z0-9._]{1,30}"
DATE = r"(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},\s+\d{4}"
CNT = r"\d[\d.,]*[KMB]?"
AUTHOR_PATTERNS = [
    re.compile(rf"\(@({USERNAME})\)\s*[•·]\s*Instagram", re.I),
    re.compile(rf"^\s*@?({USERNAME})\s*-\s*{DATE}\s*:", re.I),
    re.compile(rf"^\s*{CNT}\s+likes?,\s*{CNT}\s+comments?\s*-\s*@?({USERNAME})\s+on\s+{DATE}\s*:", re.I),
]

def author_from(text):
    if not text: return None
    for p in AUTHOR_PATTERNS:
        m = p.search(text)
        if m: return m.group(1).lower()
    return None

codes = [c.strip() for c in open("shortcodes.txt") if c.strip()]
done = {p.stem for p in META_DIR.glob("*.json")}
for i, code in enumerate(codes):
    if code in done: continue
    rec = {"shortcode": code, "url": f"https://www.instagram.com/p/{code}/"}
    try:
        page = fetch(rec["url"])
        og_title = meta_content(page, [("property", "og:title")])
        tw_title = meta_content(page, [("name", "twitter:title")])
        og_desc = meta_content(page, [("property", "og:description")])
        g_desc = meta_content(page, [("name", "description")])
        rec.update({
            "og_title": og_title,
            "twitter_title": tw_title,
            "og_description": og_desc,
            "description": og_desc or g_desc,
            "og_image": meta_content(page, [("property", "og:image"), ("name", "twitter:image")]),
            "og_video": meta_content(page, [("property", "og:video")]),
            "og_url": meta_content(page, [("property", "og:url")]),
            "author": author_from(tw_title) or author_from(og_title) or author_from(og_desc) or author_from(g_desc),
        })
        if rec["og_image"]:
            try:
                img = fetch(rec["og_image"], binary=True)
                (THUMB_DIR / f"{code}.jpg").write_bytes(img)
                rec["thumb_bytes"] = len(img)
            except Exception as e:
                rec["thumb_error"] = str(e)
    except Exception as e:
        rec["error"] = str(e)
    (META_DIR / f"{code}.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1))
    print(f"[{i+1}/{len(codes)}] {code} ok={'error' not in rec} video={bool(rec.get('og_video'))}", flush=True)
    time.sleep(1.0)
print("EXTRACTION DONE:", len(list(META_DIR.glob('*.json'))), "of", len(codes))
