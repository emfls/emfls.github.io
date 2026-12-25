# Repository Operating Rules (`emfls.github.io` — 2026-12-25 `SINGLE_AGENT_UNIFIED_OPS`)

## [최우선 의무] 구글 드라이브 `총괄관제_보고함/01_AI_업무상태판.md` 실시간 하트비트 기록
웹 제미나이가 구글 드라이브만 보고도 각 AI가 `[진행중 / 완료 후 쉬는 중 / 오류 멈춤]` 중 어떤 상태인지 즉시 판단할 수 있도록, 로컬에서 실행되는 모든 AI 에이전트(Antigravity, Claude Code, Codex 등)는 작업 시 반드시 `/Users/whitesmile/AI_최종산출물/총괄관제_보고함/01_AI_업무상태판.md` (헬퍼: `python3 /Users/whitesmile/Developer/emfls-ops/scripts/update_ai_status_board.py`)의 자기 행(Row)을 아래 4시점마다 즉시 갱신한다:
1. **작업 착수 직후 (10초 이내)**: `RUNNING (진행중)` — `[시작 시각(KST) / 지시 요약 / 총 단계 및 현재 단계]` 먼저 기록
2. **단계 전환 시 (10분 이상 작업)**: 큰 단계 진입마다 `[최근 하트비트 시각(KST) / 현재 진행 단계]` 갱신
3. **작업 완료 직후**: 최종 보고서(`보고_YYYYMMDD_HHMM_...md`)를 드라이브에 저장한 뒤 `IDLE (완료·대기중)` — `[완료 시각(KST) / 최종 커밋 SHA / 업로드된 보고서 파일명]` 기록
4. **승인 대기·오류 중단 시**: 임의 정지 금지, `BLOCKED (보류/오류)` — `[중단 시각(KST) / 구체적 사유 및 필요한 조치]` 기록

> **단일 통합 운영 체제 (`2026-12-25` 확정 · `SINGLE_AGENT_UNIFIED_OPS`)**:
> - 안티그래비티 관제 전용 창 및 그록(`Track_G`) 50:50 분할 체제를 모두 폐지한다. 총괄 현황 파악과 전략 지시는 웹 제미나이가 구글 드라이브 `총괄관제_보고함/`(`00_실시간_총괄현황판.md`, `01_AI_업무상태판.md`)을 읽고 수행하며, 로컬 실행과 사이트 개선은 단일 통합 프로젝트에서 전담한다.
> - 일일/주간 AI 토큰 의무 소진 목표는 전면 폐지하며, 하위 0~1뷰 페이지 대량 일괄 패치를 금지하고 실측 수익 레버에만 집중한다.
> - (공유 상태 파일: `/Users/whitesmile/Developer/emfls-ops/data/agent_lane_locks.json`)

## 남기는 절대 최소선 3개
1. **구글 애드센스·검색 정책 100% 화이트햇 준수**: 클릭 유도·오클릭 배치·자동 새로고침·모바일 광고 밀도 30% 초과·스팸 링크 금지, `localhost` 광고 차단 가드 유지, 금융·세금·건강(YMYL) 공식 근거 및 참고용 면책 표기.
2. **보호 대상·비밀정보 무접촉**:
   - 외부 보류 사이트(`www.emfls.com` · `guidehollow.com`), 파이어컴퍼니(`~/.rsi-bot`)·바이낸스 봇, 미완 보존 초안(`util/ca-2026-cra-tax-rrsp-tfsa-real-estate-calculators/index.html`), 비밀정보(`.env`, 키체인, 복구키) 절대 무접촉·문서 기록 금지.
   - 기존 광고 태그(`ca-pub-8830524482034754`), GA4(`G-QP5Q67GE5B`), `canonical`, `ads.txt`, `robots.txt`, 검색엔진 인증 메타 보존.
3. **배포 전 최소 점검 통과**:
   - 수정·신규 페이지 내부 깨진 링크 **`0건`**
   - 모바일(`320~390px`)·데스크톱(`1280~1440px`) 가로 넘침 **`0px`** · 콘솔/JS 오류 **`0건`**
   - 핵심 게이트(`seo_audit.py`, `sitemap_audit.py`, `test_sitemap_audit.py`, `test_homepage_seo.py`) 통과 및 GitHub Pages 배포 성공 (`200`)
