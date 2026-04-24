#!/bin/bash
# ============================================================
# RPA Backend Startup Script
# Xvfb (virtual display) + x11vnc + noVNC + uvicorn
# ============================================================

set -e

echo "[STARTUP] Starting virtual display (Xvfb)..."
Xvfb :99 -screen 0 1920x1080x24 -ac +extension GLX +render -noreset &
XVFB_PID=$!
sleep 1

echo "[STARTUP] Starting VNC server (x11vnc)..."
x11vnc -display :99 -forever -nopw -shared -rfbport 5900 -quiet -xkb &
X11VNC_PID=$!
sleep 1

echo "[STARTUP] Starting noVNC (websockify on port 6080)..."
websockify --web /opt/novnc 6080 localhost:5900 &
NOVNC_PID=$!
sleep 1

export DISPLAY=:99

echo "[STARTUP] Virtual display ready (DISPLAY=:99)"
echo "[STARTUP] noVNC available at http://localhost:6080/vnc.html"
echo "[STARTUP] Starting uvicorn..."

exec uvicorn main:app --host 0.0.0.0 --port 8000
