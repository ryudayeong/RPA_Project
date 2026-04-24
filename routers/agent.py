"""
routers/agent.py — AI Agent API 엔드포인트

POST /api/agent/run          SSE 스트림 (에이전트 실행)
GET  /api/agent/sessions     세션 목록
GET  /api/agent/sessions/{id}  세션 상세
POST /api/agent/sessions/{id}/verify  결과 검증
"""

import asyncio
import json
import os
import traceback
import uuid
from datetime import datetime
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query, File, UploadFile
from fastapi.responses import StreamingResponse, FileResponse
from sqlalchemy.orm import Session

import database
from schemas.models import (
    AgentRunRequest,
    AgentExecuteRequest,
    AgentSessionResponse,
    AgentSessionListResponse,
)
from dependencies import get_db, get_current_user
from backend.app.agent.llm_client import get_llm_client
from backend.app.agent.agent_controller import AgentController
from backend.app.agent.result_verifier import ResultVerifier

router = APIRouter(prefix="/api/agent", tags=["AI Agent"])

# 파일 업로드 제한
_MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB
_MAX_FILE_COUNT = 5
_ALLOWED_EXTENSIONS = {
    ".xlsx", ".xls", ".csv", ".pdf", ".txt", ".doc", ".docx",
    ".png", ".jpg", ".jpeg", ".json", ".xml",
}


@router.post("/upload")
async def upload_files(
    files: List[UploadFile] = File(...),
    current_user: database.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """파일 업로드 — multipart/form-data로 파일 수신, upload_id 반환"""
    if len(files) > _MAX_FILE_COUNT:
        raise HTTPException(
            status_code=400,
            detail=f"최대 {_MAX_FILE_COUNT}개 파일까지 첨부 가능합니다.",
        )

    upload_id = str(uuid.uuid4())
    upload_dir = os.path.join(os.getcwd(), "uploads", "agent", upload_id)
    os.makedirs(upload_dir, exist_ok=True)

    saved_files = []
    for f in files:
        # 확장자 검증
        ext = os.path.splitext(f.filename or "")[1].lower()
        if ext not in _ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail=f"허용되지 않는 파일 형식입니다: {ext} (허용: {', '.join(sorted(_ALLOWED_EXTENSIONS))})",
            )

        # 크기 검증 (파일을 읽으면서 체크)
        content = await f.read()
        if len(content) > _MAX_FILE_SIZE:
            raise HTTPException(
                status_code=400,
                detail=f"파일 크기 초과: {f.filename} ({len(content) / 1024 / 1024:.1f}MB > 10MB)",
            )

        # 저장
        safe_name = f.filename or f"file_{len(saved_files)}{ext}"
        file_path = os.path.join(upload_dir, safe_name)
        with open(file_path, "wb") as fh:
            fh.write(content)

        saved_files.append({
            "name": safe_name,
            "size": len(content),
            "type": f.content_type or "application/octet-stream",
        })

    return {"upload_id": upload_id, "files": saved_files}


@router.post("/run")
async def run_agent(
    body: AgentRunRequest,
    current_user: database.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """에이전트 실행 — SSE 스트림으로 단계별 이벤트 전송"""
    try:
        llm_client = get_llm_client()
    except Exception as e:
        raise HTTPException(
            status_code=503,
            detail=f"AI 서비스 초기화 실패: LLM 클라이언트를 생성할 수 없습니다. ({str(e)[:100]})",
        )

    controller = AgentController(db, current_user, llm_client)

    # 파일 첨부 처리
    attached_files = []
    upload_dir = None
    if body.upload_id:
        upload_dir = os.path.join(os.getcwd(), "uploads", "agent", body.upload_id)
        if os.path.isdir(upload_dir):
            for fname in os.listdir(upload_dir):
                fpath = os.path.join(upload_dir, fname)
                if os.path.isfile(fpath):
                    attached_files.append({
                        "name": fname,
                        "path": fpath,
                        "size": os.path.getsize(fpath),
                    })

    async def event_stream():
        try:
            async for event in controller.process_instruction(body.instruction, attached_files, upload_dir):
                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
        except asyncio.CancelledError:
            # 클라이언트 연결 끊김 — 정상 종료
            return
        except Exception as e:
            error_event = {
                "step": "error",
                "message": f"AI 진단: SSE 스트리밍 중 오류가 발생했습니다. ({str(e)[:150]})",
            }
            yield f"data: {json.dumps(error_event, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


@router.post("/sessions/{session_id}/execute")
async def execute_session(
    session_id: str,
    body: AgentExecuteRequest,
    current_user: database.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Phase 2: 파라미터 확인 후 워크플로우 실행 — SSE 스트림"""
    # 세션 소유권/상태 검증
    session = (
        db.query(database.AgentSession)
        .filter(
            database.AgentSession.id == session_id,
            database.AgentSession.user_id == current_user.id,
        )
        .first()
    )
    if not session:
        raise HTTPException(status_code=404, detail="세션을 찾을 수 없습니다")
    if session.status != "parameters_required":
        raise HTTPException(
            status_code=400,
            detail=f"실행 가능한 상태가 아닙니다. (현재: {session.status})",
        )

    try:
        llm_client = get_llm_client()
    except Exception as e:
        raise HTTPException(
            status_code=503,
            detail=f"AI 서비스 초기화 실패: {str(e)[:100]}",
        )

    controller = AgentController(db, current_user, llm_client)

    async def event_stream():
        try:
            async for event in controller.execute_session(session_id, body.params):
                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
        except asyncio.CancelledError:
            return
        except Exception as e:
            error_event = {
                "step": "error",
                "message": f"AI 진단: 실행 SSE 스트리밍 중 오류가 발생했습니다. ({str(e)[:150]})",
            }
            yield f"data: {json.dumps(error_event, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


@router.get("/sessions", response_model=AgentSessionListResponse)
async def list_sessions(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_user: database.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """에이전트 세션 목록 조회"""
    try:
        query = db.query(database.AgentSession).filter(
            database.AgentSession.user_id == current_user.id
        )
        total = query.count()
        sessions = (
            query.order_by(database.AgentSession.created_at.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )
        return AgentSessionListResponse(
            total=total, limit=limit, offset=offset, sessions=sessions
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"세션 목록 조회 실패: {str(e)[:100]}",
        )


@router.get("/sessions/{session_id}", response_model=AgentSessionResponse)
async def get_session(
    session_id: str,
    current_user: database.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """에이전트 세션 상세 조회"""
    session = (
        db.query(database.AgentSession)
        .filter(
            database.AgentSession.id == session_id,
            database.AgentSession.user_id == current_user.id,
        )
        .first()
    )
    if not session:
        raise HTTPException(status_code=404, detail="세션을 찾을 수 없습니다")
    return session


@router.post("/sessions/{session_id}/verify")
async def verify_session(
    session_id: str,
    current_user: database.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """실행 완료 후 결과 검증"""
    session = (
        db.query(database.AgentSession)
        .filter(
            database.AgentSession.id == session_id,
            database.AgentSession.user_id == current_user.id,
        )
        .first()
    )
    if not session:
        raise HTTPException(status_code=404, detail="세션을 찾을 수 없습니다")

    if not session.execution_id:
        raise HTTPException(status_code=400, detail="실행 기록이 없습니다")

    execution = (
        db.query(database.Execution)
        .filter(database.Execution.id == session.execution_id)
        .first()
    )
    if not execution:
        raise HTTPException(status_code=404, detail="실행 기록을 찾을 수 없습니다")

    if execution.status not in ("success", "failed"):
        raise HTTPException(status_code=400, detail="실행이 아직 완료되지 않았습니다")

    try:
        llm_client = get_llm_client()
        verifier = ResultVerifier(llm_client)
        result = await verifier.verify(execution, session.instruction)
    except Exception as e:
        raise HTTPException(
            status_code=503,
            detail=f"AI 검증 서비스 오류: {str(e)[:100]}",
        )

    session.verification_result = result.get("verdict", "failed")
    session.verification_reasoning = result.get("reasoning", "")
    session.status = "verified"
    session.finished_at = datetime.utcnow()
    db.commit()

    return {
        "verdict": session.verification_result,
        "reasoning": session.verification_reasoning,
    }


@router.post("/generate-nodes")
async def generate_nodes(
    body: dict,
    current_user: database.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    AI를 사용하여 에디터에 추가할 노드를 생성한다.
    하이브리드 모드: 수동 에디터에서 AI가 노드를 생성해서 병합.

    body: {
      "instruction": "네이버에서 검색하고 결과를 스크린샷으로 저장해줘",
      "start_id": 5,  (기존 노드 개수, ID 충돌 방지)
      "context": { "existing_nodes": [...] }  (선택사항)
    }
    """
    instruction = body.get("instruction", "").strip()
    if not instruction:
        raise HTTPException(status_code=400, detail="instruction이 필요합니다")

    start_id = body.get("start_id", 1)

    try:
        from backend.app.agent.workflow_generator import WorkflowPlanner, WorkflowBuilder

        llm_client = get_llm_client()
        planner = WorkflowPlanner()
        builder = WorkflowBuilder()

        plan = await planner.plan(instruction, llm_client)

        nodes, edges = builder.build_nodes_only(plan, start_id=start_id)

        return {
            "nodes": nodes,
            "edges": edges,
            "plan_name": plan.get("name", "AI 생성 노드"),
            "plan_description": plan.get("description", ""),
            "variables": plan.get("variables", {}),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"노드 생성 실패: {str(e)[:300]}")


@router.get("/executions/{execution_id}/screenshots/{filename}")
async def get_execution_screenshot(
    execution_id: str,
    filename: str,
    db: Session = Depends(get_db),
):
    """실행 중 캡처된 스텝 스크린샷 파일 서빙 (인증 불필요 — img 태그 호환)"""
    # 실행 존재 여부 확인
    execution = (
        db.query(database.Execution)
        .filter(database.Execution.id == execution_id)
        .first()
    )
    if not execution or not execution.output_path:
        raise HTTPException(status_code=404, detail="실행을 찾을 수 없습니다")

    # 파일명 안전성 검증 (path traversal 방지)
    safe_filename = os.path.basename(filename)
    if safe_filename != filename or ".." in filename:
        raise HTTPException(status_code=400, detail="잘못된 파일명입니다")

    file_path = os.path.join(execution.output_path, "_steps", safe_filename)
    if not os.path.isfile(file_path):
        # 에러 스크린샷 폴더에서도 확인
        file_path = os.path.join(execution.output_path, "_error_screenshots", safe_filename)
        if not os.path.isfile(file_path):
            raise HTTPException(status_code=404, detail="스크린샷을 찾을 수 없습니다")

    return FileResponse(file_path, media_type="image/png")


@router.get("/env")
async def get_env_mode(
    current_user: database.User = Depends(get_current_user),
):
    """현재 환경 모드 조회"""
    from backend.app.agent.config import APP_ENV_MODE, LLM_MODE
    return {
        "mode": APP_ENV_MODE,
        "llm_mode": LLM_MODE,
    }


@router.post("/env/switch")
async def switch_env_mode(
    body: dict,
    current_user: database.User = Depends(get_current_user),
):
    """환경 모드 전환 (HOME / COMPANY)"""
    from backend.app.agent.config import switch_env

    mode = body.get("mode", "").upper()
    if mode not in ("HOME", "COMPANY"):
        raise HTTPException(status_code=400, detail="mode는 HOME 또는 COMPANY만 가능합니다")

    try:
        result = switch_env(mode)
        return {"status": "ok", "message": f"환경이 {mode}로 전환되었습니다.", **result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"환경 전환 실패: {str(e)}")
