# ============================================================
# RPA Platform — Backend Dockerfile
# Playwright 공식 이미지 (Ubuntu Noble 기반)
# 브라우저 + 모든 시스템 의존성 사전 설치됨
# + Xvfb / x11vnc / noVNC (실시간 브라우저 모니터링)
# ============================================================
ARG PLAYWRIGHT_VERSION=1.52.0
FROM mcr.microsoft.com/playwright/python:v${PLAYWRIGHT_VERSION}-noble

# 한글 폰트 + 가상 디스플레이 + VNC
RUN apt-get update && apt-get install -y --no-install-recommends \
    fonts-noto-cjk \
    fonts-nanum \
    curl \
    xvfb \
    x11vnc \
    && pip install --no-cache-dir websockify \
    && mkdir -p /opt/novnc \
    && curl -sL https://github.com/novnc/noVNC/archive/refs/tags/v1.5.0.tar.gz \
       | tar xz -C /opt/novnc --strip-components=1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Python 의존성 설치
COPY backend/requirements-docker.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# 소스 복사 (프로젝트 루트 기준)
COPY main.py database.py dependencies.py ./
COPY routers/ ./routers/
COPY schemas/ ./schemas/
COPY backend/ ./backend/
COPY scripts/ ./scripts/

# output 폴더 생성
RUN mkdir -p /app/output

# 시작 스크립트
COPY backend/start.sh /app/start.sh
RUN chmod +x /app/start.sh

EXPOSE 8000 6080

CMD ["/app/start.sh"]
