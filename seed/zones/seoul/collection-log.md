# 수집 진행 로그

회차마다 한 항목씩 적는다. 계정별 상태는 accounts.csv의 collect_status, collect_range, collected_at, posts_collected, reels_seeded, places_seeded, batch 컬럼에 있다. 결정은 adr-seed-account-collection.md에 적고 여기에는 결과만 적는다.

## 레지스트리 (2026-10-07) 실사용자 공유 이력 계정

운영 DB의 실사용자 공유 390건(작성자 206명)에서 수도권 장소 공유 이력이 있거나 이름, 소개글에 수도권 지명이 있는 계정 175개를 후보로 잡았다. 프로필을 읽어 130개를 포함(전용 50, 광역 80)하고 45개를 뺐다(업체 계정, 다른 지역 중심, 팔로워 300 미만, 계정 없음, 수도권 근거 없음). 판정 근거는 data/build_candidates.py 와 data/candidates-2026-10-07.csv 에 있다. 9/15 이후 공유 231건 중 서울 78건, 경기 27건으로 수도권이 장소가 붙은 공유의 83%였다.
