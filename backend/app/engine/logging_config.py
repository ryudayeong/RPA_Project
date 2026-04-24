"""
RPA 플랫폼 구조화 로깅 설정.

모든 모듈에서 표준 logging 사용:
  import logging
  logger = logging.getLogger("rpa.engine")
  logger.info("메시지", extra={"execution_id": "..."})

콘솔 출력: 컬러 + 타임스탬프 + 모듈명
파일 출력: JSON Lines (logs/rpa.jsonl)
"""

import os
import json
import logging
import logging.handlers
from datetime import datetime


class JsonFormatter(logging.Formatter):
    """JSON Lines 포맷터 (파일 로그용)."""

    def format(self, record: logging.LogRecord) -> str:
        log_data = {
            "ts": datetime.utcnow().isoformat() + "Z",
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        # extra 필드 추가
        for key in ("execution_id", "node_id", "node_type", "duration_ms"):
            val = getattr(record, key, None)
            if val is not None:
                log_data[key] = val

        if record.exc_info and record.exc_info[1]:
            log_data["exception"] = str(record.exc_info[1])

        return json.dumps(log_data, ensure_ascii=False)


class ColorConsoleFormatter(logging.Formatter):
    """컬러 콘솔 포맷터."""

    COLORS = {
        "DEBUG": "\033[36m",     # cyan
        "INFO": "\033[32m",      # green
        "WARNING": "\033[33m",   # yellow
        "ERROR": "\033[31m",     # red
        "CRITICAL": "\033[1;31m",  # bold red
    }
    RESET = "\033[0m"

    def format(self, record: logging.LogRecord) -> str:
        color = self.COLORS.get(record.levelname, "")
        ts = datetime.utcnow().strftime("%H:%M:%S")
        name_short = record.name.split(".")[-1]
        msg = record.getMessage()

        # extra context
        extra_parts = []
        exec_id = getattr(record, "execution_id", None)
        if exec_id:
            extra_parts.append(f"exec={exec_id[:8]}")
        node_id = getattr(record, "node_id", None)
        if node_id:
            extra_parts.append(f"node={node_id[:8]}")
        extra_str = f" [{', '.join(extra_parts)}]" if extra_parts else ""

        return f"{color}[{ts}] [{record.levelname[0]}] [{name_short}]{extra_str}{self.RESET} {msg}"


def setup_logging(log_dir: str = "logs", level: str = "INFO"):
    """로깅 시스템 초기화. 앱 시작 시 1회 호출."""
    root_logger = logging.getLogger("rpa")
    root_logger.setLevel(getattr(logging, level.upper(), logging.INFO))

    # 중복 핸들러 방지
    if root_logger.handlers:
        return

    # 1. 콘솔 핸들러
    console = logging.StreamHandler()
    console.setFormatter(ColorConsoleFormatter())
    console.setLevel(logging.INFO)
    root_logger.addHandler(console)

    # 2. 파일 핸들러 (JSON Lines, 10MB x 5파일 로테이션)
    os.makedirs(log_dir, exist_ok=True)
    log_path = os.path.join(log_dir, "rpa.jsonl")
    file_handler = logging.handlers.RotatingFileHandler(
        log_path, maxBytes=10 * 1024 * 1024, backupCount=5, encoding="utf-8"
    )
    file_handler.setFormatter(JsonFormatter())
    file_handler.setLevel(logging.DEBUG)
    root_logger.addHandler(file_handler)

    # 외부 라이브러리 로깅 레벨 조정
    logging.getLogger("apscheduler").setLevel(logging.WARNING)
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
