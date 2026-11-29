"""배치 작업 1단계: 서버가 화면에 찍은 읽기 결과 조각을 받아 풀어 둔다.

서버의 run.sh 는 결과를 xz(없으면 gzip)와 base64 로 줄여 50,000자 조각(part-00, part-01, ...)으로 나누고, show.sh 가 조각 하나를
「== part-00 (1/2) <sha256 앞 16자>」 줄 다음에 한 줄로 찍는다. 작업자가 그 한 줄을 복사하면 아래처럼 받는다.

사용(data-migration/에서):
  python3 batch/decode_read.py --round 2026-11-23 --part 0 --sha16 1a2b3c4d5e6f7a8b   # 클립보드(pbpaste)에서 조각 0 을 받는다
  python3 batch/decode_read.py --round 2026-11-23 --after   # 넣은 뒤 클립보드의 after.sh 출력에서 after_json 줄을 after.txt 로 저장한다
  python3 batch/decode_read.py --round 2026-11-23 --part 1 --sha16 ... --file part1.txt  # 파일에서 받는다
  python3 batch/decode_read.py --round 2026-11-29 --part 1 --through 4 --sha16 ...       # show.sh 1 4 가 이어 찍은 조각 1~4 를 한 번에 받는다
  python3 batch/decode_read.py --round 2026-11-23 --unpack                              # 받은 조각을 이어 풀고 요약을 찍는다
  python3 batch/decode_read.py --round 2026-11-23 --show                                # 풀어 둔 counts.txt 를 회원 번호를 가려 찍는다

받은 조각과 푼 결과는 work/read/<읽기 폴더>/parts/, out/ 에 주인만 읽는 파일로 둔다. 결과에는 회원 번호와 캡션이 들어 있어서
화면에 찍을 때는 --show 처럼 회원 번호를 가리고, 대화나 커밋에 옮기지 않는다.
"""
import argparse
import base64
import binascii
import glob
import gzip
import hashlib
import io
import json
import lzma
import os
import re
import subprocess
import tarfile

import roundlib as rl

B64 = re.compile(r"^[A-Za-z0-9+/=]+$")


def clean(text):
    return re.sub(r"\s+", "", text)


PART_CHARS = 50000  # run.sh 의 split -b 50000 과 같아야 한다


def take_part(rnd, n, sha16, path, through=None):
    if path:
        with open(path, encoding="ascii", errors="strict") as f:
            raw = f.read()
    else:
        raw = subprocess.run(["pbpaste"], capture_output=True, check=True).stdout.decode("ascii", errors="strict")
    # 복사할 때 앞뒤 머리 줄이 함께 잡혀도 조각만 남긴다(조각은 공백 없는 base64 한 줄이다).
    lines = [clean(x) for x in raw.splitlines() if clean(x) and B64.match(clean(x)) and len(clean(x)) > 100]
    if not lines and sha16:
        # 마지막 조각은 짧을 수 있다(2026-11-23 둘째 조각 12자). 긴 줄이 없으면 화면 sha 와 같은 짧은 base64 줄만 받는다.
        lines = [clean(x) for x in raw.splitlines() if clean(x) and B64.match(clean(x))
                 and hashlib.sha256(clean(x).encode("ascii")).hexdigest()[:16] == sha16.lower()]
    if len(lines) != 1:
        raise SystemExit(f"base64 조각 한 줄을 찾지 못했습니다(후보 {len(lines)}줄). show.sh 가 찍은 긴 줄 하나만 복사해 주세요.")
    part = lines[0]
    got = hashlib.sha256(part.encode("ascii")).hexdigest()[:16]
    if sha16 and got != sha16.lower():
        raise SystemExit(f"조각 {n} 의 sha256 앞 16자가 다릅니다: 받은 값 {got}, 화면 값 {sha16}. 다시 복사해 주세요.")
    if through is None or through == n:
        dest = os.path.join(rnd.read_dir, "parts", f"part-{n:02d}.b64")
        rl.write_private(dest, part)
        print(f"조각 {n}: {len(part)}자, sha256 앞 16자 {got}" + (" (화면 값과 같음)" if sha16 else " (화면 값을 주지 않아 대조하지 않음)"))
        return
    # 조각 여럿을 한 줄로 이어 찍은 경우(2026-11-29 조각 9개): 50,000자씩 다시 나눠 조각마다 저장한다.
    count = through - n + 1
    pieces = [part[i:i + PART_CHARS] for i in range(0, len(part), PART_CHARS)]
    if len(pieces) != count or any(len(x) != PART_CHARS for x in pieces[:-1]):
        raise SystemExit(f"이어 찍은 줄 {len(part)}자는 조각 {count}개({n}~{through})로 나뉘지 않습니다. 다시 복사해 주세요.")
    for k, piece in enumerate(pieces):
        rl.write_private(os.path.join(rnd.read_dir, "parts", f"part-{n + k:02d}.b64"), piece)
    print(f"조각 {n}~{through}: {len(part)}자, sha256 앞 16자 {got}" + (" (화면 값과 같음)" if sha16 else " (화면 값을 주지 않아 대조하지 않음)")
          + f", 조각 {count}개로 나눠 저장")


def unpack(rnd):
    parts = sorted(glob.glob(os.path.join(rnd.read_dir, "parts", "part-*.b64")))
    if not parts:
        raise SystemExit("받은 조각이 없습니다. --part 로 먼저 받습니다.")
    nums = [int(os.path.basename(p)[5:7]) for p in parts]
    if nums != list(range(len(nums))):
        raise SystemExit(f"조각 번호가 비었습니다: {nums}")
    text = "".join(open(p, encoding="ascii").read() for p in parts)
    try:
        blob = base64.b64decode(text, validate=True)
    except binascii.Error as e:
        raise SystemExit(f"base64 를 풀지 못했습니다({e}). 마지막 조각까지 받았는지 봅니다.")
    raw = lzma.decompress(blob) if blob[:6] == b"\xfd7zXZ\x00" else gzip.decompress(blob)
    out = rl.private_dir(os.path.join(rnd.read_dir, "out"))
    with tarfile.open(fileobj=io.BytesIO(raw)) as tar:
        for m in tar.getmembers():
            if not m.isfile() or "/" in m.name or m.name.startswith("."):
                raise SystemExit(f"예상하지 못한 묶음 항목: {m.name}")
            rl.write_private(os.path.join(out, m.name), tar.extractfile(m).read())
    print(f"조각 {len(parts)}개를 이어 풀었습니다: {', '.join(sorted(os.listdir(out)))}")
    show(rnd)


def mask_counts(text):
    """counts.txt 의 회원 번호(members, member_id 칸)를 가린다."""
    out, cols = [], None
    for line in text.splitlines():
        if re.match(r"^\s*member_id: ", line):
            out.append(re.sub(r"member_id: .*", "member_id: ***", line))
            continue
        if line.startswith("|"):
            cells = line.split("|")
            if any(c.strip() in ("members", "member_id") for c in cells):
                cols = [i for i, c in enumerate(cells) if c.strip() in ("members", "member_id")]
            elif cols:
                for i in cols:
                    if i < len(cells):
                        cells[i] = " *** "
                line = "|".join(cells)
        elif line.startswith("+"):
            pass
        else:
            cols = None
        out.append(line)
    return "\n".join(out)


def show(rnd):
    out = os.path.join(rnd.read_dir, "out")
    for name in ("info.txt", "export.err"):
        path = os.path.join(out, name)
        if os.path.exists(path):
            body = open(path, encoding="utf-8").read().strip()
            # info.txt 의 폴더 목록은 파일 이름만 남긴다
            print(f"== {name}\n{body if body else '(비어 있음)'}")
    path = os.path.join(out, "counts.txt")
    if os.path.exists(path):
        print("== counts.txt (회원 번호는 *** 로 가림)")
        print(mask_counts(open(path, encoding="utf-8").read()))


def save_after(rnd):
    """클립보드의 after.sh 출력에서 after_json 줄을 work/read/<읽기 폴더>/after.txt 로 옮긴다.
    셸 로캘이 C 이면 pbpaste 가 한글을 ? 로 바꾸므로(2026-11-23) LANG 을 UTF-8 로 두고 읽는다."""
    env = dict(os.environ, LANG="en_US.UTF-8", LC_ALL="en_US.UTF-8")
    raw = subprocess.run(["pbpaste"], capture_output=True, check=True, env=env).stdout.decode("utf-8", errors="strict")
    found = [x.strip() for x in raw.splitlines() if x.strip().startswith("after_json: {")]
    if len(found) != 1:
        raise SystemExit(f"after_json 줄을 찾지 못했습니다(후보 {len(found)}줄). after.sh 출력 끝까지 복사해 주세요.")
    data = json.loads(found[0].split("after_json: ", 1)[1])
    if data.get("round") != rnd.name:
        raise SystemExit(f"after_json 의 회차({data.get('round')})가 {rnd.name} 과 다릅니다.")
    if "??" in found[0]:
        raise SystemExit("after_json 에 ? 로 깨진 글자가 있습니다. 클립보드를 UTF-8 로 읽지 못했으니 다시 복사해 주세요.")
    dest = os.path.join(rnd.read_dir, "after.txt")
    rl.write_private(dest, found[0] + "\n")
    print(f"after_json 을 {dest} 에 저장했습니다(batch {[b['id'] for b in data.get('batches', [])]}, 실패 게시물 {data.get('failedMedia')}).")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--round", required=True)
    p.add_argument("--part", type=int)
    p.add_argument("--through", type=int, help="조각 여럿을 한 줄로 이어 찍었을 때 마지막 조각 번호(show.sh <첫 번호> <마지막 번호>)")
    p.add_argument("--sha16", help="show.sh 가 조각 머리 줄에 찍은 sha256 앞 16자")
    p.add_argument("--file", help="클립보드 대신 읽을 파일")
    p.add_argument("--unpack", action="store_true")
    p.add_argument("--show", action="store_true")
    p.add_argument("--after", action="store_true", help="클립보드의 after.sh 출력에서 after_json 줄을 after.txt 로 저장한다")
    args = p.parse_args()
    rnd = rl.Round(args.round)
    if args.part is not None:
        take_part(rnd, args.part, args.sha16, args.file, args.through)
    if args.after:
        save_after(rnd)
    if args.unpack:
        unpack(rnd)
    elif args.show:
        show(rnd)


if __name__ == "__main__":
    main()
