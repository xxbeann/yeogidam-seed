"""배치 작업(데이터 클렌징) 회차 도구가 함께 쓰는 이름 규칙, 경로, 상태 파일 읽기.

회차(round)는 seed 회차 이름과 같다. 하루 첫 회차는 「2026-11-22」, 같은 날 두 번째 회차는 「2026-11-22-2」다.
이름 규칙은 지난 회차 기록과 맞췄다.
  읽기 폴더          ex1122, ex1122_2                (data-migration/work/read/ 아래, 서버 ~/yeogidam-migration/ 아래)
  내보내기 꼬리표    1122_1, 1122_2                  (work/failed_<꼬리표>/, work/link_audit_<꼬리표>/, work/place_details_<꼬리표>/)
  고치기 이름        relink_linkaudit_20261122, relink_linkaudit_20261122_2, place-info-20261122, place-info-20261122-2,
                     cover_20261122, cover_20261122_2, meta_20261122, meta_20261122_2
  넣기 묶음          batch_20261122, batch_20261122_2
  seed 파일          wrong_links_20261122.json, wrong_links_20261122-2.json, place_info_20261122.json, place_info_20261122_2.json
"""
import datetime as dt
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
DM = os.path.dirname(HERE)                       # data-migration/
REPO = os.path.dirname(DM)                       # 저장소 뿌리
SEED = os.path.join(REPO, "seed")
# DM_WORK 는 읽기 폴더(read/)와 내보내기 폴더(failed_, link_audit_, place_details_)만 옮긴다. batch/, ssm/, seedwork/, thumbs/ 는
# 늘 data-migration/work/ 에 쓰므로, 회차를 통째로 시험할 때는 저장소를 따로 받은 작업 폴더(git worktree)에서 돌린다.
WORK = os.environ.get("DM_WORK") or os.path.join(DM, "work")
STATE = os.path.join(HERE, "round_state.json")
CHECKED = os.path.join(SEED, "zones", "_review", "failed_posts_checked.json")
AUDIT_CP = os.path.join(SEED, "zones", "_linkaudit", "checkpoint.json")
RDS_FAILED = os.path.join(SEED, "zones", "_review", "rds_failed.tsv")
ROUND_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})(?:-(\d+))?$")
KST = dt.timezone(dt.timedelta(hours=9))


class Round:
    """회차 이름 하나에서 나오는 폴더와 파일 이름."""

    def __init__(self, name):
        m = ROUND_RE.match(name or "")
        if not m:
            raise SystemExit(f"회차 이름은 2026-11-22 이나 2026-11-22-2 꼴이어야 합니다: {name!r}")
        y, mo, d, n = m.groups()
        self.name = name
        self.date = dt.date(int(y), int(mo), int(d))
        self.seq = int(n) if n else 1
        self.mmdd = f"{mo}{d}"
        self.ymd = f"{y}{mo}{d}"
        suffix = f"_{self.seq}" if self.seq > 1 else ""
        self.read_name = f"ex{self.mmdd}{suffix}"
        self.tag = f"{self.mmdd}_{self.seq}"
        self.relink_fix = f"relink_linkaudit_{self.ymd}{suffix}"
        self.place_info_fix = f"place-info-{self.ymd}" + (f"-{self.seq}" if self.seq > 1 else "")
        self.cover_fix = f"cover_{self.ymd}{suffix}"
        self.meta_fix = f"meta_{self.ymd}{suffix}"
        self.bundle = f"batch_{self.ymd}{suffix}"
        self.wrong_links = os.path.join(SEED, "zones", "_linkaudit", f"wrong_links_{self.ymd}" + (f"-{self.seq}" if self.seq > 1 else "") + ".json")
        self.place_info = os.path.join(SEED, "zones", "_placeinfo", f"place_info_{self.ymd}{suffix}.json")
        self.read_dir = os.path.join(WORK, "read", self.read_name)
        self.failed_dir = os.path.join(WORK, f"failed_{self.tag}")
        self.audit_dir = os.path.join(WORK, f"link_audit_{self.tag}")
        self.pd_dir = os.path.join(WORK, f"place_details_{self.tag}")
        self.answers = os.path.join(WORK, f"answers_{self.tag}", "answers.json")            # ask_discord.py take
        self.answers_now = os.path.join(WORK, f"answers_{self.tag}", "current.json")        # build_exports.py

    def kst_label(self):
        return f"{self.date.month}/{self.date.day}"


def load_json(path, default=None):
    if not os.path.exists(path):
        if default is not None:
            return default
        raise SystemExit(f"파일이 없습니다: {path}")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def load_state():
    return load_json(STATE)


def save_state(state):
    text = json.dumps(state, ensure_ascii=False, indent=1) + "\n"
    with open(STATE, "w", encoding="utf-8") as f:
        f.write(text)


# 넣은 뒤 세션이 끊기면 work/(커밋하지 않음)가 사라져 기록을 이어 갈 수 없다. make_records.py 가 쓰는 값만 잠금(inProgress.resume)에 담아 커밋한다.
# 회원 정보, 캡션, 제보 내용은 담지 않는다.
RESUME_KEYS = ("snapshotUtc", "checkedUntilBefore", "nextPlaceFrom", "nextReportFrom", "failedMedia", "failedShares", "failedIdsNotInSeed")


def round_numbers(rnd):
    """이번 회차의 연결 감사와 장소 채우기 차수(new_round.py 가 만든 round.json). 없으면 빈 값."""
    cfg = load_json(os.path.join(WORK, "seedwork", rnd.name, "round.json"), default={"none": True})
    return {"auditNo": cfg.get("linkaudit", {}).get("audit_no"), "placeInfoNo": cfg.get("placeinfo", {}).get("info_no")}


def resume_values(summary, rnd):
    return {**{k: summary.get(k) for k in RESUME_KEYS}, "newFailedCount": len(summary.get("newFailed") or []), **round_numbers(rnd)}


def round_values(rnd, state):
    """기록에 쓸 값. 이 컴퓨터의 summary.json 을 먼저 쓰고, 없으면 잠금에 담아 둔 값을 쓴다."""
    path = os.path.join(rnd.read_dir, "summary.json")
    if os.path.exists(path):
        return resume_values(load_json(path), rnd)
    cur = state.get("inProgress") or {}
    if cur.get("round") == rnd.name and cur.get("resume"):
        print("summary.json 이 없어 round_state.json 의 잠금에 담아 둔 값으로 이어서 기록합니다.")
        return cur["resume"]
    raise SystemExit(f"파일이 없습니다: {path} (잠금에 담아 둔 값도 없습니다)")


def private_dir(path):
    os.makedirs(path, mode=0o700, exist_ok=True)
    os.chmod(path, 0o700)
    return path


def write_private(path, data, mode=0o600):
    """개인 정보가 들어갈 수 있는 파일은 주인만 읽게 쓴다(덤프, 캡션, 운영 읽기 결과)."""
    private_dir(os.path.dirname(path))
    if isinstance(data, str):
        data = data.encode("utf-8")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode)
    with os.fdopen(fd, "wb") as f:
        f.write(data)
    os.chmod(path, mode)


def dump_private_json(path, obj):
    write_private(path, json.dumps(obj, ensure_ascii=False, indent=1))


def checked_until():
    return load_json(CHECKED)["checked_until"]


def audit_from():
    return int(load_json(AUDIT_CP)["maxMediaPlacesId"])


def rds_failed_ids():
    with open(RDS_FAILED, encoding="utf-8") as f:
        rows = f.read().splitlines()
    head = rows[0].split("\t")
    col = head.index("media_id")
    return sorted(int(r.split("\t")[col]) for r in rows[1:] if r.strip())


def utc_to_kst(text):
    """'2026-11-22 02:32:11.527170'(UTC) -> datetime(KST)."""
    base = text.split(".")[0]
    return dt.datetime.strptime(base, "%Y-%m-%d %H:%M:%S").replace(tzinfo=dt.timezone.utc).astimezone(KST)
