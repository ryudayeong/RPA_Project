# RPA Lite Edition — 기술 상세 명세서 (Technical Specification)

> **문서 버전**: 1.0.0
> **최종 수정일**: 2025-02-18
> **작성 기준**: 실제 소스 코드 정적 분석 기반

---

## 목차

1. [시스템 개요 및 기술 스택](#1-시스템-개요-및-기술-스택)
2. [시스템 아키텍처](#2-시스템-아키텍처)
3. [데이터베이스 상세 설계](#3-데이터베이스-상세-설계)
4. [핵심 엔진 로직 분석](#4-핵심-엔진-로직-분석)
5. [보안 및 인증 메커니즘](#5-보안-및-인증-메커니즘)
6. [인프라 및 배포 전략](#6-인프라-및-배포-전략)
7. [기술적 난제 해결 사례](#7-기술적-난제-해결-사례)

---

## 1. 시스템 개요 및 기술 스택

### 1.1 프로젝트 정의

RPA Lite Edition은 **비개발자가 웹 브라우저 자동화 워크플로우를 시각적으로 설계·실행·관리**할 수 있는 경량 RPA(Robotic Process Automation) 플랫폼이다. 엔터프라이즈 RPA 솔루션(UiPath, Automation Anywhere)의 핵심 가치를 계승하면서, 다음 세 가지 설계 원칙을 차별점으로 한다.

| 원칙 | 설명 |
|------|------|
| **경량화** | 단일 `main.py` 엔트리포인트로 전체 백엔드 부트스트랩. Docker Compose 2-서비스 구성으로 5분 내 배포 가능 |
| **비동기 자동화** | Playwright 비동기 API를 별도 ProactorEventLoop 스레드에서 구동하여, 최대 3개 브라우저 병렬 실행 지원 |
| **보안성** | JWT Bearer 토큰 기반 전 API 인증. Blob 다운로드 방식으로 파일 스트리밍 경로까지 인증 적용 |

### 1.2 기술 스택 상세

#### Backend

| 라이브러리 | 버전 | 역할 |
|-----------|------|------|
| Python | 3.11 | 런타임 |
| FastAPI | 0.128.0 | 비동기 REST API 프레임워크 |
| Uvicorn | 0.40.0 | ASGI 서버 |
| SQLAlchemy | 2.0.46 | ORM (Declarative Base) |
| psycopg2-binary | 2.9.10 | PostgreSQL 드라이버 |
| Playwright | 1.52.0 | 비동기 브라우저 자동화 |
| python-jose | 3.4.0 | JWT 토큰 인코딩/디코딩 |
| passlib + bcrypt | 1.7.4 / 4.3.0 | 비밀번호 해싱 (bcrypt) |
| python-dotenv | 1.2.1 | `.env` 환경변수 로더 |
| openpyxl | 3.1.5 | Excel 읽기/쓰기 |

#### Frontend

| 라이브러리 | 버전 | 역할 |
|-----------|------|------|
| Vue.js | 3.5.25 | SPA 프레임워크 (Composition API) |
| Vue Router | 5.0.2 | 클라이언트 사이드 라우팅 |
| Pinia | 3.0.4 | 상태 관리 |
| Vue Flow | 1.48.2 | 노드 기반 워크플로우 에디터 |
| Axios | 1.13.5 | HTTP 클라이언트 + 인터셉터 |
| Tailwind CSS | 4.1.18 | 유틸리티 기반 CSS (Vite 플러그인) |
| Vite | 7.3.1 | 빌드 도구 |
| TypeScript | 5.9.3 | 정적 타입 시스템 |

#### Infrastructure

| 기술 | 역할 |
|------|------|
| PostgreSQL | 관계형 데이터베이스 (JSONB 지원) |
| Docker + Docker Compose | 컨테이너 오케스트레이션 |
| Nginx | 프론트엔드 정적 파일 서빙 + API 리버스 프록시 |

---

## 2. 시스템 아키텍처

### 2.1 전체 인터랙션 구조

```mermaid
graph TB
    subgraph "Frontend (Vue 3 + Nginx)"
        UI[Vue SPA<br/>:80]
        VF[Vue Flow Editor]
        AX[Axios + JWT Interceptor]
    end

    subgraph "Backend (FastAPI + Uvicorn)"
        API[FastAPI App<br/>:8000]
        AUTH[dependencies.py<br/>JWT Auth]
        RT_AUTH[routers/auth.py]
        RT_PROJ[routers/projects.py]
        RT_WF[routers/workflows.py]
        RT_DASH[routers/dashboard.py]
    end

    subgraph "Execution Engine (Daemon Thread)"
        ENG[WorkflowEngine]
        RUN[runner.py<br/>16 Executors]
        BM[BrowserManager<br/>Semaphore=3]
        PW[Playwright<br/>Chromium]
        RES[VariableResolver<br/>이중중괄호 파서]
    end

    subgraph "Database"
        PG[(PostgreSQL<br/>JSONB)]
    end

    UI --> |HTTPS /api/*| AX
    AX --> |Bearer Token| API
    API --> AUTH
    API --> RT_AUTH & RT_PROJ & RT_WF & RT_DASH
    RT_WF --> |run_engine_in_thread| ENG
    ENG --> RUN --> PW
    ENG --> RES
    ENG --> BM
    API --> PG
    ENG --> PG
```

### 2.2 요청 흐름 (Workflow Execution)

```mermaid
sequenceDiagram
    participant U as Browser (Vue)
    participant N as Nginx (:80)
    participant F as FastAPI (:8000)
    participant T as Engine Thread
    participant P as Playwright
    participant DB as PostgreSQL

    U->>N: POST /api/workflows/{id}/execute
    N->>F: Reverse Proxy
    F->>DB: INSERT Execution (status=pending)
    F->>T: run_engine_in_thread(engine)
    F-->>U: 200 OK (execution_id)

    Note over T: 새 스레드 + ProactorEventLoop

    T->>DB: UPDATE status=running
    T->>P: launch(headless) → new_page()
    loop 각 노드 순차 실행
        T->>P: executor.execute(page, params, resolver)
        T->>DB: INSERT ExecutionLog
    end
    T->>P: cleanup(pw, browser, context)
    T->>DB: UPDATE status=success
```

### 2.3 Playwright 이벤트 루프 분리의 기술적 이유

Windows 환경에서 Uvicorn은 기본적으로 `SelectorEventLoop`를 사용한다. 그러나 Playwright의 비동기 API는 내부적으로 subprocess transport를 통해 브라우저 프로세스와 통신하며, 이 transport는 Windows에서 **`ProactorEventLoop`에서만 지원**된다.

두 이벤트 루프는 동일 스레드에서 공존할 수 없으므로, `browser.py`의 `run_engine_in_thread()` 함수가 **별도 daemon 스레드**를 생성하고, 해당 스레드 내부에서 `asyncio.WindowsProactorEventLoopPolicy()`를 설정한 뒤 `asyncio.run(engine.execute())`를 호출한다.

```python
# browser.py:74-87 — 스레드 격리 핵심 로직
def _worker():
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
    asyncio.run(engine.execute())

thread = threading.Thread(target=_worker, daemon=True, name="workflow-engine")
thread.start()
```

이 전략의 핵심 이점:
- Uvicorn의 `SelectorEventLoop`는 전혀 수정하지 않음 (API 안정성 보장)
- 각 실행마다 독립된 이벤트 루프 → Playwright 인스턴스 간 크로스-루프 오염 불가
- `daemon=True` 설정으로 메인 프로세스 종료 시 자동 정리

---

## 3. 데이터베이스 상세 설계

### 3.1 ERD (Entity Relationship Diagram)

```mermaid
erDiagram
    USERS ||--o{ PROJECTS : "owner_id"
    USERS ||--o{ EXECUTIONS : "executed_by"
    PROJECTS ||--o{ WORKFLOWS : "project_id"
    WORKFLOWS ||--o{ EXECUTIONS : "workflow_id"
    EXECUTIONS ||--o{ EXECUTION_LOGS : "execution_id"

    USERS {
        string id PK "UUID v4"
        string email UK "UNIQUE INDEX"
        string password_hash "bcrypt"
        string name
        string role "user | admin"
        string is_active "true | false"
        datetime created_at
    }

    PROJECTS {
        string id PK "UUID v4"
        string name
        text description
        string status "active | archived"
        string owner_id FK
        datetime created_at
        datetime updated_at
    }

    WORKFLOWS {
        string id PK "UUID v4"
        string project_id FK
        string name
        text description
        jsonb definition "nodes + edges"
        jsonb variables
        datetime created_at
        datetime updated_at
    }

    EXECUTIONS {
        string id PK "UUID v4"
        string workflow_id FK
        string workflow_name "캐싱"
        string status "pending|running|success|failed|cancelled"
        datetime started_at
        datetime finished_at
        string current_node_id
        jsonb progress "total/completed nodes"
        jsonb result
        text error_message
        string output_path "output/exec-id/"
        string executed_by FK "NOT NULL"
    }

    EXECUTION_LOGS {
        string id PK "UUID v4"
        string execution_id FK
        string node_id
        string level "info|warn|error"
        text message
        jsonb details
        datetime timestamp
    }
```

### 3.2 테이블 상세 명세

#### `users` 테이블

| 컬럼 | 타입 | 제약조건 | 설명 |
|------|------|---------|------|
| `id` | `VARCHAR` | PK, default=`uuid4()` | 사용자 고유 식별자 |
| `email` | `VARCHAR` | UNIQUE, INDEX, NOT NULL | 로그인 이메일 |
| `password_hash` | `VARCHAR` | NOT NULL | bcrypt 해시 (`passlib.CryptContext`) |
| `name` | `VARCHAR` | NOT NULL | 사용자 표시명 |
| `role` | `VARCHAR` | default=`"user"` | 권한 등급 (`user` / `admin`) |
| `is_active` | `VARCHAR` | default=`"true"` | 계정 활성화 상태 |
| `created_at` | `TIMESTAMP` | default=`utcnow()` | 가입 일시 |

#### `workflows` 테이블

| 컬럼 | 타입 | 제약조건 | 설명 |
|------|------|---------|------|
| `id` | `VARCHAR` | PK | 워크플로우 고유 식별자 |
| `project_id` | `VARCHAR` | NOT NULL | 소속 프로젝트 FK |
| `name` | `VARCHAR` | NOT NULL | 워크플로우 명칭 |
| `description` | `TEXT` | nullable | 설명 |
| `definition` | `JSONB` | NOT NULL | Vue Flow의 `{nodes: [], edges: []}` 구조 |
| `variables` | `JSONB` | default=`{}` | 워크플로우 레벨 변수 저장소 |
| `created_at` | `TIMESTAMP` | default=`utcnow()` | 생성 일시 |
| `updated_at` | `TIMESTAMP` | auto-update | 최종 수정 일시 |

#### `executions` 테이블

| 컬럼 | 타입 | 제약조건 | 설명 |
|------|------|---------|------|
| `id` | `VARCHAR` | PK | 실행 고유 식별자 = 결과 폴더명 |
| `workflow_id` | `VARCHAR` | NOT NULL | 실행 대상 워크플로우 FK |
| `workflow_name` | `VARCHAR` | nullable | 워크플로우명 캐싱 (조회 성능) |
| `status` | `VARCHAR` | default=`"pending"` | 상태 머신: `pending→running→success/failed/cancelled` |
| `started_at` | `TIMESTAMP` | default=`utcnow()` | 실행 시작 시각 |
| `finished_at` | `TIMESTAMP` | nullable | 실행 종료 시각 |
| `current_node_id` | `VARCHAR` | nullable | 현재 실행 중인 노드 ID |
| `progress` | `JSONB` | nullable | `{"total_nodes": N, "completed_nodes": M}` |
| `result` | `JSONB` | nullable | 실행 결과 요약 |
| `error_message` | `TEXT` | nullable | 실패 시 에러 메시지 |
| `output_path` | `VARCHAR` | nullable | `output/{execution_id}/` 절대 경로 |
| `executed_by` | `VARCHAR` | NOT NULL | 실행자 사용자 ID FK |

#### `execution_logs` 테이블

| 컬럼 | 타입 | 제약조건 | 설명 |
|------|------|---------|------|
| `id` | `VARCHAR` | PK | 로그 고유 식별자 |
| `execution_id` | `VARCHAR` | NOT NULL | 소속 실행 FK |
| `node_id` | `VARCHAR` | nullable | 해당 노드 ID |
| `level` | `VARCHAR` | NOT NULL | `info` / `warn` / `error` |
| `message` | `TEXT` | NOT NULL | 로그 메시지 본문 |
| `details` | `JSONB` | nullable | executor 반환값 등 추가 데이터 |
| `timestamp` | `TIMESTAMP` | default=`utcnow()` | 로그 발생 시각 |

### 3.3 커넥션 풀 설정

`database.py`의 `_pool_opts` 딕셔너리로 관리되며, `_create_engine_safe()` 함수에서 적용된다.

| 파라미터 | 값 | 의미 |
|---------|-----|------|
| `pool_pre_ping` | `True` | 사용 전 `SELECT 1`로 유효성 검사 |
| `pool_size` | `10` | 기본 커넥션 풀 크기 |
| `max_overflow` | `20` | 최대 추가 커넥션 (총 30개) |
| `pool_timeout` | `30` | 커넥션 대기 타임아웃 (초) |
| `pool_recycle` | `1800` | 30분마다 커넥션 재활용 |
| `connect_timeout` | `5` | DB 연결 시도 타임아웃 (초) |

---

## 4. 핵심 엔진 로직 분석

### 4.1 Execution Isolation (실행별 결과 격리)

각 워크플로우 실행은 고유한 Execution ID(UUID v4) 기반의 독립된 출력 폴더를 갖는다.

**생성 흐름:**

```
routers/workflows.py:execute_workflow()
  ├── execution_id = str(uuid.uuid4())
  ├── output_path = os.path.join(os.getcwd(), "output", execution_id)
  ├── os.makedirs(output_path, exist_ok=True)     ← 라우터에서 1차 생성
  └── DB에 output_path 저장

workflow_engine.py:execute()
  ├── output_path = execution.output_path
  ├── os.makedirs(output_path, exist_ok=True)     ← 엔진에서 2차 보장
  └── resolver.context["__output_path__"] = output_path
```

executor들은 `resolver.context.get("__output_path__")`로 경로를 참조하여, 모든 산출물(스크린샷, JSON, TXT, Excel)을 해당 폴더에 저장한다.

**디렉토리 구조 예시:**
```
output/
├── a1b2c3d4-e5f6-.../
│   ├── screenshot_20250218_143022.png
│   ├── result.json
│   └── extracted_data.txt
└── f7g8h9i0-j1k2-.../
    └── report.xlsx
```

### 4.2 Chain Execution (체인 실행 모델)

`WorkflowEngine._execute_chain()` 메서드가 `manual_trigger` 노드부터 시작하여 edge 그래프를 따라 순차적으로 노드를 실행한다.

```mermaid
flowchart TD
    START([manual_trigger]) --> CHECK{노드 타입?}
    CHECK -->|일반 노드| EXEC[_execute_node<br/>run_node → executor]
    CHECK -->|condition| COND[_handle_condition<br/>true/false 분기]
    CHECK -->|loop| LOOP[_handle_loop<br/>반복 본체 실행]

    EXEC --> NEXT[_get_next_node<br/>edge 탐색]
    COND --> NEXT
    LOOP --> NEXT
    NEXT --> |다음 노드 존재| CHECK
    NEXT --> |null| END([실행 종료])
```

**Edge 기반 그래프 탐색:**

```python
# workflow_engine.py:48-60
def _get_edges_from(self, node_id, source_handle=None):
    """source 노드에서 나가는 edge 필터링"""
    results = []
    for e in self.edges:
        if e["source"] == node_id:
            if source_handle is None or e.get("sourceHandle") == source_handle:
                results.append(e)
    return results

def _get_next_node(self, node_id, source_handle=None):
    """다음 노드 반환 (없으면 None → 체인 종료)"""
    edges = self._get_edges_from(node_id, source_handle)
    if edges:
        return self.nodes.get(edges[0]["target"])
    return None
```

**Condition 노드 분기:**

`_handle_condition()` 메서드는 `ConditionExecutor`가 반환한 `{"result": bool}`을 읽어, `sourceHandle`이 `"true"` 또는 `"false"`인 edge를 따라 다음 노드를 결정한다.

**Loop 노드 반복:**

`_handle_loop()` 메서드는 `LoopExecutor`가 반환한 `{"items": list}`를 순회하며, `sourceHandle="loop_body"` edge를 따라 본체 노드 체인을 반복 실행한다. 반복 변수(`currentItem`, `loopIndex`)는 `resolver.context`에 주입되어 본체 노드에서 `{{currentItem}}`으로 참조 가능하다. 최대 반복 횟수는 1,000회로 안전 제한된다.

### 4.3 Runner — Executor 디스패치

`runner.py`의 `EXECUTORS` 딕셔너리가 노드 타입 문자열을 executor 인스턴스에 매핑한다.

| 노드 타입 | Executor 클래스 | 주요 동작 |
|----------|----------------|----------|
| `url_navigate` | `URLNavigateExecutor` | `page.goto(url)` |
| `click` | `ClickExecutor` | `page.click(selector)` |
| `text_input` | `TextInputExecutor` | `page.fill(selector, value)` |
| `text_extract` | `TextExtractExecutor` | `page.inner_text()` / `locator().all_inner_texts()` |
| `screenshot` | `ScreenshotExecutor` | `page.screenshot()` → `__output_path__` |
| `wait` | `WaitExecutor` | `page.wait_for_selector()` / `asyncio.sleep()` |
| `file_download` | `FileDownloadExecutor` | 파일 존재 확인 + 경로 반환 |
| `file_upload` | `FileUploadExecutor` | `page.set_input_files()` |
| `excel_read` | `ExcelReadExecutor` | openpyxl 읽기 → context 주입 |
| `excel_write` | `ExcelWriteExecutor` | openpyxl 쓰기 → `__output_path__` |
| `csv_read` | `CsvReadExecutor` | CSV 파싱 → context 주입 |
| `condition` | `ConditionExecutor` | Python `eval()` → `{"result": bool}` |
| `loop` | `LoopExecutor` | items/count 기반 → `{"items": list}` |
| `save_json` | `SaveJsonExecutor` | JSON 직렬화 → `__output_path__` |
| `save_txt` | `SaveTxtExecutor` | 텍스트 저장 → `__output_path__` |
| `log` | `LogExecutor` | context에 로그 메시지 기록 |

모든 executor는 `BaseExecutor` 추상 클래스를 상속하며, `async execute(self, page, params, resolver) → dict` 인터페이스를 준수한다.

### 4.4 Variable Resolver (변수 치환 엔진)

`resolver.py`의 `VariableResolver` 클래스가 `{{변수명}}` 문법을 실제 수집 데이터로 치환한다.

**파싱 메커니즘:**

```python
# resolver.py:23-38
def resolve(self, value):
    pattern = r"\{\{(.*?)\}\}"  # 이중 중괄호 매칭

    def replacer(match):
        key = match.group(1).strip()
        if key.startswith("env."):
            # {{env.SECRET_KEY}} → .env 파일의 환경변수
            return str(self.context.get("env", {}).get(key[4:], ""))
        result = self.context.get(key, match.group(0))
        if isinstance(result, (list, dict)):
            return json.dumps(result, ensure_ascii=False)
        return str(result)

    return re.sub(pattern, replacer, value)
```

**변수 스코프 체계:**

| 변수 형식 | 소스 | 예시 |
|----------|------|------|
| `{{extracted_text}}` | 이전 노드의 `outputVariable` | text_extract 결과 |
| `{{currentItem}}` | Loop 반복 변수 | 현재 순회 아이템 |
| `{{loopIndex}}` | Loop 인덱스 변수 | 0-based 인덱스 |
| `{{__output_path__}}` | 엔진 주입 (시스템) | 실행별 출력 폴더 경로 |
| `{{env.SECRET_KEY}}` | `.env` 파일 | 환경변수 참조 |

---

## 5. 보안 및 인증 메커니즘

### 5.1 JWT 기반 인증 프로세스

```mermaid
sequenceDiagram
    participant C as Client (Vue)
    participant A as auth.py
    participant D as dependencies.py
    participant DB as PostgreSQL

    Note over C,A: 로그인 흐름
    C->>A: POST /api/auth/login {email, password}
    A->>DB: SELECT * FROM users WHERE email=?
    A->>A: verify_password(plain, hash)<br/>passlib.bcrypt.verify()
    A->>A: create_access_token({sub: user.id})<br/>jose.jwt.encode(HS256)
    A-->>C: {access_token, token_type, user}

    Note over C,D: 인증된 API 호출
    C->>D: GET /api/projects<br/>Authorization: Bearer {token}
    D->>D: jwt.decode(token, SECRET_KEY)
    D->>DB: SELECT * FROM users WHERE id={sub}
    D-->>C: 200 OK + data
```

**핵심 구현체:**

| 함수 | 위치 | 역할 |
|------|------|------|
| `get_password_hash(password)` | `dependencies.py:34` | `CryptContext(schemes=["bcrypt"])` 기반 해싱 |
| `verify_password(plain, hashed)` | `dependencies.py:30` | bcrypt 해시 검증 |
| `create_access_token(data)` | `dependencies.py:38` | `jose.jwt.encode()`, HS256, 30분 만료 |
| `get_current_user(credentials)` | `dependencies.py:47` | `HTTPBearer` → JWT 디코딩 → DB 사용자 조회 |

**토큰 구조:**
```json
{
  "sub": "a1b2c3d4-uuid-of-user",
  "exp": 1708300000
}
```

### 5.2 인증 기반 파일 스트리밍

**문제**: 실행 결과 파일 다운로드 시 `<a href="..." target="_blank">` 방식은 브라우저가 새 탭을 열며 Authorization 헤더를 전송하지 않아 `401 Unauthorized` 발생.

**해결**: `fetch() + Blob + createObjectURL` 전략을 적용하여 인증 헤더가 포함된 파일 스트리밍을 구현.

```
ExecutionDetailView.vue:downloadFile()
  ├── localStorage.getItem('access_token')
  ├── fetch(url, { headers: { Authorization: `Bearer ${token}` } })
  ├── response.blob()
  ├── URL.createObjectURL(blob)
  ├── <a>.click() → 브라우저 다운로드 트리거
  └── URL.revokeObjectURL(url) → 메모리 해제
```

**백엔드**: `workflows.py:download_execution_file()` 엔드포인트는 `Depends(get_current_user)`로 인증을 강제하며, `FileResponse`로 파일을 스트리밍한다.

### 5.3 프론트엔드 토큰 관리

`api/index.ts`에서 Axios 인터셉터가 모든 요청에 자동으로 토큰을 주입한다.

```
Request Interceptor:
  localStorage.getItem('access_token') → Authorization: Bearer {token}

Response Interceptor:
  401 응답 → localStorage 토큰 삭제 → /login 리다이렉트
```

---

## 6. 인프라 및 배포 전략

### 6.1 Docker Compose 멀티 컨테이너 구성

```mermaid
graph LR
    subgraph "Docker Host (172.20.10.158)"
        subgraph "rpa-frontend (:80)"
            NG[Nginx]
            VUE[Vue SPA<br/>dist/]
        end
        subgraph "rpa-backend (:8000)"
            UV[Uvicorn]
            FA[FastAPI]
            PW[Playwright<br/>Chromium]
        end
        VOL[(Volume<br/>rpa-output)]
    end

    EXT[외부 사용자] --> |:80| NG
    NG --> |/api/* proxy| UV
    NG --> |/* static| VUE
    FA --> |output/| VOL
    FA --> |DB 연결| PG[(PostgreSQL<br/>172.20.10.158:5432)]
```

**컨테이너 상세:**

| 서비스 | 이미지 베이스 | 포트 | 특이사항 |
|--------|-------------|------|---------|
| `backend` | `python:3.11-slim` | 8000 | `playwright install --with-deps chromium` |
| `frontend` | `node:20-alpine` → `nginx:alpine` | 80 | 2-stage 빌드 |

### 6.2 APP_ENV 기반 지능형 환경 전환

`database.py`의 `_create_engine_safe()` 함수가 환경에 따라 DB를 자동 선택하고, 장애 시 폴백한다.

```mermaid
flowchart TD
    START[서버 시작] --> ENV{APP_ENV?}
    ENV -->|local| LOCAL[DATABASE_URL_LOCAL<br/>localhost:5432]
    ENV -->|prod| PROD[DATABASE_URL_PROD<br/>172.20.10.158:5432]

    PROD --> TEST1{연결 테스트<br/>SELECT 1<br/>timeout=5s}
    TEST1 -->|성공| OK1[prod DB 사용]
    TEST1 -->|실패| FALLBACK[자동 폴백 → local DB]

    FALLBACK --> TEST2{local 연결 테스트}
    TEST2 -->|성공| OK2[local DB로 운영]
    TEST2 -->|실패| CRASH[서버 시작 실패<br/>raise Exception]

    LOCAL --> TEST3{연결 테스트}
    TEST3 -->|성공| OK3[local DB 사용]
    TEST3 -->|실패| CRASH
```

**APP_ENV에 따른 전체 설정 자동 전환:**

| 설정 | `APP_ENV=local` | `APP_ENV=prod` |
|------|----------------|----------------|
| DB | `localhost:5432` | `172.20.10.158:5432` |
| CORS | 개발 주소 명시 허용 | `.env`에 지정된 IP만 |
| Browser | `headless=false` (보임) | `headless=true` (숨김) |
| DB 폴백 | 없음 | prod 실패 시 local 자동 전환 |

### 6.3 지능형 환경 전환 시스템 (Intelligent Environment Switching System)

본 프로젝트는 단일 환경변수 `APP_ENV`를 중심축으로, 5개 서브시스템의 동작 모드가 **연쇄적으로 자동 결정**되는 지능형 환경 전환 아키텍처를 채택하고 있다. 이 설계는 개발자가 `.env` 파일의 한 줄만 변경하면 로컬 개발 환경과 운영 배포 환경이 완전히 전환되도록 보장한다.

#### 6.3.1 환경 전환 연쇄 구조 (Cascade Architecture)

```mermaid
graph TD
    ENV["🔑 APP_ENV<br/>(local | prod)"]

    ENV --> DB["1️⃣ Database Selector<br/>database.py"]
    ENV --> CORS["2️⃣ CORS Policy<br/>main.py"]
    ENV --> BROWSER["3️⃣ Browser Mode<br/>browser.py"]
    ENV --> FALLBACK["4️⃣ Failover Engine<br/>database.py"]
    ENV --> FRONTEND["5️⃣ API Endpoint<br/>api/index.ts"]

    DB -->|local| DB_L["DATABASE_URL_LOCAL<br/>localhost:5432"]
    DB -->|prod| DB_P["DATABASE_URL_PROD<br/>172.20.10.158:5432"]

    CORS -->|local| CORS_L["localhost:5173<br/>localhost:5174<br/>127.0.0.1:5173"]
    CORS -->|prod| CORS_P["CORS_ORIGINS 환경변수<br/>쉼표 구분 리스트"]

    BROWSER -->|local| BR_L["headless=false<br/>브라우저 UI 표시"]
    BROWSER -->|prod| BR_P["headless=true<br/>서버 백그라운드"]

    FALLBACK -->|local| FB_L["폴백 없음<br/>즉시 실패"]
    FALLBACK -->|prod| FB_P["prod 실패 시<br/>→ local DB 자동 전환"]

    FRONTEND -->|local| FE_L["http://localhost:8000"]
    FRONTEND -->|prod| FE_P["nginx /api/ 프록시<br/>→ backend:8000"]
```

#### 6.3.2 서브시스템별 구현 상세

**1. Database Selector (`database.py:13-18`)**

환경변수 우선순위 체계를 통해 DB 대상을 결정한다. `APP_ENV`가 `"prod"`일 때만 `DATABASE_URL_PROD`를 선택하며, 그 외 모든 값(`"local"`, 미설정, 오타)은 안전하게 로컬 DB로 폴백된다.

```python
APP_ENV = os.getenv("APP_ENV", "local")        # 미설정 시 "local"
DATABASE_URL = DB_PROD if APP_ENV == "prod" else DB_LOCAL  # prod만 명시적 매칭
```

**2. CORS Policy (`main.py:28-31`)**

CORS 설정에서 `allow_origins=["*"]`와 `allow_credentials=True`를 동시에 사용하면 브라우저의 CORS preflight에서 거부된다 (W3C CORS 사양 위반). 따라서 local 모드에서도 개발 서버의 실제 origin을 명시적으로 나열한다.

```python
if APP_ENV == "local":
    # Vite dev 서버의 가능한 주소를 모두 허용
    cors_origins = ["http://localhost:5173", "http://localhost:5174", "http://127.0.0.1:5173"]
else:
    cors_origins = os.getenv("CORS_ORIGINS", "...").split(",")
```

**3. Browser Mode (`browser.py:40-43`)**

`BROWSER_HEADLESS` 환경변수가 명시적으로 설정되지 않은 경우, `APP_ENV`로부터 기본값을 유도한다. 이 2단계 결정 구조로 인해 (a) 환경 전환 시 자동으로 적절한 모드가 선택되고, (b) 필요 시 `BROWSER_HEADLESS=false`로 운영 서버에서도 디버깅이 가능하다.

```python
app_env = os.getenv("APP_ENV", "local")
default_headless = "true" if app_env == "prod" else "false"    # 1단계: APP_ENV 유도
headless = os.getenv("BROWSER_HEADLESS", default_headless)     # 2단계: 명시적 오버라이드
```

**4. Failover Engine (`database.py:108-129`)**

`_create_engine_safe()` 함수는 `APP_ENV=prod`일 때만 활성화되는 2단계 폴백 전략을 구현한다.

| 단계 | 동작 | 타임아웃 |
|------|------|---------|
| 1차 | `DATABASE_URL_PROD`로 연결 시도 + `SELECT 1` | 5초 |
| 2차 (폴백) | 실패 시 `DATABASE_URL_LOCAL`로 재시도 | 5초 |
| 최종 | 양측 모두 실패 시 `raise Exception` → 서버 시작 중단 | - |

이 전략은 회사 서버에서 DB가 일시적으로 응답하지 않을 때도 로컬 DB를 통해 서비스가 부분적으로 유지되도록 하는 **graceful degradation** 패턴이다.

**5. Frontend API Endpoint (`api/index.ts:20`)**

```typescript
baseURL: import.meta.env.VITE_API_URL || 'http://localhost:8000'
```

- `local`: `VITE_API_URL` 미설정 → `http://localhost:8000` 직접 연결
- `prod`: Docker Compose에서 `VITE_API_URL=""` 전달 → 빈 문자열 → nginx의 상대 경로 `/api/*` → 리버스 프록시

#### 6.3.3 환경 전환 검증 매트릭스

| 검증 항목 | `APP_ENV=local` 기대값 | `APP_ENV=prod` 기대값 |
|-----------|----------------------|---------------------|
| 서버 콘솔 | `[DB] local 연결 성공 → localhost:5432/basic` | `[DB] prod 연결 성공 → 172.20.10.158:5432/basic` |
| CORS 허용 | `http://localhost:5173` 외 2건 | `.env` CORS_ORIGINS 값 |
| 브라우저 | Chromium 창 표시 | 백그라운드 실행 |
| DB 장애 시 | 즉시 실패 (개발 중 빠른 피드백) | local 폴백 후 서비스 유지 |

### 6.4 deploy.sh 자동 배포 파이프라인

```mermaid
flowchart LR
    A[개발 PC] -->|1. SSH 연결 확인| B[172.20.10.158]
    A -->|2. rsync 파일 전송| B
    B -->|3. docker compose down| C[기존 컨테이너 정리]
    C -->|4. docker compose up --build| D[새 이미지 빌드 + 실행]
    D --> E[배포 완료<br/>:80 + :8000]
```

**rsync 제외 목록:** `venv/`, `node_modules/`, `__pycache__/`, `.git/`, `output/`, `screenshots/`, `.env` (서버 환경변수와 로컬 환경변수 분리)

---

## 7. 기술적 난제 해결 사례 (Troubleshooting)

### 7.1 [WinError 183] 파일 이미 존재 충돌

| 항목 | 내용 |
|------|------|
| **에러** | `[WinError 183] 파일이 이미 있으므로 만들 수 없습니다` |
| **발생 위치** | `file_download_executor.py` → `os.makedirs()` |
| **근본 원인** | `save_json` 노드가 이미 생성한 파일 경로에 대해 `file_download` 노드가 `os.makedirs()`를 재호출하며 Windows에서 충돌 |
| **해결** | `FileDownloadExecutor`를 파일 생성 로직 제거 → 파일 존재 확인 + 경로 반환만 수행하도록 재설계 |

### 7.2 401 Unauthorized 파일 다운로드

| 항목 | 내용 |
|------|------|
| **에러** | 다운로드 파일 내용이 `{"detail":"Not authenticated"}` |
| **발생 위치** | `ExecutionDetailView.vue` → `<a href="..." target="_blank">` |
| **근본 원인** | 브라우저의 `window.open` / `<a>` 태그는 `Authorization` 헤더를 전송할 수 없음 |
| **해결 (1차)** | `<a>` → `<button @click="downloadFile()">` + `fetch()` + Blob 방식으로 전환 |
| **해결 (2차)** | `localStorage.getItem('token')` → `'access_token'`으로 키 이름 수정 (저장 시 키와 불일치) |

### 7.3 DB 연결 타임아웃 및 세션 누수

| 항목 | 내용 |
|------|------|
| **에러** | 서버 전체 응답 불가 (모든 API `curl` 타임아웃) |
| **발생 위치** | `workflow_engine.py` → `SessionLocal()` 호출 위치 |
| **근본 원인 (1)** | `__init__`에서 생성한 DB 세션을 별도 스레드에서 사용 → 세션 스레드 안전성 위반 |
| **근본 원인 (2)** | `SessionLocal()`이 `semaphore.acquire()` 전에 호출 → 세마포어 대기 중 DB 커넥션 점유 |
| **해결** | `self.db = SessionLocal()`을 `execute()` 메서드의 세마포어 획득 후로 이동. `finally` 블록에서 `self.db.close()` 보장 |

### 7.4 Playwright 크로스-스레드 인스턴스 오류

| 항목 | 내용 |
|------|------|
| **에러** | `Event loop is closed` / Playwright 인스턴스 재사용 오류 |
| **발생 위치** | `BrowserManager` 클래스 레벨 `_browser` 캐시 |
| **근본 원인** | 스레드 A의 이벤트 루프에서 생성된 Playwright 인스턴스를 스레드 B의 이벤트 루프에서 사용 불가 |
| **해결** | 클래스 레벨 캐싱 전면 제거. `create_context()`가 매 실행마다 독립된 `playwright → browser → context` 튜플을 생성하고, `cleanup()`으로 완전 해제 |

### 7.5 NodeConfigPanel 필드 키 불일치

| 항목 | 내용 |
|------|------|
| **에러** | 워크플로우 실행 시 executor가 파라미터를 읽지 못함 (빈 값) |
| **발생 위치** | `NodeConfigPanel.vue` ↔ 각 executor의 `params.get()` |
| **근본 원인** | 프론트엔드 필드 키(`text`, `variable`, `filename`)와 백엔드 파라미터 키(`value`, `variable_name`, `fileName`)가 12곳 이상 불일치 |
| **해결** | `NodeConfigPanel.vue`의 `fieldDefs` 전수 조사 → 모든 `key` 값을 백엔드 executor의 `params.get()` 키와 일치하도록 수정 |

### 7.6 CORS Wildcard + Credentials 충돌로 인한 프론트엔드 무한 로딩

| 항목 | 내용 |
|------|------|
| **에러** | 프론트엔드 대시보드 무한 로딩 (백엔드는 정상 구동) |
| **발생 위치** | `main.py` → `CORSMiddleware` 설정 |
| **근본 원인** | `allow_origins=["*"]` + `allow_credentials=True` 동시 사용. W3C CORS 사양에 의해 브라우저가 preflight 응답을 거부 → Axios 요청이 모두 CORS 에러로 실패 → `loading=true` 상태가 영원히 해제되지 않음 |
| **해결** | `["*"]` 대신 실제 개발 서버 주소(`localhost:5173`, `5174`, `127.0.0.1:5173`)를 명시적으로 나열하여 CORS 스펙 준수 |

---

> **이 문서는 실제 소스 코드의 정적 분석에 기반하여 작성되었으며, 인용된 모든 함수명·클래스명·파일 경로는 실제 구현체와 일치합니다.**
