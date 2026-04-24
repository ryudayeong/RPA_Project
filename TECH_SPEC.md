# RPA Platform - Technical Specification v2.0

## 1. System Overview

### 1.1 Architecture

```
                    ┌─────────────────────────────────────┐
                    │          Vue 3 Frontend              │
                    │   (Vite + TypeScript + Tailwind)     │
                    │                                       │
                    │  ┌───────┐ ┌────────┐ ┌───────────┐ │
                    │  │Workflow│ │  Agent  │ │ Dashboard │ │
                    │  │Editor  │ │  Chat   │ │  & Logs   │ │
                    │  └───┬───┘ └────┬───┘ └─────┬─────┘ │
                    └──────┼──────────┼───────────┼───────┘
                           │          │           │
                    ───────┼──────────┼───────────┼──── HTTP/SSE
                           │          │           │
                    ┌──────┴──────────┴───────────┴───────┐
                    │          FastAPI Backend              │
                    │                                       │
                    │  ┌─────────┐ ┌────────┐ ┌─────────┐ │
                    │  │ Routers │ │  Auth   │ │Schedules│ │
                    │  │(7 APIs) │ │  (JWT)  │ │ (Cron)  │ │
                    │  └────┬────┘ └────────┘ └─────────┘ │
                    │       │                               │
                    │  ┌────┴────────────────────────────┐ │
                    │  │       Workflow Engine v2          │ │
                    │  │  ┌──────────┐ ┌──────────────┐  │ │
                    │  │  │ Self-    │ │  28 Executors │  │ │
                    │  │  │ Healing  │ │  (incl. new   │  │ │
                    │  │  │ Selector │ │  email_send)  │  │ │
                    │  │  └──────────┘ └──────────────┘  │ │
                    │  │  ┌──────────┐ ┌──────────────┐  │ │
                    │  │  │ Variable │ │   Browser     │  │ │
                    │  │  │ Resolver │ │   Manager     │  │ │
                    │  │  │          │ │ (CDP/Default) │  │ │
                    │  │  └──────────┘ └──────────────┘  │ │
                    │  └─────────────────────────────────┘ │
                    │       │                               │
                    │  ┌────┴────┐  ┌──────────────────┐  │
                    │  │ AI Agent│  │  LLM Client       │  │
                    │  │Controller│ │(Groq / Ollama)    │  │
                    │  └─────────┘  └──────────────────┘  │
                    └──────────────────┬──────────────────┘
                                       │
                    ┌──────────────────┴──────────────────┐
                    │         PostgreSQL Database           │
                    │  users | projects | workflows |       │
                    │  executions | logs | schedules |      │
                    │  agent_sessions                       │
                    └──────────────────────────────────────┘
```

### 1.2 Technology Stack

| Layer | Technology | Version |
|-------|-----------|---------|
| **Frontend** | Vue 3 + TypeScript | 3.4+ |
| **Build Tool** | Vite | 5.x |
| **CSS** | Tailwind CSS | 3.x |
| **State** | Pinia | 2.x |
| **Graph Editor** | Vue Flow | 1.x |
| **Backend** | FastAPI | 0.100+ |
| **ORM** | SQLAlchemy | 2.x |
| **Database** | PostgreSQL | 15+ |
| **Browser** | Playwright | 1.40+ |
| **LLM** | Groq (llama-3.3-70b) / Ollama | - |
| **Auth** | JWT (HS256) + bcrypt | - |
| **Deployment** | Docker Compose + Nginx | - |

---

## 2. Backend API Specification

### 2.1 Authentication (`/api/auth`)

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| POST | `/api/auth/register` | 사용자 등록 | No |
| POST | `/api/auth/login` | JWT 토큰 발급 | No |
| GET | `/api/auth/me` | 현재 사용자 정보 | Yes |

**JWT Token Format:**
- Algorithm: HS256
- Expiry: 30 minutes (configurable via `JWT_EXPIRE_MINUTES`)
- Payload: `{ sub: user_id, exp: timestamp }`

### 2.2 Projects (`/api/projects`)

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/projects` | 프로젝트 목록 (워크플로우 수 포함) |
| POST | `/api/projects` | 프로젝트 생성 |
| GET | `/api/projects/{id}` | 프로젝트 상세 |
| PUT | `/api/projects/{id}` | 프로젝트 수정 |
| DELETE | `/api/projects/{id}` | 프로젝트 삭제 |

### 2.3 Workflows (`/api/workflows`)

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/projects/{pid}/workflows` | 워크플로우 생성 |
| GET | `/api/projects/{pid}/workflows` | 프로젝트별 워크플로우 목록 |
| GET | `/api/workflows/{id}` | 워크플로우 정의 조회 |
| PUT | `/api/workflows/{id}` | 워크플로우 수정 |
| DELETE | `/api/workflows/{id}` | 워크플로우 삭제 |
| POST | `/api/workflows/{id}/execute` | 워크플로우 실행 (비동기) |

### 2.4 Executions (`/api/executions`)

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/executions` | 실행 목록 (페이징, 필터) |
| GET | `/api/executions/{id}` | 실행 상태 조회 |
| POST | `/api/executions/{id}/cancel` | 실행 취소 |
| GET | `/api/executions/{id}/logs` | 실행 로그 조회 |
| GET | `/api/executions/{id}/files` | 출력 파일 목록 |
| GET | `/api/executions/{id}/files/{name}` | 파일 다운로드 |

### 2.5 AI Agent (`/api/agent`)

| Method | Endpoint | Description | Response |
|--------|----------|-------------|----------|
| POST | `/api/agent/run` | 자연어 명령 실행 | SSE Stream |
| POST | `/api/agent/sessions/{id}/execute` | 파라미터 확인 후 실행 | SSE Stream |
| GET | `/api/agent/sessions` | 에이전트 세션 목록 | JSON |
| GET | `/api/agent/sessions/{id}` | 세션 상세 | JSON |
| POST | `/api/agent/sessions/{id}/verify` | 실행 결과 LLM 검증 | JSON |

### 2.6 Templates (`/api/templates`)

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/templates` | 템플릿 목록 (카테고리 필터) |
| GET | `/api/templates/categories` | 카테고리 목록 |
| GET | `/api/templates/{id}` | 템플릿 상세 (steps 포함) |
| POST | `/api/templates/{id}/deploy` | 프로젝트에 워크플로우로 배포 |

### 2.7 Schedules (`/api/schedules`)

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/schedules` | 스케줄 목록 |
| POST | `/api/schedules` | 스케줄 생성 |
| PUT | `/api/schedules/{id}` | 스케줄 수정 |
| DELETE | `/api/schedules/{id}` | 스케줄 삭제 |

### 2.8 System (`/api/system`)

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/health` | 서버 + DB 상태 확인 |
| GET | `/api/system/info` | 시스템 정보 (버전, 실행기 목록) |
| GET | `/api/system/self-healing-stats` | Self-Healing 복구 이력 |

---

## 3. Workflow Engine v2

### 3.1 Execution Pipeline

```
┌─────────────┐     ┌───────────────┐     ┌──────────────┐
│ API Request  │────>│ Create        │────>│ Launch in    │
│ (execute)    │     │ Execution     │     │ Background   │
│              │     │ Record (DB)   │     │ Thread       │
└─────────────┘     └───────────────┘     └──────┬───────┘
                                                   │
     ┌─────────────────────────────────────────────┘
     │
     v
┌─────────────────────────────────────────────────────────┐
│                  WorkflowEngine.execute()                 │
│                                                           │
│  1. Acquire Browser Semaphore (max 3 concurrent)         │
│  2. Create ProactorEventLoop (Windows compatible)         │
│  3. Launch Browser (CDP or Default mode)                  │
│  4. Initialize Variable Resolver + Self-Healing Engine   │
│  5. Load workflow variables from DB                       │
│  6. Find start node (manual_trigger)                      │
│                                                           │
│  ┌─── Execute Chain Loop ──────────────────────────────┐ │
│  │                                                      │ │
│  │  For each node in chain:                            │ │
│  │    ├─ Check global timeout                          │ │
│  │    ├─ Resolve {{variables}} in params               │ │
│  │    ├─ Execute node (with per-node timeout)          │ │
│  │    │   ├─ On success: store output, log, continue   │ │
│  │    │   ├─ On failure:                               │ │
│  │    │   │   ├─ Try Self-Healing (if selector node)   │ │
│  │    │   │   ├─ Retry (if retryCount > 0)            │ │
│  │    │   │   ├─ Skip (if continueOnError)            │ │
│  │    │   │   └─ Capture error screenshot & fail       │ │
│  │    ├─ Handle condition: eval → true/false branch    │ │
│  │    ├─ Handle loop: iterate items with body chain    │ │
│  │    └─ Follow edge to next node                      │ │
│  │                                                      │ │
│  └──────────────────────────────────────────────────────┘ │
│                                                           │
│  7. Build execution metrics                               │
│  8. Update status (success/failed)                        │
│  9. Cleanup (page, browser, semaphore)                    │
└─────────────────────────────────────────────────────────┘
```

### 3.2 Self-Healing Selector Engine

셀렉터 실패 시 자동 복구하는 3단계 파이프라인:

```
원본 셀렉터 실패
       │
       v
┌──────────────────────┐
│  Stage 1: Cache      │──── 이전 복구 이력에서 동일 셀렉터 검색
│  (즉시, 0ms)         │     → 히트 시 바로 사용
└──────────┬───────────┘
           │ miss
           v
┌──────────────────────┐
│  Stage 2: Rule-Based │──── CSS 셀렉터 구문 분석 기반 대체 생성
│  (즉시, ~10ms)       │     - > 를 공백으로 완화
│                       │     - :nth-child 제거
│                       │     - 부분 매칭 (class*=)
│                       │     - ID/클래스 변환
└──────────┬───────────┘
           │ all failed
           v
┌──────────────────────┐
│  Stage 3: LLM-Based  │──── HTML 구조를 LLM에 전달하여 셀렉터 생성
│  (~2-5초)             │     - 페이지 HTML 요약 추출 (max 8KB)
│                       │     - LLM에 CSS 셀렉터 배열 요청
│                       │     - 제안된 셀렉터 순차 검증
└──────────┬───────────┘
           │ all failed
           v
┌──────────────────────┐
│  Stage 4: Structural │──── JavaScript로 페이지 구조 직접 분석
│  Analysis (~100ms)    │     - aria-label, data-testid 기반 탐색
│                       │     - 태그+클래스 조합 탐색
│                       │     - purpose 키워드 기반 매칭
└──────────────────────┘
```

**복구 이력 관리:**
- 모든 성공적 복구는 메모리 캐시에 저장 (최대 100건)
- 동일 셀렉터 재실패 시 캐시에서 즉시 복구 (Stage 1)
- 복구 이력은 `/api/system/self-healing-stats`로 조회 가능

### 3.3 Executor Catalog (28 Types)

#### Core Executors (16)

| Type | Description | Key Params |
|------|-------------|-----------|
| `url_navigate` | URL 이동 + 봇 챌린지 자동 대기 | url, wait_until, timeout |
| `click` | 3단계 폴백 클릭 (normal → scroll+force → JS) | selector, click_type, force |
| `text_input` | 텍스트 입력 (폴백: type → JS setValue) | selector, value |
| `text_extract` | 텍스트/HTML/속성 추출 (단일/다중) | selector, variable_name, all, extract_type |
| `screenshot` | 페이지/요소 캡처 | fileName, selector, full_page |
| `wait` | 시간/셀렉터/네트워크 대기 | ms, selector, wait_for |
| `file_download` | 파일 존재 확인 | filePath |
| `file_upload` | 파일 업로드 | selector, filePath |
| `excel_read` | Excel 읽기 | file_path, sheet_name |
| `excel_write` | Excel 쓰기 (스타일, 자동 너비, 필터) | filePath, data, sheet, style |
| `csv_read` | CSV 읽기 | file_path, has_header |
| `condition` | 조건 분기 (Python 표현식) | condition |
| `loop` | 반복 (리스트/횟수) | items, count |
| `save_json` | JSON 파일 저장 | data, filePath |
| `save_txt` | 텍스트 파일 저장 | content, filePath |
| `log` | 실행 로그 기록 | message, level |

#### Advanced Executors (11)

| Type | Description | Key Params |
|------|-------------|-----------|
| `keyboard` | 키보드 입력/단축키 | keys, delay |
| `select_option` | 드롭다운 선택 | selector, value, label |
| `hover` | 마우스 호버 | selector, delay_after |
| `scroll` | 페이지/요소 스크롤 | selector, x, y, behavior |
| `iframe` | iframe 컨텍스트 전환 | selector |
| `cookie` | 쿠키 관리 | action, name, value |
| `http_request` | REST API 호출 | method, url, headers, body |
| `js_execute` | JavaScript 실행 | script, variable_name |
| `tab_manage` | 탭/윈도우 관리 | action, tab_index |
| `alert_handle` | 다이얼로그 처리 | action, text |
| `element_exists` | 요소 존재 확인 | selector, timeout |

#### Communication Executor (1)

| Type | Description | Key Params |
|------|-------------|-----------|
| `email_send` | SMTP 이메일 전송 + 첨부 | to, subject, body, attachments |

### 3.4 Variable Resolver

**지원 구문:**

| 구문 | 예시 | 설명 |
|------|------|------|
| `{{var}}` | `{{username}}` | 단순 변수 |
| `{{env.KEY}}` | `{{env.API_KEY}}` | 환경변수 |
| `{{obj.key}}` | `{{response.data.name}}` | 중첩 접근 |
| `{{arr[0]}}` | `{{items[0]}}` | 배열 인덱싱 |
| `{{__now__}}` | `14:30:55` | 현재 시간 |
| `{{__date__}}` | `2026-02-25` | 오늘 날짜 |
| `{{__datetime__}}` | `2026-02-25 14:30:55` | 전체 시간 |
| `{{__timestamp__}}` | `1772064655` | Unix 타임스탬프 |
| `{{__random__}}` | `4721` | 랜덤 정수 |
| `{{__random_uuid__}}` | `a3f2c8...` | UUID4 |

### 3.5 Browser Manager

**두 가지 모드:**

| Mode | 설정 | 특징 |
|------|------|------|
| **CDP** (기본) | `BROWSER_MODE=cdp` | 실제 Chrome + CDP 연결, 봇 탐지 우회 |
| **Default** | `BROWSER_MODE=default` | Playwright Chromium + Stealth 스크립트 |

**동시성 관리:**
- `threading.Semaphore(3)` — 최대 3개 동시 실행
- 각 실행은 독립 스레드 + 독립 이벤트 루프 (ProactorEventLoop)
- Windows Playwright subprocess 호환 보장

---

## 4. AI Agent System

### 4.1 Agent Pipeline

```
사용자 명령 → LLM 분석 → 워크플로우 매칭/생성 → 파라미터 추출
                                                        │
                                                        v
                                                   사용자 확인
                                                        │
                                                        v
                                               워크플로우 실행
                                                        │
                                                        v
                                               LLM 결과 검증
```

### 4.2 LLM Integration

| Mode | Provider | Model | Use Case |
|------|----------|-------|----------|
| GROQ | Groq Cloud | llama-3.3-70b-versatile | 개발/일반 |
| INTERNAL | Ollama | gpt-oss:120b | 운영/사내 |

---

## 5. Database Schema

### 5.1 Entity Relationship

```
users ──< projects ──< workflows ──< executions ──< execution_logs
  │                                       │
  └──< agent_sessions                     └──< schedules
```

### 5.2 Core Tables

**users**: id(UUID PK), email(unique), password_hash, name, role, is_active, created_at

**projects**: id(UUID PK), owner_id(FK), name, description, status, created_at, updated_at

**workflows**: id(UUID PK), project_id, name, description, definition(JSONB), variables(JSONB), created_at, updated_at

**executions**: id(UUID PK), workflow_id, workflow_name, status, started_at, finished_at, current_node_id, progress(JSONB), result(JSONB), error_message, output_path, executed_by(FK)

**execution_logs**: id(UUID PK), execution_id(FK), node_id, level, message, details(JSONB), timestamp

**agent_sessions**: id(UUID PK), user_id(FK), instruction, status, action_type, matched_workflow_id/name, extracted_params(JSONB), confidence, execution_id, generated_definition(JSONB), verification_result/reasoning, agent_log(JSONB), llm_mode/model, created_at, finished_at

**schedules**: id(UUID PK), workflow_id(FK), user_id(FK), workflow_name, schedule_type, run_at, interval_minutes, cron_expression, is_active, last_run_at, next_run_at, run_count, max_runs, created_at, updated_at

---

## 6. Deployment

### 6.1 Docker Compose

```yaml
services:
  backend:
    port: 8000
    env: APP_ENV=prod, BROWSER_MODE=cdp, BROWSER_HEADLESS=true
    healthcheck: /api/health (30s interval)

  frontend:
    port: 80 (nginx)
    proxy: /api → backend:8000
```

### 6.2 Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL_PROD` | - | PostgreSQL 연결 문자열 |
| `JWT_SECRET` | - | JWT 서명 키 |
| `JWT_EXPIRE_MINUTES` | 30 | 토큰 만료 시간 |
| `BROWSER_MODE` | cdp | 브라우저 모드 (cdp/default) |
| `BROWSER_HEADLESS` | false (local), true (prod) | 헤드리스 모드 |
| `APP_ENV` | local | 환경 (local/prod) |
| `GROQ_API_KEY` | - | Groq LLM API 키 |
| `GROQ_MODEL` | llama-3.3-70b-versatile | LLM 모델 |
| `LLM_MODE` | GROQ | LLM 모드 (GROQ/INTERNAL) |
| `SMTP_HOST` | smtp.gmail.com | 이메일 SMTP 서버 |
| `SMTP_PORT` | 587 | SMTP 포트 |
| `SMTP_USER` | - | SMTP 계정 |
| `SMTP_PASSWORD` | - | SMTP 비밀번호 |
| `AGENT_MAX_EXECUTION_SECONDS` | 600 | 전체 실행 타임아웃 |

---

## 7. Security

### 7.1 Authentication & Authorization
- bcrypt (12 rounds) 비밀번호 해싱
- JWT HS256 토큰 인증
- 사용자별 데이터 격리 (쿼리 필터)
- CORS 화이트리스트 방식

### 7.2 Input Validation
- Pydantic 스키마 검증 (모든 API 입력)
- SQL Injection 방지 (SQLAlchemy ORM)
- XSS 방지 (프론트엔드 Vue 자동 이스케이프)

---

## 8. Template Library

### 8.1 Built-in Templates (10)

| ID | Category | Name | Difficulty |
|----|----------|------|-----------|
| `price_monitoring` | 비즈니스 인텔리전스 | 경쟁사 가격 모니터링 | Intermediate |
| `news_clipping` | 미디어 모니터링 | 뉴스 모니터링 리포트 | Beginner |
| `google_search_scrape` | 데이터 수집 | 구글 검색 결과 수집 | Beginner |
| `website_monitoring` | 인프라 모니터링 | 웹사이트 상태 점검 | Intermediate |
| `api_data_collection` | 데이터 수집 | REST API 데이터 수집 | Advanced |
| `product_detail_scrape` | 데이터 수집 | 상품 상세 정보 수집 | Intermediate |
| `social_trend_monitor` | 미디어 모니터링 | 소셜 트렌드 모니터링 | Intermediate |
| `naver_news_email` | 미디어 모니터링 | 네이버 뉴스 수집 → 이메일 전송 | Intermediate |
| `coupang_product_ranking` | 데이터 수집 | 쿠팡 상품 랭킹 Top 20 | Intermediate |
| `multi_site_comparison` | 비즈니스 인텔리전스 | 다중 사이트 비교 분석 | Advanced |
