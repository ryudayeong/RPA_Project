# RPA Automation Platform - 개발명세서

> **문서 버전:** v2.1.0
> **최종 수정일:** 2026-02-26
> **작성 목적:** 기술 지원 및 발표용 개발 명세

---

## 1. 시스템 개요

### 1.1 프로젝트 정의

본 시스템은 **자연어 기반 RPA(Robotic Process Automation) 자동화 플랫폼**으로, 사용자가 자연어로 업무를 지시하면 LLM(Large Language Model)이 실행 가능한 워크플로우를 자동 생성하고, Playwright 브라우저 엔진이 이를 실행하는 **End-to-End 지능형 업무 자동화 시스템**이다.

### 1.2 핵심 기술 스택

| 계층 | 기술 | 버전 | 역할 |
|------|------|------|------|
| **백엔드 프레임워크** | FastAPI + Uvicorn | 0.128.0 / 0.40.0 | 비동기 REST API, SSE 스트리밍 |
| **브라우저 자동화** | Playwright (Python) | 1.52.0 | CDP/Default 모드 브라우저 제어 |
| **AI 엔진** | Groq Cloud / Ollama | - | 워크플로우 생성, Self-Healing 셀렉터 복구 |
| **프론트엔드** | Vue 3 + TypeScript + Vite | 3.x / 5.x | SPA, 반응형 대시보드 |
| **상태 관리** | Pinia | 2.x | 전역 인증 상태, 알림 관리 |
| **워크플로우 에디터** | VueFlow (@vue-flow/core) | - | 노드-엣지 기반 비주얼 워크플로우 설계 |
| **스타일링** | Tailwind CSS | 3.x | 유틸리티 기반 반응형 UI |
| **데이터베이스** | PostgreSQL + SQLAlchemy | 16.x / 2.0.46 | ORM 기반 데이터 영속화 |
| **인증** | JWT (python-jose) + bcrypt | - | 토큰 기반 사용자 인증 |
| **스케줄러** | APScheduler | - | Cron/Interval/Once 기반 자동 실행 |
| **배포** | Docker Compose + Nginx | - | 컨테이너화, SSL, 리버스 프록시 |
| **실시간 모니터링** | noVNC + Xvfb + x11vnc | 1.5.0 | 웹 기반 실시간 브라우저 관제 |

### 1.3 시스템 아키텍처

```
┌─────────────────────────────────────────────────────────────────┐
│                        사용자 (브라우저)                          │
│                  https://172.20.10.158                           │
└──────────────────────────┬──────────────────────────────────────┘
                           │ HTTPS (443)
┌──────────────────────────▼──────────────────────────────────────┐
│                    Nginx (리버스 프록시)                          │
│   /           → Vue SPA (정적 파일)                              │
│   /api/       → FastAPI 백엔드 (SSE 지원)                        │
│   /vnc/       → noVNC (WebSocket, 실시간 브라우저 뷰)             │
└───────┬──────────────┬──────────────┬───────────────────────────┘
        │              │              │
   ┌────▼────┐   ┌─────▼─────┐   ┌───▼────┐
   │ Vue SPA │   │  FastAPI   │   │ noVNC  │
   │ (dist/) │   │  (:8000)   │   │ (:6080)│
   └─────────┘   └─────┬─────┘   └───┬────┘
                        │             │
          ┌─────────────┼─────────────┤
          │             │             │
   ┌──────▼──────┐ ┌───▼───┐ ┌──────▼──────┐
   │  Playwright  │ │  DB   │ │   Xvfb      │
   │  (브라우저)  │ │ PgSQL │ │ 가상 디스플레이│
   └──────┬──────┘ └───────┘ └─────────────┘
          │
   ┌──────▼──────┐
   │  LLM Server │
   │  (Ollama /  │
   │   Groq)     │
   └─────────────┘
```

---

## 2. 데이터베이스 설계

### 2.1 ERD 및 테이블 구조

총 **7개 테이블**로 구성되며, 모든 PK는 UUID(String) 타입을 사용한다.

#### User (사용자)

| 컬럼 | 타입 | 설명 |
|------|------|------|
| id | UUID (PK) | 사용자 고유 식별자 |
| email | VARCHAR (UNIQUE) | 로그인 이메일 |
| password_hash | VARCHAR | bcrypt 해시 비밀번호 |
| name | VARCHAR | 표시 이름 |
| role | VARCHAR | 역할 (user / admin) |
| is_active | VARCHAR | 활성 상태 ("true" / "false") |
| created_at | TIMESTAMP | 가입 일시 |

#### Project (프로젝트)

| 컬럼 | 타입 | 설명 |
|------|------|------|
| id | UUID (PK) | 프로젝트 식별자 |
| name | VARCHAR | 프로젝트명 |
| description | TEXT | 설명 |
| status | VARCHAR | 상태 (active) |
| owner_id | UUID (FK → User) | 소유자 |
| created_at / updated_at | TIMESTAMP | 생성/수정 일시 |

#### Workflow (워크플로우)

| 컬럼 | 타입 | 설명 |
|------|------|------|
| id | UUID (PK) | 워크플로우 식별자 |
| project_id | UUID (FK → Project) | 소속 프로젝트 |
| name | VARCHAR | 워크플로우명 |
| description | TEXT | 설명 |
| definition | JSONB | 노드/엣지 정의 `{nodes: [], edges: []}` |
| variables | JSONB | 워크플로우 변수 `{key: value}` |
| created_at / updated_at | TIMESTAMP | 생성/수정 일시 |

#### Execution (실행 이력)

| 컬럼 | 타입 | 설명 |
|------|------|------|
| id | UUID (PK) | 실행 식별자 |
| workflow_id | UUID (FK → Workflow) | 실행 대상 워크플로우 |
| workflow_name | VARCHAR | 워크플로우명 (캐시) |
| status | VARCHAR | pending / running / success / failed / cancelled |
| started_at / finished_at | TIMESTAMP | 시작/종료 시각 |
| current_node_id | VARCHAR | 실패 노드 ID |
| progress | JSONB | `{total_nodes, completed_nodes}` |
| error_message | TEXT | 오류 메시지 |
| output_path | VARCHAR | 결과 파일 경로 |
| executed_by | UUID | 실행 사용자 |

#### ExecutionLog (실행 로그)

| 컬럼 | 타입 | 설명 |
|------|------|------|
| id | UUID (PK) | 로그 식별자 |
| execution_id | UUID (FK → Execution) | 소속 실행 |
| node_id | VARCHAR | 노드 식별자 |
| level | VARCHAR | info / warn / error |
| message | TEXT | 로그 메시지 |
| details | JSONB | 상세 데이터 (파라미터, 결과, traceback 등) |
| timestamp | TIMESTAMP | 기록 시각 |

#### AgentSession (AI 에이전트 세션)

| 컬럼 | 타입 | 설명 |
|------|------|------|
| id | UUID (PK) | 세션 식별자 |
| user_id | UUID (FK → User) | 사용자 |
| instruction | TEXT | 자연어 지시문 |
| status | VARCHAR | processing → parameters_required → executing → completed |
| action_type | VARCHAR | match / create |
| matched_workflow_id | UUID | 생성/매칭된 워크플로우 |
| extracted_params | JSONB | 추출된 파라미터 |
| generated_definition | JSONB | AI 생성 워크플로우 정의 |
| agent_log | JSONB | 에이전트 처리 이력 (배열) |
| llm_mode / llm_model | VARCHAR | 사용된 LLM 정보 |
| execution_id | VARCHAR | 실행 ID (Phase 2) |
| created_at / finished_at | TIMESTAMP | 세션 시작/종료 |

#### Schedule (스케줄)

| 컬럼 | 타입 | 설명 |
|------|------|------|
| id | UUID (PK) | 스케줄 식별자 |
| workflow_id | UUID (FK → Workflow) | 대상 워크플로우 |
| schedule_type | VARCHAR | once / interval / cron |
| run_at | TIMESTAMP | 1회 실행 시각 |
| interval_minutes | INTEGER | 반복 간격 (분) |
| cron_expression | VARCHAR | Cron 표현식 |
| is_active | VARCHAR | 활성 상태 |
| run_count / max_runs | INTEGER | 실행 횟수 / 최대 횟수 |
| last_run_at / next_run_at | TIMESTAMP | 마지막/다음 실행 시각 |

### 2.2 DB 연결 전략

**Failover Chain** 패턴을 적용하여 환경에 따라 자동 연결을 수행한다.

```
1순위: DATABASE_URL 환경변수 (명시 지정)
2순위: APP_ENV=prod → DATABASE_URL_PROD
3순위: host.docker.internal (Docker 내부)
4순위: DATABASE_URL_LOCAL (로컬 개발)
```

**연결 풀 설정:**
- `pool_size=10`, `max_overflow=20`, `pool_timeout=30`
- `pool_pre_ping=True` (연결 유효성 사전 검증)

---

## 3. 백엔드 상세 설계

### 3.1 워크플로우 실행 엔진 (WorkflowEngine)

워크플로우 실행 엔진은 노드-엣지 그래프를 DFS(깊이 우선 탐색) 방식으로 순회하며 각 노드를 실행하는 **비동기 실행 코어**이다.

#### 3.1.1 실행 흐름

```
execute()
  │
  ├── BrowserManager.create_context()  ← 브라우저 인스턴스 생성
  │     └── CDP 모드 / Default 모드 자동 선택
  │
  ├── 워크플로우 변수 초기화 (DB → Context)
  │
  ├── _execute_chain(start_node, page)
  │     │
  │     ├── manual_trigger → skip (진행률만 업데이트)
  │     │
  │     ├── condition → _handle_condition()
  │     │     └── 조건 평가 → true/false 분기 라우팅
  │     │
  │     ├── loop → _handle_loop()
  │     │     └── items 순회 → body chain 반복 실행
  │     │
  │     └── 일반 노드 → _execute_node()
  │           ├── 파라미터 변수 치환 (VariableResolver)
  │           ├── 타임아웃 적용 (asyncio.wait_for)
  │           ├── run_node() 실행
  │           ├── 실패 시 Self-Healing 시도
  │           ├── Exponential Backoff 재시도
  │           └── 에러 스크린샷 자동 캡처
  │
  ├── 성공 → status="success", 메트릭 기록
  │
  └── 실패 → status="failed", error_message 기록
```

#### 3.1.2 재시도 전략 (Exponential Backoff with Jitter)

```
delay = min(base × factor^attempt, max_delay) ± jitter

base_delay  = 1.0초
factor      = 2.0
max_delay   = 30.0초
jitter_ratio = ±25%

attempt 0: ~1.0초
attempt 1: ~2.0초
attempt 2: ~4.0초
attempt 3: ~8.0초
attempt 4: ~16.0초
attempt 5: ~30.0초 (cap)
```

**에러 분류:**

| 분류 | 판별 기준 | 재시도 여부 |
|------|-----------|------------|
| **영구적 에러** | TypeError, ValueError, KeyError, "지원하지 않는 노드 타입" | 즉시 중단 |
| **일시적 에러** | timeout, network, navigation failed, target closed | 재시도 수행 |

#### 3.1.3 타임아웃 관리

| 구분 | 기본값 | 설정 방법 |
|------|--------|-----------|
| 노드 타임아웃 | 60초 | 노드 config의 `timeout` 필드 |
| 전역 타임아웃 | 600초 (10분) | `AGENT_MAX_EXECUTION_SECONDS` 환경변수 |
| 페이지 기본 타임아웃 | 30초 | `page.set_default_timeout(30000)` |
| 네비게이션 타임아웃 | 60초 | `page.set_default_navigation_timeout(60000)` |

#### 3.1.4 실행 메트릭 수집

```python
{
  "total_elapsed_ms": 45230,       # 총 소요 시간
  "nodes_executed": 15,             # 실행된 노드 수
  "errors": 1,                      # 에러 발생 수
  "retried_nodes": 2,               # 재시도 발생 노드 수
  "slowest_node": {                 # 가장 느린 노드
    "node_id": "abc123",
    "type": "text_extract",
    "elapsed_ms": 12500
  },
  "self_healing": {                 # Self-Healing 이력
    "healed_count": 1,
    "details": [{"original": "#old", "healed": "#new", "method": "auto"}]
  }
}
```

### 3.2 브라우저 관리자 (BrowserManager)

#### 3.2.1 듀얼 모드 브라우저

| 모드 | 실행 방식 | 장점 | 단점 |
|------|-----------|------|------|
| **CDP** (기본) | 시스템 Chrome → subprocess → CDP 연결 | 봇 탐지 우회 (Akamai, 네이버 등) | Chrome 설치 필요 |
| **Default** | Playwright 내장 Chromium 직접 실행 | 자체 내장, 휴대성 | 봇 탐지에 취약 |

**모드 자동 결정 로직:**
```
BROWSER_MODE=cdp (기본)
  → Chrome 바이너리 탐색 (Windows/Linux 경로)
  → 발견 시: CDP 모드 활성화
  → 미발견 시: Default 모드 폴백
```

#### 3.2.2 스텔스 기법

Default 모드에서 봇 탐지를 회피하기 위한 초기화 스크립트:

```javascript
// navigator.webdriver 속성 제거
Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
// 가짜 플러그인 배열
Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3, 4, 5] });
// 한국어 언어 설정
Object.defineProperty(navigator, 'languages', { get: () => ['ko-KR', 'ko', 'en-US', 'en'] });
// chrome.runtime 객체 존재 위장
window.chrome = { runtime: {} };
```

**컨텍스트 설정:**
- User-Agent: `Chrome/131.0.0.0`
- Viewport: `1920×1080`
- Locale: `ko-KR`
- Timezone: `Asia/Seoul`

#### 3.2.3 동시성 제어

```python
_semaphore = threading.Semaphore(3)  # 최대 3개 동시 브라우저
_cdp_port_counter = 9222             # CDP 포트 자동 할당 (9222~9230 순환)
```

**스레드 격리 모델:**
```
uvicorn (SelectorEventLoop)
  └── POST /api/workflows/{id}/execute
        └── run_engine_in_thread(engine)
              └── 새 스레드 (ProactorEventLoop)
                    └── asyncio.run(engine.execute())
                          └── Playwright → Browser → Context → Page
```

각 실행은 독립 스레드에서 독립 이벤트 루프를 생성하여 uvicorn과 완전 격리된다. Windows의 ProactorEventLoop를 사용하여 Playwright subprocess 호환성을 보장한다.

### 3.3 Self-Healing 셀렉터 엔진

웹 페이지의 DOM 구조가 변경되어 기존 CSS 셀렉터가 실패할 경우, **자동으로 대체 셀렉터를 탐색하여 복구**하는 지능형 장애 복구 시스템이다.

#### 3.3.1 복구 계층 (Recovery Hierarchy)

```
1단계: 원본 셀렉터 시도
  ↓ (실패)
2단계: 규칙 기반 대안 생성 (10~20개 변형)
  │  ├── > (직계 자식) → 공백 (후손) 변환
  │  ├── :nth-child(), :nth-of-type() 제거
  │  ├── #id → [id="id"], [data-id="id"]
  │  ├── .class → [class*="class"] (부분 매칭)
  │  ├── 복합 셀렉터 → 마지막 컴포넌트 추출
  │  └── 속성 셀렉터 → 부분 매칭 변환
  ↓ (모두 실패)
3단계: LLM 기반 복구
  │  ├── 페이지 HTML 스니펫 추출 (최대 8,000자)
  │  ├── LLM에 "실패 셀렉터 + HTML → 5개 대안 제안" 요청
  │  └── 제안된 셀렉터 순서대로 시도
  ↓ (실패)
4단계: 구조 분석 폴백
  │  └── HTML 계층 구조 파싱 → XPath 유사 대안 생성
  ↓ (실패)
5단계: 상세 에러 로그와 함께 실패 보고
```

#### 3.3.2 복구 캐시

성공한 셀렉터 복구 이력을 전역 캐시에 저장하여, 동일 URL에서 같은 셀렉터 실패 시 즉시 캐시된 대안을 사용한다.

```python
_heal_history: List[{
    "original": "#old_selector",
    "healed": "[data-id='new']",
    "url": "https://example.com/page",
    "timestamp": "2026-02-26T15:30:00Z"
}]
```

### 3.4 변수 해석기 (VariableResolver)

워크플로우 노드 파라미터 내의 `{{변수명}}` 패턴을 런타임 값으로 치환하는 엔진이다.

#### 3.4.1 지원 문법

| 문법 | 예시 | 설명 |
|------|------|------|
| 단순 참조 | `{{search_query}}` | 컨텍스트 변수 |
| 환경 변수 | `{{env.SECRET_KEY}}` | OS 환경변수 |
| 점 표기법 | `{{response.data.id}}` | 중첩 객체 접근 |
| 배열 인덱싱 | `{{items[0]}}`, `{{items[-1]}}` | 양수/음수 인덱스 |
| 혼합 접근 | `{{users[0].name}}` | 배열 + 객체 복합 |
| 내장 변수 | `{{__now__}}`, `{{__date__}}` | 시스템 변수 |

#### 3.4.2 내장 변수

| 변수명 | 출력 형식 | 예시 |
|--------|-----------|------|
| `__now__` | `HH:MM:SS` | `15:30:45` |
| `__date__` | `YYYY-MM-DD` | `2026-02-26` |
| `__datetime__` | `YYYY-MM-DD HH:MM:SS` | `2026-02-26 15:30:45` |
| `__timestamp__` | Unix 타임스탬프 | `1772089845` |
| `__random__` | 4자리 랜덤 정수 | `5823` |
| `__random_uuid__` | UUID4 (하이픈 없음) | `a1b2c3d4e5f6...` |

#### 3.4.3 타입 보존

단일 변수 참조(`{{names}}`)의 경우 원본 타입(list, dict 등)을 그대로 반환한다. 복수 변수 혼합 시(`이름: {{name}}, 나이: {{age}}`)에는 문자열로 연결한다.

### 3.5 노드 실행기 (Executors) — 27종

모든 실행기는 `BaseExecutor` 인터페이스의 `async execute(page, params, resolver)` 메서드를 구현한다.

#### 3.5.1 브라우저 조작 (11종)

| 실행기 | 기능 | 주요 파라미터 | 폴백 전략 |
|--------|------|--------------|-----------|
| `url_navigate` | URL 이동 | url, wait_for_selector | domcontentloaded → networkidle |
| `click` | 요소 클릭 | selector, click_type | 일반 → scroll+force → JavaScript 클릭 |
| `text_input` | 텍스트 입력 | selector, value | fill → click+keyboard.type → JavaScript |
| `text_extract` | 텍스트 추출 | selector, variable_name, all | textContent / innerHTML / attribute |
| `screenshot` | 스크린샷 저장 | fileName, full_page | viewport / full_page |
| `wait` | 대기 | selector+timeout / ms | 셀렉터 대기 / 고정 대기 |
| `keyboard` | 키보드 입력 | key / text | 특수키(Enter, Escape 등) / 텍스트 타이핑 |
| `hover` | 마우스 호버 | selector | - |
| `scroll` | 스크롤 | direction, amount | up/down/left/right |
| `select_option` | 드롭다운 선택 | selector, value/label | value / label 매칭 |
| `element_exists` | 요소 존재 확인 | selector, variable_name | boolean 반환 |

#### 3.5.2 페이지 관리 (4종)

| 실행기 | 기능 | 주요 파라미터 |
|--------|------|--------------|
| `iframe` | iframe 진입/탈출 | selector, action(enter/exit) |
| `tab_manage` | 탭 관리 | action(open/close/switch), url/index |
| `alert_handle` | 알림 처리 | action(accept/dismiss/type) |
| `cookie` | 쿠키 관리 | action(set/delete/clear), name, value |

#### 3.5.3 데이터 처리 (7종)

| 실행기 | 기능 | 주요 파라미터 |
|--------|------|--------------|
| `excel_write` | 엑셀 저장 | filePath, data, sheet |
| `excel_read` | 엑셀 읽기 | file_path, sheet_name |
| `csv_read` | CSV 읽기 | filePath, delimiter |
| `save_json` | JSON 저장 | filePath, data |
| `save_txt` | 텍스트 저장 | filePath, text |
| `http_request` | HTTP 호출 | url, method, body, variable_name |
| `js_execute` | JavaScript 실행 | script, variable_name |

#### 3.5.4 흐름 제어 (3종)

| 실행기 | 기능 | 주요 파라미터 |
|--------|------|--------------|
| `condition` | 조건 분기 | expression (JavaScript boolean 평가) |
| `loop` | 반복 | items_source, item_variable, index_variable |
| `log` | 로그 출력 | message, level(info/warn/error) |

#### 3.5.5 커뮤니케이션 (2종)

| 실행기 | 기능 | 주요 파라미터 |
|--------|------|--------------|
| `email_send` | SMTP 이메일 발송 | to, subject, body, attachments |
| `smart_email_send` | AI 이메일 발송 | to, topic → LLM이 제목/본문 자동 생성 |

### 3.6 AI 에이전트 시스템

#### 3.6.1 2-Phase 실행 프로토콜

자연어 지시를 워크플로우로 변환하고 실행하는 과정을 **2단계로 분리**하여, 사용자가 파라미터를 확인/수정할 수 있는 중간 체크포인트를 제공한다.

```
[Phase 1: 워크플로우 생성 + 파라미터 추출]

  사용자 지시 입력
      │
      ▼
  analyzing ─── LLM 지시 분석
      │
      ▼
  creating ──── LLM이 워크플로우 계획(steps) 생성
      │           ├── 27종 노드 타입 레퍼런스 제공
      │           ├── 검증된 셀렉터 목록 포함
      │           └── 3회 재시도 (실패 피드백 반영)
      ▼
  create_plan ── 계획 표시 (N단계 스텝 목록)
      │
      ▼
  created ────── Plan → Definition 변환 (순수 Python)
      │           └── WorkflowBuilder: nodes + edges 자동 배치
      ▼
  extracting ─── 파라미터 추출 + 자격증명 자동 인식
      │           ├── instruction에서 아이디/비밀번호 패턴 감지
      │           ├── 이메일 주소 자동 추출
      │           └── 변수 분류 (자격증명 vs 일반)
      ▼
  parameters_required ←── [Phase 1 종료, 사용자 확인 대기]


[Phase 2: 실행]

  사용자 파라미터 확인/수정 → 실행 버튼
      │
      ▼
  executing ──── 실행 준비 (Execution 레코드 생성)
      │
      ▼
  started ────── WorkflowEngine 실행 (별도 스레드)
      │
      ▼
  execution_log ── 실시간 로그 스트리밍 (DB 폴링 → SSE)
      │              └── 1초 간격 폴링, 최대 600초
      ▼
  done ─────────── 실행 완료 (성공/실패)
```

#### 3.6.2 LLM 클라이언트 이중화

| 모드 | 서비스 | 모델 | 용도 |
|------|--------|------|------|
| **GROQ** (개발) | Groq Cloud API | llama-3.3-70b-versatile | 빠른 개발/테스트 |
| **INTERNAL** (운영) | 사내 Ollama 서버 | gpt-oss:120b | 운영 환경, 데이터 보안 |

**Ollama 클라이언트 타임아웃 설정:**
```python
Timeout(connect=15.0, read=600.0, write=15.0, pool=15.0)
```
> 120B 파라미터 모델의 복잡 프롬프트 처리에 최대 170초 이상 소요되므로, read 타임아웃을 600초로 설정.

#### 3.6.3 자격증명 자동 추출

사용자 지시문에서 아이디/비밀번호/이메일을 자동 감지하는 정규표현식 기반 추출 시스템:

```python
# 지원 패턴
"아이디/비밀번호로 로그인"           → (id, pw) 추출
"아이디: xxx, 비밀번호: yyy"        → (id, pw) 추출
"id: xxx pw: yyy"                  → (id, pw) 추출
"curie01@yu.ac.kr 메일주소로"       → 이메일 추출
```

추출된 값은 워크플로우 변수의 빈 자격증명 필드에 자동으로 채워진다.

#### 3.6.4 검증된 셀렉터 레퍼런스

LLM 프롬프트에 주요 사이트의 **검증된 CSS 셀렉터**를 포함하여 생성 정확도를 향상:

| 사이트 | 셀렉터 | 용도 |
|--------|--------|------|
| 네이버 로그인 | `#id`, `#pw`, `.btn_login` | 로그인 폼 |
| 네이버 메일 | `#recipient_input_element`, `#subject_title`, `.editor_area iframe`, `button.button_write_task` | 메일 작성 |
| 쿠팡 | `[class*="productName"]`, `[class*="priceValue"]` | 상품 정보 |
| 구글 | `h3` | 검색 결과 |

### 3.7 스케줄러 엔진

APScheduler 기반의 워크플로우 자동 실행 시스템으로, 3가지 스케줄 유형을 지원한다.

| 유형 | 트리거 | 예시 |
|------|--------|------|
| **once** | DateTrigger | 2026-03-01 09:00 1회 실행 |
| **interval** | IntervalTrigger | 매 30분마다 반복 |
| **cron** | CronTrigger | `0 9 * * MON-FRI` (평일 09시) |

**생명주기:**
```
앱 시작 → init_scheduler() → DB에서 활성 스케줄 로드 → APScheduler 등록
  → 트리거 시점 도달 → _run_scheduled_workflow() 호출
    → Execution 생성 → run_engine_in_thread() → run_count 증가
    → max_runs 도달 시 자동 비활성화
앱 종료 → scheduler.shutdown(wait=False)
```

### 3.8 구조화 로깅 시스템

#### 콘솔 출력 (ColorConsoleFormatter)

```
[15:30:45] [I] [workflow_engine] >> [abc123] click | 로그인 버튼 클릭 | params=['selector']
[15:30:46] [I] [workflow_engine] [OK] [abc123] click (1200ms)
```

#### 파일 출력 (JSON Lines)

```json
{"ts":"2026-02-26T15:30:45.123Z","level":"INFO","logger":"rpa.engine","message":"click 완료","execution_id":"abc123","node_id":"node456","duration_ms":1200}
```

**로테이션 정책:** 10MB × 5파일, UTF-8 인코딩

---

## 4. 프론트엔드 상세 설계

### 4.1 아키텍처 개요

```
src/
  ├── main.ts                    # Vue 앱 진입점, 플러그인 등록
  ├── App.vue                    # 루트 컴포넌트
  ├── api/index.ts               # Axios 인스턴스 + API 메서드
  ├── types/api.ts               # TypeScript 타입 정의
  ├── router/index.ts            # Vue Router 설정 + 인증 가드
  ├── stores/
  │   ├── auth.ts                # Pinia 인증 스토어
  │   └── notifications.ts       # 토스트 알림 스토어
  ├── layouts/
  │   └── MainLayout.vue         # 사이드바 + 헤더 + router-view
  ├── views/                     # 페이지 단위 컴포넌트 (11개)
  └── components/
      └── editor/                # 워크플로우 에디터 전용 컴포넌트
```

### 4.2 Pinia 상태 관리

#### 4.2.1 인증 스토어 (auth.ts)

```typescript
export const useAuthStore = defineStore('auth', () => {
  // 반응형 상태
  const user = ref<UserResponse | null>(null)
  const token = ref<string | null>(null)
  const loading = ref(false)
  const error = ref<string | null>(null)

  // 계산 속성
  const isAuthenticated = computed(() => !!token.value)

  // 액션
  async function login(data: LoginRequest): Promise<void>
  async function register(data: RegisterRequest): Promise<void>
  function logout(): void

  return { user, token, loading, error, isAuthenticated, login, register, logout }
})
```

**토큰 영속화:** `localStorage.setItem('access_token', token)`
**자동 로그아웃:** Axios 응답 인터셉터에서 401 수신 시 `logout()` 호출 → 로그인 페이지 리다이렉트

#### 4.2.2 HTTP 클라이언트 인터셉터

```typescript
// 요청 인터셉터: JWT 토큰 자동 주입
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('access_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

// 응답 인터셉터: 401 → 자동 로그아웃
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem('access_token')
      window.location.href = '/login'
    }
    return Promise.reject(error)
  }
)
```

### 4.3 SSE 실시간 관제

#### 4.3.1 Agent SSE 스트리밍

AI 에이전트의 2-Phase 실행은 **Server-Sent Events(SSE)**를 통해 실시간으로 프론트엔드에 전달된다.

```typescript
// Phase 1: 워크플로우 생성 스트리밍
agentApi.run(instruction, (event: AgentEvent) => {
  events.value.push(event)

  if (event.step === 'parameters_required') {
    // Phase 1 종료 → 파라미터 확인 UI 표시
    awaitingParamConfirmation.value = true
    paramMetadata.value = event.variable_metadata
  }
})

// Phase 2: 실행 로그 스트리밍
agentApi.executeSession(sessionId, params, (event: AgentEvent) => {
  events.value.push(event)  // 실시간 로그 업데이트
})
```

#### 4.3.2 Execution SSE 스트리밍

워크플로우 실행 상세 페이지에서는 SSE로 실시간 로그와 상태를 수신한다.

```typescript
executionsApi.stream(execId, (event) => {
  if (event.type === 'status') {
    // 상태 업데이트 (progress, status)
    execution.value = { ...execution.value, ...event }
  } else if (event.type === 'log') {
    // 중복 방지 후 로그 추가
    if (!logs.value.some(l => l.id === event.id)) {
      logs.value.push(event)
    }
  } else if (event.type === 'done') {
    // 완료 시 파일 목록 갱신
    executionsApi.getFiles(execId).then(res => files.value = res.files)
  }
}, abortController.signal)
```

**폴백 전략:** SSE 연결 실패 시 3초 간격 HTTP 폴링으로 자동 전환.

### 4.4 주요 화면 구성

#### 4.4.1 대시보드 (DashboardView)

실행 통계, 일별 추이, 상태 분포, 성능 지표를 시각화하는 관제 화면.

| 위젯 | 데이터 소스 | 시각화 |
|------|------------|--------|
| 실행 중 카운트 | `/api/dashboard/summary` | 숫자 카드 (실시간) |
| 활성 스케줄 수 | `/api/dashboard/summary` | 숫자 카드 |
| 일별 실행 추이 | `/api/dashboard/stats` | 라인 차트 (7일) |
| 상태 분포 | `/api/dashboard/stats` | 도넛 차트 (성공/실패/취소) |
| 상위 워크플로우 | `/api/dashboard/stats` | 가로 막대 차트 |
| 시간대별 분포 | `/api/dashboard/stats` | 히트맵 (24시간) |
| 평균 실행 시간 | `/api/dashboard/stats` | 수치 표시 |

#### 4.4.2 워크플로우 에디터 (WorkflowEditorView)

**VueFlow** 기반의 노드-엣지 비주얼 편집기.

**기능:**
- 드래그 앤 드롭 노드 배치 (27종 노드 팔레트)
- 엣지 연결 (sourceHandle → targetHandle)
- 노드 설정 패널 (우측 사이드바)
  - 파라미터 입력 폼
  - outputVariable 설정
  - 재시도/타임아웃 설정
- 컨텍스트 메뉴 (노드 추가/삭제)
- 실시간 자동 저장 (debounce 1초)
- 워크플로우 검증 후 실행
- 변수 관리 다이얼로그

**커스텀 노드 컴포넌트 (ActionNode.vue):**
- 27종 노드 타입별 고유 SVG 아이콘
- 상태 표시 (실행 중/성공/실패)
- 입출력 핸들 (조건: true/false, 루프: body/done)

#### 4.4.3 AI 에이전트 (AgentView)

자연어 채팅 인터페이스로 RPA 작업을 지시하는 화면.

**UI 구성:**
- 채팅 형태의 이벤트 스트림 (단계별 색상 구분)
- 파라미터 확인 폼 (자격증명/일반 분리, 비밀번호 마스킹)
- 파라미터 입력 현황 프로그레스 바
- **실시간 브라우저 보기** 버튼 (noVNC 연동)
  - 새 창 열기: 독립 팝업에서 브라우저 모니터링
  - 인라인 보기: 페이지 내 iframe 임베드
- 세션 히스토리 사이드바
- 예제 워크플로우 퀵 선택

**단계별 시각적 표현:**

| 단계 | 아이콘 | 색상 | 라벨 |
|------|--------|------|------|
| analyzing | CPU | 파랑 | AI 분석 |
| creating | 망치 | 파랑 | 생성 중 |
| create_plan | 지도 | 보라 | 설계 완료 |
| created | 패키지 | 초록 | 생성 완료 |
| parameters_required | 편집 | 노랑 | 파라미터 확인 |
| executing | 번개 | 노랑 | 준비 중 |
| started | 재생 | 파랑 | 실행 시작 |
| execution_log | 터미널 | 회색 | 실행 로그 |
| done | 체크 | 초록 | 완료 |
| error | X | 빨강 | 오류 |

#### 4.4.4 실행 상세 (ExecutionDetailView)

| 영역 | 기능 |
|------|------|
| **상태 카드** | 실행 상태, 소요 시간, 노드 진행률 바 |
| **실시간 브라우저** | noVNC 임베드 (실행 중일 때만 표시) |
| **타임라인** | 노드별 로그 그룹핑, 성공/실패 도트 표시 |
| **전체 로그** | 시간순 테이블, 레벨별 필터링 (info/warn/error) |
| **파일 탭** | 생성 파일 목록, 이미지/JSON/텍스트 미리보기, 다운로드 |
| **에러 해결 제안** | 에러 메시지 분석 → 해결 방안 자동 제시 |

### 4.5 라우팅 및 인증 가드

```typescript
// 보호된 라우트 (로그인 필수)
/                        → 대시보드
/projects                → 프로젝트 목록
/projects/:id/workflows  → 워크플로우 목록
/workflows/:id/editor    → 워크플로우 에디터
/executions              → 실행 이력
/executions/:id          → 실행 상세
/agent                   → AI 에이전트
/schedules               → 스케줄 관리
/templates               → 템플릿 갤러리

// 공개 라우트
/login                   → 로그인
/register                → 회원가입
```

**네비게이션 가드:**
```typescript
router.beforeEach((to, from, next) => {
  if (to.meta.requiresAuth && !token) return next('/login')
  if (to.meta.guest && token) return next('/')
  next()
})
```

---

## 5. 인프라 및 배포

### 5.1 Docker Compose 구성

```yaml
services:
  backend:
    image: playwright/python:v1.52.0-noble (base)
    ports: 8000 (API), 6080 (noVNC)
    volumes: rpa-output:/app/output
    healthcheck: curl /api/health (30초 간격)
    environment:
      - APP_ENV=prod
      - BROWSER_HEADLESS=false    # 가상 디스플레이 렌더링
      - DISPLAY=:99               # Xvfb 디스플레이
      - LLM_MODE=INTERNAL
      - INTERNAL_LLM_MODEL=gpt-oss:120b

  frontend:
    image: nginx:alpine
    ports: 80 (HTTP→HTTPS 리다이렉트), 443 (HTTPS)
    volumes: SSL 인증서 마운트
    depends_on: backend
```

### 5.2 실시간 브라우저 모니터링 (noVNC)

Docker 컨테이너 내부에서 실제 브라우저가 가상 디스플레이에 렌더링되며, VNC를 통해 웹 브라우저에서 실시간 관제할 수 있다.

```
[컨테이너 내부]
  Xvfb (:99)          ← 1920×1080 가상 디스플레이
    │
    ├── Playwright     ← headless=false, DISPLAY=:99
    │     └── Chromium ← 실제 브라우저 렌더링
    │
    ├── x11vnc         ← 디스플레이 캡처 → VNC 프로토콜 (5900)
    │
    └── websockify     ← VNC → WebSocket 변환 (6080)
          └── noVNC    ← 웹 클라이언트 (vnc.html)

[외부 접속]
  https://서버주소/vnc/vnc.html
    → nginx 프록시 → websockify (6080) → x11vnc → 가상 디스플레이
```

### 5.3 Nginx 리버스 프록시

```
HTTP (:80)  → 301 → HTTPS (:443)
HTTPS (:443)
  ├── /          → Vue SPA (try_files → index.html)
  ├── /api/      → FastAPI (:8000), SSE 지원 (proxy_buffering off)
  └── /vnc/      → noVNC (:6080), WebSocket 지원 (Upgrade 헤더)
```

**SSL:** 자체 서명 인증서 (10년 유효), TLS 1.2/1.3

### 5.4 로컬 개발 환경

| 항목 | 설정 |
|------|------|
| APP_ENV | local |
| BROWSER_HEADLESS | false (크롬 창 직접 확인) |
| BROWSER_MODE | cdp (시스템 Chrome 사용) |
| LLM_MODE | GROQ (Groq Cloud, 빠른 응답) |
| DB | localhost:5432/basic |
| 프론트엔드 | Vite dev server (:5173) |
| 백엔드 | Uvicorn (:8000, --reload) |

---

## 6. API 명세

### 6.1 인증 API

| 메서드 | 경로 | 설명 |
|--------|------|------|
| POST | `/api/auth/register` | 회원가입 (email, password, name) → JWT 토큰 |
| POST | `/api/auth/login` | 로그인 (email, password) → JWT 토큰 |
| GET | `/api/auth/me` | 현재 사용자 정보 조회 |
| GET | `/api/auth/logout` | 로그아웃 |

### 6.2 프로젝트/워크플로우 API

| 메서드 | 경로 | 설명 |
|--------|------|------|
| POST | `/api/projects` | 프로젝트 생성 |
| GET | `/api/projects` | 프로젝트 목록 |
| PUT | `/api/projects/{id}` | 프로젝트 수정 |
| DELETE | `/api/projects/{id}` | 프로젝트 삭제 |
| POST | `/api/projects/{pid}/workflows` | 워크플로우 생성 |
| GET | `/api/projects/{pid}/workflows` | 워크플로우 목록 |
| GET | `/api/workflows/{id}` | 워크플로우 상세 |
| PUT | `/api/workflows/{id}` | 워크플로우 수정 |
| DELETE | `/api/workflows/{id}` | 워크플로우 삭제 |

### 6.3 실행 API

| 메서드 | 경로 | 설명 |
|--------|------|------|
| POST | `/api/workflows/{id}/execute` | 워크플로우 실행 (비동기) |
| GET | `/api/executions` | 실행 이력 목록 (필터, 페이징) |
| GET | `/api/executions/{id}` | 실행 상세 |
| GET | `/api/executions/{id}/logs` | 실행 로그 (SSE 스트리밍) |
| POST | `/api/executions/{id}/cancel` | 실행 취소 |
| GET | `/api/executions/{id}/output-files` | 출력 파일 목록 |
| GET | `/api/executions/{id}/output-files/{name}` | 파일 다운로드 |

### 6.4 AI 에이전트 API

| 메서드 | 경로 | 설명 |
|--------|------|------|
| POST | `/api/agent/run` | 자연어 지시 처리 (SSE, Phase 1) |
| POST | `/api/agent/sessions/{id}/execute` | 파라미터 확인 후 실행 (SSE, Phase 2) |
| GET | `/api/agent/sessions` | 세션 목록 |
| GET | `/api/agent/sessions/{id}` | 세션 상세 |
| POST | `/api/agent/sessions/{id}/verify` | 실행 결과 검증 |

### 6.5 스케줄/대시보드/시스템 API

| 메서드 | 경로 | 설명 |
|--------|------|------|
| CRUD | `/api/schedules` | 스케줄 관리 |
| GET | `/api/dashboard/summary` | 대시보드 요약 |
| GET | `/api/dashboard/stats` | 통계 데이터 |
| GET | `/api/templates` | 템플릿 목록 |
| POST | `/api/templates/{id}/instantiate` | 템플릿 인스턴스화 |
| GET | `/api/health` | 헬스 체크 |
| GET | `/api/system/info` | 시스템 정보 |
| GET | `/api/system/self-healing-stats` | Self-Healing 통계 |

---

## 7. 보안 설계

### 7.1 인증 및 인가

| 항목 | 구현 |
|------|------|
| 비밀번호 해싱 | bcrypt (passlib, 자동 솔트) |
| 토큰 방식 | JWT (HS256, 30분 만료) |
| 토큰 전달 | `Authorization: Bearer <token>` |
| 토큰 저장 | localStorage |
| 행 수준 접근 제어 | owner_id / user_id 필터링 |

### 7.2 통신 보안

| 항목 | 구현 |
|------|------|
| HTTPS | 자체 서명 SSL (TLS 1.2/1.3) |
| HTTP → HTTPS | 301 리다이렉트 강제 |
| CORS | 운영 환경: 허용 도메인 명시 |

### 7.3 데이터 보호

| 항목 | 구현 |
|------|------|
| 자격증명 마스킹 | UI에서 `****` 처리, 로그에 비포함 |
| 환경 변수 | `.env` 파일 (Git 미포함) |
| SQL 인젝션 | SQLAlchemy ORM (파라미터 바인딩) |
| 입력 검증 | Pydantic 모델 기반 |

---

## 8. 성능 및 제약 사항

### 8.1 성능 지표

| 항목 | 수치 |
|------|------|
| 최대 동시 브라우저 | 3개 |
| 노드 타임아웃 (기본) | 60초 |
| 전체 실행 타임아웃 | 600초 (10분) |
| 루프 최대 반복 | 1,000회 |
| Self-Healing 시도 | 최대 3단계 (규칙→LLM→구조) |
| HTML 추출 제한 | 8,000자 |
| SSE 폴링 간격 | 1초 |
| DB 연결 풀 | 10 (최대 30) |

### 8.2 리소스 사용량

| 항목 | 예상 |
|------|------|
| 메모리 (실행당) | 100~200 MB (브라우저 컨텍스트) |
| 디스크 (출력) | 실행별 스크린샷, 로그, 파일 |
| LLM 응답 시간 | GROQ: ~5초, Ollama 120B: ~170초 |

---

## 9. 코드 규모

| 구성 요소 | 기술 | 추정 코드량 |
|-----------|------|------------|
| 워크플로우 엔진 | Python (async) | ~800 라인 |
| 브라우저 관리자 | Python (Playwright) | ~280 라인 |
| Self-Healing | Python (LLM + 규칙) | ~300 라인 |
| 변수 해석기 | Python (정규표현식) | ~170 라인 |
| 스케줄러 | Python (APScheduler) | ~240 라인 |
| 27종 실행기 | Python (async) | ~3,000 라인 |
| AI 에이전트 | Python (LLM 연동) | ~1,500 라인 |
| API 라우터 | Python (FastAPI) | ~1,500 라인 |
| DB 모델 + 마이그레이션 | Python (SQLAlchemy) | ~500 라인 |
| **백엔드 합계** | | **~8,300 라인** |
| 프론트엔드 뷰 (11개) | Vue 3 + TypeScript | ~4,500 라인 |
| 컴포넌트 + 스토어 | Vue 3 + Pinia | ~1,000 라인 |
| API 클라이언트 + 타입 | TypeScript | ~500 라인 |
| **프론트엔드 합계** | | **~6,000 라인** |
| **총 합계** | | **~14,300 라인** |
