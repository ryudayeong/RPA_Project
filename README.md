# RPA Automation Platform v2.0

**AI 기반 브라우저 자동화 플랫폼** - 자연어 명령으로 웹 자동화 워크플로우를 생성하고 실행하는 엔터프라이즈급 RPA 시스템

---

## Key Features

### Browser Automation Engine
- **28개 실행기 (Executor)** - URL 이동, 클릭, 텍스트 추출, 스크린샷, 파일 처리, 이메일 전송 등
- **CDP 모드** - 실제 Chrome을 통한 봇 탐지 우회 (Akamai, reCAPTCHA)
- **Self-Healing Selectors** - 셀렉터 실패 시 LLM 기반 자동 복구
- **변수 시스템** - `{{variable}}`, `{{env.KEY}}`, `{{obj.key[0].name}}` 중첩 접근

### AI Agent
- **자연어 명령** - "네이버 뉴스 5개 수집해서 이메일로 보내줘"
- **워크플로우 자동 생성** - LLM이 명령을 분석하여 워크플로우 자동 생성
- **결과 검증** - 실행 완료 후 LLM이 결과를 자동 검증

### Visual Workflow Editor
- **드래그 앤 드롭** - Vue Flow 기반 비주얼 워크플로우 빌더
- **실시간 로그** - 실행 중 노드별 진행 상황 실시간 확인
- **10개 프리셋 템플릿** - 뉴스 수집, 가격 모니터링, 상품 랭킹 등

### Enterprise Features
- **Multi-user** - JWT 인증 + 사용자별 데이터 격리
- **스케줄링** - 일회성 / 반복 / Cron 기반 자동 실행
- **Docker 배포** - docker-compose로 원클릭 배포

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | Vue 3 + TypeScript + Tailwind CSS + Vue Flow |
| Backend | FastAPI + SQLAlchemy + Playwright |
| Database | PostgreSQL |
| AI/LLM | Groq (llama-3.3-70b) / Ollama |
| Deployment | Docker Compose + Nginx |

---

## Quick Start

### Prerequisites

- Python 3.11+
- Node.js 18+
- PostgreSQL 15+
- Google Chrome (CDP 모드용)

### 1. Clone & Setup

```bash
git clone <repository-url>
cd RPA-Project_New

# Backend
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium
```

### 2. Environment Configuration

```bash
# .env 파일 생성
cat > .env << 'EOF'
# Database
DATABASE_URL_PROD=postgresql://user:password@localhost:5432/rpa_db

# Auth
JWT_SECRET=your-secret-key-here
JWT_EXPIRE_MINUTES=30

# Browser
BROWSER_MODE=cdp
BROWSER_HEADLESS=false

# LLM (Groq)
LLM_MODE=GROQ
GROQ_API_KEY=your-groq-api-key
GROQ_MODEL=llama-3.3-70b-versatile

# Email (optional)
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your-email@gmail.com
SMTP_PASSWORD=your-app-password
EOF
```

### 3. Frontend Build

```bash
cd frontend
npm install
npm run build  # Production build → dist/
cd ..
```

### 4. Run

```bash
# Development (backend + frontend SPA serving)
uvicorn main:app --host 0.0.0.0 --port 8000 --reload

# Open browser → http://localhost:8000
```

### Docker Deployment

```bash
docker-compose up -d
# Frontend: http://localhost (port 80)
# Backend API: http://localhost:8000
```

---

## Project Structure

```
RPA-Project_New/
├── main.py                          # FastAPI 앱 진입점
├── database.py                      # SQLAlchemy 모델 정의
├── dependencies.py                  # 인증 헬퍼 (JWT)
├── schemas/models.py                # Pydantic 스키마
├── routers/                         # API 라우터 (7개)
│   ├── auth.py                      # 인증 (로그인/회원가입)
│   ├── projects.py                  # 프로젝트 CRUD
│   ├── workflows.py                 # 워크플로우 CRUD + 실행
│   ├── dashboard.py                 # 대시보드 통계
│   ├── agent.py                     # AI 에이전트 (SSE)
│   ├── templates.py                 # 템플릿 라이브러리
│   └── schedules.py                 # 스케줄 관리
│
├── backend/app/
│   ├── engine/                      # 워크플로우 실행 엔진
│   │   ├── workflow_engine.py       # 메인 엔진 (조건/루프/Self-Healing)
│   │   ├── runner.py                # 노드 타입 → 실행기 디스패치
│   │   ├── resolver.py              # {{변수}} 해석기
│   │   ├── browser.py               # Playwright 브라우저 풀 (CDP/Default)
│   │   ├── self_healing.py          # Self-Healing 셀렉터 엔진
│   │   ├── templates.py             # 워크플로우 템플릿 (10개)
│   │   └── executors/               # 28개 실행기
│   │       ├── base.py              # 추상 베이스 클래스
│   │       ├── url_navigate_executor.py
│   │       ├── click_executor.py
│   │       ├── text_extract_executor.py
│   │       ├── excel_write_executor.py  # Enhanced (스타일/자동너비/필터)
│   │       ├── email_send_executor.py   # NEW: SMTP 이메일 전송
│   │       └── ... (22 more)
│   │
│   └── agent/                       # AI 에이전트 시스템
│       ├── agent_controller.py      # 메인 오케스트레이터
│       ├── llm_client.py            # LLM 클라이언트 (Groq/Ollama)
│       ├── workflow_generator.py    # 워크플로우 자동 생성
│       └── ...
│
├── frontend/                        # Vue 3 프론트엔드
│   └── src/
│       ├── api/index.ts             # Axios API 클라이언트
│       ├── types/api.ts             # TypeScript 타입 정의
│       ├── components/editor/       # 워크플로우 에디터 컴포넌트
│       └── views/                   # 페이지 (11개)
│
├── docker-compose.yml               # 프로덕션 배포 설정
├── TECH_SPEC.md                     # 상세 기술 명세서
└── requirements.txt                 # Python 의존성
```

---

## Executor Types (28)

### Core (16)
`url_navigate` `click` `text_input` `text_extract` `screenshot` `wait` `file_download` `file_upload` `excel_read` `excel_write` `csv_read` `condition` `loop` `save_json` `save_txt` `log`

### Advanced (11)
`keyboard` `select_option` `hover` `scroll` `iframe` `cookie` `http_request` `js_execute` `tab_manage` `alert_handle` `element_exists`

### Communication (1)
`email_send`

---

## Template Library (10)

| Template | Category | Description |
|----------|----------|-------------|
| 경쟁사 가격 모니터링 | 비즈니스 인텔리전스 | 이커머스 가격 수집 → 엑셀 비교 |
| 뉴스 모니터링 리포트 | 미디어 모니터링 | 네이버 뉴스 키워드 수집 |
| 구글 검색 결과 수집 | 데이터 수집 | 구글 검색 → 엑셀 저장 |
| 웹사이트 상태 점검 | 인프라 모니터링 | 사이트 가용성 + 성능 측정 |
| REST API 데이터 수집 | 데이터 수집 | API 호출 → JSON 저장 |
| 상품 상세 정보 수집 | 데이터 수집 | 쿠팡 상품 데이터 종합 수집 |
| 소셜 트렌드 모니터링 | 미디어 모니터링 | 네이버 트렌드 키워드 수집 |
| **네이버 뉴스 → 이메일** | 미디어 모니터링 | 뉴스 5개 수집 + 이메일 발송 |
| **쿠팡 Top 20 랭킹** | 데이터 수집 | 상품 랭킹 엑셀 리포트 |
| 다중 사이트 비교 분석 | 비즈니스 인텔리전스 | 구글+네이버 교차 비교 |

---

## API Endpoints

| Group | Endpoints | Description |
|-------|-----------|-------------|
| Auth | 3 | 로그인, 회원가입, 사용자 정보 |
| Projects | 5 | 프로젝트 CRUD |
| Workflows | 6 | 워크플로우 CRUD + 실행 |
| Executions | 6 | 실행 상태/로그/파일 관리 |
| Agent | 5 | AI 에이전트 (SSE 스트림) |
| Templates | 4 | 템플릿 조회 + 배포 |
| Schedules | 4 | 스케줄 CRUD |
| System | 3 | 헬스체크, 시스템 정보 |

**Total: 36 API Endpoints**

---

## Self-Healing Selectors

실행 중 CSS 셀렉터가 실패하면 자동으로 대체 셀렉터를 찾는 시스템:

1. **캐시 조회** - 이전 복구 이력에서 동일 셀렉터 검색
2. **규칙 기반** - CSS 구문 분석으로 완화된 셀렉터 생성
3. **LLM 기반** - 페이지 HTML을 LLM에 전달하여 셀렉터 생성
4. **구조 분석** - JavaScript로 페이지 DOM 직접 탐색

모든 복구 과정은 실행 로그에 기록되어 디버깅과 분석이 가능합니다.

---

## License

Private Project - All Rights Reserved
