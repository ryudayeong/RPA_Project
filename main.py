import sys
import os
from dotenv import load_dotenv

# ── 1단계: 환경변수 + 경로 설정 (모든 내부 모듈 import보다 반드시 먼저 실행) ──
load_dotenv()
current_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, current_dir)
sys.path.insert(0, os.path.join(current_dir, "backend"))

# ── 2단계: Playwright 이벤트 루프는 browser.py에서 별도 ProactorEventLoop 스레드로 관리 ──
# (uvicorn 기본 SelectorEventLoop는 건드리지 않음 — 충돌 방지)

# ── 2.5단계: 구조화 로깅 초기화 (다른 모듈 import 전) ──
from backend.app.engine.logging_config import setup_logging
setup_logging()

# ── 3단계: 경로 설정 완료 후 내부 모듈 import ──
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from database import Base, engine

_is_sqlite = str(engine.url).startswith("sqlite")
from routers import auth, projects, workflows, dashboard, agent, templates, schedules

# DB 테이블 생성 (테이블 미존재 시 자동 생성, 실패해도 앱은 기동)
try:
    Base.metadata.create_all(bind=engine)
    print("[Startup] DB tables OK")
except Exception as e:
    print(f"[Startup] DB table creation failed (server continues): {e}")


# ── 스키마 마이그레이션: create_all()은 기존 테이블에 새 컬럼을 추가하지 않으므로 수동 보완 ──
def _ensure_columns():
    """기존 테이블에 누락된 컬럼을 ALTER TABLE로 추가 (이미 있으면 무시)"""
    _col_type_map = {"JSONB": "TEXT", "TIMESTAMP": "DATETIME"} if _is_sqlite else {}
    migrations = [
        # agent_sessions: 워크플로우 자동 생성 기능용 컬럼
        ("agent_sessions", "action_type", "VARCHAR"),
        ("agent_sessions", "generated_definition", "JSONB"),
        ("agent_sessions", "matched_workflow_name", "VARCHAR"),
        ("agent_sessions", "extracted_params", "JSONB"),
        ("agent_sessions", "confidence", "VARCHAR"),
        ("agent_sessions", "execution_id", "VARCHAR"),
        ("agent_sessions", "verification_result", "VARCHAR"),
        ("agent_sessions", "verification_reasoning", "TEXT"),
        ("agent_sessions", "agent_log", "JSONB"),
        ("agent_sessions", "llm_mode", "VARCHAR"),
        ("agent_sessions", "llm_model", "VARCHAR"),
        ("agent_sessions", "finished_at", "TIMESTAMP"),
        ("agent_sessions", "attached_files", "JSONB"),
        ("agent_sessions", "upload_dir", "VARCHAR"),
        # executions: 추가 컬럼
        ("executions", "workflow_name", "VARCHAR"),
        ("executions", "current_node_id", "VARCHAR"),
        ("executions", "progress", "JSONB"),
        ("executions", "result", "JSONB"),
        ("executions", "error_message", "TEXT"),
        ("executions", "output_path", "VARCHAR"),
    ]
    from sqlalchemy import text as _text, inspect as _inspect

    try:
        with engine.connect() as conn:
            if _is_sqlite:
                # SQLite: PRAGMA table_info로 기존 컬럼 확인 후 ALTER TABLE ADD COLUMN
                for table, col, col_type in migrations:
                    try:
                        existing = {row[1] for row in conn.execute(_text(f"PRAGMA table_info({table})"))}
                        if col not in existing:
                            mapped_type = _col_type_map.get(col_type, col_type)
                            conn.execute(_text(f"ALTER TABLE {table} ADD COLUMN {col} {mapped_type}"))
                    except Exception:
                        pass
            else:
                # PostgreSQL: ADD COLUMN IF NOT EXISTS
                for table, col, col_type in migrations:
                    try:
                        conn.execute(
                            _text(
                                f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {col} {col_type}"
                            )
                        )
                    except Exception:
                        pass
            conn.commit()
        print("[Startup] Schema migration OK")
    except Exception as e:
        print(f"[Startup] Schema migration skipped: {e}")


_ensure_columns()

app = FastAPI(title="RPA Automation Platform", version="3.0.0")

# CORS: APP_ENV에 따라 자동 설정
# 주의: allow_origins=["*"] + allow_credentials=True 는 CORS 스펙 위반 → 브라우저 차단
# local 모드에서는 실제 프론트엔드 주소를 명시하되 credentials 허용
APP_ENV = os.getenv("APP_ENV", "local")

if APP_ENV == "local":
    cors_origins = [
        "http://localhost:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5173",
    ]
else:
    cors_origins = os.getenv(
        "CORS_ORIGINS", "http://172.20.10.158,http://172.20.10.158:80"
    ).split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 라우터 등록
app.include_router(auth.router)
app.include_router(projects.router)
app.include_router(workflows.router)
app.include_router(dashboard.router)
app.include_router(agent.router)
app.include_router(templates.router)
app.include_router(schedules.router)


# ── 스케줄러 초기화 (startup 이벤트) ──
@app.on_event("startup")
async def startup_event():
    """앱 시작 시 APScheduler 초기화 + 활성 스케줄 로드."""
    try:
        from backend.app.engine.scheduler import init_scheduler
        init_scheduler()
        print("[Startup] Scheduler OK")
    except Exception as e:
        print(f"[Startup] Scheduler init failed (server continues): {e}")


@app.on_event("shutdown")
async def shutdown_event():
    """앱 종료 시 스케줄러 정리."""
    try:
        from backend.app.engine.scheduler import get_scheduler
        scheduler = get_scheduler()
        if scheduler.running:
            scheduler.shutdown(wait=False)
            print("[Shutdown] Scheduler stopped")
    except Exception:
        pass


@app.get("/api/health")
def health_check():
    """서버 상태 + DB 연결 확인 (배포 후 디버깅용)"""
    from database import engine as db_engine
    from sqlalchemy import text as _sa_text

    db_ok = False
    db_info = ""
    try:
        with db_engine.connect() as conn:
            conn.execute(_sa_text("SELECT 1"))
        db_ok = True
        db_info = str(db_engine.url).split("@")[-1]  # 호스트:포트/DB만 노출
    except Exception as e:
        db_info = f"{type(e).__name__}: {e}"
    return {
        "status": "ok" if db_ok else "degraded",
        "app_env": APP_ENV,
        "cors_origins": cors_origins,
        "db_connected": db_ok,
        "db_target": db_info,
    }


@app.get("/api/system/self-healing-stats")
def self_healing_stats():
    """Self-Healing 셀렉터 복구 이력 조회"""
    from backend.app.engine.self_healing import SelfHealingSelector
    history = SelfHealingSelector.get_heal_history()
    return {
        "total_heals": len(history),
        "history": history[-20:],  # 최근 20건만
    }


@app.get("/api/system/info")
def system_info():
    """시스템 정보 (버전, 엔진 상태, 실행기 목록)"""
    from backend.app.engine.runner import EXECUTORS
    return {
        "version": "3.0.0",
        "engine": {
            "executor_count": len(EXECUTORS),
            "executor_types": sorted(EXECUTORS.keys()),
            "features": [
                "self_healing_selectors",
                "cdp_browser_mode",
                "stealth_mode",
                "retry_with_timeout",
                "error_screenshots",
                "variable_interpolation",
                "loop_and_condition",
                "email_send",
                "llm_workflow_generation",
            ],
        },
    }


# ── 프론트엔드 정적 파일 서빙 (SPA) ──
# API 라우터 등록 후에 마운트해야 API 라우트가 우선순위를 가짐
_frontend_dist = os.path.join(current_dir, "frontend", "dist")

if os.path.isdir(_frontend_dist):
    # 정적 자원 (JS, CSS, 이미지 등)
    _assets_dir = os.path.join(_frontend_dist, "assets")
    if os.path.isdir(_assets_dir):
        app.mount("/assets", StaticFiles(directory=_assets_dir), name="spa-assets")

    @app.get("/vite.svg")
    async def serve_vite_svg():
        return FileResponse(os.path.join(_frontend_dist, "vite.svg"))

    # SPA 폴백: /api 이외의 모든 경로를 index.html로 전달
    @app.get("/{full_path:path}")
    async def spa_fallback(request: Request, full_path: str):
        # /api 경로는 SPA가 처리하지 않음 (404로 빠지도록)
        if full_path.startswith("api/"):
            from fastapi.responses import JSONResponse
            return JSONResponse(status_code=404, content={"detail": "Not Found"})
        # 정적 파일이 있으면 직접 서빙
        file_path = os.path.join(_frontend_dist, full_path)
        if full_path and os.path.isfile(file_path):
            return FileResponse(file_path)
        # 나머지는 SPA index.html
        return FileResponse(os.path.join(_frontend_dist, "index.html"))

    print(f"[Startup] Frontend SPA served from {_frontend_dist}")
else:

    @app.get("/")
    def root():
        return {
            "message": "RPA Backend Running (frontend not built - run 'npm run build' in frontend/)"
        }
