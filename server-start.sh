#!/bin/bash
# RPA Server Setup & Start Script
# Runs on remote server (172.20.10.158)

set -e
cd "$(dirname "$0")"
echo "=== RPA Server Setup ==="

# 1. Stop existing server
echo "[1/6] Stopping existing server..."
pkill -f "uvicorn main:app" 2>/dev/null || true
sleep 1

# 2. Python venv + deps
echo "[2/6] Python dependencies..."
if [ ! -d "venv" ]; then
    python3 -m venv venv
fi
source venv/bin/activate
pip install -r requirements.txt -q 2>/dev/null

# 3. Google Chrome (CDP mode - bot detection bypass)
echo "[3/6] Google Chrome..."
if ! command -v google-chrome &>/dev/null && ! command -v google-chrome-stable &>/dev/null; then
    echo "  Installing Google Chrome (for CDP mode)..."
    if command -v apt-get &>/dev/null; then
        wget -q -O /tmp/chrome.deb https://dl.google.com/linux/direct/google-chrome-stable_current_amd64.deb 2>/dev/null
        apt-get install -y /tmp/chrome.deb 2>/dev/null || (dpkg -i /tmp/chrome.deb 2>/dev/null; apt-get -f install -y 2>/dev/null) || true
        rm -f /tmp/chrome.deb
    elif command -v yum &>/dev/null; then
        yum install -y https://dl.google.com/linux/direct/google-chrome-stable_current_x86_64.rpm 2>/dev/null || true
    fi
    if command -v google-chrome &>/dev/null || command -v google-chrome-stable &>/dev/null; then
        echo "  Google Chrome installed OK"
    else
        echo "  Chrome install failed (will fallback to Playwright Chromium)"
    fi
else
    echo "  Google Chrome already installed."
fi

# 4. Playwright browser (fallback)
echo "[4/6] Playwright browsers..."
if [ ! -d "$HOME/.cache/ms-playwright" ]; then
    echo "  Installing Playwright Chromium (first time)..."
    playwright install chromium
    playwright install-deps chromium 2>/dev/null || true
else
    echo "  Playwright browsers already installed."
fi

# 5. Ensure .env is prod mode
echo "[5/6] Checking .env..."
if grep -q "APP_ENV=local" .env 2>/dev/null; then
    sed -i 's/APP_ENV=local/APP_ENV=prod/' .env
    echo "  Changed APP_ENV to prod"
fi
if grep -q "BROWSER_HEADLESS=false" .env 2>/dev/null; then
    sed -i 's/BROWSER_HEADLESS=false/BROWSER_HEADLESS=true/' .env
    echo "  Changed BROWSER_HEADLESS to true"
fi

# 6. Start server (background with nohup)
echo "[6/6] Starting server..."
source venv/bin/activate
nohup python3 -m uvicorn main:app --host 0.0.0.0 --port 8000 > server.log 2>&1 &
SERVER_PID=$!
sleep 2

# Verify
if kill -0 $SERVER_PID 2>/dev/null; then
    echo ""
    echo "=== Server started (PID: $SERVER_PID) ==="
    echo "  URL: http://172.20.10.158:8000"
    echo "  Logs: tail -f /root/rpa-project/server.log"
    echo "  Stop: pkill -f 'uvicorn main:app'"
    echo ""
else
    echo "[ERROR] Server failed to start. Check server.log:"
    tail -20 server.log
fi
