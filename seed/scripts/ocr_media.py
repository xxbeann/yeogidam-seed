"""needs_media 게시물의 판독용 이미지를 Apple Vision OCR(scripts/ocr/ocr)로 읽어 data/ocr{suffix}/<code>.json 에 글자 줄을 저장한다.
이미지 판독 에이전트가 메모리 부족으로 멈출 때, 글자만 뽑아 텍스트 파싱 에이전트에 넘기기 위한 대안 경로.
사용: python3 scripts/ocr_media.py --zone busan --round 01-shared [--list data/needs_media_x.json] [--min-conf 0.3]
"""
import json, subprocess, glob, pathlib
from zonelib import ctx_from_args, SEED_ROOT
def extra(ap): ap.add_argument("--list"); ap.add_argument("--min-conf", type=float, default=0.3)
ctx, a = ctx_from_args(extra)
OCR = SEED_ROOT / "scripts" / "ocr" / "ocr"
targets = json.load(open(a.list if a.list else ctx.d("needs_media")))
out_dir = ctx.ddir("ocr"); out_dir.mkdir(parents=True, exist_ok=True)
def key(p):
    n = pathlib.Path(p).stem
    return (0 if n == "cover" else 1 if n.startswith("slide") else 2 if n == "0" else 3, n)
done = 0
for t in targets:
    code = t["code"]; dst = out_dir / f"{code}.json"
    if dst.exists(): continue
    files = sorted(glob.glob(str(ctx.media / code / "*.jpg")), key=key)
    if not files: json.dump({"code": code, "images": []}, open(dst, "w")); continue
    res = subprocess.run([str(OCR)] + files, capture_output=True, text=True)
    images = []
    for line in res.stdout.splitlines():
        try: d = json.loads(line)
        except Exception: continue
        lines = [l["text"] for l in d["lines"] if l.get("conf", 0) >= a.min_conf]
        images.append({"file": pathlib.Path(d["file"]).name, "lines": lines})
    json.dump({"code": code, "handle": t["handle"], "images": images}, open(dst, "w"), ensure_ascii=False, indent=1)
    done += 1; print(code, len(files), "images", sum(len(i["lines"]) for i in images), "lines", flush=True)
print("DONE", done)
