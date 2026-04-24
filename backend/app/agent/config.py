"""
AI Agent 환경 설정

APP_ENV_MODE: HOME (집/개발) | COMPANY (회사/운영)
LLM_MODE: GROQ (Groq Cloud) | INTERNAL (사내 Ollama)

HOME 모드:   Groq API + 로컬 DB + headless=False
COMPANY 모드: 사내 LLM + Docker DB + headless=True (또는 cdp)
"""

import os
from pathlib import Path
from dotenv import load_dotenv, set_key

_ENV_PATH = Path(__file__).resolve().parents[3] / ".env"
load_dotenv(_ENV_PATH)

# ── 환경 모드 (HOME / COMPANY) ──
APP_ENV_MODE = os.getenv("APP_ENV_MODE", "HOME").upper()

# ── LLM 모드 ──
LLM_MODE = os.getenv("LLM_MODE", "GROQ").upper()

# ── Groq Cloud (HOME 모드) ──
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

# ── Internal Ollama (COMPANY 모드) ──
INTERNAL_LLM_URL = os.getenv("INTERNAL_LLM_URL", "http://222.103.88.219:11434")
INTERNAL_LLM_MODEL = os.getenv("INTERNAL_LLM_MODEL", "gemma3:27b")

# ── 에이전트 실행 설정 ──
AGENT_MAX_EXECUTION_SECONDS = int(os.getenv("AGENT_MAX_EXECUTION_SECONDS", "600"))
AGENT_POLL_INTERVAL_SECONDS = float(os.getenv("AGENT_POLL_INTERVAL_SECONDS", "1.0"))

# ── 워크플로우 자동 생성 설정 ──
AGENT_CREATE_ENABLED = os.getenv("AGENT_CREATE_ENABLED", "true").lower() == "true"
AGENT_CREATE_MAX_RETRIES = int(os.getenv("AGENT_CREATE_MAX_RETRIES", "2"))


# ── 환경 전환 함수 ──
_PROFILES = {
    "HOME": {
        "APP_ENV": "local",
        "APP_ENV_MODE": "HOME",
        "LLM_MODE": "GROQ",
        "BROWSER_HEADLESS": "false",
        "DATABASE_URL_LOCAL": os.getenv(
            "DATABASE_URL_LOCAL",
            "postgresql://postgres:postgre147@localhost:5432/basic",
        ),
    },
    "COMPANY": {
        "APP_ENV": "prod",
        "APP_ENV_MODE": "COMPANY",
        "LLM_MODE": "INTERNAL",
        "BROWSER_HEADLESS": "true",
        "DATABASE_URL_PROD": os.getenv(
            "DATABASE_URL_PROD",
            "postgresql://st1:rhksflwk1@host.docker.internal:5432/basic",
        ),
    },
}


def switch_env(mode: str) -> dict:
    """
    환경을 HOME 또는 COMPANY로 전환한다.
    .env 파일을 업데이트하고, 런타임 변수도 갱신한다.

    Returns: 전환된 프로필 설정 dict
    """
    global APP_ENV_MODE, LLM_MODE

    mode = mode.upper()
    if mode not in _PROFILES:
        raise ValueError(f"유효하지 않은 모드: {mode}. HOME 또는 COMPANY만 가능합니다.")

    profile = _PROFILES[mode]
    env_path = str(_ENV_PATH)

    for key, value in profile.items():
        set_key(env_path, key, value)
        os.environ[key] = value

    APP_ENV_MODE = mode
    LLM_MODE = profile["LLM_MODE"]

    return {"mode": mode, "profile": profile}
