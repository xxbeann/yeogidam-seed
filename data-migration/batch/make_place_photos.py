"""새로 넣을 카카오 장소의 대표 사진을 받아 WebP로 만들고, 운영에 넣기 직전에 S3에 올린다(2026-12-26 정콩 결정).

장소 사진은 앱(PlaceThumbnailService)과 같은 순서로 정한다: 운영에 저장된 사진, 카카오 대표 사진, 게시물 표지. Google 장소는 게시물
표지를 쓴다. 카카오 대표 사진이 없거나 못 받거나 긴 변이 400px보다 짧으면 게시물 표지로 남는다.

사용(data-migration/에서):
  python3 batch/make_place_photos.py --round 2026-12-26            # 사진을 받아 줄인다. make_batch.py, make_relink.py보다 먼저 돌린다
  python3 batch/make_place_photos.py --round 2026-12-26 --upload   # 넣어도 된다는 답을 들은 뒤 덤프 전에 S3에 올리고 다시 읽어 확인한다
  python3 batch/make_place_photos.py --seed <seed_data.json>       # 시드 적재(make_seed_load.py)에 쓸 사진. --upload도 같다

사진 주소는 받아 둔 카카오맵 상세(seed/zones/*/data/panel3/, work/seedwork/<회차>/**/kakao_raw/의 <카카오 id>.json)에 있으면 그 값을 쓰고, 없으면 상세를 2초
간격으로 읽는다. 받는 규칙은 fetch_images.py와 같고 결과는 work/images/kakao.jsonl에 덧붙인다. 다시 돌리면 끝난 장소는 건너뛴다.
make_batch.py, make_relink.py, make_seed_load.py는 만든 WebP가 있는 장소에 그 키를 넣으므로, 올리지 않고 넣으면 사진이 깨진다.
ssh를 쓸 수 없어 S3에 올리지 못하는 회차는 사진을 받지 않거나, SQL을 만들 때 PLACE_PHOTOS=off를 앞에 붙여 게시물 표지로 넣는다.
"""
import argparse
import ast
import csv
import datetime as dt
import glob
import json
import os
import subprocess
import sys
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SEED = os.path.join(os.path.dirname(ROOT), "seed")
THUMBS = os.path.join(ROOT, "work", "thumbs")
UPLOADED = os.path.join(ROOT, "work", "upload", "uploaded_keys.txt")
PREFIX = "yeogidam/prod/place-thumbnails/"
PAGE_INTERVAL, IMAGE_INTERVAL = 2.0, 0.3
_uploaded = None


def uploaded_keys():
    global _uploaded
    if _uploaded is None:
        _uploaded = set(open(UPLOADED, encoding="utf-8").read().split()) if os.path.exists(UPLOADED) else set()
    return _uploaded


def photo_key(kakao_id):
    """줄인 WebP가 이 노트북에 있거나 올린 기록이 있으면 S3 키를, 없으면 None(게시물 표지)을 돌려준다."""
    if os.environ.get("PLACE_PHOTOS") == "off":
        return None
    key = f"{PREFIX}{kakao_id}.webp"
    return key if os.path.exists(os.path.join(THUMBS, key)) or key in uploaded_keys() else None


def as_list(value):
    if isinstance(value, str):
        value = ast.literal_eval(value) if value.strip() else []
    return [str(v) for v in value or []]


def round_ids(name):
    """회차 batch(seed_data.json)와 연결 고치기 파일에 나오는 카카오 장소 번호. 운영에 이미 있는 장소가 섞여도 SQL이 새 장소에만 쓴다."""
    sys.path.insert(0, HERE)
    import roundlib as rl
    rnd = rl.Round(name)
    data = json.load(open(os.path.join(SEED, "zones", "_rdsfailed", "seed_data.json"), encoding="utf-8"))
    ids = {i for r in data["reels"] if r.get("round", data.get("round")) == name for i in as_list(r.get("kakao_place_ids"))}
    path = rnd.wrong_links
    if os.path.exists(path):
        links = json.load(open(path, encoding="utf-8"))
        for item in links.get("items") or []:
            ids.add(str(((item.get("correct") or {}).get("kakao_place_id")) or ""))
        for item in links.get("adds") or []:
            ids.add(str(((item.get("place") or {}).get("kakao_place_id")) or ""))
    else:
        print(f"연결 고치기 파일이 없습니다(고칠 연결이 없는 회차면 맞습니다): {os.path.relpath(path, ROOT)}")
    return sorted(i for i in ids if i.isdigit())


def seed_ids(path):
    return sorted({str(p["kakao_place_id"]) for p in json.load(open(path, encoding="utf-8")).get("places") or []})


def saved_photo_urls(ids):
    """seed와 정기 회차가 받아 둔 카카오맵 상세에서 대표 사진 주소를 읽는다. 상세가 있는데 사진이 없으면 빈 글자다."""
    wanted, urls = set(ids), {}
    saved = glob.glob(os.path.join(SEED, "zones", "*", "data", "panel3", "*.json"))
    saved += sorted(glob.glob(os.path.join(ROOT, "work", "seedwork", "*", "**", "kakao_raw", "*.json"), recursive=True))
    for path in saved:
        place_id = os.path.basename(path)[:-5]
        if place_id in wanted:
            try:
                with open(path, encoding="utf-8") as f:
                    detail = json.load(f)
                if "summary" in detail:
                    urls[place_id] = (detail["summary"] or {}).get("main_photo_url") or ""
            except (ValueError, AttributeError):
                continue
    return urls


def download(fi, place_id, saved):
    if place_id in saved:
        photo = saved[place_id]
    else:
        _, body = fi.Fetcher(PAGE_INTERVAL).get(f"https://place-api.map.kakao.com/places/panel3/{place_id}",
                                                {"User-Agent": fi.DESKTOP_UA, "pf": "web", "Referer": "https://place.map.kakao.com/"},
                                                fi.kakao_api_host, fi.MAX_PAGE_BYTES)
        try:
            photo = (json.loads(body).get("summary") or {}).get("main_photo_url")
        except ValueError:
            raise fi.Failure("bad_json")
    if not photo:
        return {"status": "none", "reason": "no_main_photo"}
    fetcher, parts = fi.Fetcher(IMAGE_INTERVAL), urllib.parse.urlsplit(photo)
    try:
        body, extension, kind = fetcher.image("https://img1.kakaocdn.net/cthumb/local/C800x400.q50/?fname="
                                              + urllib.parse.quote(photo, safe=""), fi.kakao_cdn)
        source = "cthumb"
    except fi.Failure as failure:
        if failure.reason not in ("http_403", "http_404"):
            raise
        body, extension, kind = fetcher.image(urllib.parse.urlunsplit(("https",) + tuple(parts)[1:]), fi.kakao_cdn)
        source = "original"
    name = f"kakao/{place_id}{extension}"
    with open(os.path.join(fi.IMAGES, name), "wb") as f:
        f.write(body)
    return {"status": "ok", "file": name, "bytes": len(body), "type": kind, "source": source, "host": (parts.hostname or "").lower()}


def received_photos():
    """받은 기록(kakao.jsonl)의 마지막 줄이 ok인 장소 번호."""
    sys.path.insert(0, ROOT)
    import prepare_thumbnails as pt
    return set(pt.fetched_sources("kakao"))


def thumbnail_states():
    """prepare_thumbnails.py가 쓴 결과 표에서 카카오 장소마다 상태를 읽는다(ok, rejected_small, error, missing_source)."""
    path = os.path.join(ROOT, "work", "thumbnails-webp.tsv")
    with open(path, encoding="utf-8") as f:
        return {row["id"]: row["status"] for row in csv.DictReader(f, delimiter="\t") if row["origin"] == "kakao"}


def fetch(ids):
    sys.path.insert(0, ROOT)
    import fetch_images as fi
    os.makedirs(os.path.join(fi.IMAGES, "kakao"), exist_ok=True)
    log = os.path.join(fi.IMAGES, "kakao.jsonl")
    finished = fi.load_finished(log)
    pending = [i for i in ids if i not in finished and photo_key(i) is None]
    saved, blocked = saved_photo_urls(pending), 0
    print(f"카카오 장소 {len(ids)}곳, 이번에 받을 것 {len(pending)}곳(받아 둔 상세가 있는 곳 {len(saved)})")
    for place_id in pending:
        record = {"id": place_id}
        try:
            record.update(download(fi, place_id, saved))
            blocked = 0
        except fi.Failure as failure:
            record.update(status="fail", reason=failure.reason)
            blocked = blocked + 1 if failure.blocked else 0
        record["at"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
        with open(log, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
        if record["status"] == "fail":
            print(f"  {place_id}: 받지 못했습니다({record['reason']}). 다시 돌리면 다시 받습니다.")
        if blocked >= fi.BLOCKED_LIMIT:
            raise SystemExit("403이나 429가 연달아 나와 멈춥니다. 시간을 두고 다시 돌립니다.")
    # 받은 기록이 ok인데 WebP가 없으면 이번에 받은 것이 없어도 줄인다. 앞 실행이 줄이다가 멈춘 사진이 게시물 표지로 남지 않는다(2026-12-26).
    received = received_photos()
    if any(i in received and photo_key(i) is None for i in ids):
        subprocess.run(["python3", os.path.join(ROOT, "prepare_thumbnails.py"), "--only", "kakao"], check=True, cwd=ROOT,
                       stdout=subprocess.DEVNULL)
        states = thumbnail_states()
        left = [i for i in ids if i in received and photo_key(i) is None]
        small = [i for i in left if states.get(i) == "rejected_small"]
        broken = [f"{i}({states.get(i, '결과 표에 없음')})" for i in left if i not in small]
        if small:
            print(f"긴 변이 400px보다 짧아 게시물 표지를 쓸 곳 {len(small)}: {', '.join(small[:20])}")
        if broken:
            print(f"주의: 사진을 받았는데 WebP로 바꾸지 못한 곳 {len(broken)}: {', '.join(broken[:20])}. 원인을 고치고 다시 돌립니다.")
    ready = [i for i in ids if photo_key(i)]
    rest = [i for i in ids if not photo_key(i)]
    print(f"카카오 사진을 쓸 곳 {len(ready)}, 게시물 표지로 남을 곳 {len(rest)}{': ' + ', '.join(rest[:20]) if rest else ''}")


def upload(ids):
    sys.path.insert(0, ROOT)
    import upload_thumbnails as up
    os.makedirs(up.UPLOAD, exist_ok=True)
    keys = [f"{PREFIX}{i}.webp" for i in ids if photo_key(i)]
    existing = up.s3_keys((PREFIX,))
    sizes = {k: os.path.getsize(os.path.join(THUMBS, k)) for k in keys if os.path.exists(os.path.join(THUMBS, k))}
    pending = [k for k in keys if k not in existing and k in sizes]
    print(f"사진을 쓸 곳 {len(keys)}, S3에 이미 있음 {len(set(keys) & existing)}, 올릴 것 {len(pending)}")
    for batch in up.batches(pending, sizes, 45 * 1048576):
        up.upload_batch(batch, ".webp", "image/webp")
        with open(UPLOADED, "a", encoding="utf-8") as f:
            f.write("\n".join(batch) + "\n")
    missing = sorted(set(keys) - up.s3_keys((PREFIX,)))
    if missing:
        raise SystemExit(f"S3에 없는 사진이 {len(missing)}장이라 운영에 넣으면 안 됩니다: {missing[:5]}")
    print("S3 확인: 사진이 모두 있습니다. 이제 넣어도 됩니다.")


def main():
    parser = argparse.ArgumentParser()
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--round", help="정기 회차 이름")
    source.add_argument("--seed", help="시드 적재에 쓸 seed_data.json")
    parser.add_argument("--upload", action="store_true", help="줄인 사진을 S3에 올리고 확인한다(작업자가 넣으라고 한 뒤에만)")
    args = parser.parse_args()
    ids = round_ids(args.round) if args.round else seed_ids(args.seed)
    if not ids:
        print("카카오 장소가 없어 받을 사진이 없습니다.")
        return
    (upload if args.upload else fetch)(ids)


if __name__ == "__main__":
    main()
