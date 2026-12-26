"""실사용자 공유가 실패한 게시물(zones/_usershare/targets.tsv)의 캡션, 위치 태그, 미디어 주소를 인스타 공개 페이지에서 받는다.
앱 서버(save-instagram-reel 의 instagram_media.ts)와 같은 순서로 로그인 없이 읽는다: embed 페이지 → 공개 게시물 페이지 → 로그아웃 GraphQL.
위치 태그와 영상 주소는 공개 게시물 페이지나 GraphQL 에만 있어서, embed 로 게시물을 찾았어도 두 곳을 한 번 더 본다.
쓰는 것: zones/_usershare/data/posts/usershare.json(피드 번들과 같은 꼴, 서명 URL 이 들어 있어 git 제외)과
         zones/_usershare/media/<code>/ 의 이미지(사진 0.jpg, 캐러셀 slide_NN.jpg, 영상 cover.jpg).
요청 사이를 1.5초 쉬고, 403 이나 429 가 세 번 이어지면 받은 것을 저장한 뒤 종료 코드 2 로 멈춘다(2026-12-26). 시간을 두고 화면에 찍힌 남은 게시물만 이어 받는다.
사용 (seed/ 에서): python3 scripts/usershare_fetch.py [--only CODE ...] [--no-media] [--retry-wait 초]
--retry-wait(또는 USERSHARE_RETRY_WAIT)를 주면 막히거나 영상 주소가 빠진 게시물만 그만큼 쉬고 두 번까지 다시 받는다. 사람이 이어 받을 수 없는 클라우드 회차에서 240 으로 쓰고, 기본은 0(다시 받지 않음)이다.
끝까지 안 된 게시물은 data/posts/fetch_problems.json 에 적는다(kind: hidden 로그인해야 보이거나 지워짐, blocked 인스타가 막아 하나도 못 읽음, partial 일부만 읽음, no_video 영상 주소만 없음).
"""
import argparse, json, os, pathlib, re, sys, time, urllib.error, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent / "zones" / os.environ.get("USERSHARE_ZONE", "_usershare")   # 다른 목록은 USERSHARE_ZONE=_userpartial 처럼 zone 을 바꿔 돌린다
OUT = ROOT / "data" / "posts" / "usershare.json"
MEDIA = ROOT / "media"
UA = "Mozilla/5.0"
HEADERS = {"User-Agent": UA, "Accept-Language": "ko,en;q=0.9"}
IG = os.environ.get("USERSHARE_IG", "https://www.instagram.com")   # 시험에서만 바꾼다
DOC_ID = "27130156389949648"   # PolarisLoggedOutDesktopWWWPostRootContentQuery(앱과 같은 값)
ap = argparse.ArgumentParser(); ap.add_argument("--only", nargs="*"); ap.add_argument("--no-media", action="store_true"); ap.add_argument("--retry-wait", type=int, default=int(os.environ.get("USERSHARE_RETRY_WAIT") or 0)); a = ap.parse_args()

GAP = 1.5     # 인스타 요청 사이 쉬는 시간(초). data-cleansing 스킬 rules.md 「외부 서비스」
LIMIT = 3     # 403 이나 429 가 이만큼 이어지면 멈춘다
class Blocked(BaseException): pass   # 게시물마다 오류를 넘기는 except Exception 에 걸리지 않게 BaseException 으로 둔다
_streak = 0; short = set(); shown = set(); walled = set(); now = None   # short: 막혀서 덜 받은 게시물, shown: embed 화면은 열린 게시물(그런데도 게시물이 없으면 숨겨졌거나 지워진 것), walled: 로그인 화면으로 돌려진 게시물
def blocked(e):   # 막힌 응답이면 센다
    global _streak
    if getattr(e, "code", None) not in (403, 429): return
    _streak += 1; short.add(now)
    if _streak >= LIMIT: raise Blocked(e.code)
def http(url, data=None, headers=None):
    global _streak
    req = urllib.request.Request(url, data=data, headers={**HEADERS, **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            if "/accounts/login" in r.geturl(): walled.add(now)   # 화면의 토큰으로 GraphQL 은 될 수 있어 그대로 이어 간다
            body = r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e: blocked(e); raise
    _streak = 0; return body
def jload(s):
    try: return json.loads(s)
    except Exception: return None
def script_json(s):   # <script> 안의 JSON 이나 .handle({...}) 인자
    s = s.strip()
    if s.startswith("{"): return jload(s)
    h = s.find(".handle(")
    if h < 0: return None
    st = s.find("{", h); depth = 0; q = esc = False
    for i in range(st, len(s)):
        ch = s[i]
        if esc: esc = False; continue
        if q and ch == "\\": esc = True; continue
        if ch == '"': q = not q; continue
        if q: continue
        if ch == "{": depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0: return jload(s[st:i + 1])
    return None
MEDIA_KEYS = ("display_url", "image_versions2", "video_versions", "edge_sidecar_to_children", "carousel_media")
def find_post(v, code, depth=0):
    if v is None or depth > 80: return None
    if isinstance(v, str): return find_post(jload(v), code, depth + 1) if v[:1] in "{[" else None
    if isinstance(v, dict):
        if (v.get("shortcode") == code or v.get("code") == code) and any(k in v for k in MEDIA_KEYS): return v
        vals = v.values()
    elif isinstance(v, list): vals = v
    else: return None
    for c in vals:
        p = find_post(c, code, depth + 1)
        if p: return p
    return None
def post_in_html(html, code):
    for m in re.finditer(r"<script\b[^>]*>(.*?)</script>", html, re.S):
        p = find_post(script_json(m.group(1)), code)
        if p: return p
    return None
def media_id(code):
    al = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"; v = 0
    for ch in code: v = v * 64 + al.index(ch)
    return str(v)

def first_url(node, video):   # GraphQL 꼴(display_url, video_url)과 API 꼴(image_versions2, video_versions)을 함께 읽는다
    if video and node.get("video_url"): return node["video_url"]
    if not video and node.get("display_url"): return node["display_url"]
    vs = node.get("video_versions") if video else (node.get("image_versions2") or {}).get("candidates")
    return vs[0].get("url") if isinstance(vs, list) and vs else None
def is_video(n): return n.get("is_video") is True or n.get("media_type") == 2 or n.get("__typename") in ("GraphVideo", "XDTGraphVideo")
def normalize(n, code):
    side = ((n.get("edge_sidecar_to_children") or {}).get("edges")) or None
    kids = [e.get("node") or {} for e in side] if side else (n.get("carousel_media") or None)
    mt = 8 if kids or n.get("media_type") == 8 or "Sidecar" in str(n.get("__typename")) else (2 if is_video(n) else 1)
    cap = n.get("caption")
    caption = cap.get("text") if isinstance(cap, dict) else None
    if caption is None and n.get("edge_media_to_caption"):
        edges = n["edge_media_to_caption"].get("edges") or []
        caption = edges[0]["node"].get("text") if edges else None
    loc = n.get("location") or None
    if loc:
        aj = jload(loc.get("address_json")) if isinstance(loc.get("address_json"), str) else None
        loc = {"pk": str(loc.get("pk") or loc.get("id") or ""), "name": loc.get("name"), "lat": loc.get("lat"), "lng": loc.get("lng"),
               "address": (aj or {}).get("street_address") or loc.get("address") or None, "city": (aj or {}).get("city_name") or loc.get("city") or None}
    tags = []
    for e in ((n.get("edge_media_to_tagged_user") or {}).get("edges") or []): tags.append(((e.get("node") or {}).get("user") or {}).get("username"))
    for t in ((n.get("usertags") or {}).get("in") or []): tags.append((t.get("user") or {}).get("username"))
    owner = (n.get("owner") or n.get("user") or {}).get("username")
    return {"code": code, "handle": owner, "taken_at": n.get("taken_at_timestamp") or n.get("taken_at"), "media_type": mt, "caption": caption,
            "location": loc, "usertags": [t for t in tags if t], "coauthors": [c.get("username") for c in (n.get("coauthor_producers") or []) if c.get("username")],
            "image_url": first_url(n, False), "video_url": first_url(n, True) if mt == 2 else None,
            "carousel": [{"image_url": first_url(k, False), "video_url": first_url(k, True) if is_video(k) else None} for k in kids] if kids else None}
def merge(base, extra):   # embed 결과에 공개 페이지나 GraphQL 결과의 빈 칸을 채운다
    if not base: return extra
    if not extra: return base
    out = dict(base)
    for k, v in extra.items():
        if out.get(k) in (None, [], "") and v not in (None, [], ""): out[k] = v
    if extra.get("carousel") and base.get("carousel") and len(extra["carousel"]) == len(base["carousel"]):
        out["carousel"] = [{**b, "video_url": b.get("video_url") or e.get("video_url")} for b, e in zip(base["carousel"], extra["carousel"])]
    return out

def fetch(code):
    got, src = None, []
    for path in ("embed/captioned/", "embed/"):
        try:
            p = post_in_html(http(f"{IG}/p/{code}/{path}"), code); time.sleep(GAP)
            if code not in walled: shown.add(code)
        except Exception: p = None; time.sleep(GAP)
        if p: got = normalize(p, code); src.append("embed"); break
    try:
        html = http(f"{IG}/p/{code}/"); time.sleep(GAP)
    except Exception: html = ""; time.sleep(GAP)
    p = post_in_html(html, code) if html else None
    if p: got = merge(got, normalize(p, code)); src.append("page")
    elif html:
        tok = re.search(r'\["LSD",\[\],\{"token":"([^"]+)"', html)
        if tok:
            form = urllib.parse.urlencode({"lsd": tok.group(1), "fb_api_caller_class": "RelayModern", "fb_api_req_friendly_name": "PolarisLoggedOutDesktopWWWPostRootContentQuery",
                                           "server_timestamps": "true", "variables": json.dumps({"media_id": media_id(code)}), "doc_id": DOC_ID}).encode()
            try:
                body = http(f"{IG}/api/graphql", data=form, headers={"X-FB-LSD": tok.group(1), "X-IG-App-ID": "936619743392459",
                            "Referer": f"https://www.instagram.com/p/{code}/", "Content-Type": "application/x-www-form-urlencoded"}); time.sleep(GAP)
                p = find_post(jload(body), code)
            except Exception: p = None; time.sleep(GAP)
            if p: got = merge(got, normalize(p, code)); src.append("graphql")
    if got: got["fetched_from"] = src
    return got

def download(url, path):
    if not url or (path.exists() and path.stat().st_size > 0): return
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"})
    with urllib.request.urlopen(req, timeout=60) as r: path.write_bytes(r.read())
    time.sleep(0.5)

targets = [l.split("\t")[0] for l in (ROOT / "targets.tsv").read_text().splitlines()[1:] if l.strip()]
if a.only: targets = [c for c in targets if c in set(a.only)]
OUT.parent.mkdir(parents=True, exist_ok=True)
have = {p["code"]: p for p in json.load(open(OUT))} if OUT.exists() else {}
def problem(code):   # 덜 받은 까닭. 다 받았으면 None
    p = have.get(code)
    if p and p["media_type"] == 2 and not p.get("video_url"): return "no_video"
    if p: return "partial" if code in short or code in left else None
    return "hidden" if code in shown and code not in short and code not in left else "blocked"
todo = targets
for n in range(3 if a.retry_wait else 1):
    if n: print(f"{len(todo)}개를 {a.retry_wait}초 뒤 다시 받음({n}번째): " + " ".join(todo), flush=True); time.sleep(a.retry_wait); _streak = 0
    miss, stop = [], None
    for i, code in enumerate(todo, 1):
        now = code; short.discard(code); walled.discard(code)
        try: p = have.get(code) if have.get(code, {}).get("caption") is not None and not a.only and not n else merge(have.get(code) if n else None, fetch(code))
        except Blocked as e: stop = (e.args[0], todo[i - 1:]); break
        if p: have[code] = p
        else: miss.append(code)
        if p and not a.no_media:
            d = MEDIA / code; d.mkdir(parents=True, exist_ok=True)
            try:
                if p["media_type"] == 8:
                    for k, s in enumerate(p.get("carousel") or []): download(s.get("image_url"), d / f"slide_{k:02d}.jpg")
                elif p["media_type"] == 2: download(p.get("image_url"), d / "cover.jpg")
                else: download(p.get("image_url"), d / "0.jpg")
            except Exception as e: print("MEDIA ERR", code, e, flush=True)
        if i % 10 == 0:
            json.dump(list(have.values()), open(OUT, "w"), ensure_ascii=False); print(f"[{i}/{len(todo)}] 받음 {len(have)} 못 받음 {len(miss)}", flush=True)
    left = set(stop[1]) if stop else set()   # 멈춰서 보지 못한 게시물
    probs = {c: k for c in todo if (k := problem(c))}
    todo = list(probs)
    if not todo: break
PROB = OUT.parent / "fetch_problems.json"
kept = [x for x in (json.load(open(PROB)) if PROB.exists() else []) if x["code"] not in targets]   # --only 로 이어 받을 때 앞에서 못 읽은 것을 남긴다
json.dump(kept + [{"code": c, "kind": k} for c, k in probs.items()], open(PROB, "w"), ensure_ascii=False, indent=1)
json.dump(list(have.values()), open(OUT, "w"), ensure_ascii=False)
print(f"{'멈춤' if stop else '끝'}: 받음 {len(have)} / 못 받음 {len(miss)} {miss}")
print("위치 태그", sum(1 for p in have.values() if p.get("location")), "영상 주소", sum(1 for p in have.values() if p.get("video_url") or any((s or {}).get("video_url") for s in p.get("carousel") or [])))
again = list(dict.fromkeys([c for c in targets if c in short] + (stop[1] if stop else [])))
if again: print("막혀서 덜 받은 게시물(시간을 두고 이어 받는다): --only " + " ".join(again))
if stop: print(f"인스타가 막음(HTTP {stop[0]} 가 {LIMIT}번 이어짐): 우회하지 않고 멈춘다"); sys.exit(2)
