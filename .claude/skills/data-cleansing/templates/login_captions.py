"""운영 캡션이 인스타 로그인 안내 문구로 들어간 게시물의 원본 캡션, 작성자, 첫 화면을 모은다(2026-11-29-2 회차부터).

1단계 읽기 폴더의 login_caption.tsv(media_id, shortcode, ...)에 적힌 게시물마다 seed zone 의 받은 기록(data/posts/usershare.json)과 받은 사진(media/<code>/)을 찾아
- caption_override.json: {shortcode: 원본 캡션}. 연결 감사와 영업시간 채우기 스크립트가 운영 캡션 대신 읽는다(roundcfg.load_media).
- meta_restore.json(권한 600, git 에 넣지 않는 work/ 아래): [{"media_id", "shortcode", "caption", "author", "cover_file"}]. data-migration 이 운영 캡션 되돌리기 SQL 을 만든다.
을 쓴다. 원본 캡션은 운영에 되돌릴 값이라 seed 커밋 파일에는 넣지 않는다. 받은 기록이 없는 게시물이 있으면 멈춘다.
사용: python3 login_captions.py"""
import csv, json, os, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import roundcfg as rc

def _read_dir():
    """1단계 읽기 폴더(work/read/<이름>/)를 summary.json 의 round 로 찾는다(이름이 ex1129_2, ex1130 처럼 회차마다 다르다)."""
    for d in sorted((rc.DM / "work" / "read").glob("*/summary.json")):
        try:
            if json.loads(d.read_text(encoding="utf-8")).get("round") == rc.ROUND:
                return d.parent
        except ValueError:
            continue
    return rc.DM / "work" / "read" / f"ex{rc.TAG}"


READ = _read_dir()
ZONES = ["_rdsfailed", "_linkaudit", "_usershare", "_userpartial", "_expo"]
if not (READ / "login_caption.tsv").exists():
    raise SystemExit(f"{READ / 'login_caption.tsv'} 이 없습니다. 1단계 읽기가 로그인 문구 캡션 목록을 만들지 않았으면 이 스크립트는 돌리지 않아도 됩니다.")
rows = list(csv.DictReader(open(READ / "login_caption.tsv", encoding="utf-8"), delimiter="\t"))

found = {}
for z in ZONES:
    p = rc.SEED / "zones" / z / "data" / "posts" / "usershare.json"
    if not p.exists():
        continue
    for r in json.loads(p.read_text(encoding="utf-8")):
        code = r.get("code")
        if code and code not in found and r.get("caption") is not None:
            found[code] = (z, r)


def cover_of(z, code):
    d = rc.SEED / "zones" / z / "media" / code
    for name in ("cover.jpg", "slide_00.jpg", "0.jpg"):
        if (d / name).exists():
            return str((d / name).relative_to(rc.ROOT))
    return None


override, restore, missing = {}, [], []
for row in rows:
    code = row["shortcode"]
    if code not in found:
        missing.append(code)
        continue
    z, r = found[code]
    cap = r["caption"] or ""
    if rc.LOGIN_CAPTION_MARK in cap:
        missing.append(f"{code}(받은 캡션도 로그인 문구)")
        continue
    override[code] = cap
    restore.append({"media_id": int(row["media_id"]), "shortcode": code, "caption": cap,
                    "author": (r.get("handle") or "").lower() or None, "cover_file": cover_of(z, code), "zone": z})
if missing:
    raise SystemExit("받은 기록이 없는 게시물: " + ", ".join(missing))

(HERE / "caption_override.json").write_text(json.dumps(override, ensure_ascii=False, indent=1), encoding="utf-8")
os.chmod(HERE / "caption_override.json", 0o600)
out = HERE / "meta_restore.json"
fd = os.open(out, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
with os.fdopen(fd, "w", encoding="utf-8") as f:
    json.dump(restore, f, ensure_ascii=False, indent=1)
os.chmod(out, 0o600)
print(f"게시물 {len(rows)}, 원본 캡션 {len(override)}, 빈 캡션 {sum(1 for x in restore if not x['caption'])}, "
      f"작성자 없음 {sum(1 for x in restore if not x['author'])}, 첫 화면 없음 {[x['shortcode'] for x in restore if not x['cover_file']]}")
