from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func, cast, Date, extract
from datetime import datetime, timedelta
import database
from schemas.models import DashboardSummary
from dependencies import get_db, get_current_user

router = APIRouter(prefix="/api/dashboard", tags=["📊 Dashboard"])


@router.get("/summary", response_model=DashboardSummary)
async def get_summary(
    current_user: database.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    total_projects = (
        db.query(func.count(database.Project.id))
        .filter(database.Project.owner_id == current_user.id)
        .scalar()
    )
    total_workflows = (
        db.query(func.count(database.Workflow.id))
        .join(database.Project, database.Workflow.project_id == database.Project.id)
        .filter(database.Project.owner_id == current_user.id)
        .scalar()
    )
    total_executions = (
        db.query(func.count(database.Execution.id))
        .filter(database.Execution.executed_by == current_user.id)
        .scalar()
    )
    success_count = (
        db.query(func.count(database.Execution.id))
        .filter(
            database.Execution.executed_by == current_user.id,
            database.Execution.status == "success",
        )
        .scalar()
    )
    success_rate = (success_count / total_executions * 100) if total_executions > 0 else 0.0

    today = datetime.utcnow().date()
    executions_today = (
        db.query(func.count(database.Execution.id))
        .filter(
            database.Execution.executed_by == current_user.id,
            cast(database.Execution.started_at, Date) == today,
        )
        .scalar()
    )

    recent_executions = (
        db.query(database.Execution)
        .filter(database.Execution.executed_by == current_user.id)
        .order_by(database.Execution.started_at.desc())
        .limit(10)
        .all()
    )

    return DashboardSummary(
        total_projects=total_projects,
        total_workflows=total_workflows,
        total_executions=total_executions,
        success_rate=round(success_rate, 1),
        executions_today=executions_today,
        recent_executions=recent_executions,
    )


@router.get("/stats")
async def get_detailed_stats(
    current_user: database.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """대시보드 상세 통계: 일별 실행 추이, 상태 분포, 활성 스케줄, 인기 워크플로우."""

    # 1. 최근 7일 실행 추이 (일별)
    seven_days_ago = datetime.utcnow() - timedelta(days=7)
    daily_rows = (
        db.query(
            cast(database.Execution.started_at, Date).label("date"),
            database.Execution.status,
            func.count(database.Execution.id).label("count"),
        )
        .filter(
            database.Execution.executed_by == current_user.id,
            database.Execution.started_at >= seven_days_ago,
        )
        .group_by(cast(database.Execution.started_at, Date), database.Execution.status)
        .all()
    )

    # 날짜별 집계
    daily_trend = {}
    for row in daily_rows:
        date_str = row.date.isoformat() if row.date else "unknown"
        if date_str not in daily_trend:
            daily_trend[date_str] = {"date": date_str, "success": 0, "failed": 0, "cancelled": 0, "total": 0}
        status_key = row.status if row.status in ("success", "failed", "cancelled") else "total"
        if status_key != "total":
            daily_trend[date_str][status_key] = row.count
        daily_trend[date_str]["total"] += row.count

    # 7일 전체 날짜 포함 (빈 날짜도 0으로)
    trend_list = []
    for i in range(7):
        d = (datetime.utcnow() - timedelta(days=6 - i)).date().isoformat()
        entry = daily_trend.get(d, {"date": d, "success": 0, "failed": 0, "cancelled": 0, "total": 0})
        trend_list.append(entry)

    # 2. 상태 분포
    status_counts = (
        db.query(database.Execution.status, func.count(database.Execution.id))
        .filter(database.Execution.executed_by == current_user.id)
        .group_by(database.Execution.status)
        .all()
    )
    status_breakdown = {s: c for s, c in status_counts}

    # 3. 인기 워크플로우 Top 5
    top_workflows = (
        db.query(
            database.Execution.workflow_name,
            database.Execution.workflow_id,
            func.count(database.Execution.id).label("exec_count"),
        )
        .filter(database.Execution.executed_by == current_user.id)
        .group_by(database.Execution.workflow_name, database.Execution.workflow_id)
        .order_by(func.count(database.Execution.id).desc())
        .limit(5)
        .all()
    )

    # 4. 현재 실행 중
    running_count = (
        db.query(func.count(database.Execution.id))
        .filter(
            database.Execution.executed_by == current_user.id,
            database.Execution.status == "running",
        )
        .scalar()
    )

    # 5. 활성 스케줄 수
    active_schedules = (
        db.query(func.count(database.Schedule.id))
        .filter(
            database.Schedule.user_id == current_user.id,
            database.Schedule.is_active == "true",
        )
        .scalar()
    )

    # 6. 평균 실행 시간 (완료된 실행만)
    completed_execs = (
        db.query(database.Execution)
        .filter(
            database.Execution.executed_by == current_user.id,
            database.Execution.status.in_(["success", "failed"]),
            database.Execution.started_at.isnot(None),
            database.Execution.finished_at.isnot(None),
        )
        .order_by(database.Execution.started_at.desc())
        .limit(50)
        .all()
    )

    durations = []
    for ex in completed_execs:
        if ex.started_at and ex.finished_at:
            diff = (ex.finished_at - ex.started_at).total_seconds()
            if diff > 0:
                durations.append(diff)

    avg_duration_sec = round(sum(durations) / len(durations), 1) if durations else 0
    min_duration_sec = round(min(durations), 1) if durations else 0
    max_duration_sec = round(max(durations), 1) if durations else 0

    # 7. 워크플로우별 평균 실행 시간 Top 5 (가장 느린 것)
    wf_durations: dict[str, list] = {}
    for ex in completed_execs:
        if ex.started_at and ex.finished_at:
            name = ex.workflow_name or "(삭제됨)"
            diff = (ex.finished_at - ex.started_at).total_seconds()
            if diff > 0:
                if name not in wf_durations:
                    wf_durations[name] = []
                wf_durations[name].append(diff)

    slowest_workflows = sorted(
        [
            {"name": name, "avg_sec": round(sum(ds) / len(ds), 1), "count": len(ds)}
            for name, ds in wf_durations.items()
        ],
        key=lambda x: x["avg_sec"],
        reverse=True,
    )[:5]

    # 8. 시간대별 실행 분포 (24시간)
    hourly_rows = (
        db.query(
            extract("hour", database.Execution.started_at).label("hour"),
            func.count(database.Execution.id).label("count"),
        )
        .filter(
            database.Execution.executed_by == current_user.id,
            database.Execution.started_at >= seven_days_ago,
        )
        .group_by(extract("hour", database.Execution.started_at))
        .all()
    )
    hourly_dist = {int(r.hour): r.count for r in hourly_rows}
    hourly_distribution = [{"hour": h, "count": hourly_dist.get(h, 0)} for h in range(24)]

    return {
        "daily_trend": trend_list,
        "status_breakdown": status_breakdown,
        "top_workflows": [
            {"name": w.workflow_name or "(삭제됨)", "id": w.workflow_id, "count": w.exec_count}
            for w in top_workflows
        ],
        "running_count": running_count,
        "active_schedules": active_schedules,
        "performance": {
            "avg_duration_sec": avg_duration_sec,
            "min_duration_sec": min_duration_sec,
            "max_duration_sec": max_duration_sec,
            "sample_count": len(durations),
        },
        "slowest_workflows": slowest_workflows,
        "hourly_distribution": hourly_distribution,
    }
