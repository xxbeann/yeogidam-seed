"""usershare_fetch.py 가 받은 게시물을 캡션 파싱 입력(시드 청크와 같은 꼴)으로 나눈다.
쓰는 것: zones/_usershare/data/chunks/chunk_NN.json, 인스타에서 열리지 않은 게시물은 data/unavailable.json(결과에서 빠진다).
사용 (seed/ 에서): python3 scripts/usershare_chunks.py [--size 60]
"""
import argparse, datetime, json, os, pathlib, shutil
ROOT = pathlib.Path(__file__).resolve().parent.parent / "zones" / os.environ.get("USERSHARE_ZONE", "_usershare")   # 다른 목록은 USERSHARE_ZONE=_userpartial 처럼 zone 을 바꿔 돌린다
ap = argparse.ArgumentParser(); ap.add_argument("--size", type=int, default=60); a = ap.parse_args()
targets = [l.split("\t") for l in (ROOT / "targets.tsv").read_text().splitlines()[1:] if l.strip()]
posts = {p["code"]: p for p in json.load(open(ROOT / "data" / "posts" / "usershare.json"))}
rows, gone = [], []
for code, status, reason, *_ in targets:
    p = posts.get(code)
    if not p or p.get("caption") is None and not p.get("image_url"):
        gone.append({"shortcode": code, "status": status, "failure_reason": reason or None, "why": "인스타 공개 페이지에서 열리지 않음(지워졌거나 비공개)"}); continue
    rows.append({"code": code, "handle": p.get("handle"), "date": datetime.date.fromtimestamp(p["taken_at"]).isoformat() if p.get("taken_at") else None,
                 "media_type": p["media_type"], "carousel_count": len(p.get("carousel") or []), "caption": p.get("caption"), "location": p.get("location"),
                 "usertags": p.get("usertags"), "coauthors": p.get("coauthors"), "app_failure_reason": reason or status})
out = ROOT / "data" / "chunks"
if out.exists(): shutil.rmtree(out)
out.mkdir(parents=True)
for i in range(0, len(rows), a.size):
    json.dump(rows[i:i + a.size], open(out / f"chunk_{i // a.size:02d}.json", "w"), ensure_ascii=False, indent=1)
json.dump(gone, open(ROOT / "data" / "unavailable.json", "w"), ensure_ascii=False, indent=1)
print(f"청크 {len(rows)}개 게시물 → {(len(rows) + a.size - 1) // a.size}개 파일, 인스타에서 열리지 않음 {len(gone)}")
