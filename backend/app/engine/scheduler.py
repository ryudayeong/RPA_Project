"""
ScheduleEngine — APScheduler 기반 워크플로우 자동 실행 스케줄러.

지원 스케줄 타입:
  - once: 특정 시간에 1회 실행
  - interval: N분 간격으로 반복 실행
  - cron: Cron 표현식으로 반복 실행

동작 방식:
  1. FastAPI startup 시 init_scheduler() 호출 → 활성 스케줄 로드
  2. 각 스케줄에 대해 APScheduler job 등록
  3. 트리거 시점에 _run_scheduled_workflow() 호출 → WorkflowEngine 실행
  4. 실행 후 run_count, last_run_at, next_run_at 갱신
"""

import os
import uuid
import logging
from datetime import datetime, timedelta

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.date import DateTrigger
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.cron import CronTrigger

logger = logging.getLogger("rpa.scheduler")

_scheduler: AsyncIOScheduler | None = None


def get_scheduler() -> AsyncIOScheduler:
    global _scheduler
    if _scheduler is None:
        _scheduler = AsyncIOScheduler(timezone="Asia/Seoul")
    return _scheduler


def init_scheduler():
    """앱 시작 시 호출: 활성 스케줄을 DB에서 읽어 APScheduler에 등록."""
    scheduler = get_scheduler()

    try:
        from database import SessionLocal, Schedule, Workflow
        db = SessionLocal()
        try:
            active_schedules = (
                db.query(Schedule)
                .filter(Schedule.is_active == "true")
                .all()
            )
            loaded = 0
            for s in active_schedules:
                # max_runs 초과 확인
                if s.max_runs and s.run_count:
                    try:
                        if int(s.run_count) >= int(s.max_runs):
                            continue
                    except (ValueError, TypeError):
                        pass

                # once 타입이 이미 과거인 경우 스킵
                if s.schedule_type == "once" and s.run_at:
                    if s.run_at < datetime.utcnow():
                        continue

                try:
                    _register_job(scheduler, s)
                    loaded += 1
                except Exception as e:
                    logger.warning(f"스케줄 등록 실패 [{s.id[:8]}]: {e}")

            logger.info(f"[Scheduler] {loaded}/{len(active_schedules)} 스케줄 로드 완료")
        finally:
            db.close()
    except Exception as e:
        logger.error(f"[Scheduler] 초기화 실패: {e}")

    if not scheduler.running:
        scheduler.start()
        logger.info("[Scheduler] APScheduler 시작됨")


def _register_job(scheduler: AsyncIOScheduler, schedule):
    """Schedule 레코드를 APScheduler job으로 등록."""
    job_id = f"schedule_{schedule.id}"

    # 기존 job 제거 (중복 방지)
    existing = scheduler.get_job(job_id)
    if existing:
        scheduler.remove_job(job_id)

    trigger = None
    if schedule.schedule_type == "once" and schedule.run_at:
        trigger = DateTrigger(run_date=schedule.run_at)

    elif schedule.schedule_type == "interval" and schedule.interval_minutes:
        minutes = int(schedule.interval_minutes)
        trigger = IntervalTrigger(minutes=minutes)

    elif schedule.schedule_type == "cron" and schedule.cron_expression:
        trigger = CronTrigger.from_crontab(schedule.cron_expression)

    if trigger is None:
        logger.warning(f"스케줄 [{schedule.id[:8]}] 트리거 생성 실패: type={schedule.schedule_type}")
        return

    scheduler.add_job(
        _run_scheduled_workflow,
        trigger=trigger,
        id=job_id,
        kwargs={
            "schedule_id": schedule.id,
            "workflow_id": schedule.workflow_id,
            "user_id": schedule.user_id,
        },
        replace_existing=True,
        misfire_grace_time=300,  # 5분 내 실행 누락 시 즉시 실행
    )

    # next_run_at 갱신
    job = scheduler.get_job(job_id)
    if job and job.next_run_time:
        try:
            from database import SessionLocal
            db = SessionLocal()
            try:
                sched = db.query(type(schedule)).filter_by(id=schedule.id).first()
                if sched:
                    sched.next_run_at = job.next_run_time.replace(tzinfo=None)
                    db.commit()
            finally:
                db.close()
        except Exception:
            pass


async def _run_scheduled_workflow(schedule_id: str, workflow_id: str, user_id: str):
    """스케줄 트리거 시 호출: 워크플로우를 실행하고 스케줄 상태 갱신."""
    from database import SessionLocal, Schedule, Workflow, Execution
    from backend.app.engine.workflow_engine import WorkflowEngine
    from backend.app.engine.browser import run_engine_in_thread

    logger.info(f"[Scheduler] 스케줄 실행 시작: schedule={schedule_id[:8]}, workflow={workflow_id[:8]}")

    db = SessionLocal()
    try:
        # 워크플로우 조회
        workflow = db.query(Workflow).filter(Workflow.id == workflow_id).first()
        if not workflow:
            logger.error(f"[Scheduler] 워크플로우 없음: {workflow_id}")
            return

        # 실행 레코드 생성
        execution_id = str(uuid.uuid4())
        output_path = os.path.join(os.getcwd(), "output", execution_id)
        os.makedirs(output_path, exist_ok=True)

        execution = Execution(
            id=execution_id,
            workflow_id=workflow_id,
            workflow_name=workflow.name,
            status="pending",
            started_at=datetime.utcnow(),
            output_path=output_path,
            executed_by=user_id,
        )
        db.add(execution)
        db.commit()

        # 엔진 실행
        engine = WorkflowEngine(execution_id=execution_id, definition=workflow.definition)
        run_engine_in_thread(engine)

        # 스케줄 상태 갱신
        schedule = db.query(Schedule).filter(Schedule.id == schedule_id).first()
        if schedule:
            schedule.last_run_at = datetime.utcnow()
            try:
                schedule.run_count = str(int(schedule.run_count or "0") + 1)
            except (ValueError, TypeError):
                schedule.run_count = "1"

            # max_runs 도달 시 비활성화
            if schedule.max_runs:
                try:
                    if int(schedule.run_count) >= int(schedule.max_runs):
                        schedule.is_active = "false"
                        scheduler = get_scheduler()
                        job_id = f"schedule_{schedule_id}"
                        if scheduler.get_job(job_id):
                            scheduler.remove_job(job_id)
                        logger.info(f"[Scheduler] max_runs 도달, 비활성화: {schedule_id[:8]}")
                except (ValueError, TypeError):
                    pass

            # next_run_at 갱신
            scheduler = get_scheduler()
            job = scheduler.get_job(f"schedule_{schedule_id}")
            if job and job.next_run_time:
                schedule.next_run_at = job.next_run_time.replace(tzinfo=None)
            elif schedule.schedule_type == "once":
                schedule.next_run_at = None

            schedule.updated_at = datetime.utcnow()
            db.commit()

        logger.info(f"[Scheduler] 스케줄 실행 완료: execution={execution_id[:8]}")

    except Exception as e:
        logger.error(f"[Scheduler] 실행 오류: {e}")
    finally:
        db.close()


def add_schedule(schedule) -> bool:
    """새 스케줄을 APScheduler에 등록 (CRUD에서 호출)."""
    scheduler = get_scheduler()
    try:
        _register_job(scheduler, schedule)
        return True
    except Exception as e:
        logger.error(f"[Scheduler] 등록 실패: {e}")
        return False


def remove_schedule(schedule_id: str):
    """스케줄을 APScheduler에서 제거."""
    scheduler = get_scheduler()
    job_id = f"schedule_{schedule_id}"
    if scheduler.get_job(job_id):
        scheduler.remove_job(job_id)


def update_schedule(schedule) -> bool:
    """기존 스케줄을 재등록."""
    remove_schedule(schedule.id)
    return add_schedule(schedule)
