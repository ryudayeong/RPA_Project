"""
워크플로우 스케줄링 API — 예약 실행 CRUD
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import Optional
from datetime import datetime
from pydantic import BaseModel
import uuid

import database
from dependencies import get_db, get_current_user

router = APIRouter(prefix="/api/schedules", tags=["Schedules"])


# ── Pydantic Models ──

class ScheduleCreate(BaseModel):
    workflow_id: str
    schedule_type: str  # once, interval, cron
    run_at: Optional[str] = None  # ISO datetime (once 타입)
    interval_minutes: Optional[int] = None  # interval 타입
    cron_expression: Optional[str] = None  # cron 타입
    max_runs: Optional[int] = None


class ScheduleUpdate(BaseModel):
    is_active: Optional[bool] = None
    interval_minutes: Optional[int] = None
    cron_expression: Optional[str] = None
    max_runs: Optional[int] = None


class ScheduleResponse(BaseModel):
    id: str
    workflow_id: str
    workflow_name: Optional[str]
    schedule_type: str
    run_at: Optional[str]
    interval_minutes: Optional[str]
    cron_expression: Optional[str]
    is_active: str
    last_run_at: Optional[str]
    next_run_at: Optional[str]
    run_count: str
    max_runs: Optional[str]
    created_at: Optional[str]

    class Config:
        from_attributes = True


# ── Endpoints ──

@router.get("/status")
async def scheduler_status(
    current_user: database.User = Depends(get_current_user),
):
    """스케줄러 엔진 상태 조회."""
    try:
        from backend.app.engine.scheduler import get_scheduler
        scheduler = get_scheduler()
        jobs = scheduler.get_jobs()
        return {
            "running": scheduler.running,
            "job_count": len(jobs),
            "jobs": [
                {
                    "id": job.id,
                    "next_run": job.next_run_time.isoformat() if job.next_run_time else None,
                    "trigger": str(job.trigger),
                }
                for job in jobs
            ],
        }
    except Exception as e:
        return {"running": False, "error": str(e)}


@router.get("")
async def list_schedules(
    current_user: database.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """현재 사용자의 모든 스케줄 조회."""
    schedules = (
        db.query(database.Schedule)
        .filter(database.Schedule.user_id == current_user.id)
        .order_by(database.Schedule.created_at.desc())
        .all()
    )
    return {"schedules": [_format_schedule(s) for s in schedules]}


@router.post("", status_code=201)
async def create_schedule(
    data: ScheduleCreate,
    current_user: database.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """워크플로우 스케줄 생성."""
    # 워크플로우 존재 확인
    workflow = db.query(database.Workflow).filter(database.Workflow.id == data.workflow_id).first()
    if not workflow:
        raise HTTPException(status_code=404, detail="워크플로우를 찾을 수 없습니다")

    # 유효성 검증
    if data.schedule_type == "once" and not data.run_at:
        raise HTTPException(status_code=400, detail="once 타입은 run_at이 필요합니다")
    if data.schedule_type == "interval" and not data.interval_minutes:
        raise HTTPException(status_code=400, detail="interval 타입은 interval_minutes가 필요합니다")
    if data.schedule_type == "cron" and not data.cron_expression:
        raise HTTPException(status_code=400, detail="cron 타입은 cron_expression이 필요합니다")

    run_at = None
    next_run_at = None
    if data.run_at:
        run_at = datetime.fromisoformat(data.run_at)
        next_run_at = run_at

    schedule = database.Schedule(
        id=str(uuid.uuid4()),
        workflow_id=data.workflow_id,
        workflow_name=workflow.name,
        user_id=current_user.id,
        schedule_type=data.schedule_type,
        run_at=run_at,
        interval_minutes=str(data.interval_minutes) if data.interval_minutes else None,
        cron_expression=data.cron_expression,
        is_active="true",
        next_run_at=next_run_at,
        run_count="0",
        max_runs=str(data.max_runs) if data.max_runs else None,
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )
    db.add(schedule)
    db.commit()
    db.refresh(schedule)

    # APScheduler에 등록
    try:
        from backend.app.engine.scheduler import add_schedule
        add_schedule(schedule)
    except Exception as e:
        print(f"[Schedule] APScheduler 등록 실패 (CRUD는 성공): {e}")

    return _format_schedule(schedule)


@router.get("/{schedule_id}")
async def get_schedule(
    schedule_id: str,
    current_user: database.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """스케줄 상세 조회."""
    schedule = (
        db.query(database.Schedule)
        .filter(database.Schedule.id == schedule_id, database.Schedule.user_id == current_user.id)
        .first()
    )
    if not schedule:
        raise HTTPException(status_code=404, detail="스케줄을 찾을 수 없습니다")
    return _format_schedule(schedule)


@router.put("/{schedule_id}")
async def update_schedule(
    schedule_id: str,
    data: ScheduleUpdate,
    current_user: database.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """스케줄 수정 (활성/비활성, 설정 변경)."""
    schedule = (
        db.query(database.Schedule)
        .filter(database.Schedule.id == schedule_id, database.Schedule.user_id == current_user.id)
        .first()
    )
    if not schedule:
        raise HTTPException(status_code=404, detail="스케줄을 찾을 수 없습니다")

    if data.is_active is not None:
        schedule.is_active = "true" if data.is_active else "false"
    if data.interval_minutes is not None:
        schedule.interval_minutes = str(data.interval_minutes)
    if data.cron_expression is not None:
        schedule.cron_expression = data.cron_expression
    if data.max_runs is not None:
        schedule.max_runs = str(data.max_runs)
    schedule.updated_at = datetime.utcnow()

    db.commit()
    db.refresh(schedule)

    # APScheduler 업데이트
    try:
        from backend.app.engine.scheduler import update_schedule, remove_schedule
        if schedule.is_active == "true":
            update_schedule(schedule)
        else:
            remove_schedule(schedule.id)
    except Exception as e:
        print(f"[Schedule] APScheduler 업데이트 실패: {e}")

    return _format_schedule(schedule)


@router.delete("/{schedule_id}", status_code=204)
async def delete_schedule(
    schedule_id: str,
    current_user: database.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """스케줄 삭제."""
    schedule = (
        db.query(database.Schedule)
        .filter(database.Schedule.id == schedule_id, database.Schedule.user_id == current_user.id)
        .first()
    )
    if not schedule:
        raise HTTPException(status_code=404, detail="스케줄을 찾을 수 없습니다")

    # APScheduler에서 제거
    try:
        from backend.app.engine.scheduler import remove_schedule
        remove_schedule(schedule.id)
    except Exception:
        pass

    db.delete(schedule)
    db.commit()


def _format_schedule(s) -> dict:
    """Schedule 모델을 JSON-safe dict로 변환."""
    return {
        "id": s.id,
        "workflow_id": s.workflow_id,
        "workflow_name": s.workflow_name,
        "schedule_type": s.schedule_type,
        "run_at": s.run_at.isoformat() if s.run_at else None,
        "interval_minutes": s.interval_minutes,
        "cron_expression": s.cron_expression,
        "is_active": s.is_active,
        "last_run_at": s.last_run_at.isoformat() if s.last_run_at else None,
        "next_run_at": s.next_run_at.isoformat() if s.next_run_at else None,
        "run_count": s.run_count,
        "max_runs": s.max_runs,
        "created_at": s.created_at.isoformat() if s.created_at else None,
    }
