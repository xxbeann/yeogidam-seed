"""클라우드에서 운영에 닿는 도구. AWS Systems Manager 로 서버의 정해진 명령 네 개만 부른다.

사용(data-migration/에서):
  python3 batch/make_read.py --round 2026-12-27      # 기준값을 정한다(지금과 같다. 붙여 넣을 글은 쓰지 않는다)
  python3 batch/cloud_run.py read --round 2026-12-27    # 운영을 읽어 work/read/<읽기 폴더>/out 에 푼다 → build_exports.py 로 이어 간다
  python3 batch/make_place_photos.py --round 2026-12-27   # 새 카카오 장소의 대표 사진을 받아 줄인다(check 앞)
  python3 batch/cloud_run.py check --round 2026-12-27   # seed 결과를 내용으로 만들어 보내고 확인만 한다
  python3 batch/cloud_run.py apply --round 2026-12-27   # 대표 사진을 S3 에 올리고, 방금 확인한 내용을 넣고, 넣은 뒤 확인을 after.txt 에 남긴다 → make_records.py
  python3 batch/cloud_run.py result --round 2026-12-27  # apply 의 응답을 놓쳤을 때 서버에 남은 결과를 다시 받는다

운영에 보내는 것은 「이 게시물에 이 장소」라는 내용뿐이고 SQL 은 서버가 만든다. 표지 사진 고치기(make_cover_fix.py, make_meta_fix.py)는
서버에 사진 파일을 보내야 해서 여기서 하지 않는다.
환경 변수: YEOGIDAM_INSTANCE_ID(운영 앱 서버), AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_REGION(없으면 ap-northeast-2).
boto3 가 필요하다(pip install boto3).
"""
import argparse
import base64
import datetime as dt
import glob
import gzip
import hashlib
import json
import lzma
import os
import re
import subprocess
import sys
import time

import decode_read
import make_batch
import make_place_photos as mpp
import make_read
import make_ssm_bundle
import roundlib as rl

sys.path.insert(0, os.path.join(rl.DM, "server"))
import content as ct  # noqa: E402

PART_CHARS = 20000
WAIT = {"read": 330, "check": 630, "apply": 1830, "result": 90}


def send(command, params):
    """명령 하나를 보내고 (성공했는지, 출력)을 돌려준다."""
    local = os.environ.get("YEOGIDAM_GATE_LOCAL")
    if local:       # 연습용: AWS 대신 이 프로그램이 같은 문서를 읽어 돌린다
        r = subprocess.run([local, command, json.dumps(params)], capture_output=True, text=True)
        return r.returncode == 0, r.stdout
    try:
        import boto3
    except ImportError:
        raise SystemExit("boto3 가 없습니다. pip install boto3 로 설치합니다.")
    server = os.environ.get("YEOGIDAM_INSTANCE_ID")
    if not server:
        raise SystemExit("환경 변수 YEOGIDAM_INSTANCE_ID 가 없습니다.")
    ssm = boto3.client("ssm", region_name=os.environ.get("AWS_REGION", "ap-northeast-2"))
    # 한 번만 보낸다. 응답을 못 받았다고 다시 보내면 넣기가 두 번 시도될 수 있다(서버도 같은 회차를 두 번 넣지 않는다).
    cid = ssm.send_command(InstanceIds=[server], DocumentName=f"yeogidam-batch-{command}",
                           Parameters={k: [str(v)] for k, v in params.items()})["Command"]["CommandId"]
    until = time.time() + WAIT[command]
    while time.time() < until:
        time.sleep(1 if command in ("result", "check") else 3)
        try:
            r = ssm.get_command_invocation(CommandId=cid, InstanceId=server)
        except ssm.exceptions.InvocationDoesNotExist:
            continue
        if r["Status"] not in ("Pending", "InProgress", "Delayed"):
            return r["Status"] == "Success", r["StandardOutputContent"]
    raise SystemExit(f"{command} 가 {WAIT[command]}초 안에 끝나지 않았습니다. 넣기였다면 다시 보내지 말고, 잠시 뒤 cloud_run.py result --round <회차> 로 넣은 결과를 받습니다.")


def call(command, params):
    ok, out = send(command, params)
    text = "\n".join(x for x in out.splitlines() if not x.startswith("gate_json: ")).strip()
    if command != "result" and text:
        print(text)
    return ok, out


def meta(out, what):
    for m in re.findall(r"^gate_json: (\{.*\})$", out, re.M):
        d = json.loads(m)
        if d["what"] == what:
            return d
    return None


def fetch(rnd, m):
    """result 로 조각을 받아 이어 붙이고 sha256 을 맞춘다."""
    text = ""
    for n in range(1, m["parts"] + 1):
        ok, out = call("result", {"round": rnd.name, "what": m["what"], "part": n})
        if not ok:
            raise SystemExit(f"{m['what']} 결과 {n}번 조각을 받지 못했습니다: {out.strip()[:200]}")
        text += out.strip()
    if hashlib.sha256(text.encode()).hexdigest() != m["sha256"]:
        raise SystemExit(f"{m['what']} 결과의 sha256 이 다릅니다. 다시 받습니다.")
    return text


def fetch_text(rnd, m, path):
    data = lzma.decompress(base64.b64decode(fetch(rnd, m)))
    rl.write_private(path, data)
    return data.decode("utf-8")


# ---- 내용 만들기 ----

KEEP = ("kakao_place_id", "name", "category", "address", "road_address", "telephone", "latitude", "longitude", "opening_hours", "menus")
KEEP_GOOGLE = ("google_place_id", "existing_place_id", "name", "category", "address", "country_code", "latitude", "longitude", "address_place")


def only(row, keys):
    return {k: row[k] for k in keys if row.get(k) not in (None, "")}


def kakao(p):
    out = only(p, KEEP)
    out["kakao_place_id"] = str(out["kakao_place_id"])
    if mpp.photo_key(out["kakao_place_id"]):
        out["photo"] = True
    for k in ("latitude", "longitude"):
        out[k] = float(out[k])
    if out.get("opening_hours"):
        out["opening_hours"] = [{"dayOfWeek": d["dayOfWeek"], "periods": [only(x, ("opensAt", "closesAt")) for x in d["periods"]]}
                                for d in out["opening_hours"]]
    if out.get("menus"):
        out["menus"] = [{"name": " ".join(m["name"].split()), "price": m.get("price")} for m in out["menus"]]
    return out


def google(p):
    return only(p, KEEP_GOOGLE)


def google_api(fetched, ids):
    keys = ("id", "name", "address", "country", "latitude", "longitude", "establishment", "category", "types")
    return {i: {k: fetched[i].get(k) for k in keys} for i in ids if i in fetched}   # 분류가 없는 장소도 있어 빈 칸(null)을 남긴다


def round_commit(rnd):
    """이번 회차의 seed 결과를 마지막으로 바꾼 커밋. 운영 기록(mg_batch)에 남아 어느 seed 로 넣었는지 찾을 때 쓴다."""
    files = [p for p in (os.path.join(make_batch.DEFAULT_ZONE, "seed_data.json"), rnd.wrong_links, rnd.place_info) if os.path.exists(p)]
    out = subprocess.run(["git", "-C", rl.SEED, "log", "-1", "--format=%h", "--", *files], capture_output=True, text=True, check=True)
    return out.stdout.strip()


def make_content(rnd, fetched):
    out = {"version": 1, "round": rnd.name, "seed_commit": round_commit(rnd), "checked_until": rl.checked_until(),
           "last_batch_id": int(rl.load_state()["lastBatchId"])}
    summary = rl.load_json(os.path.join(rnd.read_dir, "summary.json"), default={"none": True})
    out["report_media"] = sorted({r["mediaId"] for r in summary.get("reports", []) if r.get("mediaStatus") == "SUCCEEDED"})

    seed = rl.load_json(os.path.join(make_batch.DEFAULT_ZONE, "seed_data.json"))
    posts = [r for r in seed["reels"] if r.get("round", seed.get("round")) == rnd.name and (r.get("kakao_place_ids") or r.get("google_place_ids"))]
    if posts:
        ks = {str(i) for r in posts for i in r.get("kakao_place_ids") or []}
        gs = {str(i) for r in posts for i in r.get("google_place_ids") or []}
        rows = []
        for r in posts:
            row = {"shortcode": r["shortcode"], "rds_media_id": int(r["rds_media_id"])}
            for k in ("kakao_place_ids", "google_place_ids", "place_order"):
                if r.get(k):
                    row[k] = [str(x) for x in r[k]]
            row.update(only(r, ("author_username", "description")))   # 운영에 비어 있을 때만 채운다
            rows.append(row)
        out["fill"] = {"posts": rows, "places": [kakao(p) for p in {str(p["kakao_place_id"]): p for p in seed["places"]}.values() if str(p["kakao_place_id"]) in ks],
                       "google_places": [google(g) for g in seed.get("google_places") or [] if str(g["google_place_id"]) in gs],
                       "google_api": google_api(fetched, gs)}

    if os.path.exists(rnd.wrong_links):
        w = rl.load_json(rnd.wrong_links)
        items = []
        for x in w.get("items") or []:
            row = {"shortcode": x["shortcode"], "wrong_place_id": next(x[k] for k in ("wrongPlaceId", "placeId", "wrong_place_id") if k in x), "media_id": int(x["media_id"]),
                   "remove": not (x.get("correct") or x.get("correct_google"))}
            if x.get("correct"):
                row["correct"] = kakao(x["correct"])
            if x.get("correct_google"):
                row["correct_google"] = google(x["correct_google"])
            items.append(row)
        adds = []
        for x in w.get("adds") or []:
            g = x.get("google") or (x["place"] if (x.get("place") or {}).get("google_place_id") else None)
            if g:
                adds.append({"shortcode": x["shortcode"], "order": x["order"], "google": google(g)})
            elif x.get("place"):
                adds.append({"shortcode": x["shortcode"], "order": x["order"], "place": kakao(x["place"])})
        lists = [{"shortcode": x["shortcode"], "list": [only(e, ("position", "link_id", "add_kakao_id", "add_google_id")) for e in x.get("list") or []]}
                 for x in w.get("lists") or []]
        if items or adds:
            gs = {x["correct_google"]["google_place_id"] for x in items if x.get("correct_google")} | {x["google"]["google_place_id"] for x in adds if x.get("google")}
            out["relink"] = {"items": items, "adds": adds, "lists": lists, "google_api": google_api(fetched, gs)}

    if os.path.exists(rnd.place_info):
        rows = []
        for p in rl.load_json(rnd.place_info)["places"]:
            k = kakao({"kakao_place_id": p["kakaoPlaceId"], "latitude": 0, "longitude": 0, "opening_hours": p.get("opening_hours"), "menus": p.get("menus")})
            if k.get("opening_hours") or k.get("menus"):
                rows.append({"placeId": p["placeId"], "kakaoPlaceId": k["kakao_place_id"], **only(k, ("opening_hours", "menus"))})
        if rows:
            out["place_info"] = {"places": rows}
    try:
        return ct.validate(out)
    except ct.Rejected as e:
        raise SystemExit(f"보내기 전에 멈췄습니다. 내용이 정한 형식과 다릅니다: {e}")


# ---- 명령 ----

def cmd_read(rnd, args):
    params = rl.load_json(os.path.join(rnd.read_dir, "params.json"))
    codes = make_read.answer_codes(rnd)
    ok, out = call("read", {"round": rnd.name, "checkedUntil": params["checkedUntil"], "auditFrom": params["auditFrom"], "placeFrom": params["placeFrom"],
                            "reportFrom": params["reportFrom"], "answerCodes": "c:" + ",".join(codes) if codes else "-"})
    m = meta(out, "read")
    if not ok or not m:
        raise SystemExit(1)
    text = fetch(rnd, m)
    box = rl.private_dir(os.path.join(rnd.read_dir, "parts"))
    for old in glob.glob(os.path.join(box, "part-*.b64")):
        os.remove(old)
    for n, i in enumerate(range(0, len(text), decode_read.PART_CHARS)):
        rl.write_private(os.path.join(box, f"part-{n:02d}.b64"), text[i:i + decode_read.PART_CHARS])
    decode_read.unpack(rnd)


def sent_path(rnd):
    return os.path.join(rl.DM, "work", "ssm", rnd.bundle, "sent.json")


def cmd_check(rnd, args):
    fetched = rl.load_json(args.google)["places"] if args.google else {}
    c = make_content(rnd, fetched)
    print("보낼 내용: " + json.dumps(ct.sizes(c)))
    raw = json.dumps(c, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")
    text = base64.b64encode(gzip.compress(raw, compresslevel=9, mtime=0)).decode("ascii")
    sha = hashlib.sha256(text.encode()).hexdigest()
    parts = [text[i:i + PART_CHARS] for i in range(0, len(text), PART_CHARS)]
    if os.path.exists(sent_path(rnd)):
        os.remove(sent_path(rnd))
    for n, piece in enumerate(parts, 1):
        ok, out = call("check", {"round": rnd.name, "part": n, "parts": len(parts), "sha256": sha, "data": piece})
        if not ok:
            break
    m = meta(out, "check")
    if m:
        path = os.path.join(rl.DM, "work", "ssm", rnd.bundle, "check.txt")
        fetch_text(rnd, m, path)
        print(f"자세한 출력: {path}")
    if not ok:
        raise SystemExit(1)
    rl.dump_private_json(sent_path(rnd), {"round": rnd.name, "sha256": sha, "photos": sorted(ct.photo_ids(c)), "at": dt.datetime.now(rl.KST).isoformat(timespec="seconds")})


def upload_photos(ids):
    """대표 사진을 새 키로만 올린다. 이미 있는 키는 덮지 않는다(If-None-Match). 다 있는지는 서버가 넣기 전에 다시 본다."""
    files = {f"{mpp.PREFIX}{i}.webp": os.path.join(mpp.THUMBS, f"{mpp.PREFIX}{i}.webp") for i in ids}
    files = {k: p for k, p in files.items() if os.path.exists(p)}
    if not files:
        return
    local, made = os.environ.get("YEOGIDAM_GATE_LOCAL"), 0
    if not local:
        import boto3
        from botocore.exceptions import ClientError
        bucket, region = make_ssm_bundle.s3_place()
        s3 = boto3.client("s3", region_name=region)
    for key, path in sorted(files.items()):
        if local:
            subprocess.run([local, "photo", json.dumps({"key": key, "path": path})], check=True)
            made += 1
            continue
        with open(path, "rb") as f:
            try:
                s3.put_object(Bucket=bucket, Key=key, Body=f.read(), ContentType="image/webp", IfNoneMatch="*")
                made += 1
            except ClientError as e:
                if e.response["Error"]["Code"] != "PreconditionFailed":
                    raise SystemExit(f"사진을 올리지 못해 넣지 않았습니다({e.response['Error']['Code']}).")
    print(f"대표 사진 {len(files)}장: 올림 {made}, 이미 있음 {len(files) - made}")


def cmd_result(rnd, args):
    """넣기의 응답을 놓쳤을 때 서버에 남은 결과를 다시 받는다. after 가 있으면 끝까지 들어간 것이다."""
    got = []
    for what, path in result_paths(rnd):
        ok, out = call("result", {"round": rnd.name, "what": what, "part": 0})
        m = meta(out, what)
        if ok and m:
            fetch_text(rnd, m, path)
            got.append(what)
            print(f"{what}: {path}")
    print("끝까지 들어갔습니다. make_records.py 로 이어 갑니다." if "after" in got
          else "넣은 뒤 확인이 없습니다. 아직 도는 중이거나 멈춘 것입니다. apply 결과와 cloud.md 「넣다가 멈췄을 때」를 봅니다.")


def result_paths(rnd):
    box = os.path.join(rl.DM, "work", "ssm", rnd.bundle)
    return (("check", os.path.join(box, "check.txt")), ("apply", os.path.join(box, "apply.txt")), ("after", os.path.join(rnd.read_dir, "after.txt")))


def cmd_apply(rnd, args):
    sent = rl.load_json(sent_path(rnd))
    upload_photos(sent["photos"])
    ok, out = call("apply", {"round": rnd.name, "sha256": sent["sha256"]})
    for what, path in result_paths(rnd):
        m = meta(out, what)
        if m:
            fetch_text(rnd, m, path)
            print(f"{what}: {path}")
    if not ok:
        raise SystemExit(1)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("command", choices=("read", "check", "apply", "result"))
    p.add_argument("--round", required=True)
    p.add_argument("--google", help="fetch_google_places.py 가 만든 값 파일(해외 장소가 있을 때)")
    args = p.parse_args()
    {"read": cmd_read, "check": cmd_check, "apply": cmd_apply, "result": cmd_result}[args.command](rl.Round(args.round), args)


if __name__ == "__main__":
    main()
