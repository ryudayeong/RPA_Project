#!/bin/bash
# ============================================================
# RPA Lite Edition — 원격 서버 배포 스크립트
# 로컬 PC → 회사 서버(172.20.10.158)로 코드 전송 후 Docker 빌드/실행
#
# 사용법:  bash deploy.sh
# rsync 없는 환경(Git Bash 등)에서도 동작하도록 scp 기반
# ============================================================

set -e

# ── 설정 ──
REMOTE_USER="root"
REMOTE_HOST="172.20.10.158"
REMOTE_DIR="/opt/rpa-project"
LOCAL_DIR="$(cd "$(dirname "$0")" && pwd)"
TMP_DIR="/tmp/rpa-deploy-$$"

# 색상
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

log()  { echo -e "${GREEN}[배포]${NC} $1"; }
warn() { echo -e "${YELLOW}[주의]${NC} $1"; }
err()  { echo -e "${RED}[에러]${NC} $1"; exit 1; }

# ── 1. 서버 연결 확인 ──
log "서버 연결 확인 중... ${REMOTE_USER}@${REMOTE_HOST}"
if ! ssh -o ConnectTimeout=5 ${REMOTE_USER}@${REMOTE_HOST} "echo ok" > /dev/null 2>&1; then
    echo "❌ 서버에 연결할 수 없습니다. SSH 키 설정을 확인하세요."
    echo "   ssh-copy-id ${REMOTE_USER}@${REMOTE_HOST}"
    exit 1
fi
log "서버 연결 성공"

# ── 2. 임시 폴더에 필요한 파일만 복사 ──
log "배포용 임시 폴더 준비 중..."
rm -rf "${TMP_DIR}"
mkdir -p "${TMP_DIR}"

tar -cf - \
    --exclude='.git' \
    --exclude='venv' \
    --exclude='node_modules' \
    --exclude='__pycache__' \
    --exclude='*.pyc' \
    --exclude='output' \
    --exclude='screenshots' \
    --exclude='.env' \
    --exclude='frontend/dist' \
    -C "${LOCAL_DIR}" . | tar -xf - -C "${TMP_DIR}"

log "임시 폴더 준비 완료 ($(du -sh "${TMP_DIR}" | cut -f1))"

# ── 3. 원격 디렉토리 생성 + 파일 전송 ──
log "원격 디렉토리 생성... ${REMOTE_DIR}"
ssh ${REMOTE_USER}@${REMOTE_HOST} "mkdir -p ${REMOTE_DIR}"

log "파일 전송 중... (scp)"
scp -r "${TMP_DIR}/." ${REMOTE_USER}@${REMOTE_HOST}:${REMOTE_DIR}/
log "파일 전송 완료"
rm -rf "${TMP_DIR}"

# ── 4. 서버 실제 IP 감지 + .env 생성 ──
log "서버 .env 파일 생성 중 (실제 IP 자동 감지 + APP_ENV=prod)..."
ssh ${REMOTE_USER}@${REMOTE_HOST} << 'ENVSCRIPT'
    REAL_IP=$(hostname -I | awk '{print $1}')
    echo "[원격] 감지된 서버 IP: $REAL_IP"

    cat > /opt/rpa-project/.env << ENVFILE
# ============================================================
# RPA Lite Edition — 서버 환경 설정 (deploy.sh 자동 생성)
# 서버 IP: ${REAL_IP} (자동 감지)
# ============================================================

# ── 환경 (서버는 항상 prod) ──
APP_ENV=prod

# ── Database ──
DATABASE_URL_PROD=postgresql://st1:rhksflwk1@${REAL_IP}:5432/basic
DATABASE_URL_LOCAL=postgresql://postgres:postgre147@localhost:5432/basic

# ── Auth (JWT) ──
SECRET_KEY=change-me-to-a-random-string
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30

# ── CORS (prod 전용, 쉼표 구분) ──
CORS_ORIGINS=http://${REAL_IP},http://${REAL_IP}:80

# ── Playwright Browser ──
BROWSER_HEADLESS=true
ENVFILE

    echo "[원격] .env 생성 완료 (APP_ENV=prod, IP=$REAL_IP)"

    # docker-compose.yml 내 IP도 실제 IP로 치환
    if [ -f /opt/rpa-project/docker-compose.yml ]; then
        sed -i "s/172\.20\.10\.158/${REAL_IP}/g" /opt/rpa-project/docker-compose.yml
        echo "[원격] docker-compose.yml IP → $REAL_IP 치환 완료"
    fi
ENVSCRIPT
log "서버 .env 생성 완료"

# ── 5. DB 초기화 (PostgreSQL 계정/DB/보안 자동 설정) ──
log "DB 초기화 확인 중 (계정/DB/pg_hba 자동 설정)..."
ssh ${REMOTE_USER}@${REMOTE_HOST} << 'DBSCRIPT'
    set -e
    DB_USER="st1"
    DB_PASS="rhksflwk1"
    DB_NAME="basic"

    echo "[DB] PostgreSQL 상태 확인..."
    systemctl is-active --quiet postgresql || { echo "[DB] PostgreSQL 시작 중..."; systemctl start postgresql; }

    # 사용자 확인/생성
    USER_OK=$(su - postgres -c "psql -tAc \"SELECT 1 FROM pg_roles WHERE rolname='${DB_USER}'\"" 2>/dev/null)
    if [ "$USER_OK" != "1" ]; then
        echo "[DB] 사용자 '${DB_USER}' 생성 중..."
        su - postgres -c "psql -c \"CREATE USER ${DB_USER} WITH PASSWORD '${DB_PASS}' CREATEDB;\""
        echo "[DB] ✅ 사용자 생성 완료"
    else
        echo "[DB] ✅ 사용자 '${DB_USER}' 존재 확인"
    fi

    # DB 확인/생성
    DB_OK=$(su - postgres -c "psql -tAc \"SELECT 1 FROM pg_database WHERE datname='${DB_NAME}'\"" 2>/dev/null)
    if [ "$DB_OK" != "1" ]; then
        echo "[DB] 데이터베이스 '${DB_NAME}' 생성 중..."
        su - postgres -c "psql -c \"CREATE DATABASE ${DB_NAME} OWNER ${DB_USER};\""
        echo "[DB] ✅ 데이터베이스 생성 완료"
    else
        echo "[DB] ✅ 데이터베이스 '${DB_NAME}' 존재 확인"
    fi

    # 권한 부여
    su - postgres -c "psql -c \"GRANT ALL PRIVILEGES ON DATABASE ${DB_NAME} TO ${DB_USER};\"" 2>/dev/null
    echo "[DB] ✅ 권한 부여 완료"

    # pg_hba.conf Docker 대역 허용
    PG_HBA=$(find /etc/postgresql -name pg_hba.conf 2>/dev/null | head -1)
    if [ -n "$PG_HBA" ] && ! grep -q "172.16.0.0/12" "$PG_HBA" 2>/dev/null; then
        echo "[DB] pg_hba.conf에 Docker 대역 추가 중..."
        cp "$PG_HBA" "${PG_HBA}.bak"
        echo -e "\n# Docker 컨테이너 접속 허용 (RPA deploy.sh 자동)\nhost    all    all    172.16.0.0/12    md5" >> "$PG_HBA"
        echo "[DB] ✅ Docker 대역(172.16.0.0/12) 허용 추가"
    else
        echo "[DB] ✅ Docker 대역 허용 규칙 이미 존재"
    fi

    # listen_addresses = '*' 확인
    PG_CONF=$(dirname "$PG_HBA")/postgresql.conf
    if [ -f "$PG_CONF" ]; then
        if ! grep -qE "^listen_addresses\s*=\s*'\*'" "$PG_CONF" 2>/dev/null; then
            echo "[DB] listen_addresses = '*' 설정 중..."
            sed -i "s/^#\?\s*listen_addresses\s*=.*/listen_addresses = '*'/" "$PG_CONF"
            echo "[DB] ✅ listen_addresses 설정 완료"
        else
            echo "[DB] ✅ listen_addresses = '*' 이미 설정됨"
        fi
    fi

    # PostgreSQL 재시작
    echo "[DB] PostgreSQL 재시작 중..."
    systemctl restart postgresql
    sleep 2
    echo "[DB] ✅ PostgreSQL 재시작 완료"

    # 외부 접속 검증
    REAL_IP=$(hostname -I | awk '{print $1}')
    PGPASSWORD="${DB_PASS}" psql -U "${DB_USER}" -d "${DB_NAME}" -h "${REAL_IP}" -c "SELECT 'OK' AS db_check;" 2>&1 && \
        echo "[DB] ✅ 외부 접속 테스트 성공 (${DB_USER}@${REAL_IP}/${DB_NAME})" || \
        echo "[DB] ⚠️  외부 접속 테스트 실패 — 수동 확인 필요"
DBSCRIPT
log "DB 초기화 완료"

# ── 6. Docker 빌드 및 실행 ──
log "Docker 빌드 및 실행 중..."
ssh ${REMOTE_USER}@${REMOTE_HOST} << 'REMOTE_SCRIPT'
    set -e
    cd /opt/rpa-project

    echo "[원격] Docker Compose 빌드 시작..."
    docker compose down --remove-orphans 2>/dev/null || true
    docker compose up -d --build

    echo ""
    echo "[원격] 컨테이너 상태:"
    docker compose ps

    # 헬스체크
    echo ""
    echo "[원격] 백엔드 기동 대기 (12초)..."
    sleep 12

    REAL_IP=$(hostname -I | awk '{print $1}')

    echo "[원격] 헬스체크:"
    HEALTH=$(curl -s http://localhost:8000/api/health 2>/dev/null)
    if [ -n "$HEALTH" ]; then
        echo "$HEALTH" | python3 -m json.tool 2>/dev/null || echo "$HEALTH"
    else
        echo "⚠️  헬스체크 응답 없음"
        echo "    docker logs rpa-backend --tail 30:"
        docker logs rpa-backend --tail 30 2>&1
    fi

    # Playwright 브라우저 동작 확인
    echo ""
    echo "[원격] Playwright 브라우저 확인:"
    docker exec rpa-backend python3 -c "
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page()
    page.goto('https://example.com')
    title = page.title()
    browser.close()
    print(f'  ✅ Chromium 정상 — 페이지 타이틀: {title}')
" 2>&1 || echo "  ⚠️  Playwright 브라우저 테스트 실패 — docker logs rpa-backend --tail 20 확인"

    echo ""
    echo "============================================"
    echo "🎉 배포 완료!"
    echo "  프론트엔드: http://${REAL_IP}"
    echo "  백엔드 API: http://${REAL_IP}:8000"
    echo "  API 문서:   http://${REAL_IP}:8000/docs"
    echo "  헬스체크:   http://${REAL_IP}/api/health"
    echo "============================================"
REMOTE_SCRIPT

log "================================================"
log "🎉 배포 완료!"
log "  웹:  http://${REMOTE_HOST}"
log "  API: http://${REMOTE_HOST}:8000/docs"
log "  헬스: http://${REMOTE_HOST}/api/health"
log "================================================"
