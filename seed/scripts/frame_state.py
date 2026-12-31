"""영상 게시물의 프레임을 끝까지 뽑았는지 글마다 media/<code>/frames.json 에 적고 읽는다(2026-12-31).
usershare_frames.py 가 적고, 회차 도구 collect.py(성공 게시물)와 rds_round.py chunk(실패 게시물)가 missing() 으로 읽어 사진을 볼 에이전트에게 알린다.
꼴: {"video": {"problem": "", "secs": 142, "every": 2, "n": 72, "raw": 72}, "slide_09": {...}}. problem 이 비어 있으면 끝까지 뽑은 것이다."""
import json, os, re
OLD = {2: 45, 3: 10}   # 2026-12-31 까지는 영상 45장(90초), 캐러셀 영상 10장(30초)에서 멈췄다. 기록이 없는데 장수가 꼭 이만큼이면 뒤가 잘렸을 수 있다
def name(prefix): return prefix.rstrip("_") or "video"
def videos(p):   # 영상 칸마다 (파일 이름 앞부분, 주소, 간격 초)
    v = [("", p.get("video_url"), 2)] if p.get("media_type") == 2 else []
    return v + [(f"slide_{k:02d}_", s["video_url"], 3) for k, s in enumerate(p.get("carousel") or []) if (s or {}).get("video_url")]
def taken(d, prefix):   # 이 스크립트가 뽑은 프레임만. 사람이 더한 f66s_01.jpg 같은 것은 세지 않는다
    return sorted(f for f in d.glob(f"{prefix}f*.jpg") if re.fullmatch(re.escape(prefix) + r"f\d+\.jpg", f.name)) if d.exists() else []
def load(d):   # 없거나 깨졌으면 빈 기록으로 본다
    try: return json.loads((d / "frames.json").read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError): return {}
def save(d, st):   # 쓰다가 꺼져도 깨지지 않게 다 쓴 뒤 이름을 바꾼다
    t = d / ".frames.json.tmp"; t.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8"); os.replace(t, d / "frames.json")
def problem(d, prefix, every, st):   # 끝까지 뽑았으면 빈 글자
    n = len(taken(d, prefix)); e = st.get(name(prefix))
    if not n: return (e or {}).get("problem") or "장면 없음"
    return e["problem"] if e else (f"앞부분만 뽑았을 수 있음({n}장)" if n == OLD[every] else "")
def missing(p, d):   # {"video": "까닭"}. 비어 있으면 모든 영상을 끝까지 뽑은 글이다
    st = load(d); return {name(x): why for x, _, every in videos(p or {}) if (why := problem(d, x, every, st))}
