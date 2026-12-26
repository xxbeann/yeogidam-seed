"""data migration에 쓸 썸네일을 S3 키와 같은 경로로 만든다. 크기 규칙은 Spring의 ThumbnailImageProcessor를 따른다.

사용(data-migration/에서)
  python3 prepare_thumbnails.py [--format webp|jpeg] [--only seed|instagram|kakao] [--limit N] [--force] [--workers 6]
                                [--seed-dir ../seed]

seed       ../seed/zones/*/rounds/*/seed_data.json의 reels[].thumbnail_file을 읽는다. 같은 shortcode가 여러 회차에 있으면
           round.json의 loaded_at이 가장 늦은 회차를 쓰고, 날짜가 같으면 경로를 정렬해 뒤에 오는 회차를 쓴다.
instagram  work/images/instagram.jsonl에서 id마다 마지막 줄을 보고 status가 ok인 이미지만 쓴다. 시드에도 있는 shortcode는 시드 원본을
           쓰고, 시드 원본 파일이 없을 때만 instagram 원본을 쓴다.
kakao      work/images/kakao.jsonl을 같은 방식으로 읽는다. fetch_images.py가 덧붙이는 중에 깨진 줄은 건너뛴다.

결과 파일은 work/thumbs/ 아래에 두고, work/thumbs/ 아래 경로를 그대로 S3 키로 쓴다. 확장자는 --format을 따른다.
  yeogidam/prod/instagram-thumbnails/<shortcode>.webp  seed와 instagram
  yeogidam/prod/place-thumbnails/<카카오 id>.webp       kakao

--format은 webp가 기본이다. data migration은 WebP 키로 넣기로 했고(2026-10-15), jpeg는 10월 10일에 올린 JPEG를 다시 만들 때만 쓴다.
카카오 사진은 긴 변이 400px보다 짧으면 만들지 않는다.
긴 변이 640px보다 길면 긴 변을 640px로 줄이고, 짧은 변은 Java의 Math.round처럼 반올림한다. 640px 이하면 키우지 않는다.
원본과 결과의 형식이 같고 줄이지 않았는데 인코딩한 결과가 원본보다 작지 않으면, Spring처럼 원본 바이트를 쓴다.
투명한 부분은 흰색으로 채운다(Spring은 검은색으로 채운다).

webp       cwebp에 품질 75를 준다. 표본 240장을 같은 640px로 비교했을 때 지금 JPEG보다 SSIM이 조금 높고 크기는 31~34% 작았다
           (2026-10-15). 원본의 색 프로필이 sRGB가 아니면(Display P3 등) 프로필을 그대로 옮기고, sRGB이거나 없으면 빼서
           sRGB로 읽히게 한다. sRGB 프로필은 한 장에 약 3KB라서 빼는 만큼 작아진다.
jpeg       sips에 품질 50을 준다. sips의 품질 척도는 Java ImageIO와 달라서 sips 78은 Spring의 0.78보다 파일이 1.6배에서
           1.8배 크고, sips 50 근처가 Spring 0.78과 크기가 비슷하다(같은 원본을 Spring 코드로 옮긴 Java와 비교, 2026-10-10).
           sips는 원본의 색 프로필을 그대로 두고, 프로필이 없으면 sRGB 프로필을 붙인다.
sips가 없는 리눅스(클라우드 회차)에서는 크기, 형식, 색 프로필을 Pillow로 읽는다(2026-12-26). webp는 양쪽 모두 cwebp가 만들고,
jpeg는 sips가 만들므로 macOS에서만 된다.
같은 폴더의 임시 파일에 쓴 뒤 os.replace로 옮기고, 원본보다 새로운 결과 파일이 있으면 --force가 없는 한 건너뛴다.
--limit은 원본마다 id를 정렬한 뒤 앞에서부터 센다.

결과 표(webp는 work/thumbnails-webp.tsv, jpeg는 work/thumbnails.tsv)는 돌릴 때마다 세 원본 전체로 다시 쓰고,
이번에 만들지 않은 대상은 디스크의 파일로 상태를 정한다.
  ok              결과 파일이 원본보다 새롭다. bytes, width, height에는 결과 파일의 값을 적는다.
  rejected_small  카카오 사진의 긴 변이 400px보다 짧아 만들지 않았다.
  missing_source  원본 파일이 없다.
  error           sips(리눅스는 Pillow)나 cwebp가 원본을 읽거나 바꾸지 못했다. 결과 파일을 남기지 않고, 다음 실행에서 다시 만든다.
  pending         아직 만들지 않았다. 앞선 실행에서 실패한 대상도 다시 만들기 전까지 pending으로 적는다.
"""
import argparse
import glob
import io
import json
import math
import os
import re
import shutil
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(ROOT, "work")
IMAGES = os.path.join(WORK, "images")
THUMBS = os.path.join(WORK, "thumbs")
FORMATS = {
    "webp": {"extension": ".webp", "table": os.path.join(WORK, "thumbnails-webp.tsv")},
    "jpeg": {"extension": ".jpg", "table": os.path.join(WORK, "thumbnails.tsv")},
}
ORIGINS = {"seed": "seed_cover", "instagram": "instagram", "kakao": "kakao"}
PREFIXES = {"media": "yeogidam/prod/instagram-thumbnails", "place": "yeogidam/prod/place-thumbnails"}   # 운영 프로필 경로(PR #329)
COLUMNS = ("key", "kind", "id", "origin", "status", "bytes", "width", "height")
ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
MAX_DIMENSION = 640
MIN_PLACE_LONG_EDGE = 400
JPEG_QUALITY = "50"   # Spring의 0.78과 결과 크기가 비슷한 sips 품질
WEBP_QUALITY = "75"   # 지금 JPEG보다 SSIM이 조금 높고 크기는 31~34% 작은 cwebp 품질
SIPS_BATCH = 500
STALE_TEMP_SECONDS = 600


class ImageError(Exception):
    pass


class Target:
    def __init__(self, origin, item_id, source, extension=".webp"):
        self.origin = origin
        self.id = item_id
        self.source = source
        self.kind = "place" if origin == "kakao" else "media"
        self.key = f"{PREFIXES[self.kind]}/{item_id}{extension}"
        self.output = os.path.join(THUMBS, self.key)

    def fresh(self):
        try:
            return os.path.getmtime(self.output) > os.path.getmtime(self.source)
        except OSError:
            return False


def seed_sources(seed_dir):
    chosen = {}
    for path in sorted(glob.glob(os.path.join(seed_dir, "zones", "*", "rounds", "*", "seed_data.json"))):
        round_dir = os.path.dirname(path)
        zone_dir = os.path.dirname(os.path.dirname(round_dir))
        with open(os.path.join(round_dir, "round.json"), encoding="utf-8") as f:
            rank = (json.load(f).get("loaded_at", ""), path)   # 아직 적재하지 않은 회차는 loaded_at이 없거나 비어 있다
        with open(path, encoding="utf-8") as f:
            reels = json.load(f)["reels"]
        for reel in reels:
            file = reel["thumbnail_file"]
            source = file if file.startswith("/") else os.path.join(zone_dir, file)
            if reel["shortcode"] not in chosen or rank >= chosen[reel["shortcode"]][0]:
                chosen[reel["shortcode"]] = (rank, source)
    return {shortcode: source for shortcode, (_, source) in chosen.items()}


def fetched_sources(kind):
    last = {}
    path = os.path.join(IMAGES, f"{kind}.jsonl")
    if os.path.exists(path):
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                try:
                    record = json.loads(line)
                    last[record["id"]] = record
                except (ValueError, KeyError, TypeError):
                    continue   # 받는 중인 프로세스가 아직 다 쓰지 않은 줄은 건너뛴다
    return {item_id: os.path.join(IMAGES, record["file"]) for item_id, record in last.items()
            if record.get("status") == "ok" and record.get("file")}


def load_targets(seed_dir, extension=".webp"):
    sources = {"seed_cover": seed_sources(seed_dir), "instagram": fetched_sources("instagram"),
               "kakao": fetched_sources("kakao")}
    # 적재한 뒤 시드 사진 폴더를 비우므로, 시드 원본이 없는 게시물은 따로 받은 instagram 원본으로 만든다(2026-12-26).
    overlap = sources["instagram"].keys() & sources["seed_cover"].keys()
    lost = {code for code in overlap if not os.path.exists(sources["seed_cover"][code]) and os.path.exists(sources["instagram"][code])}
    if lost:
        print(f"시드 원본이 없는 shortcode {len(lost)}개는 instagram 원본으로 만듭니다.")
        for shortcode in lost:
            del sources["seed_cover"][shortcode]
        overlap -= lost
    if overlap:
        print(f"시드에도 있는 instagram shortcode {len(overlap)}개는 시드 표지로 만듭니다.")
        for shortcode in overlap:
            del sources["instagram"][shortcode]
    targets = {}
    for origin, by_id in sources.items():
        invalid = [item_id for item_id in by_id if not ID.match(str(item_id))]
        if invalid:
            print(f"{origin}: 키로 쓸 수 없는 id {len(invalid)}개를 건너뜁니다: {invalid[:5]}")
        targets[origin] = [Target(origin, item_id, source, extension) for item_id, source in sorted(by_id.items())
                           if ID.match(str(item_id))]
    return targets


def sips(arguments):
    return subprocess.run(["sips", *arguments], capture_output=True, text=True)


def first_line(text):
    return next((line.strip() for line in text.splitlines() if line.strip()), "")


def pillow_properties(path):
    """sips -g와 같은 이름으로 속성을 돌려준다. 가로와 세로는 sips와 cwebp처럼 EXIF 회전을 적용하지 않은 값이다."""
    from PIL import Image, ImageCms
    with Image.open(path) as image:
        # 아이폰 사진 같은 MPO는 첫 장이 JPEG인 파일이라 sips처럼 jpeg로 본다
        image_format = {"MPO": "jpeg"}.get(image.format, image.format.lower())
        values = {"pixelWidth": str(image.width), "pixelHeight": str(image.height), "format": image_format}
        icc = image.info.get("icc_profile")
    if icc:
        try:
            values["profile"] = ImageCms.getProfileDescription(ImageCms.ImageCmsProfile(io.BytesIO(icc))).strip() or "unknown"
        except (ImageCms.PyCMSError, OSError):
            values["profile"] = "unknown"   # 이름을 읽지 못한 프로필은 sRGB로 보지 않고 그대로 옮긴다
    return values


def read_with_pillow(paths):
    properties, errors = {}, []
    for path in paths:
        try:
            properties[path] = pillow_properties(path)
        except Exception as error:   # 깨진 파일은 형식마다 다른 예외를 낸다. sips처럼 그 파일만 건너뛴다
            errors.append(f"{type(error).__name__}: {error}")
    return properties, "\n".join(errors)


def read_properties(paths, names):
    """파일마다 속성을 읽어 (경로별 속성, 오류 글)을 돌려준다. sips가 없으면 Pillow로 읽는다.

    sips -g 한 번으로 여러 파일의 속성을 읽는다.

    sips는 심볼릭 링크를 풀고 디스크에 저장된 대소문자로 경로를 찍으므로, 찍힌 경로 대신 넘긴 순서로 맞춘다.
    없는 파일은 경고만 남기고 건너뛰어 순서가 어긋나므로, 개수가 다르면 한 장씩 다시 읽는다.
    """
    if shutil.which("sips") is None:
        return read_with_pillow(paths)
    result = sips([argument for name in names for argument in ("-g", name)] + list(paths))
    entries = []
    for line in result.stdout.splitlines():
        if not line.startswith(" "):
            entries.append({})
        elif entries:
            name, _, value = line.strip().partition(": ")
            if value != "<nil>":   # 읽지 못한 값도 sips는 <nil>로 찍고 0으로 끝난다
                entries[-1][name] = value
    if len(entries) == len(paths):
        return dict(zip(paths, entries)), result.stderr
    if len(paths) == 1:
        return {}, result.stderr
    properties = {}
    for path in paths:
        properties.update(read_properties([path], names)[0])
    return properties, result.stderr


def probe(path):
    """가로, 세로, 형식, 색 프로필 이름을 돌려준다. 프로필이 없으면 이름은 None이다."""
    properties, stderr = read_properties([path], ("pixelWidth", "pixelHeight", "format", "profile"))
    values = properties.get(path, {})
    try:
        return int(values["pixelWidth"]), int(values["pixelHeight"]), values["format"], values.get("profile")
    except (KeyError, ValueError):
        raise ImageError(first_line(stderr) or "unreadable_image")


def read_sizes(paths, workers):
    """파일마다 sips를 띄우면 수십 배 느려서, 500장씩 묶어 가로와 세로를 읽는다."""
    chunks = [paths[start:start + SIPS_BATCH] for start in range(0, len(paths), SIPS_BATCH)]
    sizes = {}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for properties, _ in pool.map(lambda chunk: read_properties(chunk, ("pixelWidth", "pixelHeight")), chunks):
            for path, values in properties.items():
                if "pixelWidth" in values and "pixelHeight" in values:
                    sizes[path] = (int(values["pixelWidth"]), int(values["pixelHeight"]))
    return sizes


def resized_size(width, height):
    """ThumbnailImageProcessor.resize와 같게 계산한다. Java의 Math.round는 0.5를 올린다."""
    scale = min(1.0, MAX_DIMENSION / max(width, height))
    return max(1, math.floor(width * scale + 0.5)), max(1, math.floor(height * scale + 0.5))


def remove(path):
    try:
        os.remove(path)
    except FileNotFoundError:
        pass


def check_written(result, temp, tool):
    if result.returncode != 0 or not os.path.isfile(temp) or os.path.getsize(temp) == 0:
        raise ImageError(first_line(result.stderr) or f"{tool}_exit_{result.returncode}")


def encode_jpeg(source, temp, size, profile):
    arguments = ["-s", "format", "jpeg", "-s", "formatOptions", JPEG_QUALITY]
    if size:
        # -Z 640은 짧은 변을 가끔 내림해 Java와 1px 달라지므로, 크기를 직접 계산해 -z로 넘긴다
        arguments += ["-z", str(size[1]), str(size[0])]
    check_written(sips(arguments + [source, "--out", temp]), temp, "sips")


def encode_webp(source, temp, size, profile):
    metadata = "none" if profile is None or profile.startswith("sRGB") else "icc"
    arguments = ["cwebp", "-quiet", "-q", WEBP_QUALITY, "-metadata", metadata, "-blend_alpha", "0xffffff"]
    if size:
        arguments += ["-resize", str(size[0]), str(size[1])]
    result = subprocess.run(arguments + [source, "-o", temp], capture_output=True, text=True)
    check_written(result, temp, "cwebp")


ENCODERS = {"webp": encode_webp, "jpeg": encode_jpeg}


def make_thumbnail(target, output_format):
    if not os.path.exists(target.source):
        return "missing_source", None
    temp = os.path.join(os.path.dirname(target.output),
                        f".tmp-{os.getpid()}-{target.id}{FORMATS[output_format]['extension']}")
    try:
        width, height, image_format, profile = probe(target.source)
        long_edge = max(width, height)
        if target.origin == "kakao" and long_edge < MIN_PLACE_LONG_EDGE:
            remove(target.output)
            return "rejected_small", None
        size = resized_size(width, height) if long_edge > MAX_DIMENSION else None
        ENCODERS[output_format](target.source, temp, size, profile)
        action = "resized" if size else "encoded"
        if image_format == output_format and size is None \
                and os.path.getsize(temp) >= os.path.getsize(target.source):
            shutil.copyfile(target.source, temp)   # 다시 인코딩해도 작아지지 않으면 Spring처럼 원본 바이트를 쓴다
            action = "copied"
        os.replace(temp, target.output)
        return action, None
    except (ImageError, OSError) as error:
        remove(target.output)
        return "error", str(error)
    finally:
        remove(temp)


def make_all(work, workers, output_format):
    verdicts, counts, started = {}, {}, time.time()
    pool = ThreadPoolExecutor(max_workers=workers)
    try:
        futures = {pool.submit(make_thumbnail, target, output_format): target for target in work}
        for index, future in enumerate(as_completed(futures), 1):
            target = futures[future]
            action, reason = future.result()
            counts[action] = counts.get(action, 0) + 1
            if action in ("rejected_small", "error"):
                verdicts[target.key] = action
            if action == "error":
                print(f"  실패 {target.key} ({target.source}): {reason}", flush=True)
            if index % 500 == 0 or index == len(work):
                print(f"  {index}/{len(work)} {int(time.time() - started)}초 {json.dumps(counts)}", flush=True)
    except KeyboardInterrupt:
        pool.shutdown(wait=False, cancel_futures=True)
        raise SystemExit("중단했습니다. 다시 돌리면 만든 결과는 건너뛰고 이어서 만듭니다.")
    pool.shutdown()
    return verdicts, counts


def table_rows(targets, verdicts, workers):
    states = []
    for origin in ORIGINS.values():
        for target in targets[origin]:
            if not os.path.exists(target.source):
                states.append((target, "missing_source"))
            elif target.fresh():
                states.append((target, "ok"))
            else:
                states.append((target, verdicts.get(target.key, "pending")))
    output_sizes = read_sizes([target.output for target, status in states if status == "ok"], workers)
    # 이번에 만들지 않은 카카오 사진도 원본 해상도로 rejected_small을 가린다
    source_sizes = read_sizes([target.source for target, status in states
                               if status == "pending" and target.origin == "kakao"], workers)
    rows = []
    for target, status in states:
        values = ("", "", "")
        if status == "ok" and target.output in output_sizes:
            values = (os.path.getsize(target.output), *output_sizes[target.output])
        elif status == "ok":
            status = "error"   # 결과 파일을 읽지 못한다
        elif status == "pending" and target.source in source_sizes \
                and max(source_sizes[target.source]) < MIN_PLACE_LONG_EDGE:
            status = "rejected_small"
        rows.append(dict(zip(COLUMNS, (target.key, target.kind, target.id, target.origin, status, *values))))
    return rows


def write_table(rows, table):
    temp = f"{table}.tmp-{os.getpid()}"
    with open(temp, "w", encoding="utf-8") as f:
        f.write("\t".join(COLUMNS) + "\n")
        for row in rows:
            f.write("\t".join(str(row[column]) for column in COLUMNS) + "\n")
    os.replace(temp, table)


def remove_stale_temps(folder):
    """강제로 끊긴 실행이 남긴 임시 파일이 S3로 올라가지 않게 지운다. 같이 도는 실행의 파일은 10분이 지나지 않아 남는다."""
    for name in os.listdir(folder):
        path = os.path.join(folder, name)
        try:
            if name.startswith(".tmp-") and time.time() - os.path.getmtime(path) > STALE_TEMP_SECONDS:
                os.remove(path)
        except FileNotFoundError:
            continue


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--format", choices=tuple(FORMATS), default="webp")
    parser.add_argument("--seed-dir", default=os.path.join(ROOT, "..", "seed"))
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--only", choices=tuple(ORIGINS))
    parser.add_argument("--limit", type=int, help="원본마다 id를 정렬한 뒤 앞에서부터 이만큼만 만든다")
    parser.add_argument("--force", action="store_true", help="원본보다 새로운 결과 파일이 있어도 다시 만든다")
    args = parser.parse_args()
    if shutil.which("sips") is None:
        if args.format == "jpeg":
            raise SystemExit("sips를 찾지 못했습니다. jpeg는 macOS에서만 만듭니다.")
        try:
            from PIL import Image, ImageCms  # noqa: F401
        except ImportError:
            raise SystemExit("sips도 Pillow도 없습니다. pip install pillow 로 설치합니다.")
    if args.format == "webp" and shutil.which("cwebp") is None:
        raise SystemExit("cwebp를 찾지 못했습니다. brew install webp(리눅스는 apt-get install webp)로 설치합니다.")
    table = FORMATS[args.format]["table"]

    targets = load_targets(os.path.abspath(args.seed_dir), FORMATS[args.format]["extension"])
    for prefix in PREFIXES.values():
        os.makedirs(os.path.join(THUMBS, prefix), exist_ok=True)
        remove_stale_temps(os.path.join(THUMBS, prefix))
    selected = []
    for name, origin in ORIGINS.items():
        if args.only in (None, name):
            selected += targets[origin] if args.limit is None else targets[origin][:args.limit]
    work = [target for target in selected if args.force or not target.fresh()]
    print(f"대상 {json.dumps({origin: len(items) for origin, items in targets.items()})}, 이번에 고른 것 {len(selected)}, "
          f"이미 만들어 건너뛸 것 {len(selected) - len(work)}, 만들 것 {len(work)}", flush=True)

    verdicts, counts = make_all(work, args.workers, args.format)
    if len(selected) > len(work):
        counts["skipped"] = len(selected) - len(work)
    rows = table_rows(targets, verdicts, args.workers)
    write_table(rows, table)
    print(f"이번 실행 {json.dumps(counts)}")
    print(f"결과 표 {os.path.relpath(table, ROOT)} {len(rows)}줄")
    for origin in ORIGINS.values():
        statuses, total = {}, 0
        for row in rows:
            if row["origin"] == origin:
                statuses[row["status"]] = statuses.get(row["status"], 0) + 1
                total += row["bytes"] if row["status"] == "ok" else 0
        print(f"  {origin:<10} {json.dumps(statuses)} 결과 {total / 1024 / 1024:.1f}MB")


if __name__ == "__main__":
    main()
