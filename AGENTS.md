# Repository Operating Rules (`emfls.github.io` — 2026-12-23 전체 통합 운영 원칙)

> 소유자 결정 (`2026-12-23 20:36 KST`): **기존 `Track_A` / `Track_G` 50:50 영역 분할을 전면 해제하고 하나로 통합한다.**
> - **메인 총괄 (`Primary Owner`)**: **Antigravity** — `emfls.github.io` 전체 페이지·허브·사이트맵·RSS·계산기·광고 구조·배포·색인 파이프라인을 단독 총괄한다.
> - **보조 역할 (`Assistant Only`)**: **Grok** — 전담 구역 없이 소유자 또는 안티그래비티가 요청한 단위 보조 작업(초안 리서치·개별 글 초안·부분 검수)만 수행한다. 루트 허브·사이트맵·광고 구조 변경 및 단독 PR 병합은 하지 않는다.
> - (공유 상태 파일: `/Users/whitesmile/Developer/emfls-ops/data/agent_lane_locks.json` · 기존 백업: `docs/legacy-agents-backup-20261221.md`)

## 남기는 절대 최소선 3개
1. **구글 애드센스·검색 정책 100% 화이트햇 준수**: 클릭 유도·오클릭 배치·자동 새로고침·모바일 광고 밀도 30% 초과·스팸 링크 금지, `localhost` 광고 차단 가드 유지, 금융·세금·건강(YMYL) 공식 근거 및 참고용 면책 표기.
2. **보호 대상·비밀정보 무접촉**:
   - 외부 보류 사이트(`www.emfls.com` · `guidehollow.com`), 미완 초안(`util/ca-2026-cra-tax-rrsp-tfsa-real-estate-calculators/index.html`), 비밀정보(`.env`, 키체인, 복구키) 절대 무접촉.
   - 기존 광고 태그(`ca-pub-8830524482034754`), GA4(`G-QP5Q67GE5B`), `canonical`, `ads.txt`, `robots.txt`, 검색엔진 인증 메타 보존.
3. **배포 전 최소 점검 통과**:
   - 수정·신규 페이지 내부 깨진 링크 **`0건`**
   - 모바일(`320~390px`)·데스크톱(`1280~1440px`) 가로 넘침 **`0px`** · 콘솔/JS 오류 **`0건`**
   - 핵심 테스트(`test_sitemap_audit.py`, `test_recent_rss_feed.py`, `test_homepage_seo.py`, `test_home_search_discovery.py`) 통과 및 GitHub Pages 배포 성공 (`200`)

## 폐지·해제된 불필요 절차 (더 이상 막지 말 것)
- **`Track_A` / `Track_G` 영역 분할 및 공용 허브 동결 해제 (`2026-12-23`)**: Antigravity가 사이트 전체를 일관된 기준으로 직접 통합 개선한다.
- **만료 잠금 전면 해제**: `protectedWinners` `2,596`개 일괄 잠금, `OBSERVING`, 쿨다운, `scripts/content_launch_guard.py` 사전 차단, `PROJECT_HISTORY.md`·`TASKS.md` 매 PR 수정 의무, 한 번에 1페이지 제한 해제.
- **레거시 노션 QA 워크플로**: `workflow_dispatch`(수동 전용) 유지. (`pages-build-deployment` · `indexnow-submit.yml`만 자동 유지)

## 기본 수익 개선 루프 (단독 통합 기준)
1. 최신 GA4·GSC·AdSense 실측 데이터에서 **고유입 저단가(체류시간 누수) 페이지 + 2026/2027 고단가 미개척 검색 수요** 선정
2. 3초 인터랙티브 계산기·진단기, 4대 광고 엔진, WebSub + HTML 사이트맵 + IndexNow 색인망 일괄 적용
3. `git fetch origin && git rebase origin/main` → 핵심 테스트 + Playwright 5종 뷰포트 검증 → PR 병합 및 Pages 200 확인 → WebSub/IndexNow 즉시 푸시
4. 신규 기사 추가 시 `python3 scripts/build_content_index.py` 실행으로 `data/content-index-ko.json` · `data/home-feed-ko.json` 동기화 유지
