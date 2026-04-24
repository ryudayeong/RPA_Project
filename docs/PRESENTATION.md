# RPA Automation Platform - 개발명세서

> **문서 버전:** v2.1.0
> **최종 수정일:** 2026-02-26
> **작성 목적:** 기술 발표 및 개발명세 문서
> **프로젝트명:** 자연어 기반 지능형 RPA 자동화 플랫폼

---

## 목차

1. [시스템 개요](#1-시스템-개요)
2. [기술 스택](#2-기술-스택)
3. [시스템 아키텍처](#3-시스템-아키텍처)
4. [데이터베이스 설계](#4-데이터베이스-설계)
5. [백엔드 설계](#5-백엔드-설계)
6. [프론트엔드 설계](#6-프론트엔드-설계)
7. [인프라 및 배포](#7-인프라-및-배포)
8. [API 명세](#8-api-명세)
9. [보안 설계](#9-보안-설계)
10. [코드 규모](#10-코드-규모)
11. [기술 하이라이트 요약](#11-기술-하이라이트-요약)

---

## 1. 시스템 개요

### 1.1 프로젝트 정의

본 시스템은 **자연어 기반 RPA(Robotic Process Automation) 자동화 플랫폼**이다.

사용자가 "네이버에 로그인해서 메일을 보내줘"와 같이 자연어로 업무를 지시하면, AI가 자동으로 실행 가능한 워크플로우를 만들어주고, 브라우저를 자동 제어하여 작업을 수행한다.

비개발자도 반복적인 웹 업무를 쉽게 자동화할 수 있도록, **직관적인 UI**와 **AI 기반 워크플로우 생성**, **중단 없는 자동 실행**을 핵심 가치로 설계하였다.

### 1.2 핵심 기능

| 기능 | 설명 |
|------|------|
| **AI 에이전트** | 자연어 한 문장으로 자동화 워크플로우를 자동 생성 |
| **워크플로우 에디터** | 드래그 앤 드롭으로 자동화 작업을 설계하는 비주얼 도구 |
| **실시간 관제** | 자동화 실행 중 브라우저 화면과 로그를 실시간으로 확인 |
| **Self-Healing** | 웹사이트가 바뀌어도 스스로 고치고 계속 실행 |
| **대시보드** | 실행 현황, 성공률, 통계를 한눈에 확인 |
| **스케줄러** | 원하는 시간에 자동으로 반복 실행 |

---

## 2. 기술 스택

### 2.1 기술 스택 구성도

```mermaid
graph LR
    subgraph "Frontend"
        V["Vue 3"]
        TS["TypeScript"]
        P["Pinia"]
        VF["VueFlow"]
        TW["Tailwind CSS"]
    end

    subgraph "Backend"
        FA["FastAPI"]
        PW["Playwright"]
        SA["SQLAlchemy"]
        AP["APScheduler"]
    end

    subgraph "Infrastructure"
        DC["Docker Compose"]
        NX["Nginx + SSL"]
        NV["noVNC"]
    end

    subgraph "AI / LLM"
        OL["gpt-oss:120b"]
        OLS["Ollama Server"]
    end

    V --- TS
    V --- P
    V --- VF
    V --- TW
    FA --- PW
    FA --- SA
    FA --- AP

    style V fill:#42b883,color:#fff
    style FA fill:#009688,color:#fff
    style DC fill:#2496ed,color:#fff
    style OL fill:#f44336,color:#fff
```

### 2.2 기술 스택 상세

| 계층 | 기술 | 역할 |
|------|------|------|
| **백엔드** | FastAPI (Python) | REST API 서버, 실시간 스트리밍 |
| **브라우저 자동화** | Playwright | Chrome을 자동 제어하여 웹 작업 수행 |
| **AI 엔진** | gpt-oss:120b (Ollama) | 자연어 분석, 워크플로우 자동 생성 |
| **프론트엔드** | Vue 3 + TypeScript | 대시보드, 에디터, 에이전트 화면 |
| **워크플로우 에디터** | VueFlow | 노드를 연결하는 비주얼 에디터 |
| **스타일링** | Tailwind CSS | 반응형 UI 디자인 |
| **데이터베이스** | PostgreSQL | 사용자, 워크플로우, 실행 이력 저장 |
| **인증** | JWT + bcrypt | 로그인, 비밀번호 암호화 |
| **스케줄러** | APScheduler | 예약 자동 실행 |
| **배포** | Docker Compose + Nginx | 컨테이너 배포, HTTPS |
| **실시간 모니터링** | noVNC | 브라우저 화면을 웹에서 실시간 확인 |

---

## 3. 시스템 아키텍처

### 3.1 전체 구조

```mermaid
graph TB
    USER["사용자"]

    subgraph "Nginx"
        NGX_STATIC["/ : 웹 화면"]
        NGX_API["/api/ : API 서버"]
        NGX_VNC["/vnc/ : 브라우저 실시간 뷰"]
    end

    subgraph "Backend"
        API["FastAPI 서버"]
        ENGINE["워크플로우 실행 엔진"]
        AGENT["AI 에이전트"]
        SCHEDULER["스케줄러"]
        HEALING["Self-Healing 엔진"]
        BROWSER["Playwright + Chrome"]
    end

    DB[("PostgreSQL DB")]
    LLM["gpt-oss:120b"]
    TARGET["대상 웹사이트"]

    USER -->|"HTTPS"| NGX_STATIC
    USER -->|"HTTPS"| NGX_API
    USER -->|"HTTPS"| NGX_VNC

    NGX_API --> API
    API --> ENGINE
    API --> AGENT
    API --> SCHEDULER
    ENGINE --> HEALING
    ENGINE --> BROWSER
    AGENT --> LLM
    HEALING --> LLM
    API --> DB
    BROWSER --> TARGET

    style USER fill:#e1f5fe,stroke:#0288d1
    style DB fill:#f3e5f5,stroke:#7b1fa2
    style LLM fill:#fce4ec,stroke:#c62828
    style TARGET fill:#fff3e0,stroke:#ef6c00
```

### 3.2 동작 방식

1. 사용자의 모든 요청은 **Nginx**를 통해 HTTPS로 안전하게 수신된다.
2. 웹 화면 요청은 **Vue SPA**로, API 요청은 **FastAPI 서버**로 전달된다.
3. FastAPI 서버가 **워크플로우 실행 엔진**, **AI 에이전트**, **스케줄러**를 총괄한다.
4. 워크플로우 실행 시 **Playwright**가 Chrome 브라우저를 자동 제어하여 대상 웹사이트에서 작업을 수행한다.
5. AI 에이전트와 Self-Healing 엔진은 **gpt-oss:120b** 모델을 활용한다.

---

## 4. 데이터베이스 설계

### 4.1 ERD (테이블 관계도)

총 **7개 테이블**로 구성된다.

```mermaid
erDiagram
    User ||--o{ Project : "소유"
    User ||--o{ AgentSession : "생성"
    Project ||--o{ Workflow : "포함"
    Workflow ||--o{ Execution : "실행"
    Workflow ||--o{ Schedule : "예약"
    Execution ||--o{ ExecutionLog : "기록"

    User {
        uuid id PK
        varchar email
        varchar password_hash
        varchar name
        varchar role
    }

    Project {
        uuid id PK
        varchar name
        text description
        uuid owner_id FK
    }

    Workflow {
        uuid id PK
        uuid project_id FK
        varchar name
        jsonb definition
        jsonb variables
    }

    Execution {
        uuid id PK
        uuid workflow_id FK
        varchar status
        jsonb progress
        text error_message
    }

    ExecutionLog {
        uuid id PK
        uuid execution_id FK
        varchar level
        text message
    }

    AgentSession {
        uuid id PK
        uuid user_id FK
        text instruction
        varchar status
        jsonb generated_definition
    }

    Schedule {
        uuid id PK
        uuid workflow_id FK
        varchar schedule_type
        varchar is_active
    }
```

### 4.2 테이블 설명

| 테이블 | 역할 | 주요 컬럼 |
|--------|------|-----------|
| **User** | 사용자 계정 | 이메일, 암호화된 비밀번호, 역할(user/admin) |
| **Project** | 프로젝트 (워크플로우를 묶는 단위) | 이름, 설명, 소유자 |
| **Workflow** | 자동화 워크플로우 | 이름, 노드/엣지 정의(JSON), 변수 |
| **Execution** | 워크플로우 실행 이력 | 상태(대기/실행중/성공/실패), 진행률, 에러 메시지 |
| **ExecutionLog** | 실행 중 발생한 로그 | 로그 레벨(info/warn/error), 메시지, 상세 데이터 |
| **AgentSession** | AI 에이전트 세션 이력 | 사용자 지시문, AI가 생성한 워크플로우 정의 |
| **Schedule** | 예약 실행 설정 | 스케줄 유형(1회/반복/Cron), 활성 상태 |

`Workflow` 테이블의 `definition` 컬럼에는 에디터에서 설계한 자동화 시나리오가 JSON 형태로 저장된다. 노드(어떤 작업을 할 것인지)와 엣지(작업 순서)로 구성된 그래프 구조이다. `variables`에는 아이디, 비밀번호, URL 등 실행 시 필요한 변수가 저장된다.

`Execution` 테이블은 워크플로우 실행의 전체 생명주기를 추적한다. 상태는 `대기 → 실행중 → 성공/실패/취소` 순서로 진행되며, 진행률이 실시간으로 갱신되어 프론트엔드의 진행률 바에 반영된다.

---

## 5. 백엔드 설계

### 5.1 워크플로우 실행 엔진

워크플로우의 노드를 순서대로 실행하는 핵심 엔진이다.

```mermaid
flowchart TD
    START["실행 시작"] --> CREATE["브라우저 열기"]
    CREATE --> INIT["변수 준비"]
    INIT --> CHAIN["첫 번째 노드부터 순서대로 실행"]

    CHAIN --> TYPE{"노드 타입은?"}

    TYPE -->|"조건 분기"| COND["조건에 따라\n다른 경로로 이동"]
    TYPE -->|"반복"| LOOP["아이템 목록을\n하나씩 반복 실행"]
    TYPE -->|"일반 액션"| EXEC["노드 실행\n(클릭, 입력, 추출 등)"]

    EXEC --> RESULT{"성공?"}
    RESULT -->|"성공"| NEXT
    RESULT -->|"실패"| HEAL["Self-Healing으로\n자동 복구 시도"]

    HEAL --> HEAL_OK{"복구 성공?"}
    HEAL_OK -->|"성공"| NEXT
    HEAL_OK -->|"실패"| RETRY{"재시도 가능?"}

    RETRY -->|"가능"| WAIT["잠시 대기 후\n다시 시도"]
    WAIT --> EXEC
    RETRY -->|"불가"| FAIL["실행 실패"]

    COND --> NEXT["다음 노드로"]
    LOOP --> NEXT

    NEXT --> MORE{"다음 노드\n있음?"}
    MORE -->|"있음"| CHAIN
    MORE -->|"없음"| SUCCESS["실행 완료"]

    style SUCCESS fill:#c8e6c9
    style FAIL fill:#ffcdd2
    style HEAL fill:#e3f2fd
```

각 노드 실행이 실패하면 **Self-Healing 엔진**이 자동으로 복구를 시도한다. 복구에도 실패하면 대기 시간을 점차 늘려가며 재시도한다 (1초 → 2초 → 4초 → 8초...). 각 워크플로우 실행은 독립적인 별도 스레드에서 수행되어, 하나의 실행이 다른 작업에 영향을 주지 않는다.

---

### 5.2 브라우저 관리자

Playwright를 사용하여 Chrome 브라우저를 자동으로 제어한다.

| 항목 | 설명 |
|------|------|
| 브라우저 | 시스템에 설치된 Chrome 사용 (없으면 내장 브라우저로 대체) |
| 봇 탐지 우회 | 네이버, 쿠팡 등 봇 차단 사이트에서도 정상 동작 |
| 동시 실행 | 최대 3개의 브라우저를 동시에 실행 가능 |
| 화면 설정 | 1920x1080 해상도, 한국어 환경 |

---

### 5.3 Self-Healing 엔진

웹사이트가 업데이트되어 버튼 위치나 HTML 구조가 바뀌면, 기존 자동화는 요소를 찾지 못해 실패한다. **Self-Healing 엔진**은 이런 상황에서 자동으로 대안을 찾아 복구한다.

```mermaid
flowchart TD
    A["요소 찾기 시도"] --> B{"찾았나?"}
    B -->|"성공"| C["정상 실행"]
    B -->|"실패"| D["1단계: 규칙 기반 복구\n비슷한 요소를 자동 탐색"]

    D --> E{"대안으로 찾았나?"}
    E -->|"성공"| F["복구 성공!\n다음부터 이걸 사용"]
    E -->|"실패"| G["2단계: AI에게 물어보기\n페이지를 분석해서 대안 제안"]

    G --> H{"AI 제안으로 찾았나?"}
    H -->|"성공"| F
    H -->|"실패"| I["3단계: 페이지 구조 분석\n비슷한 구조의 요소 탐색"]

    I --> J{"찾았나?"}
    J -->|"성공"| F
    J -->|"실패"| K["실패 보고\n상세 에러 로그 기록"]

    style C fill:#c8e6c9
    style F fill:#c8e6c9
    style K fill:#ffcdd2
    style D fill:#e3f2fd
    style G fill:#f3e5f5
    style I fill:#fff9c4
```

| 단계 | 방식 | 설명 |
|------|------|------|
| **1단계** | 규칙 기반 | 비슷한 이름이나 구조를 가진 요소를 자동으로 10~20개 생성하여 시도 |
| **2단계** | AI 추론 | 페이지 내용을 AI(gpt-oss:120b)에게 보내서 대안 5개를 제안받아 시도 |
| **3단계** | 구조 분석 | 페이지의 구조적 유사성을 분석하여 비슷한 요소를 탐색 |

한번 복구에 성공한 결과는 **캐시에 저장**되어, 같은 상황이 다시 발생하면 즉시 적용된다.

---

### 5.4 지원 액션 (27종)

자동화에서 수행할 수 있는 작업 종류는 총 27가지이다.

```mermaid
graph TD
    ROOT["27종 액션"]

    ROOT --> CAT1["브라우저 조작 (11종)"]
    ROOT --> CAT2["페이지 관리 (4종)"]
    ROOT --> CAT3["데이터 처리 (7종)"]
    ROOT --> CAT4["흐름 제어 (3종)"]
    ROOT --> CAT5["커뮤니케이션 (2종)"]

    CAT1 --> B1["URL 이동 / 클릭 / 텍스트 입력"]
    CAT1 --> B2["텍스트 추출 / 스크린샷 / 대기"]
    CAT1 --> B3["키보드 / 마우스 / 스크롤"]
    CAT1 --> B4["드롭다운 선택 / 요소 확인"]

    CAT2 --> P1["iframe / 탭 관리"]
    CAT2 --> P2["알림 처리 / 쿠키 관리"]

    CAT3 --> D1["엑셀 읽기, 쓰기"]
    CAT3 --> D2["CSV / JSON / 텍스트 저장"]
    CAT3 --> D3["HTTP 요청 / JavaScript 실행"]

    CAT4 --> F1["조건 분기 / 반복 / 로그"]

    CAT5 --> C1["이메일 발송 / AI 이메일 발송"]

    style ROOT fill:#455a64,color:#fff
    style CAT1 fill:#1565c0,color:#fff
    style CAT2 fill:#2e7d32,color:#fff
    style CAT3 fill:#e65100,color:#fff
    style CAT4 fill:#6a1b9a,color:#fff
    style CAT5 fill:#c62828,color:#fff
```

| 카테고리 | 주요 액션 |
|----------|----------|
| **브라우저 조작** | URL 이동, 클릭, 텍스트 입력/추출, 스크린샷, 대기, 키보드, 마우스, 스크롤, 드롭다운, 요소 확인 |
| **페이지 관리** | iframe 진입/탈출, 탭 열기/닫기/전환, 알림 처리, 쿠키 관리 |
| **데이터 처리** | 엑셀 읽기/쓰기, CSV 읽기, JSON/텍스트 저장, HTTP 요청, JavaScript 실행 |
| **흐름 제어** | 조건 분기(if/else), 반복(Loop), 로그 출력 |
| **커뮤니케이션** | 이메일 발송, AI가 제목/본문을 자동 작성하는 이메일 발송 |

---

### 5.5 AI 에이전트

자연어 지시를 자동화 워크플로우로 변환하는 AI 시스템이다. **2단계 프로토콜**로 동작하여 안전성을 확보한다.

```mermaid
sequenceDiagram
    actor User as 사용자
    participant FE as 프론트엔드
    participant API as 서버
    participant LLM as gpt-oss:120b
    participant Browser as Chrome 브라우저

    Note over User,Browser: 1단계 - AI가 워크플로우 생성

    User->>FE: "네이버에 로그인해서 메일 보내줘"
    FE->>API: 지시 전달
    API->>LLM: 지시 분석 요청
    LLM-->>API: 실행 계획 반환
    API-->>FE: 생성된 워크플로우 + 필요한 파라미터 표시

    Note over User,Browser: 사용자가 아이디/비밀번호 등 확인

    User->>FE: 파라미터 확인 후 "실행" 클릭

    Note over User,Browser: 2단계 - 실행

    FE->>API: 실행 요청
    API->>Browser: Chrome 자동 제어
    Browser-->>API: 실행 결과

    loop 실시간 로그 전달
        API-->>FE: 진행 상황 스트리밍
    end

    API-->>FE: 완료!
```

**왜 2단계로 나눴나?**

| 단계 | 역할 | 이유 |
|------|------|------|
| **1단계** | AI가 워크플로우를 생성하고, 필요한 정보를 사용자에게 보여줌 | 사용자가 AI의 계획을 미리 확인하고 수정할 수 있음 |
| **2단계** | 사용자가 확인한 후 실제 실행 | 잘못된 자동화가 바로 실행되는 것을 방지 |

**사용 모델:** gpt-oss:120b (120B 파라미터) - Ollama 서버를 통해 자연어 분석, 워크플로우 생성, Self-Healing 셀렉터 복구에 사용된다.

---

### 5.6 스케줄러

원하는 시간에 워크플로우를 자동 실행하는 예약 시스템이다.

| 유형 | 설명 | 예시 |
|------|------|------|
| **1회 실행** | 지정한 시각에 1번 실행 | 2026-03-01 오전 9시 |
| **반복** | N분 간격으로 반복 | 매 30분마다 |
| **Cron** | 정밀한 시간 조건으로 예약 | 평일 오전 9시마다 |

최대 실행 횟수를 설정할 수 있으며, 도달 시 자동으로 비활성화된다.

---

## 6. 프론트엔드 설계

### 6.1 화면 구성

Vue 3 + TypeScript로 구축된 SPA(Single Page Application)이며, 총 **11개 화면**으로 구성된다.

```mermaid
graph TB
    subgraph "Vue 3 Application"
        ROUTER["Vue Router"]

        subgraph "주요 화면"
            DASH["대시보드"]
            PROJ["프로젝트 관리"]
            WF_EDIT["워크플로우 에디터"]
            EXEC["실행 이력 / 상세"]
            AGENT["AI 에이전트"]
            SCHED["스케줄 관리"]
            TMPL["템플릿 갤러리"]
        end

        subgraph "인증"
            LOGIN["로그인"]
            REG["회원가입"]
        end
    end

    ROUTER --> DASH
    ROUTER --> PROJ
    ROUTER --> WF_EDIT
    ROUTER --> EXEC
    ROUTER --> AGENT
    ROUTER --> SCHED
    ROUTER --> TMPL
    ROUTER --> LOGIN
    ROUTER --> REG

    style DASH fill:#42b883,color:#fff
    style AGENT fill:#2196f3,color:#fff
    style WF_EDIT fill:#ff9800,color:#fff
```

### 6.2 주요 화면 설명

#### 대시보드

| 위젯 | 설명 |
|------|------|
| 실행 현황 카드 | 현재 실행 중인 워크플로우 수, 활성 스케줄 수 |
| 일별 실행 추이 | 최근 7일간 실행 횟수 라인 차트 |
| 상태 분포 | 성공/실패/취소 비율 도넛 차트 |
| 상위 워크플로우 | 가장 많이 실행된 워크플로우 순위 |
| 시간대별 분포 | 24시간 히트맵 |

#### 워크플로우 에디터

VueFlow 기반의 비주얼 편집기로, 27종 노드를 드래그 앤 드롭으로 배치하고 연결하여 자동화를 설계한다. 변경 사항은 1초 후 자동 저장되며, 완성 후 바로 실행할 수 있다.

#### AI 에이전트

채팅 형태의 인터페이스로 자연어 지시를 입력하면, AI가 단계별로 워크플로우를 생성하는 과정을 실시간으로 보여준다. 파라미터 확인 후 실행하면 실시간 로그와 브라우저 화면을 확인할 수 있다.

#### 실행 상세

| 영역 | 기능 |
|------|------|
| 상태 카드 | 실행 상태, 소요 시간, 진행률 바 |
| 실시간 브라우저 | 브라우저 화면을 웹에서 실시간 확인 (noVNC) |
| 로그 타임라인 | 노드별 실행 로그, 성공/실패 표시 |
| 파일 탭 | 생성된 파일 미리보기 및 다운로드 |

### 6.3 인증 및 상태 관리

- **Pinia** 라이브러리로 로그인 상태를 전역 관리
- JWT 토큰을 브라우저에 저장하여 새로고침 후에도 로그인 유지
- 모든 API 요청에 인증 토큰 자동 첨부
- 토큰 만료 시 자동 로그아웃 후 로그인 페이지로 이동
- 로그인하지 않은 사용자는 로그인/회원가입 페이지만 접근 가능

---

## 7. 인프라 및 배포

### 7.1 Docker Compose 구성

```mermaid
graph TB
    subgraph "Docker Compose"
        subgraph "frontend 컨테이너"
            NGINX["Nginx\nHTTPS 제공"]
            VUE["Vue SPA"]
        end

        subgraph "backend 컨테이너"
            UVICORN["API 서버"]
            PW["Playwright + Chrome"]
            NOVNC["noVNC\n브라우저 실시간 뷰"]
        end

        DB[("PostgreSQL")]
    end

    NGINX -->|"/api/"| UVICORN
    NGINX -->|"/vnc/"| NOVNC
    UVICORN --> DB
    UVICORN --> PW

    style NGINX fill:#009688,color:#fff
    style UVICORN fill:#ff9800,color:#fff
    style DB fill:#7b1fa2,color:#fff
```

| 컨테이너 | 역할 | 주요 포트 |
|-----------|------|----------|
| **frontend** | Nginx로 HTTPS 제공, Vue 웹 화면 호스팅 | 80, 443 |
| **backend** | API 서버, 브라우저 자동화, 실시간 브라우저 뷰 | 8000, 6080 |

### 7.2 실시간 브라우저 모니터링 (noVNC)

Docker 환경에서는 모니터가 없으므로, 가상 디스플레이에 브라우저를 띄우고 그 화면을 웹으로 전송한다. 사용자는 웹 브라우저에서 자동화가 실행되는 Chrome 화면을 실시간으로 확인할 수 있다.

```mermaid
graph LR
    A["Chrome 브라우저\n(자동화 실행 중)"] --> B["가상 디스플레이\n(Xvfb)"]
    B --> C["화면 캡처\n(x11vnc)"]
    C --> D["웹으로 전송\n(noVNC)"]
    D --> E["사용자\n웹 브라우저에서 확인"]

    style A fill:#fff3e0
    style E fill:#c8e6c9
```

### 7.3 로컬 vs 운영 환경

| 항목 | 로컬 환경 | 운영 환경 (Docker) |
|------|-----------|-------------------|
| 브라우저 | Chrome 창이 직접 열림 (눈으로 확인) | 가상 디스플레이 + noVNC (웹으로 확인) |
| LLM | gpt-oss:120b (Ollama) | gpt-oss:120b (Ollama) |
| DB | localhost | Docker 내부 네트워크 |
| 프론트엔드 | Vite 개발 서버 | Nginx (HTTPS) |

---

## 8. API 명세

### 8.1 인증

| 메서드 | 경로 | 설명 |
|--------|------|------|
| POST | `/api/auth/register` | 회원가입 |
| POST | `/api/auth/login` | 로그인 |
| GET | `/api/auth/me` | 내 정보 조회 |
| GET | `/api/auth/logout` | 로그아웃 |

### 8.2 프로젝트 / 워크플로우

| 메서드 | 경로 | 설명 |
|--------|------|------|
| POST / GET | `/api/projects` | 프로젝트 생성 / 목록 |
| PUT / DELETE | `/api/projects/{id}` | 프로젝트 수정 / 삭제 |
| POST / GET | `/api/projects/{id}/workflows` | 워크플로우 생성 / 목록 |
| GET / PUT / DELETE | `/api/workflows/{id}` | 워크플로우 조회 / 수정 / 삭제 |

### 8.3 실행

| 메서드 | 경로 | 설명 |
|--------|------|------|
| POST | `/api/workflows/{id}/execute` | 워크플로우 실행 |
| GET | `/api/executions` | 실행 이력 목록 |
| GET | `/api/executions/{id}` | 실행 상세 |
| GET | `/api/executions/{id}/logs` | 실행 로그 (실시간 스트리밍) |
| POST | `/api/executions/{id}/cancel` | 실행 취소 |
| GET | `/api/executions/{id}/output-files` | 출력 파일 목록 / 다운로드 |

### 8.4 AI 에이전트

| 메서드 | 경로 | 설명 |
|--------|------|------|
| POST | `/api/agent/run` | 자연어 지시 처리 (1단계) |
| POST | `/api/agent/sessions/{id}/execute` | 확인 후 실행 (2단계) |
| GET | `/api/agent/sessions` | 세션 목록 / 상세 |

### 8.5 기타

| 메서드 | 경로 | 설명 |
|--------|------|------|
| CRUD | `/api/schedules` | 스케줄 관리 |
| GET | `/api/dashboard/summary` | 대시보드 요약 |
| GET | `/api/dashboard/stats` | 통계 데이터 |
| GET | `/api/templates` | 템플릿 목록 |
| GET | `/api/health` | 서버 상태 확인 |

---

## 9. 보안 설계

| 분류 | 항목 | 설명 |
|------|------|------|
| **인증** | 비밀번호 암호화 | bcrypt 알고리즘으로 단방향 해싱 |
| | JWT 토큰 | 로그인 시 발급, 30분 후 자동 만료 |
| | 접근 제어 | 자기 데이터만 조회/수정 가능 |
| **통신** | HTTPS | 모든 통신 암호화 (TLS 1.2/1.3) |
| | HTTP 차단 | HTTP 접속 시 자동으로 HTTPS로 전환 |
| **데이터** | 비밀번호 마스킹 | 화면에서 `****` 처리, 로그에 기록 안 함 |
| | 환경 변수 보호 | 민감 정보는 `.env` 파일로 관리 (Git 미포함) |
| | 입력 검증 | 모든 API 입력값 자동 검증 |

---

## 10. 코드 규모

```mermaid
pie title 코드 구성 비율
    "워크플로우 엔진 (800줄)" : 800
    "27종 실행기 (3,000줄)" : 3000
    "AI 에이전트 (1,500줄)" : 1500
    "API 라우터 (1,500줄)" : 1500
    "기타 백엔드 (1,500줄)" : 1500
    "프론트엔드 뷰 (4,500줄)" : 4500
    "컴포넌트+스토어 (1,500줄)" : 1500
```

| 구분 | 코드량 |
|------|--------|
| 백엔드 (Python) | ~8,300줄 |
| 프론트엔드 (Vue + TypeScript) | ~6,000줄 |
| **합계** | **~14,300줄** |

---

## 11. 기술 하이라이트 요약

본 프로젝트의 핵심 차별점 3가지이다.

| # | 기술 | 핵심 가치 | 설명 |
|---|------|-----------|------|
| 1 | **AI 에이전트** | 말하면 자동화가 만들어진다 | 자연어 한 문장이면 AI(gpt-oss:120b)가 워크플로우를 자동 생성한다. 2단계 프로토콜로 사용자가 확인한 뒤 실행되므로 안전하다. |
| 2 | **Self-Healing** | 웹사이트가 바뀌어도 멈추지 않는다 | 웹사이트 구조 변경 시 규칙 기반 → AI 추론 → 구조 분석의 3단계로 자동 복구한다. 한번 복구한 결과는 캐시에 저장하여 즉시 재사용한다. |
| 3 | **실시간 브라우저 관제** | 자동화가 뭘 하는지 직접 본다 | noVNC를 통해 자동화가 실행되는 브라우저 화면을 웹에서 실시간으로 확인할 수 있다. 실행 로그도 실시간으로 스트리밍된다. |
