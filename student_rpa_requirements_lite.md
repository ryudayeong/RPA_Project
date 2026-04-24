# RPA 시스템 요구사항 명세서 - Lite Edition

## 1. 문서 정보

| 항목  | 내용               |
| --- | ---------------- |
| 문서명 | RPA 시스템 요구사항 명세서 (Lite) |
| 버전  | 1.0              |
| 작성일 | 2026-02-09       |
| 작성자 | 정윤걸              |
| 기반  | legacy_rpa_requirements_v1.md에서 로컬 에이전트 제외 |

### 1.1 Lite Edition 범위

| 구분 | 풀스펙 (Legacy v1) | Lite Edition |
|------|-------------------|--------------|
| 아키텍처 | 웹 오케스트레이터 + 로컬 에이전트 | **웹 앱 단독** (서버사이드 실행) |
| 브라우저 자동화 | 로컬 에이전트에서 실행 | **서버에서 Playwright 직접 실행** |
| OS 다이얼로그 제어 | pywinauto / AppleScript | **제외** (Playwright API로 대체) |
| 엑셀 처리 | openpyxl + COM/xlwings 앱 제어 | **openpyxl 파일 처리만** |
| 파일 업로드 | OS 파일 선택 다이얼로그 | **Playwright `set_input_files()`** |
| 파일 다운로드 | OS 파일 저장 다이얼로그 | **Playwright 자동 다운로드** (서버 디렉토리) |
| 실행 결과 출력 | 화면 표시 | **txt / json 파일 저장** |
| 스케줄러 | Cron 기반 예약 실행 | **수동 실행만** |
| 에이전트 배포 | PyInstaller 포터블 | **제외** |
| 자격증명 | AES-256 서버 중앙 관리 | **환경변수 / .env 기반** |

---

## 2. 개요

### 2.1 프로젝트 목적
- 반복적인 웹 업무를 자동화하는 **웹 기반 RPA 플랫폼**
- 시각적 워크플로우 편집기로 비개발자도 자동화 설계 가능
- 서버에서 Playwright로 브라우저를 직접 구동하여 웹 자동화 수행
- 실행 결과를 txt/json 파일로 저장하여 활용

### 2.2 기대 효과

| 항목 | 목표 |
|------|------|
| 업무 처리 시간 | 50% 이상 단축 |
| 오류율 | 90% 이상 감소 |
| 운영 가능 시간 | 24시간 |

---

## 3. 범위 정의

### 3.1 포함 범위 (In Scope)

| 영역 | 세부 내용 |
|------|----------|
| 자동화 대상 | 웹 사이트 데이터 수집, 폼 입력, 파일 다운로드/업로드 |
| 플랫폼 기능 | 워크플로우 설계/실행/모니터링, 로그 관리 |
| 데이터 처리 | Excel/CSV 파일 읽기/쓰기 (서버사이드) |
| 결과 출력 | txt/json 파일 저장, 실행 로그 |

### 3.2 제외 범위 (Out of Scope)
- 로컬 에이전트 / 데스크톱 앱 제어
- OS 네이티브 다이얼로그 제어
- LLM/AI 기반 지능형 자동화
- Cron 스케줄 예약 실행
- 알림 발송 (이메일/Slack 등)
- 리포트 생성 (PDF 내보내기 등)

### 3.3 시스템 아키텍처

```mermaid
flowchart TB
    subgraph Client["브라우저 (사용자)"]
        direction LR
        UI["Vue 3 SPA<br>워크플로우 편집기"]
    end

    subgraph Server["백엔드 서버"]
        direction LR
        API["FastAPI<br>REST API"]
        ENGINE["워크플로우 엔진"]
        PW["Playwright<br>브라우저 자동화"]
        FILE["파일 처리<br>openpyxl / csv"]
    end

    subgraph Storage["저장소"]
        direction LR
        DB["PostgreSQL"]
        FS["파일 시스템<br>(결과 txt/json)"]
    end

    subgraph Target["자동화 대상"]
        direction LR
        WEB["웹 사이트들"]
    end

    Client <-->|"REST API"| Server
    API --> ENGINE
    ENGINE --> PW
    ENGINE --> FILE
    PW --> Target
    API --> DB
    ENGINE --> FS

    style Client fill:#e3f2fd,stroke:#1976d2
    style Server fill:#fff3e0,stroke:#f57c00
    style Storage fill:#f5f5f5,stroke:#333
    style Target fill:#e8f5e9,stroke:#388e3c
```

### 3.4 확정 기술 스택

| 구성요소 | 기술 | 비고 |
|----------|------|------|
| 백엔드 | FastAPI (Python) | REST API |
| 프론트엔드 | Vue 3 + TypeScript + Tailwind CSS | SPA |
| 워크플로우 편집기 | Vue Flow | 노드 드래그 앤 드롭 |
| 브라우저 자동화 | Playwright (Python) | 서버사이드, **headed 모드** (진행 과정 시각 확인) |
| 엑셀/CSV 처리 | openpyxl, pandas | 파일 직접 처리 |
| 데이터베이스 | PostgreSQL | JSONB (워크플로우 정의) |
| 인증 | JWT | 단순 토큰 인증 |

---

## 4. 사용자 역할

| 역할 | 설명 | 주요 기능 |
|------|------|----------|
| 관리자 (Admin) | 시스템 관리 | 사용자 관리, 시스템 설정 |
| 사용자 (User) | 워크플로우 설계/실행 | 워크플로우 CRUD, 실행, 로그 조회 |

---

## 5. 기능 요구사항

### 5.1 워크플로우 관리

#### FR-001 워크플로우 설계
| 항목 | 내용 |
|------|------|
| ID | FR-001 |
| 우선순위 | Must |
| 설명 | 시각적 편집기(Vue Flow)로 자동화 워크플로우를 설계한다 |
| 상세 | - 드래그 앤 드롭으로 노드 배치<br>- 노드 간 연결선 생성/삭제<br>- 노드별 파라미터 설정 패널<br>- 조건 분기/반복 구조 지원<br>- 워크플로우 저장/불러오기 (JSONB) |
| 수용 기준 | - 10개 이상 노드 구성 가능<br>- 저장 후 재진입 시 동일 상태<br>- 유효성 검증 오류 시 메시지 표시 |

#### FR-002 프로젝트 관리
| 항목 | 내용 |
|------|------|
| ID | FR-002 |
| 우선순위 | Must |
| 설명 | 워크플로우를 프로젝트 단위로 관리한다 |
| 상세 | - 프로젝트 생성/수정/삭제<br>- 프로젝트별 워크플로우 목록<br>- 프로젝트 검색/필터 |
| 수용 기준 | - CRUD 정상 동작<br>- 검색/필터 정상 반영 |

### 5.2 노드 타입

#### FR-003 기본 노드
| 항목 | 내용 |
|------|------|
| ID | FR-003 |
| 우선순위 | Must |
| 설명 | 자동화에 필요한 노드들을 제공한다 |

##### 노드 목록

| 분류 | 노드 | 설명 | 파라미터 |
|------|------|------|----------|
| **트리거** | 수동 실행 | 워크플로우 시작점 | - |
| **웹 자동화** | URL 이동 | 특정 URL로 이동 | url |
| | 요소 클릭 | 셀렉터로 요소 클릭 | selector |
| | 텍스트 입력 | 입력 필드에 텍스트 입력 | selector, value |
| | 텍스트 추출 | 요소에서 텍스트 추출 | selector → output 변수 |
| | 스크린샷 | 현재 페이지 캡처 | filePath |
| | 파일 다운로드 | 다운로드 버튼 클릭 후 파일 저장 | selector, savePath |
| | 파일 업로드 | `<input type="file">`에 파일 설정 | selector, filePath |
| **데이터 처리** | Excel 읽기 | .xlsx 파일에서 데이터 읽기 | filePath, sheet, range → output 변수 |
| | Excel 쓰기 | .xlsx 파일에 데이터 쓰기 | filePath, sheet, range, data |
| | CSV 읽기 | .csv 파일 읽기 | filePath → output 변수 |
| **흐름 제어** | 조건 분기 (If/Else) | 조건에 따라 경로 분기 | condition |
| | 반복 (Loop) | 리스트/횟수 기반 반복 | items 또는 count |
| | 대기 (Wait) | 지정 시간 또는 요소 출현까지 대기 | ms 또는 selector |
| **출력** | JSON 저장 | 변수 데이터를 json 파일로 저장 | data, filePath |
| | TXT 저장 | 텍스트를 txt 파일로 저장 | text, filePath |
| | 로그 출력 | 실행 로그에 메시지 기록 | message, level |

> **총 16개 노드**. 이 중 웹 자동화 7개 + 데이터 처리 3개 + 흐름 제어 3개 + 출력 3개.

##### 노드 간 데이터 전달

```json
{
  "nodeId": "extract-001",
  "type": "텍스트 추출",
  "params": {
    "selector": "#product-price"
  },
  "output": "extractedPrice"
}
```

- 각 노드는 `output` 변수명으로 결과를 저장
- 후속 노드에서 `{{extractedPrice}}` 형태로 참조
- 워크플로우 실행 시 변수 컨텍스트에 누적 관리

#### FR-003-1 웹 페이지 제어 전략
| 항목 | 내용 |
|------|------|
| ID | FR-003-1 |
| 우선순위 | Must |
| 설명 | 웹 요소를 안정적으로 탐지하고 제어하는 전략 |

##### 요소 탐지 전략 (6단계)

| 순위 | 방식 | 예시 | 안정성 |
|------|------|------|--------|
| 1 | data 속성 | `[data-testid="login-btn"]` | 최고 |
| 2 | ID | `#submit-button` | 높음 |
| 3 | ARIA 속성 | `[aria-label="검색"]` | 높음 |
| 4 | Name 속성 | `[name="username"]` | 중간 |
| 5 | 텍스트 기반 | `button:has-text("저장")` | 중간 |
| 6 | CSS/XPath | `.btn.btn-primary` | 낮음 |

##### 폴백 셀렉터

```json
{
  "elementId": "login-btn-001",
  "name": "로그인 버튼",
  "selectors": {
    "primary": "[data-testid='login-btn']",
    "fallback": ["#loginButton", "button:has-text('로그인')"]
  },
  "waitTimeout": 30000,
  "retryCount": 3
}
```

##### 오류 복구 (규칙 기반)

```mermaid
flowchart TD
    A["요소 탐지 실패"] --> B["폴백 셀렉터 순차 시도"]
    B --> C{"성공?"}
    C -->|Yes| D["정상 진행"]
    C -->|No| E["재시도 (최대 3회, 간격 5초)"]
    E --> F{"성공?"}
    F -->|Yes| D
    F -->|No| G["워크플로우 실패 처리<br>+ 오류 로그 기록"]
```

##### 대기 전략

| 전략 | 설명 | 사용 상황 |
|------|------|----------|
| 명시적 대기 | 요소 출현까지 대기 | 기본 전략 |
| 네트워크 유휴 | `networkidle` | AJAX 후 진행 |
| 고정 대기 (지양) | `sleep(ms)` | 최후의 수단 |

##### 파일 다운로드/업로드 (Playwright API)

| 작업 | 방법 | 코드 예시 |
|------|------|----------|
| **다운로드** | `page.expect_download()` | 다운로드 이벤트 감지 → `download.save_as(path)` |
| **업로드** | `page.set_input_files()` | `<input type="file">` 요소에 파일 경로 설정 |

```python
# 다운로드 예시
async with page.expect_download() as download_info:
    await page.click("#download-btn")
download = await download_info.value
await download.save_as("/output/data.xlsx")

# 업로드 예시
await page.set_input_files("#file-input", "/input/upload.xlsx")
```

> **참고**: OS 파일 다이얼로그 제어 없이 Playwright API만으로 처리. 다이얼로그가 뜨지 않는 방식.

### 5.3 실행 관리

#### FR-004 워크플로우 실행
| 항목 | 내용 |
|------|------|
| ID | FR-004 |
| 우선순위 | Must |
| 설명 | 워크플로우를 서버에서 실행하고 제어한다 |
| 상세 | - 수동 실행 (즉시 실행) 만 지원<br>- 실행 제어: 중지 가능<br>- 동시 실행 제한: **3개**<br>- 실행 타임아웃: 워크플로우 **30분**, 노드 **3분** |
| 수용 기준 | - 실행 시작 후 3초 이내 상태 반영<br>- 중지 정상 동작<br>- 타임아웃 초과 시 자동 중지 |

##### 실행 흐름

```mermaid
flowchart LR
    A["사용자: 실행 클릭"] --> B["API: POST /executions"]
    B --> C["워크플로우 엔진:<br>노드 순차 실행"]
    C --> D["Playwright:<br>브라우저 자동화"]
    C --> E["파일 처리:<br>Excel/CSV"]
    C --> F["결과 저장:<br>txt/json"]
    D --> G["실행 완료"]
    E --> G
    F --> G
    G --> H["로그 기록"]
```

#### FR-004-1 실행 모니터링
| 항목 | 내용 |
|------|------|
| ID | FR-004-1 |
| 우선순위 | Must |
| 설명 | 실행 상태를 실시간으로 확인한다 |
| 상세 | - 실행 상태: 대기 / 실행중 / 완료 / 실패<br>- 현재 실행 중인 노드 표시<br>- 진행률 (완료 노드 수 / 전체 노드 수)<br>- 실행 로그 조회 (polling) |
| 수용 기준 | - 상태 변경 시 5초 이내 반영 (polling)<br>- 로그 조회 가능 |

> **참고**: WebSocket 대신 **polling (5초 간격)**으로 상태 갱신. 구현 단순화.

### 5.4 결과 출력

#### FR-005 실행 결과 저장
| 항목 | 내용 |
|------|------|
| ID | FR-005 |
| 우선순위 | Must |
| 설명 | 워크플로우 실행 결과를 파일로 저장한다 |
| 상세 | **JSON 저장:**<br>- 추출된 데이터를 구조화하여 `.json` 파일로 저장<br>- 파일 경로: `output/{execution_id}/result.json`<br><br>**TXT 저장:**<br>- 텍스트 형태 결과를 `.txt` 파일로 저장<br>- 파일 경로: `output/{execution_id}/result.txt`<br><br>**스크린샷:**<br>- 실행 중 캡처한 스크린샷 `.png` 파일<br>- 파일 경로: `output/{execution_id}/screenshots/`<br><br>**다운로드 파일:**<br>- Playwright로 다운로드한 파일 보관<br>- 파일 경로: `output/{execution_id}/downloads/` |
| 수용 기준 | - 실행 완료 후 결과 파일 생성 확인<br>- 웹 UI에서 결과 파일 다운로드 가능<br>- 7일 후 자동 삭제 (설정 가능) |

##### 출력 디렉토리 구조

```
output/
└── {execution_id}/
    ├── result.json          # 추출 데이터
    ├── result.txt           # 텍스트 결과
    ├── screenshots/
    │   ├── step_001.png
    │   └── step_002.png
    └── downloads/
        └── downloaded_file.xlsx
```

##### JSON 결과 형식

```json
{
  "executionId": "exec-abc-123",
  "workflowName": "데이터 수집 자동화",
  "startedAt": "2026-02-09T10:00:00",
  "finishedAt": "2026-02-09T10:02:30",
  "status": "success",
  "results": {
    "extractedTexts": [
      { "nodeId": "extract-001", "variable": "productName", "value": "상품A" },
      { "nodeId": "extract-002", "variable": "productPrice", "value": "15000" }
    ],
    "downloadedFiles": ["downloads/report.xlsx"],
    "screenshots": ["screenshots/step_001.png"]
  }
}
```

### 5.5 로그 관리

#### FR-006 실행 로그
| 항목 | 내용 |
|------|------|
| ID | FR-006 |
| 우선순위 | Must |
| 설명 | 워크플로우 실행 로그를 기록하고 조회한다 |
| 상세 | - 노드별 실행 시작/종료 시간<br>- 입력/출력 데이터<br>- 오류 발생 시 상세 정보<br>- 로그 레벨: INFO / WARN / ERROR<br>- 로그 검색/필터 |
| 보관 | **90일** (설정 가능) |
| 수용 기준 | - 모든 실행에 로그 생성<br>- 검색 응답 3초 이내 |

### 5.6 사용자 관리

#### FR-007 사용자 관리
| 항목 | 내용 |
|------|------|
| ID | FR-007 |
| 우선순위 | Must |
| 설명 | 시스템 사용자를 관리한다 |
| 인증 | **JWT 기반 자체 인증** |
| 상세 | - 사용자 등록/수정/삭제<br>- 역할: Admin / User<br>- 로그인/로그아웃<br>- 비밀번호: 최소 8자 |
| 수용 기준 | - 로그인/로그아웃 정상<br>- 역할별 접근 제어 |

### 5.7 시스템 설정

#### FR-008 시스템 설정
| 항목 | 내용 |
|------|------|
| ID | FR-008 |
| 우선순위 | Should |
| 설명 | 시스템 설정을 관리한다 |
| 상세 | - Playwright 설정: headless 모드, 타임아웃, 브라우저 종류<br>- 실행 설정: 동시 실행 수, 노드 타임아웃<br>- 출력 설정: 결과 파일 보관 기간<br>- 로그 보관 기간 |
| 수용 기준 | - 설정 변경 후 즉시 적용 |

---

## 6. 비기능 요구사항

| ID | 항목 | 요구사항 |
|----|------|----------|
| NFR-001 | 응답 시간 | 화면 조회/전환 3초 이내 |
| NFR-002 | 동시 실행 | 최소 3개 워크플로우 |
| NFR-003 | 실시간성 | 상태 갱신 5초 이내 (polling) |
| NFR-004 | 인증 | JWT 토큰, 세션 타임아웃 30분 |
| NFR-005 | 암호화 | HTTPS (TLS 1.2+) |
| NFR-006 | 브라우저 호환 | Chrome, Edge 최신 2버전 |
| NFR-007 | 사용성 | 신규 사용자 30분 내 기본 조작 가능 |
| NFR-008 | 다국어 | 한국어 우선 |

---

## 7. 인터페이스

### 7.1 화면 구성

| 화면 | 주요 기능 | 우선순위 |
|------|----------|----------|
| 로그인 | JWT 인증 | Must |
| 대시보드 | 워크플로우 목록, 최근 실행, 성공/실패 요약 | Must |
| 프로젝트 목록 | 프로젝트 CRUD | Must |
| **워크플로우 편집기** | **노드 팔레트, 캔버스(Vue Flow), 속성 패널** | **Must (핵심)** |
| 실행 화면 | 실행 버튼, 상태, 진행률, 로그 | Must |
| 결과 조회 | 실행별 결과 파일 목록, 다운로드 | Must |
| 로그 조회 | 실행 로그 검색/필터 | Must |
| 설정 | 시스템 설정 | Should |

### 7.2 워크플로우 편집기 상세

```
┌──────────────────────────────────────────────────────┐
│  프로젝트명 > 워크플로우명                    [저장] [실행]  │
├──────────┬───────────────────────┬───────────────────┤
│          │                       │                   │
│ 노드     │                       │  속성 패널          │
│ 팔레트   │     캔버스 (Vue Flow)   │                   │
│          │                       │  - 노드 이름        │
│ ─────── │     ┌───┐   ┌───┐    │  - 파라미터         │
│ 웹 자동화 │     │ A ├──▶│ B │    │  - 셀렉터           │
│ ─────── │     └───┘   └─┬─┘    │  - 변수 바인딩       │
│ 데이터   │               │       │                   │
│ ─────── │            ┌──▼──┐    │                   │
│ 흐름제어 │            │  C  │    │                   │
│ ─────── │            └─────┘    │                   │
│ 출력     │                       │                   │
│          │                       │                   │
├──────────┴───────────────────────┴───────────────────┤
│  [실행 로그]  노드A 완료 (0.5s) → 노드B 실행중...          │
└──────────────────────────────────────────────────────┘
```

### 7.3 데이터 인터페이스

| 형식 | 지원 | 용도 |
|------|------|------|
| Excel (.xlsx) | 필수 | 데이터 읽기/쓰기 (openpyxl) |
| CSV | 필수 | 데이터 읽기/쓰기 |
| JSON | 필수 | 결과 저장, API 연동 |
| TXT | 필수 | 결과 저장 |

---

## 8. 데이터 요구사항

### 8.1 데이터베이스 스키마

> PostgreSQL 사용

#### projects (프로젝트)

| 컬럼명         | 타입           | 제약조건       | 설명                   |
| ----------- | ------------ | ---------- | -------------------- |
| id          | UUID         | PK         | 고유 식별자               |
| name        | VARCHAR(100) | NOT NULL   | 프로젝트명                |
| description | TEXT         |            | 설명                   |
| status      | VARCHAR(20)  | NOT NULL   | 'active', 'archived' |
| owner_id    | UUID         | FK → users | 소유자                  |
| created_at  | TIMESTAMP    | NOT NULL   | 생성일시                 |
| updated_at  | TIMESTAMP    | NOT NULL   | 수정일시                 |

#### workflows (워크플로우)

| 컬럼명 | 타입 | 제약조건 | 설명 |
|--------|------|----------|------|
| id | UUID | PK | 고유 식별자 |
| project_id | UUID | FK → projects | 소속 프로젝트 |
| name | VARCHAR(100) | NOT NULL | 워크플로우명 |
| description | TEXT | | 설명 |
| definition | JSONB | NOT NULL | 노드/연결선 정의 |
| variables | JSONB | | 워크플로우 변수 정의 |
| created_at | TIMESTAMP | NOT NULL | 생성일시 |
| updated_at | TIMESTAMP | NOT NULL | 수정일시 |

#### executions (실행)

| 컬럼명 | 타입 | 제약조건 | 설명 |
|--------|------|----------|------|
| id | UUID | PK | 고유 식별자 |
| workflow_id | UUID | FK → workflows | 실행된 워크플로우 |
| status | VARCHAR(20) | NOT NULL | 'pending', 'running', 'success', 'failed', 'cancelled' |
| started_at | TIMESTAMP | | 시작 일시 |
| finished_at | TIMESTAMP | | 종료 일시 |
| output_path | VARCHAR(500) | | 결과 파일 디렉토리 경로 |
| error_message | TEXT | | 오류 메시지 |
| executed_by | UUID | FK → users | 실행자 |

#### execution_logs (실행 로그)

| 컬럼명 | 타입 | 제약조건 | 설명 |
|--------|------|----------|------|
| id | UUID | PK | 고유 식별자 |
| execution_id | UUID | FK → executions | 실행 인스턴스 |
| node_id | VARCHAR(100) | | 노드 ID |
| level | VARCHAR(10) | NOT NULL | 'info', 'warn', 'error' |
| message | TEXT | NOT NULL | 로그 메시지 |
| details | JSONB | | 상세 데이터 |
| timestamp | TIMESTAMP | NOT NULL | 로그 시간 |

#### users (사용자)

| 컬럼명 | 타입 | 제약조건 | 설명 |
|--------|------|----------|------|
| id | UUID | PK | 고유 식별자 |
| email | VARCHAR(255) | UNIQUE, NOT NULL | 이메일 (로그인 ID) |
| password_hash | VARCHAR(255) | NOT NULL | bcrypt 해시 |
| name | VARCHAR(100) | NOT NULL | 사용자명 |
| role | VARCHAR(20) | NOT NULL | 'admin', 'user' |
| is_active | BOOLEAN | DEFAULT true | 활성 상태 |
| created_at | TIMESTAMP | NOT NULL | 생성일시 |

#### ERD

```
┌──────────┐       ┌──────────┐
│  users   │───┐   │ projects │
└──────────┘   │   └──────────┘
               │        │
               │        ▼
               │   ┌──────────┐
               └──▶│workflows │
                   └──────────┘
                        │
                        ▼
                   ┌──────────┐     ┌────────────────┐
                   │executions│────▶│execution_logs  │
                   └──────────┘     └────────────────┘
```

### 8.2 인덱스

| 테이블 | 인덱스 | 용도 |
|--------|--------|------|
| executions | (workflow_id, started_at) | 워크플로우별 실행 이력 |
| executions | (status) | 상태별 조회 |
| execution_logs | (execution_id, timestamp) | 실행별 로그 조회 |

### 8.3 데이터 보관

| 데이터 | 보관 기간 |
|--------|----------|
| 워크플로우 정의 | 영구 |
| 실행 로그 | 90일 |
| 결과 파일 (output/) | 7일 (설정 가능) |

---

## 9. API 설계 (주요 엔드포인트)

| Method | Endpoint | 설명 |
|--------|----------|------|
| **인증** ||
| POST | `/api/auth/login` | 로그인 → JWT 발급 |
| POST | `/api/auth/register` | 회원가입 |
| GET | `/api/auth/me` | 현재 사용자 정보 |
| **프로젝트** ||
| GET | `/api/projects` | 프로젝트 목록 |
| POST | `/api/projects` | 프로젝트 생성 |
| PUT | `/api/projects/{id}` | 프로젝트 수정 |
| DELETE | `/api/projects/{id}` | 프로젝트 삭제 |
| **워크플로우** ||
| GET | `/api/projects/{id}/workflows` | 워크플로우 목록 |
| POST | `/api/projects/{id}/workflows` | 워크플로우 생성 |
| GET | `/api/workflows/{id}` | 워크플로우 상세 (definition 포함) |
| PUT | `/api/workflows/{id}` | 워크플로우 수정 (definition 저장) |
| DELETE | `/api/workflows/{id}` | 워크플로우 삭제 |
| **실행** ||
| POST | `/api/workflows/{id}/execute` | 워크플로우 실행 |
| GET | `/api/executions/{id}` | 실행 상태 조회 |
| POST | `/api/executions/{id}/cancel` | 실행 중지 |
| GET | `/api/executions/{id}/logs` | 실행 로그 조회 |
| GET | `/api/executions/{id}/files` | 결과 파일 목록 |
| GET | `/api/executions/{id}/files/{filename}` | 결과 파일 다운로드 |
| **대시보드** ||
| GET | `/api/dashboard/summary` | 요약 통계 (총 워크플로우, 성공률 등) |
| GET | `/api/executions?status=&limit=` | 실행 이력 조회 (필터) |

---

## 10. 대표 시나리오

### 시나리오: 웹 데이터 수집 → 가공 → 파일 저장

```mermaid
flowchart TD
    A["수동 실행"] --> B["URL 이동<br>(로그인 페이지)"]
    B --> C["텍스트 입력<br>(아이디)"]
    C --> D["텍스트 입력<br>(비밀번호)"]
    D --> E["요소 클릭<br>(로그인 버튼)"]
    E --> F["URL 이동<br>(데이터 페이지)"]
    F --> G["텍스트 추출<br>(필요 데이터)"]
    G --> H["스크린샷"]
    H --> I["JSON 저장<br>(추출 결과)"]
```

이 시나리오에서 사용되는 노드: 수동 실행, URL 이동 x2, 텍스트 입력 x2, 요소 클릭, 텍스트 추출, 스크린샷, JSON 저장 = **8개 노드**

---

## 11. 수용 테스트

| 시나리오 | 테스트 항목 | 합격 기준 |
|----------|-----------|----------|
| **S-001: 프로젝트** | 프로젝트 CRUD | 생성/조회/수정/삭제 정상 |
| **S-002: 워크플로우 설계** | 노드 배치/연결 | 드래그 앤 드롭 정상 |
| | 저장/불러오기 | 재진입 시 동일 상태 |
| | 파라미터 설정 | 속성 패널에서 설정 가능 |
| **S-003: 워크플로우 실행** | 실행 시작 | 상태 "running" 변경 |
| | 실행 완료 | 결과 파일 생성 확인 |
| | 실행 중지 | 중지 정상 동작 |
| | 실행 실패 | 오류 로그 기록 |
| **S-004: 웹 자동화** | URL 이동 | 페이지 로딩 확인 |
| | 클릭/입력 | 요소 조작 정상 |
| | 텍스트 추출 | 추출 데이터 변수 저장 |
| | 파일 다운로드 | 서버 디렉토리에 저장 |
| **S-005: 결과 출력** | JSON 저장 | 올바른 JSON 형식 파일 생성 |
| | TXT 저장 | 텍스트 파일 생성 |
| | 결과 다운로드 | 웹 UI에서 파일 다운로드 |
| **S-006: 오류 처리** | 셀렉터 실패 | 폴백 시도 → 실패 시 오류 로그 |
| | 타임아웃 | 자동 중지 + 로그 |

---

## 12. 단계별 구현 가이드

> AI 바이브코딩으로 진행 시 권장 순서

| 단계 | 범위 | 핵심 산출물 | 예상 기간 |
|------|------|-----------|----------|
| **1단계** | 프로젝트 뼈대 | FastAPI 프로젝트 + Vue 3 프로젝트 + DB 스키마 + JWT 인증 | 1주 |
| **2단계** | 워크플로우 편집기 | Vue Flow 기반 캔버스 + 노드 팔레트 + 속성 패널 + 저장/불러오기 | 1~2주 |
| **3단계** | 워크플로우 엔진 | 노드 순차 실행 엔진 + 변수 컨텍스트 + 조건분기/반복 | 1주 |
| **4단계** | 웹 자동화 노드 | Playwright 연동 (URL이동, 클릭, 입력, 추출, 다운로드, 업로드) | 1주 |
| **5단계** | 결과 출력 + 로그 | JSON/TXT 저장 + 실행 로그 + 결과 파일 다운로드 | 1주 |
| **6단계** | 대시보드 + 마무리 | 대시보드 화면 + 실행 이력 + UI 다듬기 | 1주 |

### 각 단계별 AI 프롬프트 힌트

**1단계**: "FastAPI로 JWT 인증이 있는 REST API를 만들어줘. PostgreSQL + SQLAlchemy + Alembic 사용"

**2단계**: "Vue 3 + Vue Flow로 드래그 앤 드롭 워크플로우 편집기를 만들어줘. 왼쪽에 노드 팔레트, 가운데 캔버스, 오른쪽에 속성 패널"

**3단계**: "워크플로우 definition JSON을 받아서 노드를 BFS 순서로 실행하는 Python 엔진을 만들어줘. 조건분기와 반복을 지원해야 해"

**4단계**: "Playwright Python으로 URL이동, 클릭, 입력, 텍스트추출을 수행하는 노드 executor들을 만들어줘"

**5단계**: "워크플로우 실행 결과를 JSON 파일로 저장하고, 웹 UI에서 다운로드할 수 있게 해줘"

**6단계**: "대시보드에 총 워크플로우 수, 최근 실행 목록, 성공/실패 비율을 보여줘"

---

## 13. 핵심 설계 명세 (부록)

> 프론트엔드와 백엔드가 공유하는 **계약서**. 이 명세 없이는 양쪽이 따로 만든 코드가 안 맞는다.

### 13.1 워크플로우 definition JSON 스키마

`workflows.definition` 컬럼에 저장되는 JSONB의 정확한 구조. Vue Flow가 저장하고, 워크플로우 엔진이 읽는다.

```jsonc
{
  "nodes": [
    {
      "id": "node-1",                          // 고유 ID (UUID 또는 자동생성)
      "type": "manual_trigger",                 // 노드 타입 (아래 타입 목록 참조)
      "position": { "x": 100, "y": 50 },       // Vue Flow 캔버스 좌표
      "data": {
        "label": "시작",                         // 사용자 지정 라벨
        "params": {}                            // 노드 타입별 파라미터 (아래 상세)
      }
    },
    {
      "id": "node-2",
      "type": "url_navigate",
      "position": { "x": 100, "y": 150 },
      "data": {
        "label": "로그인 페이지",
        "params": {
          "url": "https://example.com/login"
        }
      }
    },
    {
      "id": "node-3",
      "type": "text_input",
      "position": { "x": 100, "y": 250 },
      "data": {
        "label": "아이디 입력",
        "params": {
          "selector": "#username",
          "value": "{{env.LOGIN_ID}}"           // 변수 참조 (env, 이전 노드 출력)
        }
      }
    },
    {
      "id": "node-4",
      "type": "text_extract",
      "position": { "x": 100, "y": 350 },
      "data": {
        "label": "가격 추출",
        "params": {
          "selector": ".product-price"
        },
        "outputVariable": "price"               // 결과를 이 변수명으로 저장
      }
    },
    {
      "id": "node-5",
      "type": "condition",
      "position": { "x": 100, "y": 450 },
      "data": {
        "label": "가격 체크",
        "params": {
          "condition": "{{price}} > 10000"      // 조건 표현식
        }
      }
    },
    {
      "id": "node-6",
      "type": "loop",
      "position": { "x": 300, "y": 450 },
      "data": {
        "label": "상품 목록 반복",
        "params": {
          "items": "{{productList}}",           // 반복 대상 (배열 변수)
          "itemVariable": "currentItem",        // 현재 아이템 변수명
          "indexVariable": "loopIndex"           // 현재 인덱스 변수명
        }
      }
    }
  ],
  "edges": [
    {
      "id": "edge-1",
      "source": "node-1",
      "target": "node-2"
    },
    {
      "id": "edge-2",
      "source": "node-4",
      "target": "node-5"
    },
    {
      "id": "edge-3",
      "source": "node-5",
      "target": "node-6",
      "sourceHandle": "true"                    // 조건 분기: "true" 또는 "false"
    },
    {
      "id": "edge-4",
      "source": "node-5",
      "target": "node-9",
      "sourceHandle": "false"
    },
    {
      "id": "edge-5",
      "source": "node-6",
      "target": "node-7",
      "sourceHandle": "loop_body"               // 반복 본문 진입
    },
    {
      "id": "edge-6",
      "source": "node-7",
      "target": "node-6",
      "sourceHandle": "loop_back"               // 반복 복귀 (다음 아이템)
    },
    {
      "id": "edge-7",
      "source": "node-6",
      "target": "node-8",
      "sourceHandle": "loop_done"               // 반복 완료 후 다음 진행
    }
  ]
}
```

#### 노드 타입별 params 스키마

| 타입 | type 값 | params | outputVariable |
|------|---------|--------|----------------|
| 수동 실행 | `manual_trigger` | (없음) | - |
| URL 이동 | `url_navigate` | `{ url: string }` | - |
| 요소 클릭 | `click` | `{ selector: string }` | - |
| 텍스트 입력 | `text_input` | `{ selector: string, value: string }` | - |
| 텍스트 추출 | `text_extract` | `{ selector: string }` | 추출된 텍스트 (string) |
| 스크린샷 | `screenshot` | `{ fileName?: string }` | 파일 경로 (string) |
| 파일 다운로드 | `file_download` | `{ selector: string }` | 저장 경로 (string) |
| 파일 업로드 | `file_upload` | `{ selector: string, filePath: string }` | - |
| Excel 읽기 | `excel_read` | `{ filePath: string, sheet?: string, range?: string }` | 2차원 배열 (array) |
| Excel 쓰기 | `excel_write` | `{ filePath: string, sheet?: string, range?: string, data: string }` | - |
| CSV 읽기 | `csv_read` | `{ filePath: string }` | 2차원 배열 (array) |
| 조건 분기 | `condition` | `{ condition: string }` | - (edge 분기) |
| 반복 | `loop` | `{ items?: string, count?: number, itemVariable: string, indexVariable: string }` | - (edge 분기) |
| 대기 | `wait` | `{ ms?: number, selector?: string }` | - |
| JSON 저장 | `save_json` | `{ data: string, filePath: string }` | 파일 경로 (string) |
| TXT 저장 | `save_txt` | `{ text: string, filePath: string }` | 파일 경로 (string) |
| 로그 출력 | `log` | `{ message: string, level?: string }` | - |

> **규칙**: `params`의 모든 string 값에서 `{{변수명}}` 패턴을 런타임에 치환한다.

---

### 13.2 변수 시스템

#### 변수 참조 문법

| 문법 | 설명 | 예시 |
|------|------|------|
| `{{변수명}}` | 이전 노드 출력 또는 워크플로우 변수 참조 | `{{price}}`, `{{productList}}` |
| `{{env.키}}` | .env 환경변수 참조 | `{{env.LOGIN_ID}}`, `{{env.LOGIN_PW}}` |
| `{{loop.현재아이템변수}}` | Loop 내부에서 현재 아이템 | `{{currentItem}}` |
| `{{loop.인덱스변수}}` | Loop 내부에서 현재 인덱스 (0부터) | `{{loopIndex}}` |

#### 변수 컨텍스트 동작

```python
# 엔진 내부 변수 컨텍스트 (dict)
context = {
    # .env에서 로드
    "env": {
        "LOGIN_ID": "myuser",
        "LOGIN_PW": "mypass"
    },
    # 노드 실행 결과가 누적
    "price": "15000",                     # text_extract 노드의 outputVariable
    "productList": [                      # excel_read 노드의 outputVariable
        ["상품A", "10000"],
        ["상품B", "20000"]
    ],
    # Loop 실행 중
    "currentItem": ["상품A", "10000"],    # loop의 itemVariable
    "loopIndex": 0                         # loop의 indexVariable
}
```

#### 변수 치환 규칙

1. 노드 실행 직전에 `params` 내 모든 `{{...}}`을 `context`에서 치환
2. 노드에 `outputVariable`이 있으면, 실행 결과를 `context[outputVariable]`에 저장
3. 변수가 존재하지 않으면 빈 문자열(`""`)로 치환 + WARN 로그
4. 배열 변수를 문자열 위치에 넣으면 `JSON.stringify` 처리

#### 타입 변환

| outputVariable 타입 | 저장 형태 | 조건식에서 사용 시 |
|---------------------|----------|-----------------|
| text_extract 결과 | `string` | 문자열 비교 |
| excel_read 결과 | `list[list[string]]` | `len(변수)` 등으로 비교 |
| csv_read 결과 | `list[list[string]]` | 동일 |
| screenshot 결과 | `string` (파일 경로) | - |

---

### 13.3 조건 분기 (condition) 상세

#### 조건식 문법

**간단한 Python 표현식**으로 평가. 보안을 위해 허용 연산만 화이트리스트 처리.

| 연산 | 예시 | 설명 |
|------|------|------|
| 비교 | `{{price}} > 10000` | 숫자 비교 (자동 형변환) |
| 문자열 포함 | `"성공" in "{{statusText}}"` | 문자열 포함 여부 |
| 같음 | `{{role}} == "admin"` | 값 일치 |
| 불일치 | `{{count}} != 0` | 값 불일치 |
| AND/OR | `{{a}} > 0 and {{b}} < 100` | 복합 조건 |
| 길이 | `len({{list}}) > 0` | 배열 길이 확인 |

#### 엔진 동작

```python
# 조건 평가 (안전한 eval)
def evaluate_condition(expression: str, context: dict) -> bool:
    resolved = resolve_variables(expression, context)  # {{...}} 치환
    result = safe_eval(resolved)                        # 허용 연산만 eval
    return bool(result)
```

#### edge 분기 규칙

- condition 노드에서 나가는 edge는 **반드시 2개**: `sourceHandle: "true"`, `sourceHandle: "false"`
- `true` edge: 조건 만족 시 이동
- `false` edge: 조건 불만족 시 이동
- 한쪽만 연결해도 됨 (연결 안 된 쪽은 스킵하고 다음으로 진행)

```mermaid
flowchart TD
    A["이전 노드"] --> B{"조건: price > 10000"}
    B -->|"true"| C["비싼 상품 처리"]
    B -->|"false"| D["일반 상품 처리"]
    C --> E["합류 (다음 노드)"]
    D --> E
```

---

### 13.4 반복 (loop) 상세

#### 두 가지 모드

| 모드 | params | 설명 |
|------|--------|------|
| **items 반복** | `{ items: "{{productList}}", itemVariable: "current", indexVariable: "i" }` | 배열의 각 요소를 순회 |
| **count 반복** | `{ count: 5, itemVariable: "current", indexVariable: "i" }` | N번 반복 (current는 null) |

#### edge 규칙

Loop 노드에서 나가는 edge는 **2~3개**:

| sourceHandle | 설명 |
|-------------|------|
| `"loop_body"` | 반복 본문 진입 (매 반복마다 이쪽으로) |
| `"loop_back"` | 본문 마지막 노드 → Loop 노드로 복귀 (다음 아이템) |
| `"loop_done"` | 반복 완료 후 다음으로 진행 |

#### 엔진 동작

```python
def execute_loop(node, context, execute_node_fn):
    items = resolve_variable(node.params["items"], context)  # 배열 획득
    item_var = node.params["itemVariable"]                    # "current"
    index_var = node.params["indexVariable"]                   # "i"

    for i, item in enumerate(items):
        context[item_var] = item       # 현재 아이템 세팅
        context[index_var] = i         # 현재 인덱스 세팅
        # loop_body edge를 따라 본문 노드들 실행
        execute_body_nodes(node, "loop_body", context, execute_node_fn)

    # 반복 완료 → loop_done edge를 따라 다음 진행
```

```mermaid
flowchart TD
    A["이전 노드"] --> B["Loop<br>items: productList"]
    B -->|"loop_body"| C["텍스트 입력<br>value: {{current}}"]
    C --> D["요소 클릭<br>(저장 버튼)"]
    D -->|"loop_back"| B
    B -->|"loop_done"| E["JSON 저장<br>(결과)"]
```

#### 제한 사항

- **중첩 Loop 미지원** (v1 단순화). 필요 시 향후 추가
- 최대 반복 횟수: **1000회** (무한 루프 방지)
- 반복 중 오류 발생 시: 해당 아이템 스킵 + WARN 로그, 다음 아이템 계속 진행

---

### 13.5 Playwright 브라우저 라이프사이클

#### 생성/소멸 타이밍

```mermaid
flowchart LR
    A["실행 시작"] --> B["Browser 생성<br>(headless=false, 브라우저 창 표시)"]
    B --> C["BrowserContext 생성<br>(쿠키/세션 격리)"]
    C --> D["Page 생성"]
    D --> E["노드 1 실행"]
    E --> F["노드 2 실행"]
    F --> G["..."]
    G --> H["실행 종료"]
    H --> I["Page 닫기"]
    I --> J["Context 닫기"]
    J --> K["Browser 닫기"]
```

| 항목 | 결정 |
|------|------|
| 생성 시점 | 워크플로우 실행 시작 시 **1개** 생성 |
| 공유 범위 | 같은 실행의 **모든 웹 자동화 노드**가 동일 Page 공유 (세션/쿠키 유지) |
| headless | **false** (기본값 = headed 모드, 브라우저 창이 보여야 함. 자동화 진행 과정을 시각적으로 확인 가능) |
| 종료 시점 | 실행 완료/실패/취소 시 반드시 닫기 (리소스 누수 방지) |
| 동시 실행 격리 | 각 실행마다 **별도 BrowserContext** → 세션/쿠키 완전 격리 |
| 비 웹 노드 | Excel 읽기, JSON 저장 등은 브라우저 사용 안 함 (있어도 영향 없음) |

#### 동시 실행 격리 구조

```
Browser (Chromium, 1개 프로세스)
├── BrowserContext #1 (실행 exec-aaa)
│   └── Page #1 ← 노드들이 이 Page로 조작
├── BrowserContext #2 (실행 exec-bbb)
│   └── Page #2 ← 별도 세션, 쿠키 격리
└── BrowserContext #3 (실행 exec-ccc)
    └── Page #3
```

- Browser 인스턴스는 **서버 시작 시 1개** 생성하고 재활용 (매 실행마다 새로 띄우지 않음)
- BrowserContext만 실행마다 새로 생성 → 가볍고 빠름
- 최대 동시 3개 Context (동시 실행 제한 3개와 일치)

#### 로그인 자격증명 참조

.env에 저장하고, 노드 파라미터에서 `{{env.키}}`로 참조:

```env
# .env 파일
LOGIN_ID=myuser
LOGIN_PW=mypass123
SITE_B_ID=another_user
SITE_B_PW=another_pass
```

```jsonc
// 텍스트 입력 노드의 params
{
  "selector": "#username",
  "value": "{{env.LOGIN_ID}}"    // 런타임에 "myuser"로 치환
}
```

> **보안 주의**: .env 파일은 .gitignore에 반드시 추가. 로그에 `{{env.*}}` 값을 출력할 때는 마스킹 (`***`) 처리.

#### 오류 시 브라우저 정리

| 상황 | 동작 |
|------|------|
| 노드 실행 오류 | BrowserContext 닫기 → 실행 실패 처리 |
| 타임아웃 | Page 강제 닫기 → Context 닫기 → 실패 처리 |
| 실행 취소 | 현재 노드 중단 → Context 닫기 |
| 서버 비정상 종료 | Browser 프로세스 자동 종료 (playwright 내장) |

---

### 13.6 워크플로우 엔진 실행 흐름 (종합)

```mermaid
flowchart TD
    START["실행 요청"] --> LOAD["워크플로우 definition 로드"]
    LOAD --> INIT["변수 컨텍스트 초기화<br>(env 로드)"]
    INIT --> BROWSER["BrowserContext 생성"]
    BROWSER --> FIND["시작 노드 찾기<br>(manual_trigger)"]
    FIND --> EXEC["현재 노드 실행"]

    EXEC --> TYPE{"노드 타입?"}

    TYPE -->|"일반 노드"| RUN["실행 + outputVariable 저장"]
    RUN --> NEXT["edge 따라 다음 노드"]

    TYPE -->|"condition"| EVAL["조건 평가"]
    EVAL -->|"true"| TRUE_EDGE["true edge 다음 노드"]
    EVAL -->|"false"| FALSE_EDGE["false edge 다음 노드"]

    TYPE -->|"loop"| LOOP["반복 시작"]
    LOOP --> BODY["loop_body 노드들 실행"]
    BODY --> CHECK{"남은 아이템?"}
    CHECK -->|"Yes"| LOOP
    CHECK -->|"No"| DONE_EDGE["loop_done edge 다음 노드"]

    NEXT --> MORE{"다음 노드 있음?"}
    TRUE_EDGE --> MORE
    FALSE_EDGE --> MORE
    DONE_EDGE --> MORE

    MORE -->|"Yes"| EXEC
    MORE -->|"No"| FINISH["실행 완료"]

    FINISH --> CLEANUP["BrowserContext 닫기<br>결과 파일 저장"]

    EXEC -->|"오류 발생"| ERROR["오류 로그 기록<br>BrowserContext 닫기<br>실행 실패 처리"]
```

#### 노드 실행 오류 정책

| 정책 | 동작 |
|------|------|
| **기본: 즉시 중단** | 노드 오류 시 워크플로우 즉시 실패, 이후 노드 실행 안 함 |
| **Loop 내부 예외** | 해당 아이템만 스킵 + WARN 로그, 다음 아이템 계속 |

---

## 14. 미결사항 확정 내역 (Legacy v1 대비)

| 항목 | Legacy v1 | Lite Edition |
|------|-----------|-------------|
| 로컬 에이전트 | 포함 (Python + PyInstaller) | **제외** |
| OS 다이얼로그 | pywinauto / AppleScript | **제외** (Playwright API 대체) |
| 엑셀 앱 제어 | win32com / xlwings | **제외** (openpyxl 파일 처리만) |
| 자격증명 관리 | AES-256 서버 중앙 관리 | **환경변수 / .env** |
| 스케줄러 | Cron 기반, 최소 5분 | **수동 실행만** |
| 실시간 통신 | WebSocket | **Polling (5초)** |
| 동시 실행 | 시스템 10개, 사용자 3개 | **총 3개** |
| 타임아웃 | 워크플로우 60분, 노드 5분 | **워크플로우 30분, 노드 3분** |
| Redis | 메시지 큐 | **제외** (인메모리 큐) |
| DB 테이블 | 9개+ | **5개** |
| 노드 타입 | 범용 (16종+) | **16종 (웹 자동화 중심)** |
| 결과 출력 | 화면 표시 | **txt/json 파일 저장** |

---
