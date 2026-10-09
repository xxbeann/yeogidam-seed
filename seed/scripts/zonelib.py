"""zone·round 공용 헬퍼. 모든 스크립트는 `--zone <id> --round <id>` 로 대상을 받는다.
디렉터리 규칙:
  seed/zones/<zone>/zone.json            지역 설정(중심 좌표, 주소 규칙, 상권 용어, 장소 키에 붙일 시, 군, 구 토큰 region_terms)
  seed/zones/<zone>/accounts.csv         계정 레지스트리
  seed/zones/<zone>/data/                피드 원본, 청크, 파싱 결과, kakao_resolved.json, 감사 파일 (회차 접미사로 구분)
  seed/zones/<zone>/media/<code>/        게시물 이미지·프레임
  seed/zones/<zone>/rounds/<round>/      round.json, seed_data.json, csv 3종, 로그
"""
import json, pathlib, argparse, re

SEED_ROOT = pathlib.Path(__file__).resolve().parent.parent

def parse_args(extra=None, need_round=True):
    ap = argparse.ArgumentParser()
    ap.add_argument("--zone", required=True, help="zones/ 아래 폴더 이름 (예: gwangju)")
    ap.add_argument("--round", required=need_round, help="rounds/ 아래 폴더 이름 (예: 03-tierB-refresh)")
    if extra: extra(ap)
    return ap.parse_args()

class Ctx:
    def __init__(self, zone_id, round_id=None):
        self.zone_id = zone_id
        self.zone_dir = SEED_ROOT / "zones" / zone_id
        self.zone = json.load(open(self.zone_dir / "zone.json"))
        self.data = self.zone_dir / "data"
        self.media = self.zone_dir / "media"
        self.round_id = round_id
        if round_id:
            self.round_dir = self.zone_dir / "rounds" / round_id
            self.round_dir.mkdir(parents=True, exist_ok=True)
            rj = self.round_dir / "round.json"
            self.round = json.load(open(rj)) if rj.exists() else {"round_id": round_id, "suffix": f"_{round_id}"}
            self.suffix = self.round.get("suffix", f"_{round_id}")
    # data/ 안의 회차별 파일 이름
    def d(self, base, ext="json"):   # 예: d("place_registry") → data/place_registry_round3.json
        return self.data / f"{base}{self.suffix}.{ext}"
    def ddir(self, base):            # 예: ddir("chunks") → data/chunks_round3/
        return self.data / f"{base}{self.suffix}"
    def resolved_path(self): return self.data / "kakao_resolved.json"
    def load_resolved(self):
        p = self.resolved_path(); return json.load(open(p)) if p.exists() else {}
    def save_resolved(self, res): json.dump(res, open(self.resolved_path(), "w"), ensure_ascii=False, indent=1)
    def load_posts(self):
        """code → 게시물. data/posts/*.json(로컬 누적, git 제외)과 이 회차 번들 data/feed-bundle{suffix}.json 을 합친다.
        클라우드 세션에는 posts/ 가 없으므로 회차 번들만으로도 이미지 URL 을 찾을 수 있게 한다."""
        posts = {}
        for f in (self.data / "posts").glob("*.json"):
            for p in json.load(open(f)): posts[p["code"]] = {**p, "handle": f.stem}
        b = self.data / f"feed-bundle{getattr(self, 'suffix', '')}.json"
        if b.exists():
            for h, arr in json.load(open(b)).items():
                for p in arr: posts.setdefault(p["code"], {**p, "handle": h})
        return posts
    def norm_addr(self, a):
        if not a: return a
        a = a.strip()
        for pat, rep in self.zone.get("address", {}).get("normalize", []): a = re.sub(pat, rep, a)
        return a
    def area_regex(self):
        terms = self.zone.get("area_terms") or []
        return re.compile("(" + "|".join(map(re.escape, terms)) + ")") if terms else None
    def region_of(self, *texts):
        """게시물 한 건의 주소, 힌트(앞에 준 것부터)에서 시, 군, 구 단위 지역 토큰을 뽑는다. zone.json 의 region_terms 에 있는 말이
        낱말 그대로이거나 시, 군, 구, 읍만 붙은 꼴("나주", "나주시", "남구", "구례읍")일 때만 인정하고("나주곰탕"은 아님), 없으면 ""."""
        terms = self.zone.get("region_terms") or []
        for t in texts:
            for tok in re.split(r"[\s(),.\-/·]+", t or ""):
                for r in terms:
                    if tok == r or (tok.startswith(r) and tok[len(r):] in ("시", "군", "구", "읍")): return r
        return ""

def place_key(name, region=""):
    """등록부와 kakao_resolved.json 의 키. 지역이 있으면 "이름 | 지역", 없으면 이름만(지역을 쓰기 전의 키와 같다)."""
    return f"{name} | {region}" if region else name
def in_region(address, region):
    """카카오 지번 주소의 토큰 하나가 지역 토큰으로 시작하면 같은 지역으로 본다("나주시"는 "나주", "남구"는 "남구")."""
    return any(t.startswith(region) for t in (address or "").split())

def ctx_from_args(extra=None, need_round=True):
    a = parse_args(extra, need_round); return Ctx(a.zone, a.round), a
