#!/bin/bash
# ============================================================
# RPA Lite Edition — PostgreSQL 올인원 진단 & 수정 스크립트
# 서버(172.20.10.158)에서 root 권한으로 실행:
#   bash /opt/rpa-project/scripts/fix-pg-hba.sh
#
# 수행 항목:
#   STEP 1: PostgreSQL 엔진 구동 상태 + 포트 확인
#   STEP 2: st1 계정 + basic DB 존재 확인 (없으면 자동 생성)
#   STEP 3: pg_hba.conf Docker 대역 허용 + listen_addresses 설정
#   STEP 4: 연결 테스트 + 실제 IP 감지 → .env 자동 수정
# ============================================================
set -e

# ── 색상 ──
G='\033[0;32m'   # 녹색 (성공)
Y='\033[1;33m'   # 노란 (경고)
R='\033[0;31m'   # 빨강 (에러)
B='\033[1;34m'   # 파란 (헤더)
W='\033[1;37m'   # 흰색 (강조)
NC='\033[0m'

ok()   { echo -e "  ${G}✅ $1${NC}"; }
warn() { echo -e "  ${Y}⚠️  $1${NC}"; }
fail() { echo -e "  ${R}❌ $1${NC}"; }
head() { echo -e "\n${B}══════════════════════════════════════════${NC}"; echo -e "${B}  $1${NC}"; echo -e "${B}══════════════════════════════════════════${NC}"; }

ERRORS=0
RPA_DIR="/opt/rpa-project"
DB_USER="st1"
DB_PASS="rhksflwk1"
DB_NAME="basic"

# ============================================================
head "STEP 1: PostgreSQL 엔진 상태 확인"
# ============================================================

# 1-1. systemctl 상태
echo -e "\n${W}[1-1] PostgreSQL 서비스 상태${NC}"
if systemctl is-active --quiet postgresql 2>/dev/null; then
    ok "PostgreSQL 서비스 active (실행 중)"
    systemctl status postgresql --no-pager -l 2>/dev/null | head -5 | sed 's/^/       /'
else
    fail "PostgreSQL 서비스가 실행되지 않고 있습니다"
    echo "       시작 시도 중..."
    systemctl start postgresql 2>/dev/null && ok "PostgreSQL 시작 성공" || { fail "PostgreSQL 시작 실패"; ERRORS=$((ERRORS+1)); }
fi

# 1-2. 5432 포트 리스닝
echo -e "\n${W}[1-2] 5432 포트 리스닝 상태${NC}"
if ss -nltp 2>/dev/null | grep -q ":5432"; then
    LISTEN_INFO=$(ss -nltp 2>/dev/null | grep ":5432")
    ok "5432 포트 리스닝 중"
    echo "$LISTEN_INFO" | sed 's/^/       /'
    # 0.0.0.0 또는 * 인지 확인
    if echo "$LISTEN_INFO" | grep -qE '0\.0\.0\.0:5432|\*:5432'; then
        ok "모든 인터페이스(0.0.0.0)에서 수신 중 → 외부 접속 가능"
    elif echo "$LISTEN_INFO" | grep -q '127.0.0.1:5432'; then
        warn "localhost(127.0.0.1)에서만 수신 중 → listen_addresses 수정 필요"
        ERRORS=$((ERRORS+1))
    fi
elif netstat -nlpt 2>/dev/null | grep -q ":5432"; then
    ok "5432 포트 리스닝 중 (netstat)"
    netstat -nlpt 2>/dev/null | grep ":5432" | sed 's/^/       /'
else
    fail "5432 포트가 리스닝되지 않고 있습니다"
    ERRORS=$((ERRORS+1))
fi

# ============================================================
head "STEP 2: DB 계정 및 데이터베이스 확인"
# ============================================================

# 2-1. st1 사용자 존재 확인
echo -e "\n${W}[2-1] 사용자 '${DB_USER}' 존재 여부${NC}"
USER_EXISTS=$(su - postgres -c "psql -tAc \"SELECT 1 FROM pg_roles WHERE rolname='${DB_USER}'\"" 2>/dev/null)
if [ "$USER_EXISTS" = "1" ]; then
    ok "사용자 '${DB_USER}' 존재 확인"
else
    warn "사용자 '${DB_USER}'가 존재하지 않습니다 → 생성합니다"
    su - postgres -c "psql -c \"CREATE USER ${DB_USER} WITH PASSWORD '${DB_PASS}' CREATEDB;\"" 2>/dev/null
    if [ $? -eq 0 ]; then
        ok "사용자 '${DB_USER}' 생성 완료 (비밀번호: ${DB_PASS})"
    else
        fail "사용자 생성 실패"
        ERRORS=$((ERRORS+1))
    fi
fi

# 2-2. basic DB 존재 확인
echo -e "\n${W}[2-2] 데이터베이스 '${DB_NAME}' 존재 여부${NC}"
DB_EXISTS=$(su - postgres -c "psql -tAc \"SELECT 1 FROM pg_database WHERE datname='${DB_NAME}'\"" 2>/dev/null)
if [ "$DB_EXISTS" = "1" ]; then
    ok "데이터베이스 '${DB_NAME}' 존재 확인"
else
    warn "데이터베이스 '${DB_NAME}'가 존재하지 않습니다 → 생성합니다"
    su - postgres -c "psql -c \"CREATE DATABASE ${DB_NAME} OWNER ${DB_USER};\"" 2>/dev/null
    if [ $? -eq 0 ]; then
        ok "데이터베이스 '${DB_NAME}' 생성 완료 (소유자: ${DB_USER})"
    else
        fail "데이터베이스 생성 실패"
        ERRORS=$((ERRORS+1))
    fi
fi

# 2-3. st1 → basic 권한 확인
echo -e "\n${W}[2-3] '${DB_USER}' → '${DB_NAME}' 접속 권한${NC}"
su - postgres -c "psql -c \"GRANT ALL PRIVILEGES ON DATABASE ${DB_NAME} TO ${DB_USER};\"" 2>/dev/null
ok "'${DB_USER}'에게 '${DB_NAME}' 전체 권한 부여 완료"

# 2-4. st1로 실제 접속 테스트
echo -e "\n${W}[2-4] '${DB_USER}'로 '${DB_NAME}' 로컬 접속 테스트${NC}"
PGPASSWORD="${DB_PASS}" psql -U "${DB_USER}" -d "${DB_NAME}" -h 127.0.0.1 -c "SELECT current_user, current_database();" 2>/dev/null
if [ $? -eq 0 ]; then
    ok "로컬 접속 성공 (${DB_USER}@${DB_NAME})"
else
    warn "로컬 접속 실패 — pg_hba.conf에 127.0.0.1 md5 규칙이 필요할 수 있습니다"
    ERRORS=$((ERRORS+1))
fi

# ============================================================
head "STEP 3: pg_hba.conf / postgresql.conf 보안 설정"
# ============================================================

# pg_hba.conf 자동 탐색
PG_HBA=$(find /etc/postgresql -name pg_hba.conf 2>/dev/null | head -1)
if [ -z "$PG_HBA" ]; then
    for p in /var/lib/pgsql/data/pg_hba.conf /var/lib/postgresql/data/pg_hba.conf; do
        [ -f "$p" ] && PG_HBA="$p" && break
    done
fi
[ -z "$PG_HBA" ] && { fail "pg_hba.conf를 찾을 수 없습니다"; ERRORS=$((ERRORS+1)); }

PG_CONF=$(dirname "$PG_HBA")/postgresql.conf

echo -e "\n${W}[3-1] pg_hba.conf 위치${NC}"
ok "$PG_HBA"

# 3-1. Docker 네트워크 대역 허용
echo -e "\n${W}[3-2] Docker 네트워크(172.16.0.0/12) 허용 규칙${NC}"
if grep -q "172.16.0.0/12" "$PG_HBA" 2>/dev/null; then
    ok "Docker 대역 허용 규칙 이미 존재"
else
    cp "$PG_HBA" "${PG_HBA}.bak.$(date +%Y%m%d%H%M%S)"
    # 파일 맨 앞 (IPv4 local connections 바로 뒤)에 삽입
    # sed로 첫 번째 "host" 줄 앞에 삽입
    sed -i '/^# IPv4 local connections/a\\n# ── Docker 컨테이너 접속 허용 (RPA 자동 추가) ──\nhost    all             all             172.16.0.0/12           md5' "$PG_HBA" 2>/dev/null
    # sed 실패 시 fallback으로 맨 뒤에 추가
    if ! grep -q "172.16.0.0/12" "$PG_HBA" 2>/dev/null; then
        echo -e "\n# ── Docker 컨테이너 접속 허용 (RPA 자동 추가) ──" >> "$PG_HBA"
        echo "host    all             all             172.16.0.0/12           md5" >> "$PG_HBA"
    fi
    ok "Docker 대역 허용 규칙 추가 완료"
fi

# 3-2. 127.0.0.1 md5 확인 (st1 로컬 접속용)
echo -e "\n${W}[3-3] 로컬 접속(127.0.0.1) md5 규칙${NC}"
if grep -qE "^host\s+all\s+all\s+127\.0\.0\.1" "$PG_HBA" 2>/dev/null; then
    ok "127.0.0.1 접속 규칙 존재"
else
    echo "host    all             all             127.0.0.1/32            md5" >> "$PG_HBA"
    ok "127.0.0.1 접속 규칙 추가"
fi

# 3-3. listen_addresses 확인/수정
echo -e "\n${W}[3-4] postgresql.conf listen_addresses 설정${NC}"
if [ -f "$PG_CONF" ]; then
    CURRENT_LISTEN=$(grep -E "^listen_addresses" "$PG_CONF" 2>/dev/null || echo "")
    if [ -z "$CURRENT_LISTEN" ]; then
        # 주석 처리된 것이 있는지 확인
        COMMENTED=$(grep -E "^#\s*listen_addresses" "$PG_CONF" 2>/dev/null | head -1)
        if [ -n "$COMMENTED" ]; then
            warn "listen_addresses가 주석 처리되어 있습니다 → 활성화합니다"
            sed -i "s/^#\s*listen_addresses\s*=.*/listen_addresses = '*'/" "$PG_CONF"
        else
            warn "listen_addresses 설정 없음 → 추가합니다"
            echo "listen_addresses = '*'" >> "$PG_CONF"
        fi
        ok "listen_addresses = '*' 설정 완료"
    elif echo "$CURRENT_LISTEN" | grep -q "'\\*'"; then
        ok "listen_addresses = '*' 이미 설정됨"
    else
        warn "현재: $CURRENT_LISTEN → '*'로 변경합니다"
        sed -i "s/^listen_addresses\s*=.*/listen_addresses = '*'/" "$PG_CONF"
        ok "listen_addresses = '*' 로 변경 완료"
    fi
else
    fail "postgresql.conf를 찾을 수 없습니다: $PG_CONF"
    ERRORS=$((ERRORS+1))
fi

# 3-4. PostgreSQL 재시작
echo -e "\n${W}[3-5] PostgreSQL 재시작${NC}"
if systemctl restart postgresql 2>/dev/null; then
    ok "PostgreSQL restart 완료"
    sleep 2
elif service postgresql restart 2>/dev/null; then
    ok "PostgreSQL restart 완료"
    sleep 2
else
    fail "PostgreSQL 재시작 실패 — 수동으로 재시작하세요"
    ERRORS=$((ERRORS+1))
fi

# 재시작 후 포트 재확인
if ss -nltp 2>/dev/null | grep -qE '0\.0\.0\.0:5432|\*:5432'; then
    ok "재시작 후 0.0.0.0:5432 리스닝 확인"
elif ss -nltp 2>/dev/null | grep -q ":5432"; then
    warn "5432 리스닝 중이지만 0.0.0.0이 아닐 수 있음"
    ss -nltp 2>/dev/null | grep ":5432" | sed 's/^/       /'
else
    fail "재시작 후에도 5432 포트 미리스닝"
    ERRORS=$((ERRORS+1))
fi

# ============================================================
head "STEP 4: 연결 테스트 + IP/설정 검증"
# ============================================================

# 4-1. 실제 서버 IP 확인
echo -e "\n${W}[4-1] 실제 서버 IP 확인${NC}"
REAL_IP=$(hostname -I 2>/dev/null | awk '{print $1}')
ok "hostname -I 결과: ${REAL_IP}"

if [ "$REAL_IP" != "172.20.10.158" ] && [ -n "$REAL_IP" ]; then
    warn "실제 IP(${REAL_IP})가 예상(172.20.10.158)과 다릅니다!"

    # .env 파일 자동 수정
    ENV_FILE="${RPA_DIR}/.env"
    if [ -f "$ENV_FILE" ]; then
        echo -e "\n${W}[4-1a] .env 파일 IP 자동 수정${NC}"
        sed -i "s/172\.20\.10\.158/${REAL_IP}/g" "$ENV_FILE"
        ok ".env 내 모든 172.20.10.158 → ${REAL_IP} 로 변경"
        echo "       수정된 내용:"
        grep -n "${REAL_IP}" "$ENV_FILE" | sed 's/^/       /'
    fi

    # docker-compose.yml 자동 수정
    DC_FILE="${RPA_DIR}/docker-compose.yml"
    if [ -f "$DC_FILE" ]; then
        echo -e "\n${W}[4-1b] docker-compose.yml IP 자동 수정${NC}"
        sed -i "s/172\.20\.10\.158/${REAL_IP}/g" "$DC_FILE"
        ok "docker-compose.yml 내 모든 172.20.10.158 → ${REAL_IP} 로 변경"
    fi
else
    ok "서버 IP 일치: 172.20.10.158"
fi

# 4-2. st1로 외부 접속 시뮬레이션 (0.0.0.0 경유)
echo -e "\n${W}[4-2] st1 → basic 외부 접속 테스트 (0.0.0.0 경유)${NC}"
PGPASSWORD="${DB_PASS}" psql -U "${DB_USER}" -d "${DB_NAME}" -h "${REAL_IP}" -p 5432 -c "SELECT 'DB_CONNECTION_OK' AS result;" 2>&1
if [ $? -eq 0 ]; then
    ok "외부 접속 성공! (${DB_USER}@${REAL_IP}:5432/${DB_NAME})"
else
    fail "외부 접속 실패 — pg_hba.conf에 ${REAL_IP} 대역이 누락되었을 수 있습니다"
    # 서버 자체 IP 대역도 추가
    echo "host    all             all             ${REAL_IP}/32            md5" >> "$PG_HBA"
    systemctl reload postgresql 2>/dev/null || service postgresql reload 2>/dev/null
    ok "서버 자체 IP(${REAL_IP}/32) 허용 규칙 추가 + reload"
    ERRORS=$((ERRORS+1))
fi

# 4-3. Docker 컨테이너 백엔드 로그 확인
echo -e "\n${W}[4-3] Docker 백엔드 로그 (최근 20줄)${NC}"
if docker ps --format '{{.Names}}' 2>/dev/null | grep -q 'rpa-backend'; then
    echo "       ── docker logs rpa-backend (tail 20) ──"
    docker logs rpa-backend --tail 20 2>&1 | sed 's/^/       /'
else
    warn "rpa-backend 컨테이너가 실행 중이 아닙니다"
    echo "       docker compose up -d --build 를 실행하세요"
fi

# 4-4. 헬스체크 (컨테이너가 실행 중인 경우)
echo -e "\n${W}[4-4] 헬스체크 (/api/health)${NC}"
HEALTH=$(curl -s http://localhost:8000/api/health 2>/dev/null)
if [ -n "$HEALTH" ]; then
    echo "$HEALTH" | python3 -m json.tool 2>/dev/null | sed 's/^/       /' || echo "       $HEALTH"
    if echo "$HEALTH" | grep -q '"db_connected": true'; then
        ok "DB 연결 정상!"
    else
        fail "DB 연결 실패 — 위 로그를 확인하세요"
        ERRORS=$((ERRORS+1))
    fi
else
    warn "헬스체크 응답 없음 (백엔드 미실행 상태)"
fi

# ============================================================
head "최종 결과"
# ============================================================

echo ""
if [ $ERRORS -eq 0 ]; then
    echo -e "${G}  🎉 모든 진단 항목 통과! DB 연결 준비 완료.${NC}"
    echo ""
    echo -e "${W}  다음 단계:${NC}"
    echo "    1. docker compose down && docker compose up -d --build"
    echo "    2. curl http://localhost:8000/api/health"
    echo "    3. 브라우저에서 http://${REAL_IP} 접속 → 회원가입 테스트"
else
    echo -e "${R}  ⚠️  ${ERRORS}개 항목에서 문제 발견. 위 로그를 확인하세요.${NC}"
    echo ""
    echo -e "${W}  수동 확인 필요 항목:${NC}"
    echo "    - pg_hba.conf: $PG_HBA"
    echo "    - postgresql.conf: $PG_CONF"
    echo "    - 백엔드 로그: docker logs rpa-backend --tail 50"
fi

echo ""
echo -e "${B}══════════════════════════════════════════${NC}"
echo -e "${W}  서버 IP:   ${REAL_IP}${NC}"
echo -e "${W}  DB 계정:   ${DB_USER} / ${DB_NAME}${NC}"
echo -e "${W}  pg_hba:    ${PG_HBA}${NC}"
echo -e "${W}  RPA 경로:  ${RPA_DIR}${NC}"
echo -e "${B}══════════════════════════════════════════${NC}"
