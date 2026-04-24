# RPA Platform - Current Status (2026-02-26)

## Session 3: 보안 + 안정성 + UX 개선 라운드

### 완료된 작업 요약

| # | Task | Status | 주요 파일 |
|---|------|--------|-----------|
| 30 | **ConditionExecutor 보안 강화** (eval → AST 파서) | Done | `condition_executor.py` |
| 31 | **LoopExecutor 안전 제한** (최대 반복 10,000) | Done | `loop_executor.py` |
| 32 | **ExecutionDetailView UX 강화** (로그 필터 + 파일 미리보기 + 에러 제안) | Done | `ExecutionDetailView.vue` |
| 33 | **대시보드 성능 메트릭** (실행 시간 통계 + 시간대별 분포) | Done | `dashboard.py`, `DashboardView.vue` |
| 34 | **워크플로우 에디터 자동 저장** (30초 간격 + 미저장 경고) | Done | `WorkflowEditorView.vue` |
| 35 | **Exponential Backoff 재시도** (에러 분류 + 지수 백오프 + 지터) | Done | `workflow_engine.py` |

---

## 상세 변경 내역 (Session 3)

### 1. ConditionExecutor 보안 강화 (#30)
- `eval()` 호출을 `_SafeEvaluator(ast.NodeVisitor)` 클래스로 완전 교체
- 허용된 연산자: `==, !=, <, >, <=, >=, +, -, *, %, and, or, not, in, not in, is, is not`
- 허용된 함수: `len, int, float, str, bool, abs, min, max, round, isinstance`
- 허용된 문자열 메서드: `lower, upper, strip, startswith, endswith, replace, split, join, count, find`
- **효과**: 코드 인젝션 공격 완전 차단

### 2. LoopExecutor 안전 제한 (#31)
- `MAX_LOOP_ITERATIONS` 환경변수 지원 (기본값: 10,000)
- 다양한 입력 형식 처리: 콤마 구분 문자열, dict→items, 단일 값
- 제한 초과 시 경고 로그 + 자동 자르기
- **효과**: 무한 루프로 인한 서버 다운 방지

### 3. ExecutionDetailView UX 강화 (#32)
- **로그 레벨 필터**: 전체/INFO/WARN/ERROR 버튼으로 빠른 필터링
- **파일 미리보기 모달**: 이미지(인라인 표시), JSON(포맷팅), 텍스트 파일 직접 보기
- **에러 해결 제안**: 에러 유형별 자동 해결 방법 표시
  - 타임아웃 → "셀렉터 확인 또는 타임아웃 값 증가"
  - 프레임 에러 → "iframe enter 노드 사용"
  - 등 5개 패턴 매핑

### 4. 대시보드 성능 메트릭 (#33)
- **백엔드 API**: 평균/최소/최대 실행 시간, 가장 느린 워크플로우 Top 5, 24시간 시간대별 분포
- **프런트엔드**: 성능 요약 카드, 느린 워크플로우 목록, 시간대별 막대 차트
- `DashboardStats` TypeScript 인터페이스에 `performance`, `slowest_workflows`, `hourly_distribution` 추가

### 5. 워크플로우 에디터 자동 저장 (#34)
- 30초 간격 자동 저장 타이머 (변경사항 있을 때만)
- `hasUnsavedChanges` 상태 추적 + `markDirty()` 호출 (연결/추가/수정 시)
- `beforeunload` 이벤트로 미저장 상태에서 페이지 이탈 경고
- UI: "미저장" 뱃지 표시, 마지막 저장 시간 표시

### 6. Exponential Backoff 재시도 (#35)
- **이전**: 고정 2초 대기 (`RETRY_DELAY_SEC = 2`)
- **이후**: 지수 백오프 + 지터 (`1s → 2s → 4s → 8s... 최대 30s, ±25% 지터`)
- **에러 분류 시스템**:
  - **영구적 에러** (재시도 즉시 중단): 파라미터 누락, 구문 오류, TypeError, ValueError 등
  - **일시적 에러** (백오프 후 재시도): 타임아웃, 네트워크 오류, 브라우저 연결 끊김 등
- 메트릭에 `retried_nodes` 카운트 추가

---

## 이전 세션 완료 작업 (Session 1 ~ 2)

| # | Task | 주요 내용 |
|---|------|-----------|
| 9 | 워크플로우 소유권 검증 보안 | CRUD 소유권 확인 + 경로 탐색 방지 |
| 10 | APScheduler 스케줄 실행 엔진 | once/interval/cron 지원 |
| 11 | 실행 취소 기능 | cancel_engine() + CancelledError |
| 12 | 워크플로우 검증 API | BFS 도달성 분석 + 구조 검사 |
| 13 | 구조화된 로깅 시스템 | JSON Lines + 컬러 콘솔 |
| 14 | 프런트엔드 UX 개선 | 검증/실행 버튼 + 에러 배너 |

### 네이버 메일 발송 셀렉터 수정 (긴급 수정)
- **문제**: 테스트 3/3 성공 보고했지만 실제 메일 미발송
- **원인**: 잘못된 DOM 셀렉터 (이메일 → 검색창으로 이동)
- **해결**: DOM 분석 후 올바른 셀렉터 적용
  - 받는 사람: `#recipient_input_element`
  - 제목: `#subject_title`
  - 본문: `.editor_area iframe`
  - 보내기: `button.button_write_task`
- **결과**: "메일을 성공적으로 보냈습니다." 확인 완료

---

## Session 4: UX + 실시간 + 안정성 개선

### 완료된 작업 요약

| # | Task | Status | 주요 파일 |
|---|------|--------|-----------|
| 36 | **글로벌 Toast 알림 시스템** | Done | `notifications.ts`, `ToastContainer.vue`, `MainLayout.vue` |
| 37 | **Toast 전체 뷰 통합** | Done | 5개 뷰 + API interceptor |
| 38 | **워크플로우 검증 노드 하이라이트** | Done | `WorkflowEditorView.vue`, `ActionNode.vue` |
| 39 | **워크플로우 Import/Export** | Done | 이미 구현 완료 확인 |
| 40 | **자동저장 상태 인디케이터** | Done | `WorkflowEditorView.vue` |
| 41 | **실시간 SSE 로그 스트리밍** | Done | `workflows.py`, `ExecutionDetailView.vue`, `api/index.ts` |
| 42 | **Vue 에러 바운더리 컴포넌트** | Done | `ErrorBoundary.vue`, `MainLayout.vue` |
| 43 | **실행 기록 날짜 필터 + CSV/JSON 내보내기** | Done | `ExecutionsView.vue`, `workflows.py` |
| 44 | **워크플로우 에디터 키보드 단축키** | Done | `WorkflowEditorView.vue` |
| 45 | **Condition 엣지 True/False 라벨** | Done | `WorkflowEditorView.vue` |
| 46 | **실행 프로그레스 바** | Done | `ExecutionDetailView.vue`, `workflows.py` |
| 47 | **대시보드 실패 실행 목록 + 빠른 재실행** | Done | `DashboardView.vue` |
| 48 | **노드 설정 패널 개선** (필수 필드 + 힌트 툴팁) | Done | `NodeConfigPanel.vue` |

### 상세 변경 내역

- **Toast System (#36-37)**: Pinia 스토어 기반 글로벌 알림. 4종(성공/에러/경고/정보). TransitionGroup 애니메이션. 모든 주요 뷰 통합.
- **검증 노드 강조 (#38)**: 오류 노드에 `ring-2 ring-red-500` 빨간 테두리 자동 표시.
- **자동저장 인디케이터 (#40)**: 저장 중/완료/실패 상태별 시각 피드백.
- **SSE 실시간 스트리밍 (#41)**: 3초 폴링 → SSE 스트림. 실시간 로그 + 상태 + 진행률 반영. 폴링 자동 폴백.
- **에러 바운더리 (#42)**: `onErrorCaptured` 폴백 UI + "다시 시도" 버튼.
- **날짜 필터 + 내보내기 (#43)**: 날짜 범위 필터. CSV(BOM)/JSON 내보내기.
- **키보드 단축키 (#44)**: Ctrl+S(저장), Delete(노드 삭제), Ctrl+D(복제), Escape(선택 해제).
- **엣지 라벨 (#45)**: Condition True/False 엣지에 색상 라벨(초록/빨강) + 스타일링.
- **프로그레스 바 (#46)**: 실행 진행률을 `completed_nodes/total_nodes`로 시각화. SSE로 실시간 업데이트.
- **실패 목록 (#47)**: 대시보드에 최근 실패 실행 섹션 + 에러 메시지 표시 + 빠른 재실행 버튼.
- **노드 설정 개선 (#48)**: 필수 파라미터에 빨간 별표(*) + 빈 필드 빨간 테두리. 도움말 툴팁(hover).
- **네이버 메일 LLM 수정**: `js_execute` 사용 금지 규칙, 금지 셀렉터 + `_remove_bad_js_execute()`.

---

## 다음 개선 계획 (우선순위순)

### 1. API 에러 응답 표준화 - 우선순위: 높음
- 에러 코드 체계 (VALIDATION_ERROR, NOT_FOUND, TIMEOUT 등)
- FastAPI 글로벌 예외 핸들러

### 2. 대량 실행 및 스케줄러 보완 - 우선순위: 중간
- 여러 워크플로우 일괄 실행 API
- 스케줄러 실행 히스토리

### 3. 실행 분석 및 인사이트 - 우선순위: 중간
- 노드별 성능 통계
- 자동 최적화 추천

### 4. 워크플로우 에디터 고급 기능 - 우선순위: 중간
- Undo/Redo 히스토리
- 노드 그룹/서브워크플로우
- 미니맵

---

## 기술 스택

| 구분 | 기술 |
|------|------|
| 백엔드 | FastAPI + SQLAlchemy + Playwright |
| 프런트엔드 | Vue 3 + Pinia + Vue Flow (노드 에디터) |
| 실행 엔진 | 27개 Executor + Self-Healing + Exponential Backoff |
| AI 에이전트 | Groq LLM 기반 워크플로우 자동 생성 |
| 배포 | Docker + Nginx 리버스 프록시 |

## 아키텍처

```
[Frontend: Vue 3 + TypeScript]
    |
    | HTTP/SSE
    v
[FastAPI Backend]
    ├── routers/ (7 routers, 38+ endpoints)
    ├── backend/app/engine/
    │   ├── workflow_engine.py (실행 + Self-Healing + 취소 + Exponential Backoff)
    │   ├── browser.py (Playwright 풀 + CDP + 취소 추적)
    │   ├── scheduler.py (APScheduler 비동기 스케줄러)
    │   ├── self_healing.py (4단계 셀렉터 복구)
    │   ├── logging_config.py (구조화된 JSON 로깅)
    │   ├── runner.py (27 executor 디스패치)
    │   └── executors/ (27개 액션 실행기)
    │       ├── condition_executor.py (AST 기반 안전 평가)
    │       ├── loop_executor.py (반복 제한 + 다양한 입력)
    │       └── ... (click, text_input, screenshot 등)
    └── backend/app/agent/
        ├── agent_controller.py (LLM 오케스트레이터)
        ├── workflow_generator.py (NL -> 워크플로우, 네이버 셀렉터 수정됨)
        └── workflow_validator.py (정의 검증)
```

---

*마지막 업데이트: 2026-02-26*
*현재 상태: Session 4 완료 (Task #36~48). 다음: API 에러 표준화 또는 고급 에디터 기능*
