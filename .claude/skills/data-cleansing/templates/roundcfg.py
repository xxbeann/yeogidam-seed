"""seed 단계 본보기 스크립트가 함께 쓰는 회차 설정과 경로.

회차 작업 폴더는 data-migration/work/seedwork/<회차>/ 이다(개인 정보가 든 작업 파일이라 git 에 넣지 않는 work/ 아래).
scripts/new_round.py 가 이 폴더에 round.json 과 본보기(linkaudit/, placeinfo/, rdsfailed/)를 복사해 두면,
각 스크립트는 자기 위치에서 저장소 뿌리를 찾고 round.json 을 읽는다. 회차마다 바뀌는 값(제보 게시물, 사진까지 볼 연결,
사용자 결정, 결과 파일의 설명 글)은 스크립트가 아니라 round.json 과 decisions.json 에 적는다.
"""
import json
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent            # seedwork/<회차>/


def _root():
    for d in [HERE, *HERE.parents]:
        if (d / "data-migration").is_dir() and (d / "seed").is_dir():
            return d
    raise SystemExit("저장소 뿌리(data-migration/ 과 seed/ 가 함께 있는 폴더)를 찾지 못했습니다.")


ROOT = _root()
SEED = ROOT / "seed"
DM = ROOT / "data-migration"
CFG = json.loads((HERE / "round.json").read_text(encoding="utf-8"))
ROUND = CFG["round"]
TAG = CFG["tag"]                                  # 1122_1
SEQ = int(CFG.get("seq", 1))
YMD = CFG["ymd"]                                  # 20261122
WORK_AUDIT = DM / "work" / f"link_audit_{TAG}"
WORK_PD = DM / "work" / f"place_details_{TAG}"
WORK_FAILED = DM / "work" / f"failed_{TAG}"
LINKAUDIT = SEED / "zones" / "_linkaudit"
PLACEINFO = SEED / "zones" / "_placeinfo"
RDSFAILED = SEED / "zones" / "_rdsfailed"
WRONG_NAME = f"wrong_links_{YMD}" + (f"-{SEQ}" if SEQ > 1 else "") + ".json"
REVIEW_NAME = f"link_review_{YMD}" + (f"-{SEQ}" if SEQ > 1 else "") + ".json"
AMBIG_NAME = f"ambiguous_links_{YMD}" + (f"-{SEQ}" if SEQ > 1 else "") + ".json"
PLACE_INFO_NAME = f"place_info_{YMD}" + (f"_{SEQ}" if SEQ > 1 else "") + ".json"
RDS_SUFFIX = YMD + (f"-{SEQ}" if SEQ > 1 else "")   # rdsfailed data 파일 꼬리(review_decisions_20270103.json, place_info_20270103.json). 해를 빼면 1월 파일이 12월 파일보다 앞에 읽혀 진다(seed/scripts/decision_files.py). 2026-12-26 회차까지는 월일만 썼다


def git_show(path, commit=None):
    """회차를 시작할 때의 커밋(round.json base_commit)에 있던 seed 파일을 읽는다(다시 돌려도 기록이 겹치지 않게)."""
    commit = commit or CFG["base_commit"]
    out = subprocess.run(["git", "-C", str(ROOT), "show", f"{commit}:{path}"], capture_output=True, text=True, check=True)
    return out.stdout


# 2026-11-29 15:01 KST 부터 운영 서버에서 인스타 게시물 페이지가 로그인 페이지로 돌려져, 앱이 로그인 안내 문구를 캡션으로 저장한 게시물이 생겼다.
# 검사와 영업시간 채우기는 운영 캡션 대신 노트북에서 받은 원본 캡션으로 한다(login_captions.py 가 caption_override.json 을 쓴다).
LOGIN_CAPTION_MARK = "Instagram을 다시 방문해주셔서 감사합니다"
CAPTION_OVERRIDE = HERE / "caption_override.json"


def load_media(path):
    """1단계가 읽은 media.json 을 읽고, 운영 캡션이 로그인 안내 문구인 게시물은 caption_override.json({shortcode: 원본 캡션})의 캡션으로 바꾼다."""
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    ov = json.loads(CAPTION_OVERRIDE.read_text(encoding="utf-8")) if CAPTION_OVERRIDE.exists() else {}
    for m in d.get("media", []):
        if m.get("shortcode") in ov:
            m["opsCaption"] = m.get("caption")
            m["caption"] = ov[m["shortcode"]]
        elif LOGIN_CAPTION_MARK in (m.get("caption") or ""):
            raise SystemExit(f"{m.get('shortcode')}: 운영 캡션이 로그인 안내 문구인데 caption_override.json 에 원본 캡션이 없습니다(login_captions.py 를 먼저 돌린다).")
    return d
