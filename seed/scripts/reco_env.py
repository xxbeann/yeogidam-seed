"""reco_*.py 가 함께 쓰는 zone 과 회차 이름. 기본은 2차 시드 첫 회차(_reco, reco-1224)이고, 다른 회차는 환경 변수로 바꾼다.
사용 (seed/ 에서): RECO_ZONE=_reco2 RECO_ROUND=reco2-1225 python3 scripts/reco_check.py all"""
import os, pathlib
RZ = os.environ.get("RECO_ZONE", "_reco"); RR = os.environ.get("RECO_ROUND", "reco-1224")
KEYD = pathlib.Path.home() / ".cache" / ("yeogidam-reco" if RZ == "_reco" else f"yeogidam-reco{RZ}"); KEYD.mkdir(parents=True, exist_ok=True)   # 일부러 섞은 칸의 정답표(저장소 밖)
def bundle(data):   # 채집한 원본(data/feed-bundle-<날짜>.json, git 제외). 다시 받은 계정만 담은 feed-bundle-redo.json 은 세지 않는다
    f = sorted(pathlib.Path(data).glob("feed-bundle-[0-9]*.json"))
    if not f: raise SystemExit(f"채집한 원본이 없다: {data}/feed-bundle-<날짜>.json. 채집한 노트북에서 돌린다.")
    return f[0]
