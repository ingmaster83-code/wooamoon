# 우아달 (wooamoon)

시군구별 월출·월몰·월령·달 모양, 보름달·삭 시각, 정월대보름·추석 달맞이 시각 사이트(천문 계산 PyEphem + korean-lunar-calendar, API 키 불필요). https://wooamoon.wooahouse.com

- `data/regions.json` — 우아일출과 같은 시군구 229곳 대표 좌표(`scripts/make_regions.py`).
- `scripts/build_site.py` — 시군구 페이지+월별 14개월, 날짜별(14개월) 전국 표, 보름달·삭 목록(슈퍼문=지구 거리 36만 km 이하), 정월대보름·추석 월출 순위. 월령·조명률은 날짜별 21:00 KST 기준, 월출·월몰은 그날 안에 없으면 `--:--`.
- Actions: push·매월 2일 KST 00:20 재빌드(14개월 롤링). 네이버 토큰은 `scripts/common.py` `NAVER_TOKEN`.
