from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import Optional
import uuid
import os
import json
import asyncio
import mimetypes
from datetime import datetime

import database
from schemas.models import (
    WorkflowCreate,
    WorkflowUpdate,
    WorkflowResponse,
    ExecutionResponse,
    ExecutionListResponse,
    LogEntry,
    LogsResponse,
    FileInfo,
    FilesResponse,
)
from dependencies import get_db, get_current_user
from backend.app.engine.workflow_engine import WorkflowEngine
from backend.app.engine.browser import run_engine_in_thread

router = APIRouter(prefix="/api", tags=["🔄 Workflow & Execution"])


# ── 헬퍼: 소유권 검증 ──

def _verify_project_owner(db: Session, project_id: str, user_id: str) -> database.Project:
    """프로젝트가 현재 사용자 소유인지 확인. 아니면 404."""
    project = (
        db.query(database.Project)
        .filter(database.Project.id == project_id, database.Project.owner_id == user_id)
        .first()
    )
    if not project:
        raise HTTPException(status_code=404, detail="프로젝트를 찾을 수 없습니다")
    return project


def _get_owned_workflow(db: Session, workflow_id: str, user_id: str) -> database.Workflow:
    """워크플로우가 현재 사용자 소유 프로젝트에 속하는지 확인. 아니면 404."""
    workflow = (
        db.query(database.Workflow)
        .join(database.Project, database.Workflow.project_id == database.Project.id)
        .filter(database.Workflow.id == workflow_id, database.Project.owner_id == user_id)
        .first()
    )
    if not workflow:
        raise HTTPException(status_code=404, detail="워크플로우를 찾을 수 없습니다")
    return workflow


def _get_owned_execution(db: Session, execution_id: str, user_id: str) -> database.Execution:
    """실행 기록이 현재 사용자 것인지 확인. 아니면 404."""
    execution = (
        db.query(database.Execution)
        .filter(database.Execution.id == execution_id, database.Execution.executed_by == user_id)
        .first()
    )
    if not execution:
        raise HTTPException(status_code=404, detail="실행 기록을 찾을 수 없습니다")
    return execution


# ── Workflow CRUD ──

@router.post("/projects/{project_id}/workflows", response_model=WorkflowResponse, status_code=201)
async def create_workflow(
    project_id: str,
    data: WorkflowCreate,
    current_user: database.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = _verify_project_owner(db, project_id, current_user.id)

    new_workflow = database.Workflow(
        id=str(uuid.uuid4()),
        project_id=project_id,
        name=data.name,
        description=data.description,
        definition=data.definition.dict(),
        variables=data.variables or {},
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )
    db.add(new_workflow)
    db.commit()
    db.refresh(new_workflow)
    return new_workflow


@router.get("/projects/{project_id}/workflows", response_model=list[WorkflowResponse])
async def get_workflows(
    project_id: str,
    current_user: database.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _verify_project_owner(db, project_id, current_user.id)
    return (
        db.query(database.Workflow)
        .filter(database.Workflow.project_id == project_id)
        .all()
    )


@router.get("/workflows/{workflow_id}", response_model=WorkflowResponse)
async def get_workflow(
    workflow_id: str,
    current_user: database.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _get_owned_workflow(db, workflow_id, current_user.id)


@router.put("/workflows/{workflow_id}", response_model=WorkflowResponse)
async def update_workflow(
    workflow_id: str,
    data: WorkflowUpdate,
    current_user: database.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    workflow = _get_owned_workflow(db, workflow_id, current_user.id)

    if data.name is not None:
        workflow.name = data.name
    if data.description is not None:
        workflow.description = data.description
    if data.definition is not None:
        workflow.definition = data.definition.dict()
    if data.variables is not None:
        workflow.variables = data.variables
    workflow.updated_at = datetime.utcnow()

    db.commit()
    db.refresh(workflow)
    return workflow


@router.delete("/workflows/{workflow_id}", status_code=204)
async def delete_workflow(
    workflow_id: str,
    current_user: database.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    workflow = _get_owned_workflow(db, workflow_id, current_user.id)

    # 관련 실행 기록/로그 cascade 삭제
    executions = db.query(database.Execution).filter(database.Execution.workflow_id == workflow_id).all()
    for exe in executions:
        db.query(database.ExecutionLog).filter(database.ExecutionLog.execution_id == exe.id).delete()
        # 출력 파일 정리
        if exe.output_path and os.path.isdir(exe.output_path):
            try:
                import shutil
                shutil.rmtree(exe.output_path, ignore_errors=True)
            except Exception:
                pass
    db.query(database.Execution).filter(database.Execution.workflow_id == workflow_id).delete()
    db.query(database.Schedule).filter(database.Schedule.workflow_id == workflow_id).delete()

    db.delete(workflow)
    db.commit()


# ── Execution ──

@router.post("/workflows/{workflow_id}/execute", response_model=ExecutionResponse)
async def execute_workflow(
    workflow_id: str,
    current_user: database.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    workflow = _get_owned_workflow(db, workflow_id, current_user.id)

    running_count = (
        db.query(database.Execution)
        .filter(database.Execution.status == "running")
        .count()
    )
    if running_count >= 3:
        raise HTTPException(status_code=429, detail="동시 실행 제한(3개)을 초과했습니다")

    execution_id = str(uuid.uuid4())
    output_path = os.path.join(os.getcwd(), "output", execution_id)
    os.makedirs(output_path, exist_ok=True)

    new_execution = database.Execution(
        id=execution_id,
        workflow_id=workflow_id,
        workflow_name=workflow.name,
        status="pending",
        started_at=datetime.utcnow(),
        output_path=output_path,
        executed_by=current_user.id,
    )
    db.add(new_execution)
    db.commit()
    db.refresh(new_execution)

    engine = WorkflowEngine(execution_id=execution_id, definition=workflow.definition)

    # 별도 스레드에서 ProactorEventLoop로 엔진 실행 (Windows Playwright 호환)
    run_engine_in_thread(engine)

    return new_execution


@router.get("/executions", response_model=ExecutionListResponse)
async def list_executions(
    workflow_id: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    date_from: Optional[str] = Query(None),
    date_to: Optional[str] = Query(None),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_user: database.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(database.Execution).filter(
        database.Execution.executed_by == current_user.id
    )
    if workflow_id:
        query = query.filter(database.Execution.workflow_id == workflow_id)
    if status:
        query = query.filter(database.Execution.status == status)
    if date_from:
        try:
            df = datetime.strptime(date_from, "%Y-%m-%d")
            query = query.filter(database.Execution.started_at >= df)
        except ValueError:
            pass
    if date_to:
        try:
            dt = datetime.strptime(date_to, "%Y-%m-%d").replace(hour=23, minute=59, second=59)
            query = query.filter(database.Execution.started_at <= dt)
        except ValueError:
            pass

    total = query.count()
    executions = (
        query.order_by(database.Execution.started_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return ExecutionListResponse(
        total=total, limit=limit, offset=offset, executions=executions
    )


@router.get("/executions/{execution_id}", response_model=ExecutionResponse)
async def get_execution_status(
    execution_id: str,
    current_user: database.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _get_owned_execution(db, execution_id, current_user.id)


@router.post("/executions/{execution_id}/cancel")
async def cancel_execution(
    execution_id: str,
    current_user: database.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    execution = _get_owned_execution(db, execution_id, current_user.id)
    if execution.status != "running":
        raise HTTPException(status_code=400, detail="실행 중인 작업만 중지할 수 있습니다")

    # 실행 중인 엔진 태스크 취소 시도
    from backend.app.engine.browser import cancel_engine
    cancelled = cancel_engine(execution_id)

    execution.status = "cancelled"
    execution.finished_at = datetime.utcnow()
    db.commit()
    return {"message": "실행이 중지되었습니다", "engine_cancelled": cancelled}


@router.get("/executions/{execution_id}/logs", response_model=LogsResponse)
async def get_execution_logs(
    execution_id: str,
    level: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    current_user: database.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _get_owned_execution(db, execution_id, current_user.id)
    query = db.query(database.ExecutionLog).filter(
        database.ExecutionLog.execution_id == execution_id
    )
    if level:
        query = query.filter(database.ExecutionLog.level == level)

    total = query.count()
    logs = (
        query.order_by(database.ExecutionLog.timestamp.asc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return LogsResponse(total=total, limit=limit, offset=offset, logs=logs)


@router.get("/executions/{execution_id}/stream")
async def stream_execution(
    execution_id: str,
    request: Request,
    current_user: database.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """SSE 스트림으로 실행 상태와 로그를 실시간 전송."""
    _get_owned_execution(db, execution_id, current_user.id)

    async def event_generator():
        last_log_count = 0
        last_status = None
        last_progress = None

        while True:
            if await request.is_disconnected():
                break

            new_db = database.SessionLocal()
            try:
                execution = new_db.query(database.Execution).filter(
                    database.Execution.id == execution_id
                ).first()
                if not execution:
                    break

                progress = execution.progress if execution.progress else None
                progress_key = str(progress) if progress else None

                # 상태 또는 진행률 변경 시 전송
                if execution.status != last_status or progress_key != last_progress:
                    last_status = execution.status
                    last_progress = progress_key
                    status_data = {
                        "type": "status",
                        "status": execution.status,
                        "started_at": execution.started_at.isoformat() if execution.started_at else None,
                        "finished_at": execution.finished_at.isoformat() if execution.finished_at else None,
                        "error_message": execution.error_message,
                        "current_node_id": execution.current_node_id,
                        "progress": progress,
                    }
                    yield f"data: {json.dumps(status_data, ensure_ascii=False)}\n\n"

                # 새 로그 전송
                total_logs = new_db.query(database.ExecutionLog).filter(
                    database.ExecutionLog.execution_id == execution_id
                ).count()

                if total_logs > last_log_count:
                    new_logs = (
                        new_db.query(database.ExecutionLog)
                        .filter(database.ExecutionLog.execution_id == execution_id)
                        .order_by(database.ExecutionLog.timestamp.asc())
                        .offset(last_log_count)
                        .limit(50)
                        .all()
                    )
                    for log in new_logs:
                        log_data = {
                            "type": "log",
                            "id": log.id,
                            "node_id": log.node_id,
                            "level": log.level,
                            "message": log.message,
                            "details": log.details,
                            "timestamp": log.timestamp.isoformat() if log.timestamp else None,
                        }
                        yield f"data: {json.dumps(log_data, ensure_ascii=False)}\n\n"
                    last_log_count = total_logs

                # 완료 상태면 스트림 종료
                if execution.status in ("success", "failed", "cancelled"):
                    yield f"data: {json.dumps({'type': 'done'})}\n\n"
                    break
            finally:
                new_db.close()

            await asyncio.sleep(1)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/executions/{execution_id}/files", response_model=FilesResponse)
async def get_execution_files(
    execution_id: str,
    current_user: database.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    execution = _get_owned_execution(db, execution_id, current_user.id)
    if not execution.output_path:
        raise HTTPException(status_code=404, detail="결과 파일 경로를 찾을 수 없습니다")

    if not os.path.exists(execution.output_path):
        return FilesResponse(execution_id=execution_id, files=[])

    files = []
    for root, dirs, filenames in os.walk(execution.output_path):
        for f in filenames:
            full_path = os.path.join(root, f)
            rel_path = os.path.relpath(full_path, execution.output_path)
            mime_type, _ = mimetypes.guess_type(f)
            stat = os.stat(full_path)
            files.append(FileInfo(
                name=f,
                path=rel_path,
                size=stat.st_size,
                type=mime_type or "application/octet-stream",
                created_at=datetime.fromtimestamp(stat.st_ctime).isoformat(),
            ))

    return FilesResponse(execution_id=execution_id, files=files)


@router.get("/executions/{execution_id}/files/{filename}")
async def download_execution_file(
    execution_id: str,
    filename: str,
    current_user: database.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    execution = _get_owned_execution(db, execution_id, current_user.id)
    if not execution.output_path:
        raise HTTPException(status_code=404, detail="실행 기록을 찾을 수 없습니다")

    # 디렉토리 트래버설 방지
    safe_filename = os.path.basename(filename)
    file_path = os.path.join(execution.output_path, safe_filename)
    real_path = os.path.realpath(file_path)
    if not real_path.startswith(os.path.realpath(execution.output_path)):
        raise HTTPException(status_code=400, detail="잘못된 파일 경로입니다")

    if not os.path.isfile(file_path):
        raise HTTPException(status_code=404, detail="파일을 찾을 수 없습니다")

    return FileResponse(path=file_path, filename=safe_filename)


# ── Workflow Validation ──

@router.post("/workflows/{workflow_id}/validate")
async def validate_workflow(
    workflow_id: str,
    current_user: database.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """워크플로우 정의를 실행 전에 검증합니다."""
    workflow = _get_owned_workflow(db, workflow_id, current_user.id)

    from backend.app.agent.workflow_validator import WorkflowValidator
    validator = WorkflowValidator()
    is_valid, errors = validator.validate(workflow.definition)

    # 추가 검증: 도달 불가 노드 탐색
    warnings = []
    definition = workflow.definition
    nodes = definition.get("nodes", [])
    edges = definition.get("edges", [])

    # BFS로 시작 노드에서 도달 가능한 노드 탐색
    targets = {e["target"] for e in edges if "target" in e}
    sources = {e["source"] for e in edges if "source" in e}
    all_ids = {n["id"] for n in nodes}
    trigger_ids = {n["id"] for n in nodes if n.get("type") == "manual_trigger"}

    reachable = set(trigger_ids)
    queue = list(trigger_ids)
    edge_map = {}
    for e in edges:
        edge_map.setdefault(e.get("source"), []).append(e.get("target"))

    while queue:
        nid = queue.pop(0)
        for target in edge_map.get(nid, []):
            if target not in reachable:
                reachable.add(target)
                queue.append(target)

    unreachable = all_ids - reachable
    for uid in unreachable:
        node = next((n for n in nodes if n["id"] == uid), None)
        if node:
            label = node.get("data", {}).get("label", node.get("type", ""))
            warnings.append(f"[{label}] 시작 노드에서 도달할 수 없는 노드입니다")

    return {
        "valid": is_valid,
        "errors": errors,
        "warnings": warnings,
        "node_count": len(nodes),
        "edge_count": len(edges),
    }


# ── Re-run & Clone ──

@router.post("/executions/{execution_id}/rerun", response_model=ExecutionResponse)
async def rerun_execution(
    execution_id: str,
    current_user: database.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """이전 실행을 동일 설정으로 재실행합니다."""
    prev_exec = _get_owned_execution(db, execution_id, current_user.id)

    workflow = db.query(database.Workflow).filter(database.Workflow.id == prev_exec.workflow_id).first()
    if not workflow:
        raise HTTPException(status_code=404, detail="원본 워크플로우가 삭제되었습니다")

    # 동시 실행 제한
    running_count = (
        db.query(database.Execution)
        .filter(database.Execution.status == "running")
        .count()
    )
    if running_count >= 3:
        raise HTTPException(status_code=429, detail="동시 실행 제한(3개)을 초과했습니다")

    new_execution_id = str(uuid.uuid4())
    output_path = os.path.join(os.getcwd(), "output", new_execution_id)
    os.makedirs(output_path, exist_ok=True)

    new_execution = database.Execution(
        id=new_execution_id,
        workflow_id=workflow.id,
        workflow_name=workflow.name,
        status="pending",
        started_at=datetime.utcnow(),
        output_path=output_path,
        executed_by=current_user.id,
    )
    db.add(new_execution)
    db.commit()
    db.refresh(new_execution)

    engine = WorkflowEngine(execution_id=new_execution_id, definition=workflow.definition)
    run_engine_in_thread(engine)

    return new_execution


@router.post("/workflows/{workflow_id}/clone", response_model=WorkflowResponse)
async def clone_workflow(
    workflow_id: str,
    current_user: database.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """워크플로우를 복제합니다 (동일 프로젝트 내)."""
    original = _get_owned_workflow(db, workflow_id, current_user.id)

    clone = database.Workflow(
        id=str(uuid.uuid4()),
        project_id=original.project_id,
        name=f"{original.name} (복사본)",
        description=original.description,
        definition=original.definition,
        variables=original.variables,
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )
    db.add(clone)
    db.commit()
    db.refresh(clone)
    return clone


@router.get("/workflows/{workflow_id}/export")
async def export_workflow(
    workflow_id: str,
    current_user: database.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """워크플로우를 JSON으로 내보냅니다."""
    workflow = _get_owned_workflow(db, workflow_id, current_user.id)
    return {
        "format": "rpa_workflow_v2",
        "name": workflow.name,
        "description": workflow.description,
        "definition": workflow.definition,
        "variables": workflow.variables,
        "exported_at": datetime.utcnow().isoformat(),
    }


from pydantic import BaseModel as _BaseModel

class WorkflowImportRequest(_BaseModel):
    project_id: str
    workflow_json: dict


@router.post("/workflows/import", response_model=WorkflowResponse, status_code=201)
async def import_workflow(
    data: WorkflowImportRequest,
    current_user: database.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """JSON 데이터로 워크플로우를 가져옵니다."""
    _verify_project_owner(db, data.project_id, current_user.id)

    wf_data = data.workflow_json
    if wf_data.get("format") != "rpa_workflow_v2":
        raise HTTPException(status_code=400, detail="지원하지 않는 워크플로우 형식입니다")

    new_workflow = database.Workflow(
        id=str(uuid.uuid4()),
        project_id=data.project_id,
        name=wf_data.get("name", "가져온 워크플로우"),
        description=wf_data.get("description"),
        definition=wf_data.get("definition", {"nodes": [], "edges": []}),
        variables=wf_data.get("variables", {}),
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )
    db.add(new_workflow)
    db.commit()
    db.refresh(new_workflow)
    return new_workflow


# ── Bulk Operations ──

class BulkDeleteRequest(_BaseModel):
    execution_ids: list[str]


@router.post("/executions/bulk-delete", status_code=200)
async def bulk_delete_executions(
    data: BulkDeleteRequest,
    current_user: database.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """여러 실행 기록을 일괄 삭제합니다."""
    deleted = 0
    for eid in data.execution_ids[:100]:  # 최대 100개
        execution = (
            db.query(database.Execution)
            .filter(database.Execution.id == eid, database.Execution.executed_by == current_user.id)
            .first()
        )
        if execution:
            # 로그 삭제
            db.query(database.ExecutionLog).filter(database.ExecutionLog.execution_id == eid).delete()
            # 출력 파일 삭제
            if execution.output_path and os.path.isdir(execution.output_path):
                try:
                    import shutil
                    shutil.rmtree(execution.output_path, ignore_errors=True)
                except Exception:
                    pass
            db.delete(execution)
            deleted += 1
    db.commit()
    return {"deleted": deleted, "requested": len(data.execution_ids)}
