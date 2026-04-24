# routers/auth.py
import traceback
import logging
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import text as sa_text
from uuid import uuid4
import database
from schemas.models import RegisterRequest, LoginRequest, TokenResponse, UserResponse
from dependencies import (
    get_db,
    get_password_hash,
    verify_password,
    create_access_token,
    get_current_user,
)

logger = logging.getLogger("auth")
router = APIRouter(prefix="/api/auth", tags=["🔐 Auth"])


@router.post("/register", response_model=TokenResponse, status_code=201)
async def register(data: RegisterRequest, db: Session = Depends(get_db)):
    """회원가입 — 에러 로깅 강화"""
    try:
        # 1) DB 연결 상태 확인
        try:
            db.execute(sa_text("SELECT 1"))
        except Exception as db_err:
            logger.error(f"[Register] DB 연결 실패: {db_err}")
            print(f"[Auth] FAIL DB 연결 실패: {db_err}")
            raise HTTPException(
                status_code=503,
                detail=f"DB 연결 실패: {type(db_err).__name__}: {db_err}",
            )

        # 2) 이메일 중복 확인
        existing = db.query(database.User).filter(database.User.email == data.email).first()
        if existing:
            logger.info(f"[Register] 중복 이메일 시도: {data.email}")
            raise HTTPException(status_code=400, detail="이미 존재하는 이메일입니다")

        # 3) 유저 생성
        new_user = database.User(
            id=str(uuid4()),
            email=data.email,
            password_hash=get_password_hash(data.password),
            name=data.name,
        )
        db.add(new_user)
        db.commit()
        db.refresh(new_user)

        logger.info(f"[Register] OK 회원가입 성공: {data.email} (id={new_user.id[:8]})")
        print(f"[Auth] OK 회원가입 성공: {data.email}")

        token = create_access_token(data={"sub": new_user.id})
        return {
            "access_token": token,
            "token_type": "bearer",
            "user": {
                "id": new_user.id,
                "email": new_user.email,
                "name": new_user.name,
                "role": new_user.role,
            },
        }

    except HTTPException:
        raise  # 이미 처리된 HTTP 에러는 그대로 전파
    except Exception as e:
        tb = traceback.format_exc()
        error_type = type(e).__name__
        logger.error(f"[Register] FAIL 회원가입 실패 ({error_type}): {e}\n{tb}")
        print(f"[Auth] FAIL 회원가입 에러 ({error_type}): {e}\n{tb}")

        # 에러 유형별 사용자 친화적 메시지
        detail = f"회원가입 처리 중 오류 발생: {error_type}"
        err_str = str(e).lower()
        if "relation" in err_str and ("not exist" in err_str or "does not exist" in err_str):
            detail = "DB 테이블이 존재하지 않습니다. 서버 관리자에게 문의하세요."
        elif "connection" in err_str or "refused" in err_str:
            detail = "DB 서버에 연결할 수 없습니다."
        elif "password authentication" in err_str:
            detail = "DB 인증 실패. 서버 설정을 확인하세요."
        elif "unique" in err_str or "duplicate" in err_str:
            detail = "이미 존재하는 이메일입니다"

        raise HTTPException(status_code=500, detail=detail)


@router.post("/login", response_model=TokenResponse)
async def login(data: LoginRequest, db: Session = Depends(get_db)):
    """로그인 — 에러 로깅 강화"""
    try:
        user = db.query(database.User).filter(database.User.email == data.email).first()
        if not user or not verify_password(data.password, user.password_hash):
            logger.info(f"[Login] 로그인 실패: {data.email}")
            raise HTTPException(status_code=401, detail="이메일 또는 비밀번호 오류")

        token = create_access_token(data={"sub": user.id})
        logger.info(f"[Login] OK 로그인 성공: {data.email}")
        return {
            "access_token": token,
            "token_type": "bearer",
            "user": {
                "id": user.id,
                "email": user.email,
                "name": user.name,
                "role": user.role,
            },
        }

    except HTTPException:
        raise
    except Exception as e:
        tb = traceback.format_exc()
        logger.error(f"[Login] FAIL 로그인 에러 ({type(e).__name__}): {e}\n{tb}")
        print(f"[Auth] FAIL 로그인 에러 ({type(e).__name__}): {e}\n{tb}")
        raise HTTPException(status_code=500, detail=f"로그인 처리 중 오류: {type(e).__name__}")


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: database.User = Depends(get_current_user)):
    """내 정보 조회"""
    return {
        "id": current_user.id,
        "email": current_user.email,
        "name": current_user.name,
        "role": current_user.role,
    }
