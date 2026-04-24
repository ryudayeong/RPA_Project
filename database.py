import os
from dotenv import load_dotenv
from sqlalchemy import create_engine, text as sa_text, Column, String, Text, DateTime, JSON
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from datetime import datetime
import uuid

load_dotenv()

# ── 환경 선택자 ──
APP_ENV = os.getenv("APP_ENV", "local")  # local | prod

DB_LOCAL = os.getenv("DATABASE_URL_LOCAL", "postgresql://postgres:postgre147@localhost:5432/basic")
DB_PROD  = os.getenv("DATABASE_URL_PROD",  "postgresql://st1:rhksflwk1@172.20.10.158:5432/basic")

DATABASE_URL = DB_PROD if APP_ENV == "prod" else DB_LOCAL
Base = declarative_base()

# ============================================================
# [명세서 8.1 준수] 모든 테이블 ID는 UUID (String)
# ============================================================


class User(Base):
    """[1. 인증] 사용자 테이블 (명세서 1.2)"""

    __tablename__ = "users"
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    email = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False)  # bcrypt 해시
    name = Column(String, nullable=False)
    role = Column(String, default="user")  # user, admin
    is_active = Column(String, default="true")
    created_at = Column(DateTime, default=datetime.utcnow)


class Project(Base):
    """[2. 프로젝트] 프로젝트 테이블 (명세서 2.1)"""

    __tablename__ = "projects"
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String, nullable=False)  # title이 아닌 name (명세서 규격)
    description = Column(Text)
    status = Column(String, default="active")
    owner_id = Column(String, nullable=False)  # 명세서: 소유자 ID
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Workflow(Base):
    """[3. 워크플로우] 명세서 13.1 규격 준수 (JSONB 필수)"""

    __tablename__ = "workflows"
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id = Column(String, nullable=False)  # String UUID
    name = Column(String, nullable=False)
    description = Column(Text)
    definition = Column(JSON, nullable=False)  # 명세서 8.1: JSONB 타입
    variables = Column(JSON, default=dict)  # 명세서 13.2: 변수 저장
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Execution(Base):
    """[4. 실행 결과] 명세서 5.4 / 5.5 구조"""

    __tablename__ = "executions"
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    workflow_id = Column(String, nullable=False)
    workflow_name = Column(String)  # 명세서 4.2: 워크플로우명 캐싱
    status = Column(
        String, default="pending"
    )  # pending, running, success, failed, cancelled
    started_at = Column(DateTime, default=datetime.utcnow)
    finished_at = Column(DateTime)
    current_node_id = Column(String)  # 명세서 5.1: 현재 실행 중인 노드
    progress = Column(JSON)  # {"total_nodes": 10, "completed_nodes": 3}
    result = Column(JSON)  # 실행 결과 요약 (명세서 5.5)
    error_message = Column(Text)
    output_path = Column(String)  # output/{execution_id}/ 경로
    executed_by = Column(String, nullable=False)  # 명세서 4.2: 실행자 ID


class AgentSession(Base):
    """[6. AI Agent] 에이전트 세션 (자연어 지시 → 워크플로우 매칭/실행)"""

    __tablename__ = "agent_sessions"
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String, nullable=False)
    instruction = Column(Text, nullable=False)
    status = Column(String, default="processing")
    # processing → created → parameters_required → executing → completed → verified | failed | no_match | create_failed

    action_type = Column(String)  # "match" 또는 "create"
    matched_workflow_id = Column(String)
    matched_workflow_name = Column(String)
    extracted_params = Column(JSON)
    confidence = Column(String)  # high / medium / low
    execution_id = Column(String)
    generated_definition = Column(JSON)  # 자동 생성된 워크플로우 정의 (디버깅용)

    verification_result = Column(String)  # success / partial / failed
    verification_reasoning = Column(Text)
    agent_log = Column(JSON, default=list)

    llm_mode = Column(String)
    llm_model = Column(String)
    attached_files = Column(JSON, default=list)  # [{name, size, type}]
    upload_dir = Column(String)                    # uploads/agent/{upload_id}/

    created_at = Column(DateTime, default=datetime.utcnow)
    finished_at = Column(DateTime)


class Schedule(Base):
    """[7. 스케줄] 워크플로우 예약 실행"""

    __tablename__ = "schedules"
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    workflow_id = Column(String, nullable=False)
    workflow_name = Column(String)
    user_id = Column(String, nullable=False)
    schedule_type = Column(String, nullable=False)  # once, interval, cron
    # once: run_at (datetime), interval: interval_minutes, cron: cron_expression
    run_at = Column(DateTime)  # once 타입 전용
    interval_minutes = Column(String)  # interval 타입: "30", "60", "1440" 등
    cron_expression = Column(String)  # cron 타입: "0 9 * * 1-5" 등
    is_active = Column(String, default="true")
    last_run_at = Column(DateTime)
    next_run_at = Column(DateTime)
    run_count = Column(String, default="0")
    max_runs = Column(String)  # 최대 실행 횟수 (null이면 무제한)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class ExecutionLog(Base):
    """[5. 실행 로그] 명세서 4.5"""

    __tablename__ = "execution_logs"
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    execution_id = Column(String, nullable=False)
    node_id = Column(String)
    level = Column(String, nullable=False)  # info, warn, error
    message = Column(Text, nullable=False)
    details = Column(JSON)  # 추가 정보
    timestamp = Column(DateTime, default=datetime.utcnow)


_pool_opts = dict(
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
    pool_timeout=30,
    pool_recycle=1800,
)


def _try_connect(url, label):
    """DB 연결 시도 — 성공하면 engine 반환, 실패하면 None"""
    try:
        eng = create_engine(url, connect_args={"connect_timeout": 5}, **_pool_opts)
        with eng.connect() as conn:
            conn.execute(sa_text("SELECT 1"))
        print(f"[DB] OK {label} connected -> {url.split('@')[-1]}")
        return eng
    except Exception as e:
        print(f"[DB] FAIL {label} ({type(e).__name__}): {e}")
        return None


def _create_engine_safe():
    """엔진 생성 — 폴백 체인: primary → 172.20.10.158 직접 → host.docker.internal → local → SQLite"""
    # 1차: 환경변수에 설정된 URL (docker-compose에서는 host.docker.internal)
    eng = _try_connect(DATABASE_URL, f"{APP_ENV} primary")
    if eng:
        return eng

    if APP_ENV == "prod":
        # 2차: 직접 IP 접속 (host.docker.internal이 아닌 경우)
        direct_url = os.getenv(
            "DATABASE_URL_DIRECT",
            "postgresql://st1:rhksflwk1@host.docker.internal:5432/basic",
        )
        if direct_url != DATABASE_URL:
            eng = _try_connect(direct_url, "직접 접속")
            if eng:
                return eng

        # 3차: host.docker.internal (Docker → 호스트)
        docker_url = "postgresql://st1:rhksflwk1@host.docker.internal:5432/basic"
        if docker_url != DATABASE_URL and docker_url != direct_url:
            eng = _try_connect(docker_url, "host.docker.internal")
            if eng:
                return eng

        # 4차: local DB
        if DATABASE_URL != DB_LOCAL:
            eng = _try_connect(DB_LOCAL, "local 폴백")
            if eng:
                return eng

    # 최종 폴백: SQLite (PostgreSQL 미접속 시 로컬 파일 DB)
    sqlite_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "local.db")
    sqlite_url = f"sqlite:///{sqlite_path}"
    print(f"[DB] PostgreSQL 연결 불가 → SQLite 폴백: {sqlite_path}")
    eng = create_engine(sqlite_url, connect_args={"check_same_thread": False})
    return eng


engine = _create_engine_safe()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
