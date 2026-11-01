"""data migration에 쓸 이미지를 원래 페이지에서 받는다. 받는 규칙은 Spring과 같다.

사용(data-migration/에서):
  python3 fetch_images.py instagram work/lists/instagram_shortcodes.txt
  python3 fetch_images.py kakao work/lists/kakao_place_ids.txt [--limit 100] [--shuffle]

instagram  embed 페이지의 display_url을 먼저 보고, 없으면 게시물 페이지의 twitter:image, og:image를 쓴다(InstagramMediaHtmlReader).
kakao      panel3의 summary.main_photo_url을 카카오 CDN의 C800x400.q50 형식으로 받는다. 장소 공개 페이지의 og:image와
           같은 이미지다(KakaoPlaceMetaReader). C800x400 형식을 받지 못하면 원본 주소를 받는다.
공통       허용 호스트, 5MB 상한, 이미지 형식은 S3ThumbnailStore와 같다. 요청 사이에 --interval초를 쉰다.

받은 이미지는 work/images/<kind>/<id>.<확장자>에 두고, 결과는 work/images/<kind>.jsonl에 한 줄씩 덧붙인다.
다시 돌리면 결과가 ok나 none인 id는 건너뛰고 fail만 다시 받는다.
403이나 429가 연달아 나오면 막힌 것으로 보고 멈춘다.
"""
import argparse
import html
import json
import os
import random
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.abspath(__file__))
IMAGES = os.path.join(ROOT, "work", "images")
MAX_IMAGE_BYTES = 5 * 1024 * 1024
MAX_PAGE_BYTES = 3 * 1024 * 1024
IMAGE_TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp", "image/avif": ".avif"}
IPHONE_UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
             "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")
DESKTOP_UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
              "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0 Safari/537.36")
DOWNLOAD_UA = "Yeogidam/1.0"
EMBED_DISPLAY_URL = re.compile(r'display_url\\*"\s*:\s*\\*"(.+?)\\*"')
UNICODE_ESCAPE = re.compile(r"\\+u([0-9a-fA-F]{4})")
META_TAG = re.compile(r"<meta\b([^>]*)>", re.IGNORECASE)
ATTRIBUTE = re.compile(r"""([a-zA-Z_:][a-zA-Z0-9_:.-]*)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""", re.IGNORECASE)
IDS = {"instagram": re.compile(r"^[A-Za-z0-9_-]{1,64}$"), "kakao": re.compile(r"^[0-9]{1,20}$")}
BLOCKED_LIMIT = 8


class Failure(Exception):
    def __init__(self, reason, blocked=False):
        super().__init__(reason)
        self.reason = reason
        self.blocked = blocked


def belongs(host, domain):
    return host == domain or host.endswith("." + domain)


def instagram_page_host(host):
    return belongs(host, "instagram.com")


def instagram_cdn(host):
    return belongs(host, "cdninstagram.com") or belongs(host, "fbcdn.net")


def kakao_api_host(host):
    return host == "place-api.map.kakao.com"


def kakao_cdn(host):
    return any(belongs(host, domain) for domain in ("kakao.com", "kakaocdn.net", "daumcdn.net")) \
        or host == "postfiles.pstatic.net"


class GuardedRedirect(urllib.request.HTTPRedirectHandler):
    """리다이렉트도 https와 허용 호스트로만 따라간다."""

    def __init__(self, allowed):
        super().__init__()
        self.allowed = allowed

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parts = urllib.parse.urlsplit(newurl)
        if parts.scheme != "https" or not self.allowed((parts.hostname or "").lower()):
            raise Failure("redirect_not_allowed")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class Fetcher:
    def __init__(self, interval):
        self.interval = interval

    def get(self, url, headers, allowed, limit):
        parts = urllib.parse.urlsplit(url)
        if parts.scheme != "https" or not allowed((parts.hostname or "").lower()):
            raise Failure("host_not_allowed")
        opener = urllib.request.build_opener(GuardedRedirect(allowed))
        try:
            with opener.open(urllib.request.Request(url, headers=headers), timeout=20) as response:
                body = response.read(limit + 1)
                content_type = response.headers.get("Content-Type", "")
        except urllib.error.HTTPError as error:
            raise Failure(f"http_{error.code}", blocked=error.code in (403, 429))
        except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
            raise Failure(f"network_{type(error).__name__}")
        finally:
            time.sleep(self.interval)
        if len(body) > limit:
            raise Failure("too_large")
        return content_type, body

    def image(self, url, allowed):
        content_type, body = self.get(url, {"User-Agent": DOWNLOAD_UA,
                                            "Accept": "image/jpeg,image/png,image/webp,image/avif"},
                                      allowed, MAX_IMAGE_BYTES)
        if not body:
            raise Failure("empty")
        extension = IMAGE_TYPES.get(content_type.split(";", 1)[0].strip().lower())
        if extension is None:
            raise Failure("not_image")
        return body, extension, content_type.split(";", 1)[0].strip().lower()


def read_meta_tags(text):
    tags = {}
    for match in META_TAG.finditer(text):
        attributes = {}
        for attribute in ATTRIBUTE.finditer(match.group(1)):
            value = next(group for group in attribute.groups()[1:] if group is not None)
            attributes[attribute.group(1).lower()] = value
        name = attributes.get("property", attributes.get("name"))
        content = attributes.get("content")
        if name and content:
            tags.setdefault(name.lower(), html.unescape(content).strip())
    return tags


def instagram_image(fetcher, shortcode):
    _, body = fetcher.get(f"https://www.instagram.com/p/{shortcode}/embed/", {"User-Agent": IPHONE_UA},
                          instagram_page_host, MAX_PAGE_BYTES)
    match = EMBED_DISPLAY_URL.search(body.decode("utf-8", "ignore"))
    if match:
        url = UNICODE_ESCAPE.sub(lambda escape: chr(int(escape.group(1), 16)), match.group(1))
        url = re.sub(r"\\+/", "/", url)
        if url.startswith("https://"):
            return url, "embed"
    _, body = fetcher.get(f"https://www.instagram.com/p/{shortcode}/",
                          {"User-Agent": IPHONE_UA, "Accept-Language": "ko,en;q=0.9"},
                          instagram_page_host, MAX_PAGE_BYTES)
    tags = read_meta_tags(body.decode("utf-8", "ignore"))
    for name in ("twitter:image", "og:image"):
        if tags.get(name, "").startswith("https://"):
            return tags[name], "meta"
    return None, None


def fetch_instagram(fetcher, shortcode):
    url, source = instagram_image(fetcher, shortcode)
    if url is None:
        return {"status": "none", "reason": "no_image_url"}
    body, extension, content_type = fetcher.image(url, instagram_cdn)
    return {"status": "ok", "source": source, "body": body, "extension": extension, "type": content_type,
            "host": urllib.parse.urlsplit(url).hostname}


def fetch_kakao(fetcher, place_id):
    _, body = fetcher.get(f"https://place-api.map.kakao.com/places/panel3/{place_id}",
                          {"User-Agent": DESKTOP_UA, "pf": "web", "Referer": "https://place.map.kakao.com/"},
                          kakao_api_host, MAX_PAGE_BYTES)
    try:
        summary = json.loads(body).get("summary") or {}
    except ValueError:
        raise Failure("bad_json")
    photo = summary.get("main_photo_url")
    if not photo:
        return {"status": "none", "reason": "no_main_photo"}
    photo_host = (urllib.parse.urlsplit(photo).hostname or "").lower()
    thumbnail = "https://img1.kakaocdn.net/cthumb/local/C800x400.q50/?fname=" + urllib.parse.quote(photo, safe="")
    try:
        body, extension, content_type = fetcher.image(thumbnail, kakao_cdn)
        source = "cthumb"
    except Failure as failure:
        if failure.reason not in ("http_403", "http_404"):
            raise
        original = urllib.parse.urlunsplit(("https",) + tuple(urllib.parse.urlsplit(photo))[1:])
        body, extension, content_type = fetcher.image(original, kakao_cdn)
        source = "original"
    return {"status": "ok", "source": source, "body": body, "extension": extension, "type": content_type,
            "host": photo_host}


def load_finished(log_path):
    last = {}
    if os.path.exists(log_path):
        with open(log_path, encoding="utf-8") as f:
            for line in f:
                try:
                    record = json.loads(line)
                except ValueError:
                    continue   # 프로세스가 끊기며 반쯤 쓴 줄은 건너뛰고, 그 id는 다시 받는다
                last[record["id"]] = record["status"]
    return {item for item, status in last.items() if status in ("ok", "none")}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("kind", choices=("instagram", "kakao"))
    parser.add_argument("list_file")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--shuffle", action="store_true", help="목록을 섞어서 표본을 뽑는다")
    parser.add_argument("--interval", type=float)
    args = parser.parse_args()

    interval = args.interval if args.interval is not None else (1.5 if args.kind == "instagram" else 0.7)
    fetch = fetch_instagram if args.kind == "instagram" else fetch_kakao
    with open(args.list_file) as f:
        targets = [line.strip() for line in f if line.strip()]
    invalid = [target for target in targets if not IDS[args.kind].match(target)]
    if invalid:
        raise SystemExit(f"형식이 맞지 않는 id {len(invalid)}개: {invalid[:5]}")

    out_dir = os.path.join(IMAGES, args.kind)
    log_path = os.path.join(IMAGES, f"{args.kind}.jsonl")
    os.makedirs(out_dir, exist_ok=True)
    finished = load_finished(log_path)
    pending = [target for target in targets if target not in finished]
    if args.shuffle:
        random.Random(20261010).shuffle(pending)
    if args.limit:
        pending = pending[:args.limit]
    print(f"{args.kind}: 목록 {len(targets)}, 이미 끝남 {len(finished & set(targets))}, 이번에 받을 것 {len(pending)}, 간격 {interval}초",
          flush=True)

    fetcher = Fetcher(interval)
    counts, blocked_in_a_row, started = {}, 0, time.time()
    with open(log_path, "a", encoding="utf-8") as log:
        for index, target in enumerate(pending, 1):
            record = {"id": target}
            try:
                result = fetch(fetcher, target)
                blocked_in_a_row = 0
                if result["status"] == "ok":
                    name = f"{target}{result['extension']}"
                    with open(os.path.join(out_dir, name), "wb") as image:
                        image.write(result["body"])
                    record.update(status="ok", file=f"{args.kind}/{name}", bytes=len(result["body"]),
                                  type=result["type"], source=result["source"], host=result["host"])
                else:
                    record.update(status="none", reason=result["reason"])
            except Failure as failure:
                record.update(status="fail", reason=failure.reason)
                blocked_in_a_row = blocked_in_a_row + 1 if failure.blocked else 0
            record["at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
            log.write(json.dumps(record, ensure_ascii=False) + "\n")
            log.flush()
            key = record["status"] if record["status"] == "ok" else f"{record['status']}:{record['reason']}"
            counts[key] = counts.get(key, 0) + 1
            if index % 25 == 0 or index == len(pending):
                print(f"  {index}/{len(pending)} {int(time.time() - started)}초 {json.dumps(counts, ensure_ascii=False)}", flush=True)
            if blocked_in_a_row >= BLOCKED_LIMIT:
                print(f"403이나 429가 {BLOCKED_LIMIT}번 연달아 나와 멈춥니다. 다시 돌리면 이어서 받습니다.", flush=True)
                sys.exit(2)
    print(f"끝: {json.dumps(counts, ensure_ascii=False)}", flush=True)


if __name__ == "__main__":
    main()
