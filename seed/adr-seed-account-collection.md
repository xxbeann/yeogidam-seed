# ADR. 계정 기반 시드 수집

시드 데이터를 전국 단위로 미리 넣는다. 지역별 인스타그램 계정을 레지스트리로 관리하고, 그 계정의 게시물을 수집해 적재한다. 첫 대상은 광주다.

## 상황

- 군자역 1차는 해시태그 검색으로 게시물 116개를 모아 릴스 110건을 넣었다. 검색 결과는 매번 달라서 재현이 안 되고 증분 수집도 안 된다.
- 지역 키워드로 검색하면 지역 전용 맛집 계정이 검색어당 5개씩 나온다. 부산 all.about.busan 317K, 제주 all.about.jeju 298K, 광주 all.about.gwangju 212K다.
- 광주는 검색어 23개로 후보 62개를 모았고, 업체와 빈 계정을 뺀 47개를 프로필까지 확인했다(accounts.csv). 전용 29, 광역 18이다. 팔로워 5만 이상(tier A) 14개, 2만 이상 5만 미만(tier B) 15개다.
- 백엔드는 스프링으로 옮기는 중이라 새 DB 스키마가 없다. 시드 교환 형식은 군자 1차의 seed_data.json을 그대로 쓴다.
- 운영 수파베이스는 9월 8일부터 PIPELINE_VERSION 10이다. 공유 요청이 AI 없이 처리되려면 reel_extractions에 shortcode와 pipeline_version이 일치하는 COMPLETED, cacheable 행이 있어야 한다.

## 결정

1. 계정 레지스트리는 zone 단위로 둔다. 컬럼은 zone, handle, followers, exclusivity(전용 또는 광역), posts, tier, source, db_shares, status다.
2. 우선 팔로워 기준으로 전용 광역 상관없이 tier A, tier B 총 29개 계정에 대해 먼저 데이터를 모은다. 이때 우선 커버하려는 구역은 광주 전남권역으로 하였다.
3. 계정의 zone은 수집 범위와 순서를 정할 때만 쓴다. 장소의 zone은 카카오 확정 주소로 붙인다. 광역 계정이 올린 전남 장소는 버리지 않고 전남 시드로 쓴다.
4. 수집 순서는 실사용자 공유 이력이 있는 계정, tier A, tier B 순으로 한다. 같은 tier 안에서는 전용을 먼저 한다.
5. 게시물 수집 범위는 최근 12개월을 기본값으로 두되 확정하지 않는다. 가설 1과 2의 실험 결과로 정한다.
6. 요청이 어디서 처리됐는지를 served_by로 본다. 값은 SEED_HIT, SHARED_HIT, FRESH_PIPELINE, FAILED다. 어떻게 얻을지(컬럼 기록, 집계로 유도, 지표 카운터)는 정하지 않았다. 남은 결정에 둔다.

7. 적재가 끝난 계정은 7일마다 증분 수집한다. 계정마다 마지막으로 수집한 게시 시각 이후의 게시물만 받는다. 새 zone이나 새 계정은 처음 한 번만 12개월치를 받는다.

## 갱신 주기 근거 (2026-09-21 측정)

광주 17개 계정의 12개월 피드 6,819개로 게시 간격을 쟀다.

| 계정 | 12개월 게시물 | 주당 | 게시 간격 중앙값(일) | 최장 공백(일) |
|---|---|---|---|---|
| all.about.gwangju | 1,334 | 25.6 | 0.07 | 2.9 |
| sugartokiee | 531 | 10.2 | 0.80 | 2.8 |
| gwangju_food_stop | 466 | 9.0 | 0.78 | 4.9 |
| matmanbolga | 467 | 9.0 | 0.74 | 5.0 |
| hyanggu_foodie | 429 | 8.3 | 0.81 | 4.2 |
| omazing.gwangju | 405 | 7.8 | 0.88 | 4.9 |
| mukchaerin__gwangju | 388 | 7.5 | 0.84 | 6.0 |
| gwangju_nadri | 392 | 7.5 | 1.00 | 9.8 |
| bbo.log | 368 | 7.1 | 0.91 | 3.8 |
| 062mag | 358 | 6.9 | 1.00 | 2.9 |
| jiyoon_foodstory | 351 | 6.8 | 1.00 | 4.0 |
| gwangju_matzip | 306 | 5.9 | 1.00 | 4.0 |
| roadney_ | 302 | 5.9 | 0.99 | 7.0 |
| hotgwangju | 263 | 5.1 | 1.01 | 5.1 |
| gwangju_tasty | 199 | 3.9 | 1.16 | 10.9 |
| gwangju._holic | 260 | 9.6 | 0.77 | 7.0 (25주는 게시 없음) |

17개 계정이 하루 평균 18.7개, 주당 136개를 올린다. 대부분 하루에 한 개꼴이고 열흘 넘게 쉬는 계정은 없다.

사용자가 공유하는 게시물의 나이(2026년 9월 실사용 요청 134건):

| 게시 후 | 공유 비율 |
|---|---|
| 7일 이내 | 22% |
| 14일 이내 | 30% |
| 30일 이내 | 43% |
| 중앙값 | 31일 |

주기별 비용과 놓치는 비율을 같이 놓으면 다음과 같다. 놓치는 비율은 마지막 수집 이후 올라온 게시물이 공유될 비율의 평균이다.

| 주기 | 회당 새 게시물 | 시드에 없는 게시물이 공유될 비율(추정) | 회당 피드 요청 |
|---|---|---|---|
| 7일 | 약 130개 | 약 12% | 25번 안팎 |
| 14일 | 약 260개 | 약 22% | 35번 안팎 |
| 30일 | 약 560개 | 약 31% | 60번 안팎 |

7일로 정한 이유는 회당 처리량이 130개라 캡션 파싱 에이전트 하나로 10분이면 끝나고, 14일로 늘리면 놓치는 비율이 두 배 가까이 되기 때문이다. 7일보다 짧게 가면 놓치는 비율은 조금 줄지만 회차마다 브라우저 세션과 검수가 필요해 사람 비용이 더 든다.

증분 수집은 zones/<zone>/accounts.csv의 collected_at을 기준으로 계정마다 그 시각 이후 게시물만 받는다. 첫 페이지 33개가 대부분 계정의 일주일치를 덮고, all.about.gwangju만 6페이지가 필요하다. 받은 게시물은 회차 단위로 같은 파이프라인(캡션 파싱, 이미지 판독, 카카오 확정, 감사, 비음식 제외, 적재)을 탄다. 이미 확정된 장소 이름은 카카오를 다시 호출하지 않는다.

## 가설과 실험

가설 1. 공유되는 게시물의 90% 이상은 게시 후 12개월 이내다.

- 지금 근거: 운영 DB의 실사용자 요청 294건에서 게시일과 공유일의 차이를 쟀다. 중앙값 31.5일, 6개월 이내 82%, 12개월 이내 90%다. 표본이 팀 테스트 계정 위주라 대표성은 약하다.
- 실험: 광주 시드를 넣은 뒤 3주 동안 들어온 공유 요청의 게시물 나이를 다시 잰다. 12개월 이내가 85%를 넘으면 12개월을 유지한다. 못 넘으면 24개월로 넓힌다.

가설 2. 오래된 게시물일수록 카카오 미등재(폐업 추정) 비율이 높다.

- 지금 근거: 군자 1차에서 드롭 36곳 중 폐업 추정 26곳이 2019~2022년 게시물에서 나왔다. 연도별 비율은 세어 보지 않았다.
- 실험: 29개 계정의 게시물을 날짜 제한 없이 모으고 게시 연도를 기록한다. 12개월 이내, 12~24개월, 24개월 초과로 나눠 카카오 미등재율을 비교한다. 그 차이로 수집 범위를 정한다.

가설 3. 광주 시드를 넣으면 광주와 전남 장소 공유 요청의 절반 이상이 SEED_HIT으로 처리된다.

- 지금 근거: 시드가 군자뿐인 현재는 요청 315건 중 SEED_HIT 2건, SHARED_HIT 11건, FRESH_PIPELINE 195건, FAILED 107건이다.
- 실험: 적재 후 served_by 집계에서 광주와 전남 장소가 붙은 요청만 뽑아 SEED_HIT 비율을 본다. 3주 뒤에도 절반에 못 미치면 해시태그 검색을 보태거나 tier C까지 넓힌다.

## 모니터링

served_by를 얻는 방법은 세 가지다. 지금 수파베이스 숫자는 첫 번째 방법으로 얻었다.

1. 집계로 유도한다. 컬럼을 쓰지 않는다. 릴스의 추출 완료 시각이 요청 시각보다 앞서면 hit, 뒤면 그 요청이 AI를 돌린 것이다. 시드에서 내려줬는지는 릴스의 source가 SEED인지로 안다. source는 로더가 넣을 때 생기는 값이라 모니터링용 컬럼이 아니다.
   - 수파베이스(지금): 요청 행 reels.extraction_id가 가리키는 reel_extractions.worker_reel_id의 소유자로 판정한다. worker가 요청 자신이면 FRESH_PIPELINE, 여기담 공식 계정이면 SEED_HIT, 다른 사용자면 SHARED_HIT, processing_status가 FAILED면 FAILED다.
   - 스프링(이후): reel(shortcode, source, extracted_at)과 user_reel(user_id, reel_id, requested_at)만 있으면 된다.
2. 지표 카운터를 쓴다. DB에 쓰지 않는다. hit과 fallback이 갈리는 코드 자리에 Micrometer 카운터를 두고(reel_share_total에 served_by 태그) Actuator로 CloudWatch나 프로메테우스에 보낸다. 그래프와 알림은 거기서 본다. 로그 한 줄로 대신해도 된다. 보관 기간이 짧고 사용자별로 되짚어 보기 어렵다.
3. 요청 행에 served_by 컬럼을 쓴다. 재사용 조건이 시각 비교로 복원이 안 될 만큼 복잡해질 때만 필요하다. 지금 수파베이스처럼 파이프라인 버전이 맞아야 하거나 일부 장소만 캐시되는 경우다.

과거 분석은 1번, 실시간 대시보드는 2번으로 하는 조합이 가장 가볍다. 집계는 일별 served_by 건수와 비율, zone별 SEED_HIT 비율 두 가지다.

스프링 집계 예시:

```sql
select
  case
    when r.source = 'SEED' and r.extracted_at < ur.requested_at then 'SEED_HIT'
    when r.extracted_at < ur.requested_at then 'SHARED_HIT'
    else 'FRESH_PIPELINE'
  end as served_by,
  count(*)
from user_reel ur join reel r on r.id = ur.reel_id
group by 1;
```

수파베이스 집계(지금 쓰는 쿼리):

```sql
with req as (
  select r.id, r.processing_status, r.extraction_id, e.worker_reel_id, w.user_id as worker_user, r.created_at
  from reels r
  left join reel_extractions e on e.id = r.extraction_id
  left join reels w on w.id = e.worker_reel_id
  where r.user_id <> '2507752c-cfe6-4c3c-bf04-3cc4c473aa8d'  -- 여기담 공식(시드) 계정 제외
)
select created_at::date as day,
  case
    when processing_status = 'FAILED' then 'FAILED'
    when worker_reel_id = id then 'FRESH_PIPELINE'
    when worker_user = '2507752c-cfe6-4c3c-bf04-3cc4c473aa8d' then 'SEED_HIT'
    else 'SHARED_HIT'
  end as served_by,
  count(*)
from req group by 1, 2 order by 1, 2;
```

## 근거

- 계정은 게시물 목록이 유한하고 순서가 있다. 증분 수집과 재현이 된다. 해시태그 검색은 둘 다 안 된다.
- 시드의 목적은 공유될 게시물이 이미 들어 있을 확률을 올리는 것이다. 계정 단위에서 그 확률을 가장 잘 보여 주는 값은 팔로워다. 전용과 광역은 게시물이 광주 장소로 이어질 비율만 바꾼다.
- 실사용자 공유 이력은 직접 증거다. mukchaerin__gwangju는 25.7K로 tier B지만 공유 3건으로 최다다.
- 12개월은 근거가 약하다. 지금 표본은 팀 테스트 계정이고, 군자 1차의 폐업 드롭도 연도별로 세지 않았다.
- served_by는 요청 시각, 추출 완료 시각, source만 있으면 사후에 언제든 셀 수 있다. 컬럼은 그 셋으로 복원이 안 될 때만 둔다.

## 남은 결정

- 게시물 수집 범위. 가설 1과 2의 결과로 정한다. 날짜 대신 계정당 최근 N개나 좋아요 수 하한도 후보다.
- 계정 게시물 목록을 받는 방법. 익명으로는 게시물 하나의 og 메타만 받힌다. 로그인 브라우저로 긁을지, 그래프 API를 쓸지 정하지 않았다.
- 원본 게시물 삭제나 폐업 시 시드 정리. 증분 수집은 새 게시물만 더하고 기존 시드는 건드리지 않으므로, 삭제된 게시물과 폐업 가게를 걷어내는 주기는 따로 정해야 한다.
- served_by를 얻는 방법. 집계 유도, 지표 카운터, 컬럼 기록 중 무엇을 쓸지 나중에 다시 본다. 스프링 스키마에 extracted_at과 source를 두는 것은 어느 쪽이든 필요하다.
- zone 컬럼의 정규화 수준.
- 다음 zone 순서. all.about 계정망(부산, 제주, 강남과 성수)이 같은 운영자라 첫 후보다.
