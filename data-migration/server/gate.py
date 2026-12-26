#!/usr/bin/env python3
"""운영 앱 서버에 깔아 두는 넣기 문지기. 클라우드의 배치 작업은 AWS Systems Manager 로 이 파일의 명령 네 개만 부를 수 있다.

  gate.py read   <회차> <실패 기준 시각> <연결 기준> <장소 기준> <제보 기준> <답한 게시물 코드 또는 ->   운영을 읽기만 한다
  gate.py check  <회차> <조각 번호> <조각 수> <전체 sha256> <조각 글자>   내용을 받아 형식을 보고 확인 SQL 을 돌린다
  gate.py apply  <회차> <전체 sha256>                                      방금 확인을 통과한 그 내용만, 백업한 뒤 넣는다
  gate.py result <회차> <read|check|apply|after> <조각 번호>               위 명령의 결과를 조각으로 찍는다

- SQL 은 받지 않는다. 받는 것은 content.py 가 정한 값이고, SQL 은 서버에 깔린 틀(sql/26, 27, 72)로 여기서 만든다.
- 읽기와 백업은 읽기 전용 계정(read.cnf), 확인과 넣기는 배치 표만 고칠 수 있는 계정(write.cnf)으로 한다.
- 아래 가운데 하나라도 걸리면 넣지 않고 멈춘다: 형식이 다름, 확인이 하나라도 ok 가 아님, 확인한 지 오래됨,
  확인한 내용과 다름, 백업이 끝나지 않음, 디스크가 모자람, 장소 사진이 S3 에 없음, 이미 넣은 회차, 넣다가 멈춘 회차가 있음, 하루 횟수를 넘음, applyEnabled 가 거짓.
  한 회차에 바꾸는 수에는 한도를 두지 않는다(2026-12-26 사용자 결정). 바뀌는 수는 확인 출력에 찍는다.
- 코드(/opt/yeogidam-batch)와 설정(/etc/yeogidam-batch)은 root 것이라 이 명령을 부르는 쪽에서 바꿀 수 없다.
회원 번호와 닉네임은 찍지 않는다.
"""
import argparse
import base64
import binascii
import datetime as dt
import fcntl
import glob
import gzip
import hashlib
import io
import json
import lzma
import os
import re
import shutil
import subprocess
import sys
import tarfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, "batch")]
import content as ct  # noqa: E402
import decode_read  # noqa: E402
import make_batch  # noqa: E402
import make_place_info  # noqa: E402
import make_place_photos  # noqa: E402
import make_relink  # noqa: E402
import make_round_bundle as mrb  # noqa: E402
import make_ssm_bundle  # noqa: E402
import roundlib as rl  # noqa: E402

CONF = os.environ.get("YEOGIDAM_GATE_CONF", "/etc/yeogidam-batch")
STATE = os.environ.get("YEOGIDAM_GATE_STATE", "/var/lib/yeogidam-batch")
TARGET, STAGE = "yeogidam", "yeogidam_migration"
PART_CHARS = 20000                  # 결과 한 조각. AWS 는 명령 출력의 앞 24,000자만 돌려준다
MAX_PARTS = 60
MAX_CONTENT = 5_000_000             # 푼 내용의 크기 한도(글자 수)
MAX_RESULT_PARTS = 99
# 백업하는 표: 넣기가 고치는 앱 표와, 되돌릴 때 쓰는 작업용 DB 의 기록 표
DUMP = {TARGET: ["media", "media_places", "places", "saved_places", "shared_media", "shared_media_saved_places"],
        STAGE: ["map_media", "map_place", "mg_batch", "mg_conv_media", "mg_conv_place_info", "mg_conv_row", "mg_conv_share",
                "mg_fix_backup", "mg_place_found_at"]}
ASSERT = re.compile(r"^\| (assert_\w+) +\|\n\+-+\+\n\| (\S+) +\|$", re.M)


class Stop(Exception):
    pass


def now():
    return dt.datetime.now(dt.timezone.utc)


def limits():
    with open(os.path.join(CONF, "limits.json"), encoding="utf-8") as f:
        return json.load(f)


def folder(rnd, *parts):
    path = os.path.join(STATE, "rounds", rnd.name, *parts)
    os.makedirs(path, mode=0o700, exist_ok=True)
    return path


def save(path, data):
    rl.write_private(path, data)


def load(path):
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def client(program):
    """서버의 접속 프로그램이 MariaDB 것이면 --ssl, MySQL 것이면 --ssl-mode=REQUIRED 로 암호화 접속을 켠다."""
    version = subprocess.run([program, "--version"], capture_output=True, text=True, check=True).stdout
    return "MariaDB" in version


def mysql(account, sql, args, database=None):
    maria = client("mysql")
    cmd = ["mysql", f"--defaults-extra-file={CONF}/{account}.cnf", "--ssl" if maria else "--ssl-mode=REQUIRED",
           "--default-character-set=utf8mb4", *args] + ([database] if database else [])
    r = subprocess.run(cmd, input=sql.encode("utf-8"), capture_output=True)
    out = r.stdout.decode("utf-8", "replace")
    # 접속 오류 글에는 계정 이름과 주소가 들어 있어 가린다.
    err = re.sub(r"'[^']*'@'[^']*'|\b\d+\.\d+\.\d+\.\d+\b|[\w.-]+\.rds\.amazonaws\.com", "(가림)", r.stderr.decode("utf-8", "replace"))
    return r.returncode, out, err


def query(account, sql, database=None):
    code, out, err = mysql(account, sql, ["--batch", "--raw", "--skip-column-names"], database)
    if code:
        raise Stop(f"조회가 멈췄습니다: {err.strip()[:300]}")
    return out


def run_checked(sql, want):
    """확인이나 넣기 SQL 을 돌리고 assert 가 정한 수만큼 있고 모두 ok 인지 본다. mysql 은 오류가 나면 그 자리에서 멈추고, 넣기는
    트랜잭션 하나라 멈추면 그 고치기는 하나도 반영되지 않는다. --binary-mode 는 글자 속의 클라이언트 명령을 막는다."""
    code, out, err = mysql("write", sql, ["--table", "--show-warnings", "--binary-mode"])
    results = ASSERT.findall(out)
    fine = code == 0 and len(results) == want and all(v == "ok" for _, v in results)
    return fine, out + (f"\n오류: {err.strip()}\n" if err.strip() else "") + f"assert {len(results)}/{want}, ok {sum(v == 'ok' for _, v in results)}\n"


def put_result(rnd, what, data, compress=True):
    """결과를 압축해 두고, 클라우드가 result 로 조각마다 받아 가게 한다."""
    if isinstance(data, str):
        data = data.encode("utf-8")
    text = base64.b64encode(lzma.compress(data) if compress else data).decode("ascii")
    parts = max(1, -(-len(text) // PART_CHARS))
    if parts > MAX_RESULT_PARTS:
        raise Stop(f"결과가 너무 큽니다({parts}조각). 기준값이 맞는지 봅니다.")
    save(os.path.join(folder(rnd), f"{what}.b64"), text)
    print_meta(rnd, what, text)


def print_meta(rnd, what, text):
    print("gate_json: " + json.dumps({"round": rnd.name, "what": what, "parts": max(1, -(-len(text) // PART_CHARS)),
                                      "sha256": hashlib.sha256(text.encode()).hexdigest()}, ensure_ascii=False))


# ---- 읽기 ----

def strip_members(text):
    """실패 게시물 줄의 회원 번호를 이 읽기 안에서만 통하는 번호로 바꾼다(몇 명인지는 남는다)."""
    out, seen = [], {}
    for line in text.rstrip("\n").split("\n"):     # splitlines 는 캡션 속 U+2028 같은 글자에서도 자른다
        if line.startswith('{"') and '"memberIds"' in line:
            row = json.loads(line)
            ids = [x for x in (row.get("memberIds") or "").split(",") if x]
            row["memberIds"] = ",".join(f"m{seen.setdefault(x, len(seen) + 1)}" for x in ids) or None
            line = json.dumps(row, ensure_ascii=False)
        out.append(line)
    return "\n".join(out) + "\n"


def cmd_read(a):
    rnd = rl.Round(a.round)
    codes = [] if a.answer_codes == "-" else a.answer_codes.split(",")
    values = {"CHECKED_UNTIL": a.checked_until, "AUDIT_FROM": a.audit_from, "PLACE_FROM": a.place_from, "REPORT_FROM": a.report_from,
              "ANSWER_CODES": ", ".join(f"'{c}'" for c in codes) or "''"}
    sql = {}
    for name in ("counts.sql", "export.sql"):
        text = open(os.path.join(ROOT, "batch", "read", name + ".tmpl"), encoding="utf-8").read()
        for k, v in values.items():
            text = text.replace("{{" + k + "}}", str(v))
        sql[name] = text
    code, counts, err1 = mysql("read", sql["counts.sql"], ["--table"], TARGET)
    code2, export, err2 = mysql("read", sql["export.sql"], ["--batch", "--raw", "--skip-column-names"], TARGET)
    if code or code2:
        raise Stop(f"읽기가 멈췄습니다: {(err1 + err2).strip()[:300]}")
    export = strip_members(export)
    counts = decode_read.mask_counts(counts) + "\n"
    kinds = {}
    for line in export.rstrip("\n").split("\n"):
        if not line:
            continue
        k = json.loads(line)["kind"]
        kinds[k] = kinds.get(k, 0) + 1
    info = "== export\n" + "".join(f"{n} {k}\n" for k, n in sorted(kinds.items()))
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tar:
        for name, data in (("info.txt", info), ("counts.txt", counts), ("export.jsonl", export), ("export.err", err2)):
            t = tarfile.TarInfo(name)
            raw = data.encode("utf-8")
            t.size, t.mode = len(raw), 0o600
            tar.addfile(t, io.BytesIO(raw))
    print(info, end="")
    put_result(rnd, "read", buf.getvalue())


# ---- 확인 ----

def receive(rnd, a):
    """조각을 받아 둔다. 다 모이면 푼 내용을, 아직이면 None 을 돌려준다."""
    if not 1 <= a.part <= a.parts <= MAX_PARTS:
        raise Stop(f"조각 번호가 틀렸습니다({a.part}/{a.parts}, 최대 {MAX_PARTS}).")
    box = folder(rnd, "in-" + a.sha256[:16])
    save(os.path.join(box, f"{a.part:03d}"), a.data)
    have = [os.path.join(box, f"{n:03d}") for n in range(1, a.parts + 1)]
    missing = [n for n, p in enumerate(have, 1) if not os.path.exists(p)]
    if missing:
        print(f"조각 {a.part}/{a.parts} 받음, 남은 조각 {len(missing)}개")
        return None
    text = "".join(open(p, encoding="ascii").read() for p in have)
    shutil.rmtree(box)
    if hashlib.sha256(text.encode("ascii")).hexdigest() != a.sha256:
        raise Stop("받은 내용의 sha256 이 다릅니다. 처음부터 다시 보냅니다.")
    try:
        with gzip.GzipFile(fileobj=io.BytesIO(base64.b64decode(text, validate=True))) as f:
            raw = f.read(MAX_CONTENT + 1)
        if len(raw) > MAX_CONTENT:
            raise Stop("내용이 너무 큽니다.")
        return json.loads(raw.decode("utf-8"), parse_constant=lambda x: ct.bad("내용", "숫자가 아닌 값"))
    except (binascii.Error, OSError, EOFError, ValueError) as e:
        raise Stop(f"내용을 풀지 못했습니다({type(e).__name__}).")


def build(rnd, c):
    """내용으로 고치기 SQL 을 만든다: [(이름, 확인 SQL, 전체 SQL)]. 넣는 순서는 make_round_bundle.py 와 같다."""
    fixes, box = [], folder(rnd, "tmp")
    # 노트북에서는 만들어 둔 사진 파일로 정하지만 서버에는 파일이 없어, 내용의 photo 표시로 정한다.
    photos = ct.photo_ids(c)
    make_batch.photo_key = make_relink.photo_key = lambda i: f"{make_place_photos.PREFIX}{i}.webp" if str(i) in photos else None
    fill, relink, info = (c.get(k) or {} for k in ("fill", "relink", "place_info"))
    if fill.get("posts"):
        used = {i for p in fill["posts"] for i in p.get("kakao_place_ids") or []}
        if used != {p["kakao_place_id"] for p in fill["places"]} or len(used) != len(fill["places"]):
            raise Stop("fill 의 places 와 게시물의 장소 목록이 다릅니다.")
        save(os.path.join(box, "seed_data.json"), json.dumps({"round": rnd.name, "reels": fill["posts"], "places": fill["places"],
                                                             "google_places": fill.get("google_places") or []}, ensure_ascii=False))
        google = None
        if fill.get("google_api"):
            google = os.path.join(box, "google.json")
            save(google, json.dumps({"places": fill["google_api"]}, ensure_ascii=False))
        sql, _ = make_batch.build_fill(argparse.Namespace(zone=box, shortcodes=[], round=rnd.name, google=google, skip_place_info=False,
                                                          note=None, commit=c["seed_commit"], target=TARGET, stage=STAGE))
        cut = mrb.CUT.decode()
        if sql.count(cut) != 1:
            raise Stop("확인 부분을 자를 곳을 찾지 못했습니다.")
        fixes.append((rnd.name, sql[:sql.rfind("\n", 0, sql.index(cut)) + 1], sql))
    if relink.get("items") or relink.get("adds"):
        data = {k: relink[k] for k in ("items", "adds", "lists")}
        head, sql = make_relink.build_sql(data, relink.get("google_api") or {}, rnd.relink_fix, TARGET, STAGE)
        fixes.append((rnd.relink_fix, head, sql))
    if info.get("places"):
        path = os.path.join(box, "info.json")
        save(path, json.dumps({"places": info["places"]}, ensure_ascii=False))
        rows = make_place_info.load_rows(path, None)
        if rows:
            note = (f"{rnd.name} 영업시간과 메뉴 채우기: seed {c['seed_commit']}, 장소 {len(rows)}곳, 비어 있는 컬럼만, "
                    "sql/27_fill_place_info.sql, 클라우드 회차")
            head, sql = make_place_info.build_sql(rows, c["seed_commit"], note, TARGET, STAGE)
            fixes.append((rnd.place_info_fix, head, sql))
    shutil.rmtree(box)
    if not fixes:
        raise Stop("넣을 고치기가 없습니다.")
    return fixes


def round_facts(c):
    fill, relink = c.get("fill") or {}, c.get("relink") or {}
    kakao = [i for p in fill.get("posts", []) for i in p.get("kakao_place_ids") or []]
    google = [i for p in fill.get("posts", []) for i in p.get("google_place_ids") or []]
    rel_k = [x["correct"]["kakao_place_id"] for x in relink.get("items", []) if x.get("correct")] \
        + [x["place"]["kakao_place_id"] for x in relink.get("adds", []) if x.get("place")]
    rel_g = [x["correct_google"]["google_place_id"] for x in relink.get("items", []) if x.get("correct_google")] \
        + [x["google"]["google_place_id"] for x in relink.get("adds", []) if x.get("google")]
    media = [{"media_id": p["rds_media_id"], "places": len(p.get("kakao_place_ids") or []) + len(p.get("google_place_ids") or [])}
             for p in fill.get("posts", [])]
    return {"media": sorted(media, key=lambda x: x["media_id"]), "batch_kakao": kakao, "batch_google": google,
            "rel_kakao": sorted(set(rel_k)), "rel_google": sorted(set(rel_g))}


def impact(c):
    """확인 SQL 이 만든 작업 표와 운영에서, 실제로 바뀔 회원 쪽 행의 수를 센다."""
    media = ", ".join(str(p["rds_media_id"]) for p in (c.get("fill") or {}).get("posts", [])) or "0"
    relink = c.get("relink") or {}
    has = bool(relink.get("items") or relink.get("adds"))
    row = query("write", "SELECT (SELECT COUNT(*) FROM yeogidam.shared_media WHERE media_id IN (" + media + "))"
                + (" + (SELECT COUNT(*) FROM yeogidam.shared_media WHERE media_id IN (SELECT media_id FROM rl_target UNION SELECT media_id FROM rl_add)),"
                   " (SELECT COUNT(*) FROM rl_saved WHERE rule <> 'drop'), (SELECT COUNT(*) FROM rl_saved WHERE rule = 'drop'),"
                   " (SELECT COUNT(*) FROM rl_empty);" if has else ", 0, 0, 0;"), STAGE).split()
    return dict(zip(("sharesTouched", "savedPlacesMoved", "savedPlacesRemoved", "postsToFailed"), map(int, row)))


def run_checks(rnd, c, finished=()):
    """형식과 확인 SQL 을 차례로 본다. 통과하면 (고치기 목록, 숫자), 아니면 Stop. finished 는 앞서 넣은 고치기라 건너뛴다."""
    ct.validate(c)
    if c["round"] != rnd.name:
        raise Stop("내용의 회차가 명령의 회차와 다릅니다.")
    fixes, log = [f for f in build(rnd, c) if f[0] not in finished], [f"앞서 넣어 건너뜀: {', '.join(finished)}"] if finished else []
    if not fixes:
        raise Stop("남은 고치기가 없습니다.")
    for name, head, _ in fixes:
        fine, out = run_checked(head, head.count("AS assert"))
        log.append(f"== {name} 확인 ==\n{out}")
        if not fine:
            put_result(rnd, "check", "\n".join(log))
            raise Stop(f"{name} 확인이 통과하지 못했습니다. result check 로 자세한 출력을 봅니다.")
    numbers = {**ct.sizes(c), **impact(c)}
    log.append(query_table("read", mrb.impact_sql(rnd, round_facts(c))))
    put_result(rnd, "check", "\n".join(log))
    return fixes, numbers


def query_table(account, sql):
    code, out, err = mysql(account, sql, ["--table"], TARGET)
    if code:
        raise Stop(f"조회가 멈췄습니다: {err.strip()[:300]}")
    return out


def not_applied(rnd):
    """넣은 회차와, 넣다가 멈춘 다른 회차를 막는다. 이 회차가 고치기 하나에서 멈춘 것이면(stopped) 그 기록을 돌려줘 남은 고치기만
    이어 넣게 한다. 멈춘 고치기는 트랜잭션이라 하나도 반영되지 않았고, 혹시 반영됐어도 확인 SQL 이 막는다."""
    done = load(os.path.join(STATE, "applied.json")) or []
    mine = next((x for x in done if x["round"] == rnd.name), None)
    stuck = [x["round"] for x in done if x["status"] != "done" and not (x is mine and x["status"] == "stopped")]
    if stuck:
        raise Stop(f"넣다가 멈춘 회차가 있습니다({', '.join(stuck)}). 그 회차를 먼저 끝내거나, 서버에서 사람이 봅니다(README.md 「넣다가 멈췄을 때」).")
    if mine and mine["status"] == "done":
        raise Stop(f"{rnd.name} 은 이미 넣은 회차입니다. 더 넣을 것은 다음 회차 이름으로 넣습니다.")
    return [x for x in done if x is not mine], mine


def cmd_check(a):
    rnd = rl.Round(a.round)
    _, mine = not_applied(rnd)
    c = receive(rnd, a)
    if c is None:
        return
    passed = os.path.join(folder(rnd), "passed.json")
    if os.path.exists(passed):
        os.remove(passed)
    _, numbers = run_checks(rnd, c, mine["fixes"] if mine else ())
    save(os.path.join(folder(rnd), "content.json"), json.dumps(c, ensure_ascii=False))
    save(passed, json.dumps({"sha256": a.sha256, "content": digest(rnd), "at": now().isoformat(), "numbers": numbers}))
    print("확인 통과: " + json.dumps(numbers))


# ---- 넣기 ----

def digest(rnd):
    return hashlib.sha256(open(os.path.join(folder(rnd), "content.json"), "rb").read()).hexdigest()


def backup(rnd, lim):
    """넣기가 고치는 표를 모두 파일로 남기고, 끝까지 남았는지 본다."""
    box = os.path.join(STATE, "dumps")
    os.makedirs(box, mode=0o700, exist_ok=True)
    old = sorted(glob.glob(os.path.join(box, "before-*.sql.gz")), key=os.path.getmtime)
    for path in old[:max(0, len(old) - 2 * (lim["keepDumps"] - 1))]:
        os.remove(path)
    free = shutil.disk_usage(box).free // 1_000_000
    if free < lim["minFreeMb"]:
        raise Stop(f"디스크가 모자라 백업하지 않았습니다(남은 자리 {free}MB, 필요 {lim['minFreeMb']}MB).")
    maria, made = client("mysqldump"), []
    for db, tables in DUMP.items():
        path = os.path.join(box, f"before-{rnd.name}-{db}.sql.gz")
        cmd = ["mysqldump", f"--defaults-extra-file={CONF}/read.cnf", *(["--ssl"] if maria else ["--ssl-mode=REQUIRED", "--set-gtid-purged=OFF"]),
               "--single-transaction", "--no-tablespaces", "--skip-triggers", "--hex-blob", "--default-character-set=utf8mb4", db, *tables]
        part, found, tail = path + ".part", set(), b""
        with os.fdopen(os.open(part, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "wb") as f, gzip.GzipFile(fileobj=f, mode="wb", compresslevel=6) as z:
            p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            for line in p.stdout:
                z.write(line)
                m = re.match(rb"CREATE TABLE `(\w+)`", line)
                if m:
                    found.add(m.group(1).decode())
                if line.strip():
                    tail = line
            code = p.wait()
        if code or not tail.startswith(b"-- Dump completed") or found != set(tables):
            os.remove(part)
            raise Stop(f"백업이 끝나지 않아 넣지 않았습니다({db}, 표 {len(found)}/{len(tables)}, 종료 {code}).")
        os.replace(part, path)
        made.append(f"{os.path.basename(path)} {os.path.getsize(path):,}바이트")
    return made


def check_photos(c):
    """넣을 카카오 대표 사진이 S3 에 모두 있는지 본다. 없는 키를 넣으면 앱에서 사진이 깨진다(run.sh photos 와 같은 확인)."""
    want = {f"{make_place_photos.PREFIX}{i}.webp" for i in ct.photo_ids(c)}
    if not want:
        return
    bucket, region = make_ssm_bundle.s3_place()
    aws = shutil.which("aws", path="/usr/bin:/usr/local/bin")      # 명령 문서가 PATH 를 좁혀 두었다
    if not aws:
        raise Stop("서버에 aws 명령이 없어 사진을 확인하지 못했습니다. 넣지 않았습니다.")
    r = subprocess.run([aws, "s3api", "list-objects-v2", "--bucket", bucket, "--region", region, "--prefix", make_place_photos.PREFIX,
                        "--query", "Contents[].Key", "--output", "text"], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if r.returncode:
        raise Stop("S3 의 사진 목록을 읽지 못해 넣지 않았습니다.")
    missing = want - set(r.stdout.split())
    if missing:
        raise Stop(f"S3 에 없는 장소 사진이 {len(missing)}장 있어 넣지 않았습니다. 사진을 올린 뒤 다시 돌립니다.")


def cmd_apply(a):
    rnd, lim = rl.Round(a.round), limits()
    if lim.get("applyEnabled") is not True:
        raise Stop("넣기가 꺼져 있습니다(limits.json 의 applyEnabled). 서버 관리자가 켜야 합니다.")
    done, mine = not_applied(rnd)
    passed = load(os.path.join(folder(rnd), "passed.json"))
    if not passed or passed["sha256"] != a.sha256 or passed["content"] != digest(rnd):
        raise Stop("확인을 통과한 내용과 다릅니다. 먼저 확인(check)을 다시 합니다.")
    if now() - dt.datetime.fromisoformat(passed["at"]) > dt.timedelta(minutes=lim["checkValidMinutes"]):
        raise Stop(f"확인한 지 {lim['checkValidMinutes']}분이 지났습니다. 확인을 다시 합니다.")
    today = now().date().isoformat()
    if sum(x["at"][:10] == today for x in done) >= lim["roundsPerDay"]:
        raise Stop(f"오늘(UTC) 이미 {lim['roundsPerDay']}번 넣었습니다.")
    c = load(os.path.join(folder(rnd), "content.json"))
    check_photos(c)
    made = backup(rnd, lim)
    # 백업하는 사이 운영이 바뀌었을 수 있어 확인을 한 번 더 한다. SQL 도 여기서 다시 만든다.
    before = list(mine["fixes"]) if mine else []
    fixes, numbers = run_checks(rnd, c, before)
    entry = {"round": rnd.name, "at": now().isoformat(), "sha256": a.sha256, "seedCommit": c["seed_commit"], "numbers": numbers,
             "dumps": (mine["dumps"] if mine else []) + made, "fixes": before, "status": "running"}
    ledger = os.path.join(STATE, "applied.json")

    def record():
        save(ledger + ".new", json.dumps(done + [entry], ensure_ascii=False, indent=1))
        os.replace(ledger + ".new", ledger)

    record()
    log = ["백업: " + ", ".join(made)]
    for name, _, sql in fixes:
        fine, out = run_checked(sql, sql.count("AS assert"))
        log.append(f"== {name} 넣기 ==\n{out}")
        if not fine:
            entry["status"] = "stopped"
            entry["stoppedAt"] = name
            record()
            put_result(rnd, "apply", "\n".join(log))
            raise Stop(f"{name} 넣기에서 멈췄습니다. 앞서 넣은 고치기: {', '.join(entry['fixes']) or '없음'}. 뒤의 고치기는 돌리지 않았습니다.")
        entry["fixes"].append(name)
        record()
    entry["status"] = "done"
    record()
    os.remove(os.path.join(folder(rnd), "passed.json"))
    put_result(rnd, "apply", "\n".join(log))
    print(f"넣기 끝: {', '.join(entry['fixes'])}, 백업 {len(made)}개")
    rl.checked_until = lambda: c["checked_until"]
    after = mrb.after_sql(rnd, round_facts(c), entry["fixes"], {"lastBatchId": c["last_batch_id"]}, c.get("report_media") or [])
    put_result(rnd, "after", query_table("read", after))


def cmd_result(a):
    path = os.path.join(folder(rl.Round(a.round)), f"{a.what}.b64")
    if not os.path.exists(path):
        raise Stop(f"{a.what} 결과가 없습니다.")
    text = open(path, encoding="ascii").read()
    if a.part == 0:       # 앞 명령의 응답을 놓쳤을 때 조각 수를 다시 묻는다
        return print_meta(rl.Round(a.round), a.what, text)
    piece = text[(a.part - 1) * PART_CHARS:a.part * PART_CHARS]
    if a.part < 1 or not piece:
        raise Stop("그런 조각이 없습니다.")
    print(piece)


def pattern(p, name):
    def check(v):
        if not re.fullmatch(p, v):
            raise argparse.ArgumentTypeError(f"{name}이(가) 정한 꼴이 아닙니다")
        return v
    return check


def whole(v):
    if not re.fullmatch(r"[0-9]{1,12}", v):
        raise argparse.ArgumentTypeError("숫자가 아닙니다")
    return int(v)


def parser():
    # AWS 쪽 문서(ssm/*.json)의 allowedPattern 과 같은 검사를 여기서 다시 한다.
    p = argparse.ArgumentParser(allow_abbrev=False)
    sub = p.add_subparsers(dest="cmd", required=True)
    rnd = pattern(ct.ROUND.pattern, "회차")
    sha = pattern(r"[0-9a-f]{64}", "sha256")
    r = sub.add_parser("read")
    r.add_argument("round", type=rnd)
    r.add_argument("checked_until", type=pattern(ct.UTC.pattern, "기준 시각"))
    for name in ("audit_from", "place_from", "report_from"):
        r.add_argument(name, type=whole)
    r.add_argument("answer_codes", type=pattern(r"-|c:[A-Za-z0-9_-]{5,20}(?:,[A-Za-z0-9_-]{5,20}){0,49}", "게시물 코드"))
    c = sub.add_parser("check")
    c.add_argument("round", type=rnd)
    c.add_argument("part", type=whole)
    c.add_argument("parts", type=whole)
    c.add_argument("sha256", type=sha)
    c.add_argument("data", type=pattern(r"[A-Za-z0-9+/=]{1,20000}", "조각"))
    y = sub.add_parser("apply")
    y.add_argument("round", type=rnd)
    y.add_argument("sha256", type=sha)
    s = sub.add_parser("result")
    s.add_argument("round", type=rnd)
    s.add_argument("what", choices=("read", "check", "apply", "after"))
    s.add_argument("part", type=whole)
    return p


def main():
    os.umask(0o077)
    a = parser().parse_args()
    if a.cmd == "read" and a.answer_codes != "-":
        a.answer_codes = a.answer_codes[2:]
    try:
        os.makedirs(STATE, mode=0o700, exist_ok=True)
        with open(os.path.join(STATE, "lock"), "w") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise Stop("다른 명령이 도는 중입니다.")
            {"read": cmd_read, "check": cmd_check, "apply": cmd_apply, "result": cmd_result}[a.cmd](a)
    except (Stop, ct.Rejected) as e:
        print(f"멈춤: {e}")
        return 1
    except SystemExit as e:       # SQL 을 만드는 도구가 내용이 틀렸다고 멈춘 경우
        print(f"멈춤: {e}")
        return 1
    except Exception as e:        # 자세한 내용에는 접속 정보가 섞일 수 있어 종류만 찍는다
        print(f"멈춤: 예상하지 못한 오류({type(e).__name__})")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
