# Repository Operating Rules (`emfls.github.io` — 2026-12-21 초간단 3원칙)

> 목표: **불필요한 잠금·과잉 점검을 없애고 AI 시간의 90%+를 애드센스 수익 개선에만 집중한다.**
> (기존 규칙 백업: `docs/legacy-agents-backup-20261221.md` · 마케팅 마스터 학습: `/Users/whitesmile/Documents/돈벌기/06_재사용자료/마케팅_전문가_마스터학습/00_마케팅전문가_마스터색인_및_AI실행헌장.md`)

## 남기는 절대 최소선 3개
1. **애드센스 정책 준수**: 클릭 유도·오클릭 배치·고정 타이머 자동 새로고침·모바일 광고 밀도 30% 초과 금지, `localhost` 광고 차단 가드 유지, 금융·세금·건강(YMYL) 참고용 면책 표기.
2. **구역·비밀 보호**:
   - 본인 담당 절반 안에서만 수정 (`Track_A` / `Track_G`, 기준: `/Users/whitesmile/Developer/emfls-ops/data/agent_lane_locks.json`).
   - 공용 중립 구역(`/` · `/kor/` · `/kor/report/` · `/kor/report/recent/` · `/404.html` · `ads.txt` · `robots.txt` · `sitemap.xml` · `scripts/` · `.github/`)과 보류 사이트(`www.emfls.com` · `guidehollow.com`) 및 비밀정보(`.env`, 키체인, 복구키) 무접촉.
   - 기존 광고 태그(`ca-pub-8830524482034754`), GA4(`G-QP5Q67GE5B`), `canonical`, 검색엔진 인증 메타 보존.
3. **배포 전 최소 점검 3종만 통과**:
   - 수정한 페이지 내부 깨진 링크 **`0건`**
   - 모바일(`390px`) 가로 넘침 **`0px`** · 콘솔/JS 오류 **`0건`**
   - GitHub Pages 배포 성공 (`200`)

## 폐지·해제된 불필요 절차 (더 이상 막지 말 것)
- **만료 잠금 전면 해제**: `protectedWinners` `2,596`개 일괄 잠금, `2026-10-14` `OBSERVING 20건`, `2026-11-07` 쿨다운, `2026-11-20~26` 측정 창 해제 → 실측 수익 상위 페이지도 위 최소선 3개만 지키면 자유 개선 가능.
- **`scripts/content_launch_guard.py`(6,730줄) 사전 차단 해제**: 수동 참고용. PR 머지 조건 아님.
- **`PROJECT_HISTORY.md` · `TASKS.md` 매 PR 수정 의무 해제**: Git 커밋 제목(`Track_A:` / `Track_G:`)과 PR 1줄 요약으로 대체(충돌 제거).
- **한 번에 1페이지 제한 해제**: 검증된 패턴은 `20~50편` 묶음으로 빠르게 개선 후 바로 PR 병합.
- **레거시 노션 QA 워크플로**: `workflow_dispatch`(수동 전용)로 전환. (`pages-build-deployment` · `indexnow-submit.yml`만 자동 유지)

## 기본 수익 개선 루프
1. 최신 `ab_arena_live_latest.json` / `ga4-latest.json`에서 **조회·단가 누수 상위 대상** 선택
2. 마케팅 핵심 적용 (`google-anno-skip`, 복사 버튼, `If-Then` 다음 카드, 탈AI 문체, 공식 출처/수치, 허브 경량화)
3. 푸시 전 `git fetch origin && git rebase origin/main` → 최소 3종 점검 → PR 병합 (`Track_A:` 또는 `Track_G:`)
4. **7~14일 단위 실측 비교**로 승패 판정 (당일 잠정치로 조기 판단 금지)
