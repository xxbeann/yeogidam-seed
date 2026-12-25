"""시드 파일을 다시 조립할 때 이미 넣은 글을 잃지 않게 막는다.
운영에 넣은 회차의 사진 원본(zones/*/media)은 2026-12-26 에 지웠다. 표지 파일이 없으면 글을 빼거나 표지 칸을 비우던 조립 스크립트가 빈 목록을 쓰지 않도록,
앞서 만든 seed_data.json 에 있던 글은 적혀 있던 표지 경로를 그대로 쓰고, 글이 크게 줄면 저장하지 않고 멈춘다. 정말 줄여야 하면 SEED_ALLOW_SHRINK=1 로 돌린다."""
import json, os, pathlib
def old_thumbs(path):   # {shortcode: 앞서 적은 표지 경로}
    p = pathlib.Path(path); return {r["shortcode"]: r.get("thumbnail_file") for r in json.load(open(p))["reels"]} if p.exists() else {}
def check(path, n):   # 앞선 파일보다 글이 10% 넘게 줄면 멈춘다
    b = len(old_thumbs(path))
    if b and n < b * 0.9 and os.environ.get("SEED_ALLOW_SHRINK") != "1": raise SystemExit(f"멈춤: 글이 {b}개에서 {n}개로 줄어 {path} 를 덮지 않았다. 까닭을 확인하고, 줄이는 것이 맞으면 SEED_ALLOW_SHRINK=1 로 돌린다.")
