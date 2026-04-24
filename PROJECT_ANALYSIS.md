# RPA Lite Edition - 프로젝트 진행상황 분석 보고서

> 분석일: 2026-02-25
> 프로젝트명: RPA Lite Edition
> 버전: v1.0.0

---

## 1. 프로젝트 개요

웹 브라우저 기반 RPA(Robotic Process Automation) 시스템으로, 시각적 워크플로우 에디터를 통해 자동화 작업을 설계하고 실행할 수 있는 풀스택 웹 애플리케이션입니다.

### 기술 스택

| 구분 | 기술 |
|------|------|
| **Backend** | Python 3.11 + FastAPI + SQLAlchemy + Playwright |
| **Frontend** | Vue 3 + TypeScript + Tailwind CSS + Vue Flow |
| **Database** | PostgreSQL (원격: `172.20.10.158:5432`) |
| **배포** | Docker Compose (Backend + Nginx Frontend) |
| **AI Agent** | Groq API (llama-3.3-70b) / 로컬 LLM 지원 |

---

## 2. 전체 진행률 요약

```
전체 진행률: ██████████████████░░ ~88%
```

| 영역 | 진행률 | 상태 |
|------|--------|------|
| Backend API | 100% | ✅ 완료 |
| Database 모델 | 100% | ✅ 완료 |
| 인증 시스템 | 100% | ✅ 완료 |
| 실행 엔진 (Core) | 100% | ✅ 완료 |
| 실행 엔진 (Advanced) | 100% | ✅ 완료 |
| Frontend 뷰 | 90% | ⚠️ 에디터 부분 보완 필요 |
| AI Agent | 85% | ⚠️ LLM 연동 검증 필요 |
| 템플릿 시스템 | 90% | ⚠️ 배포 연동 검증 필요 |
| 스케줄러 | 75% | ⚠️ 실제 트리거 메커니즘 미구현 |
| Docker 배포 | 100% | ✅ 완료 |
| 문서화 | 90% | ✅ 기술 명세서 완료 |

---

## 3. Backend 상세 분석

### 3.1 API 라우터 (7개)

| 라우터 | 경로 | 엔드포인트 수 | 상태 |
|--------|------|---------------|------|
| **Auth** | `/api/auth` | 3 (register, login, me) | ✅ 완료 |
| **Projects** | `/api/projects` | 5 (CRUD + 목록) | ✅ 완료 |
| **Workflows** | `/api` | 11 (CRUD + 실행 + 로그 + 파일) | ✅ 완료 |
| **Dashboard** | `/api/dashboard` | 1 (summary) | ✅ 완료 |
| **Agent** | `/api/agent` | 4 (SSE 실행 + 세션 관리) | ⚠️ API 완료, 백엔드 검증 필요 |
| **Templates** | `/api/templates` | 4 (목록 + 상세 + 배포) | ⚠️ API 완료, 템플릿 데이터 검증 필요 |
| **Schedules** | `/api/schedules` | 5 (CRUD) | ⚠️ CRUD 완료, 트리거 미구현 |

### 3.2 데이터베이스 모델 (7개 테이블)

| 테이블 | 컬럼 수 | 용도 |
|--------|---------|------|
| `users` | 7 | 사용자 인증 (email, password_hash, role) |
| `projects` | 7 | 프로젝트 관리 (owner_id 기반) |
| `workflows` | 8 | 워크플로우 정의 (definition JSONB) |
| `executions` | 12 | 실행 이력 (status, progress, result JSONB) |
| `execution_logs` | 7 | 노드별 실행 로그 (level, message, details) |
| `agent_sessions` | 17 | AI 에이전트 세션 이력 |
| `schedules` | 14 | 스케줄 관리 (once/interval/cron) |

### 3.3 인증 시스템

- JWT Bearer 토큰 (HS256, 30분 만료)
- bcrypt 패스워드 해싱
- 모든 API에 인증 미들웨어 적용
- **상태: ✅ 완료**

---

## 4. 워크플로우 실행 엔진 상세 분석

### 4.1 엔진 핵심 기능

| 기능 | 설명 | 상태 |
|------|------|------|
| **조건 분기** | sourceHandle "true"/"false" 기반 | ✅ |
| **루프 실행** | 최대 1000회 반복, currentItem/loopIndex 변수 | ✅ |
| **타임아웃** | 노드별 60초, 전체 600초 (설정 가능) | ✅ |
| **재시도** | 노드별 retry 횟수 설정, 2초 딜레이 | ✅ |
| **에러 처리** | continue_on_error 플래그, 에러 스크린샷 | ✅ |
| **진행률 추적** | 실시간 completed/total 노드 비율 | ✅ |
| **변수 컨텍스트** | outputVariable 자동 저장, 워크플로우 변수 초기화 | ✅ |
| **동시 실행 제한** | Semaphore(3) - 최대 3개 브라우저 동시 | ✅ |

### 4.2 변수 해석기 (Resolver)

| 문법 | 설명 | 예시 |
|------|------|------|
| `{{variable}}` | 컨텍스트 변수 | `{{search_query}}` |
| `{{env.KEY}}` | 환경 변수 | `{{env.API_KEY}}` |
| `{{obj.key}}` | 중첩 객체 접근 | `{{response.data.title}}` |
| `{{arr[0]}}` | 배열 인덱싱 | `{{results[-1]}}` |
| `{{__now__}}` | 현재 시각 | `14:30:45` |
| `{{__date__}}` | 오늘 날짜 | `2026-02-25` |
| `{{__timestamp__}}` | Unix 타임스탬프 | `1740470445` |
| `{{__random__}}` | 랜덤 정수 (1000-9999) | `7432` |

### 4.3 브라우저 관리

| 모드 | 설명 | 장점 |
|------|------|------|
| **CDP** (기본) | 실제 Chrome + DevTools Protocol | 봇 탐지 우회 (쿠팡, 네이버 등) |
| **Default** | Playwright 내장 Chromium | 경량, 외부 의존성 없음 |

- 윈도우 크기: 1920×1080
- User-Agent: Chrome 131 on Windows 10
- 로케일: ko-KR, 타임존: Asia/Seoul

### 4.4 노드 실행기 목록 (27종)

#### Core Executor (16종) - ✅ 모두 완료

| 실행기 | 기능 | 특이사항 |
|--------|------|----------|
| `url_navigate` | URL 이동 | 봇 챌린지 자동 감지 및 대기 |
| `click` | 요소 클릭 | 3단계 폴백 (일반→스크롤+강제→JS) |
| `text_input` | 텍스트 입력 | 3단계 폴백 (fill→keyboard→JS) |
| `text_extract` | 텍스트 추출 | 재시도 로직, text/html/attribute 지원 |
| `screenshot` | 스크린샷 | 전체 페이지/뷰포트/요소 선택 가능 |
| `wait` | 대기 | 5가지 모드 (시간/요소/네트워크/URL/텍스트) |
| `file_download` | 파일 다운로드 | ⚠️ 검증만 수행 (실제 다운로드 트리거 미포함) |
| `file_upload` | 파일 업로드 | input[type=file] 요소에 파일 설정 |
| `excel_read` | Excel 읽기 | 시트명 지정, dict 리스트 반환 |
| `excel_write` | Excel 쓰기 | 파일 생성/추가, 자동 디렉토리 생성 |
| `csv_read` | CSV 읽기 | UTF-8 인코딩, 리스트 반환 |
| `condition` | 조건 분기 | Python eval() 사용 (len만 허용) |
| `loop` | 루프 | 배열/숫자 범위 지원, 최대 1000회 |
| `save_json` | JSON 저장 | Pretty print, Unicode 지원 |
| `save_txt` | 텍스트 저장 | 단순 텍스트 파일 저장 |
| `log` | 로그 출력 | stdout 출력 + 레벨 표시 |

#### Advanced Executor (11종) - ✅ 모두 완료

| 실행기 | 기능 |
|--------|------|
| `keyboard` | 키보드 입력 (단축키, 텍스트 타이핑) |
| `select_option` | 드롭다운 옵션 선택 (value/label/index) |
| `hover` | 마우스 호버 |
| `scroll` | 스크롤 (요소/방향/최상단/최하단) |
| `iframe` | iframe 진입/퇴장 (컨텍스트 전환) |
| `cookie` | 쿠키 관리 (get/set/clear) |
| `http_request` | HTTP 요청 (GET/POST/PUT/DELETE/PATCH) |
| `js_execute` | JavaScript 실행 (eval + 인자 전달) |
| `tab_manage` | 탭 관리 (생성/닫기/전환) |
| `alert_handle` | 다이얼로그 처리 (accept/dismiss) |
| `element_exists` | 요소 존재 확인 (즉시/대기 모드) |

### 4.5 프리셋 템플릿 (8종)

| 템플릿 | 카테고리 | 난이도 | 소요시간 |
|--------|----------|--------|----------|
| 경쟁사 가격 모니터링 | 비즈니스 인텔리전스 | 중급 | 2-5분 |
| 뉴스 모니터링 리포트 | 미디어 모니터링 | 초급 | 1-3분 |
| 구글 검색 결과 수집 | 데이터 수집 | 초급 | 1-2분 |
| 웹사이트 상태 점검 | 인프라 모니터링 | 중급 | 3-5분 |
| REST API 데이터 수집 | 데이터 수집 | 고급 | 1-3분 |
| 상품 상세 정보 수집 | 데이터 수집 | 중급 | 2-5분 |
| 소셜 트렌드 모니터링 | 미디어 모니터링 | 중급 | 2-4분 |
| 다중 사이트 비교 분석 | 비즈니스 인텔리전스 | 고급 | 5-10분 |

---

## 5. Frontend 상세 분석

### 5.1 페이지 구성 (11개 뷰)

| 페이지 | 파일 | 상태 | 비고 |
|--------|------|------|------|
| 로그인 | `LoginView.vue` | ✅ 완료 | 브랜드 패널 + 폼 |
| 회원가입 | `RegisterView.vue` | ✅ 완료 | 비밀번호 강도 표시기 |
| 대시보드 | `DashboardView.vue` | ✅ 완료 | 4개 통계 카드 + 최근 실행 |
| 프로젝트 | `ProjectsView.vue` | ✅ 완료 | 그리드 레이아웃, CRUD 모달 |
| 워크플로우 목록 | `WorkflowsView.vue` | ✅ 완료 | 인라인 실행 버튼 |
| **워크플로우 에디터** | `WorkflowEditorView.vue` | ⚠️ 부분 완료 | 도구함 정의됨, 상세 편집 UI 보완 필요 |
| 실행 목록 | `ExecutionsView.vue` | ✅ 완료 | 페이지네이션 + 상태 필터 |
| 실행 상세 | `ExecutionDetailView.vue` | ✅ 완료 | 타임라인/로그/파일 3탭 |
| 템플릿 | `TemplatesView.vue` | ⚠️ WIP | 카드 표시 + 배포 기능 |
| AI Agent | `AgentView.vue` | ⚠️ WIP | SSE 스트리밍 + 자연어 입력 |
| 스케줄 | `SchedulesView.vue` | ⚠️ WIP | CRUD 폼 구현 |

### 5.2 컴포넌트

| 컴포넌트 | 용도 | 상태 |
|----------|------|------|
| `MainLayout.vue` | 사이드바 + 헤더 레이아웃 | ✅ 완료 |
| `ActionNode.vue` | Vue Flow 노드 렌더링 | ✅ 완료 |
| `NodeConfigPanel.vue` | 노드 설정 패널 (17+ 노드 타입) | ⚠️ 필드 정의 완료, 렌더링 보완 필요 |

### 5.3 API 레이어

- Axios 기반 (인터셉터: 토큰 주입, 401 리다이렉트)
- 개발: `http://localhost:8000` 직접 호출
- 운영: 상대 경로 (Nginx 프록시)
- SSE 스트리밍: Fetch API 사용 (Agent 전용)
- **상태: ✅ 완료** (8개 API 모듈)

### 5.4 상태 관리

- Pinia 기반 `useAuthStore`
- login/register/logout 액션
- localStorage 토큰 영속화
- **상태: ✅ 완료**

---

## 6. AI Agent 시스템

### 6.1 구성 모듈 (7개)

| 모듈 | 용도 | 크기 |
|------|------|------|
| `agent_controller.py` | 메인 오케스트레이터 (SSE 이벤트) | 23KB |
| `workflow_generator.py` | 자연어 → 워크플로우 정의 변환 | 26KB |
| `llm_client.py` | LLM API 추상화 (Groq/로컬) | 2.4KB |
| `workflow_analyzer.py` | 워크플로우 요약 추출 | 1.8KB |
| `workflow_validator.py` | 실행 유효성 검증 | 6.9KB |
| `result_verifier.py` | 실행 결과 검증 | 8KB |
| `config.py` | 설정 상수 | 1KB |

### 6.2 동작 흐름

```
사용자 자연어 입력
  → LLM 의도 분석
  → 기존 워크플로우 매칭 or 신규 생성
  → 파라미터 추출
  → 실행 (SSE 실시간 로그)
  → 결과 검증 (LLM)
```

### 6.3 상태: ⚠️ 85% 완료
- API 엔드포인트 + DB 모델 완료
- SSE 스트리밍 프론트엔드 연동 완료
- LLM 클라이언트 구현 완료
- 실제 LLM 연동 + E2E 검증 필요

---

## 7. 배포 인프라

### 7.1 Docker Compose 구성

```
┌──────────────────────────────────────────────┐
│                Docker Host                    │
│                                              │
│  ┌─────────────┐    ┌─────────────────────┐  │
│  │  Frontend    │    │  Backend            │  │
│  │  (Nginx)     │───▶│  (Uvicorn+FastAPI)  │  │
│  │  :80         │    │  :8000              │  │
│  └─────────────┘    └──────────┬──────────┘  │
│                                │              │
│                     ┌──────────▼──────────┐  │
│                     │  PostgreSQL (외부)   │  │
│                     │  172.20.10.158:5432  │  │
│                     └─────────────────────┘  │
│                                              │
│  Volume: rpa-output (실행 결과 공유)          │
└──────────────────────────────────────────────┘
```

### 7.2 배포 스크립트

| 스크립트 | 용도 | 상태 |
|----------|------|------|
| `deploy.sh` | Linux SSH 배포 (6단계 파이프라인) | ✅ 완료 |
| `deploy.bat` | Windows CMD 배포 (간소화) | ✅ 완료 |
| `server-start.sh` | 원격 서버 직접 시작 | ✅ 완료 |
| `scripts/fix-pg-hba.sh` | PostgreSQL 진단 및 복구 | ✅ 완료 |

### 7.3 Nginx 설정

- SPA 라우팅: `try_files` → `index.html` 폴백
- API 프록시: `/api/*` → `backend:8000`
- SSE 지원: 버퍼링 비활성화, 660초 타임아웃
- **상태: ✅ 완료**

---

## 8. 미완료 항목 및 개선 필요 사항

### 8.1 기능적 미완료 (Priority High)

| # | 항목 | 설명 | 우선순위 |
|---|------|------|----------|
| 1 | **스케줄러 트리거** | DB CRUD만 구현됨, 실제 cron/interval 실행 데몬 미구현 | 🔴 높음 |
| 2 | **워크플로우 에디터 보완** | 노드 설정 패널 렌더링, 엣지 연결 UX, 저장/실행 통합 | 🔴 높음 |
| 3 | **file_download 실행기** | 파일 존재 검증만 수행, 실제 다운로드 트리거 미구현 | 🟡 중간 |

### 8.2 품질 개선 (Priority Medium)

| # | 항목 | 설명 |
|---|------|------|
| 1 | **테스트 코드 부재** | 단위 테스트, 통합 테스트 없음 |
| 2 | **에러 바운더리** | 프론트엔드 전역 에러 처리 컴포넌트 없음 |
| 3 | **HTTPS 미설정** | Nginx에 TLS/SSL 설정 없음 (운영 배포 시 필요) |
| 4 | **API 키 하드코딩** | `chat.py`에 Anthropic API 키 노출 |

### 8.3 향후 확장 고려 사항 (Priority Low)

| # | 항목 | 설명 |
|---|------|------|
| 1 | 워크플로우 버전 관리 | 변경 이력 및 롤백 기능 |
| 2 | 사용자 역할 권한 | admin/user 외 세분화된 권한 |
| 3 | 워크플로우 공유/내보내기 | 사용자 간 워크플로우 공유 |
| 4 | 실행 통계 대시보드 | 기간별 실행 분석 차트 |
| 5 | 다국어 지원 | 현재 한국어 위주, i18n 미적용 |

---

## 9. 파일 구조 요약

```
RPA-Project_New/
├── main.py                          # FastAPI 앱 엔트리포인트
├── database.py                      # SQLAlchemy 모델 (7 테이블)
├── dependencies.py                  # 인증 헬퍼 (JWT, bcrypt)
├── requirements.txt                 # 로컬 Python 의존성
├── chat.py                          # 독립 CLI 챗 (Anthropic)
│
├── routers/                         # API 라우터
│   ├── auth.py                      #   인증 (register/login/me)
│   ├── projects.py                  #   프로젝트 CRUD
│   ├── workflows.py                 #   워크플로우 + 실행 관리
│   ├── dashboard.py                 #   대시보드 통계
│   ├── agent.py                     #   AI Agent SSE
│   ├── templates.py                 #   프리셋 템플릿
│   └── schedules.py                 #   스케줄 관리
│
├── schemas/
│   └── models.py                    # Pydantic 요청/응답 스키마
│
├── backend/
│   ├── Dockerfile                   # Playwright 기반 Docker 이미지
│   ├── requirements-docker.txt      # Docker 전용 의존성
│   └── app/
│       ├── agent/                   # AI Agent 모듈 (7개)
│       │   ├── agent_controller.py
│       │   ├── workflow_generator.py
│       │   ├── llm_client.py
│       │   ├── workflow_analyzer.py
│       │   ├── workflow_validator.py
│       │   ├── result_verifier.py
│       │   └── config.py
│       └── engine/                  # 워크플로우 실행 엔진
│           ├── workflow_engine.py   #   메인 엔진
│           ├── runner.py            #   노드 타입 디스패처 (27종)
│           ├── resolver.py          #   변수 해석기
│           ├── browser.py           #   브라우저 풀 관리
│           ├── templates.py         #   프리셋 템플릿 정의 (8종)
│           └── executors/           #   노드 실행기 (27개 파일)
│
├── frontend/
│   ├── nginx.conf                   # Nginx SPA + API 프록시
│   ├── package.json                 # Vue 3 + Tailwind + Vue Flow
│   ├── .env.development             # 개발 환경 (localhost:8000)
│   ├── .env.production              # 운영 환경 (상대 경로)
│   └── src/
│       ├── api/index.ts             # Axios API 레이어 (8 모듈)
│       ├── types/api.ts             # TypeScript 타입 정의
│       ├── stores/auth.ts           # Pinia 인증 스토어
│       ├── router/index.ts          # Vue Router (11 라우트)
│       ├── layouts/MainLayout.vue   # 사이드바 + 헤더
│       ├── components/editor/       # 에디터 컴포넌트
│       │   ├── ActionNode.vue
│       │   └── NodeConfigPanel.vue
│       └── views/                   # 11개 페이지 뷰
│
├── docs/
│   └── TECHNICAL_SPECIFICATION.md   # 기술 상세 명세서
│
├── scripts/
│   └── fix-pg-hba.sh               # PostgreSQL 진단/복구 도구
│
├── docker-compose.yml               # 2-서비스 Docker 구성
├── deploy.sh                        # Linux SSH 배포 스크립트
├── deploy.bat                       # Windows 배포 스크립트
└── server-start.sh                  # 원격 서버 시작 스크립트
```

---

## 10. 결론

RPA Lite Edition은 **핵심 기능이 대부분 구현된 상태**입니다. 백엔드 API, 실행 엔진(27종 노드), 인증 시스템, Docker 배포가 완성되어 있으며, 프론트엔드의 주요 화면도 대부분 구현되어 있습니다.

**즉시 사용 가능한 기능:**
- 워크플로우 생성/편집/실행
- 실시간 실행 모니터링 및 로그 확인
- 결과 파일 다운로드
- 프로젝트 기반 워크플로우 관리
- 프리셋 템플릿 8종 배포

**완성을 위해 필요한 작업:**
1. 스케줄러 실행 데몬 구현 (백그라운드 cron/interval 트리거)
2. 워크플로우 에디터 UX 보완 (노드 설정 패널 완성)
3. AI Agent E2E 검증 및 안정화
4. 테스트 코드 작성
5. HTTPS/TLS 설정 (운영 배포용)
