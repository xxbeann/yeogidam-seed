"""계정 레지스트리 문서 생성. accounts.csv(포함 계정)와 data/candidates-*.csv(제외 계정 포함 전체 후보)에서 zones/<zone>/계정-레지스트리.md 를 만든다.
사용: python3 scripts/registry_md.py --zone busan
순서는 적재완료 → tier A → B → C → D, 묶음 안에서는 팔로워 순(accounts.csv 의 order 와 같다).
"""
import csv, glob, json, datetime, collections, pathlib
from zonelib import ctx_from_args
ctx, a = ctx_from_args(need_round=False)
zd = ctx.zone_dir; zj = ctx.zone; today = datetime.date.today().isoformat()
acc = list(csv.DictReader(open(zd / "accounts.csv")))
cands = []
for f in sorted(glob.glob(str(zd / "data" / "candidates-*.csv"))): cands += list(csv.DictReader(open(f)))
exc = [c for c in cands if c["decision"] == "제외"]
rate = {}
for f in sorted(glob.glob(str(zd / "data" / "post_rate-*.csv"))): rate.update({r["handle"]: r for r in csv.DictReader(open(f))})
reg = zj.get("registry", {})
def k(n):
    n = int(n or 0); return f"{n/1000:.0f}K" if n >= 10000 else f"{n/1000:.1f}K" if n >= 1000 else str(n)
done = [x for x in acc if x.get("collect_status", "").startswith(("적재완료", "수집완료"))]
wait = [x for x in acc if x not in done]
L = [f"# {zj['name']} 시드 계정 레지스트리 ({today} 갱신, scripts/registry_md.py 가 생성)\n",
     f"순서는 적재완료 계정, tier A, tier B, tier C, tier D이고 각 묶음 안에서는 팔로워 순이다. 원본은 accounts.csv(order 컬럼이 이 순서)이고, 판정을 붙인 전체 후보는 data/candidates-*.csv, 회차별 결과는 collection-log.md에 있다. 적재완료 계정은 {zj.get('refresh_days', 7)}일마다 증분 갱신한다(adr-seed-account-collection.md 결정 7).\n"]
if reg.get("method"): L += ["## 후보를 모은 방법\n", reg["method"], ""]
L += ["## 전용과 광역\n", "| 구분 | 판정 기준 | 수집할 때 |", "|---|---|---|",
      f"| 전용 | {reg.get('exclusive_def', '소개글에 이 zone 안의 지역만 있다')} | {reg.get('exclusive_collect', '게시물을 전부 긁어도 zone 안 장소가 나온다')} |",
      f"| 광역 | {reg.get('wide_def', '소개글에 zone 밖 지역이 명시돼 있다')} | {reg.get('wide_collect', '게시물을 긁은 뒤 카카오 확정 주소로 zone 밖 장소를 걸러낸다')} |", "",
      "## tier\n", "| tier | 팔로워 구간 |", "|---|---|", "| A | 5만 이상 |", "| B | 2만 이상 5만 미만 |", "| C | 5천 이상 2만 미만 |", "| D | 5천 미만 |", ""]
if done:
    L += [f"## 적재완료 ({len(done)}개)\n", "| 순서 | handle | 팔로워 | tier | 전용/광역 | 회차 | 마지막 수집 | 시드 릴스(누적) | 시드 장소 |", "|---|---|---|---|---|---|---|---|---|"]
    for x in done: L.append(f"| {x['order']} | {x['handle']} | {k(x['followers'])} | {x['tier']} | {x['exclusivity']} | {x['batch']} | {x['collected_at']} | {x['reels_seeded']} | {x['places_seeded']} |")
    L.append("")
for t in "ABCD":
    rows = [x for x in wait if x["tier"] == t]
    if not rows: continue
    hdr = "| 순서 | handle | 팔로워 | 전용/광역 | 게시물 | 12개월 추정 | 실사용자 공유 | 출처 | 비고 |" if rate else "| 순서 | handle | 팔로워 | 전용/광역 | 게시물 | 실사용자 공유 | 출처 | 비고 |"
    L += [f"## tier {t} 대기 ({len(rows)}개)\n", hdr, "|---" * (9 if rate else 8) + "|"]
    for x in rows:
        desc = (x['display_name'] + ('. ' + x['note'] if x['note'] else '')).replace('|', '\\|')
        est = f" {int(rate[x['handle']]['est_posts_12m']):,} |" if rate and x['handle'] in rate else (" |" if rate else "")
        L.append(f"| {x['order']} | {x['handle']} | {k(x['followers'])} | {x['exclusivity']} | {int(x['posts'] or 0):,} |{est} {x['db_shares'] if x['db_shares'] not in ('', '0') else ''} | {x['source']} | {desc} |")
    L.append("")
if exc:
    groups = collections.OrderedDict()
    for c in exc: groups.setdefault(c["note"].split(":")[0], []).append(c)
    L.append(f"## 제외한 계정 ({len(exc)}개)\n")
    labels = {"타지역": "타지역 중심(울산·창원·김해·양산·경주·대구·서울 등, 해당 zone 을 만들 때 재활용)", "업체": "식당·카페·빵집·술집·숙소 업체 계정", "업주": "업주 개인 계정(본인 가게 홍보가 섞임)", "비음식": "음식과 무관(부동산·뷰티·행사·여행사 등)", "기관": "지자체·공공기관", "언론": "언론", "마케팅": "계정활성화·상위노출 대행", "무관": "주제 무관", "소규모": "게시물 0개거나 팔로워 300명 미만", "보류": "보류(지역 미표기, 확인 후 편입 가능)", "업체(미확인)": "업체로 보이나 미확인"}
    for g, rows in groups.items():
        rows.sort(key=lambda c: -int(c["followers"] or 0))
        if g in ("타지역", "보류", "업주"):
            L.append(f"- **{labels.get(g, g)}**: " + ", ".join(f"{c['handle']}({k(c['followers'])}, {c['note'].split(':', 1)[1] if ':' in c['note'] else c['note']})" for c in rows))
        else:
            L.append(f"- **{labels.get(g, g)}**: " + ", ".join(f"{c['handle']}({k(c['followers'])})" for c in rows))
    L.append("")
if rate: L += ["## 게시 속도 실측\n", f"data/post_rate-*.csv 에 있다. 계정마다 피드 첫 페이지 33개의 날짜로 하루 게시 수를 재고, 고정 게시물과 오래된 이상치를 뺀 뒤 12개월 창에 곱해 추정했다(전체 게시물 수를 넘지 않게 자르고, 33개가 모두 1년 안이 아니면 1년 안 개수를 그대로 쓴다). 최근 33개로 외삽한 값이라 몰아서 올리는 계정은 실제와 다를 수 있고, 정확한 수는 채집 뒤에 나온다.", ""]
if reg.get("next"): L += ["## 다음 단계\n", reg["next"], ""]
(zd / "계정-레지스트리.md").write_text("\n".join(L))
print(f"{zd.name}: 포함 {len(acc)} (적재완료 {len(done)}), 제외 {len(exc)}")
