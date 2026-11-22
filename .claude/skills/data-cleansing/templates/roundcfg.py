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
MMDD = YMD[4:]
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
RDS_SUFFIX = MMDD + (f"-{SEQ}" if SEQ > 1 else "")   # rdsfailed data 파일 꼬리(review_decisions_1122.json, place_info_1122.json)


def git_show(path, commit=None):
    """회차를 시작할 때의 커밋(round.json base_commit)에 있던 seed 파일을 읽는다(다시 돌려도 기록이 겹치지 않게)."""
    commit = commit or CFG["base_commit"]
    out = subprocess.run(["git", "-C", str(ROOT), "show", f"{commit}:{path}"], capture_output=True, text=True, check=True)
    return out.stdout
