"""
워크플로우 템플릿 API — 프리셋 템플릿 조회 및 워크플로우 즉시 생성
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import Optional
import uuid
from datetime import datetime

import database
from dependencies import get_db, get_current_user
from backend.app.engine.templates import (
    get_templates,
    get_template_by_id,
    get_templates_by_category,
    get_all_categories,
)
from backend.app.agent.workflow_generator import WorkflowBuilder

router = APIRouter(prefix="/api/templates", tags=["Templates"])


@router.get("")
async def list_templates(
    category: Optional[str] = Query(None, description="카테고리 필터"),
    current_user: database.User = Depends(get_current_user),
):
    """모든 워크플로우 템플릿 목록 조회."""
    if category:
        templates = get_templates_by_category(category)
        return {
            "category": category,
            "templates": [{
                "id": t["id"],
                "category": t["category"],
                "name": t["name"],
                "description": t["description"],
                "difficulty": t["difficulty"],
                "estimated_time": t["estimated_time"],
                "tags": t["tags"],
                "variables": t.get("variables", {}),
            } for t in templates],
        }
    return {
        "categories": get_all_categories(),
        "templates": get_templates(),
    }


@router.get("/categories")
async def list_categories(
    current_user: database.User = Depends(get_current_user),
):
    """사용 가능한 템플릿 카테고리 목록."""
    return {"categories": get_all_categories()}


@router.get("/{template_id}")
async def get_template_detail(
    template_id: str,
    current_user: database.User = Depends(get_current_user),
):
    """특정 템플릿 상세 정보 (steps 포함)."""
    template = get_template_by_id(template_id)
    if not template:
        raise HTTPException(status_code=404, detail="템플릿을 찾을 수 없습니다")
    return template


@router.post("/{template_id}/deploy")
async def deploy_template(
    template_id: str,
    project_id: Optional[str] = Query(None, description="배포할 프로젝트 ID (없으면 자동 생성)"),
    current_user: database.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    템플릿을 실제 워크플로우로 변환하여 저장.

    - project_id가 없으면 'Templates' 프로젝트를 자동 생성/사용
    - WorkflowBuilder를 사용해 plan → definition 변환
    """
    template = get_template_by_id(template_id)
    if not template:
        raise HTTPException(status_code=404, detail="템플릿을 찾을 수 없습니다")

    # 프로젝트 결정
    if project_id:
        project = (
            db.query(database.Project)
            .filter(database.Project.id == project_id, database.Project.owner_id == current_user.id)
            .first()
        )
        if not project:
            raise HTTPException(status_code=404, detail="프로젝트를 찾을 수 없습니다")
    else:
        # "Templates" 프로젝트 find-or-create
        project = (
            db.query(database.Project)
            .filter(
                database.Project.name == "Templates",
                database.Project.owner_id == current_user.id,
            )
            .first()
        )
        if not project:
            project = database.Project(
                id=str(uuid.uuid4()),
                name="Templates",
                description="워크플로우 템플릿에서 생성된 워크플로우",
                owner_id=current_user.id,
                created_at=datetime.utcnow(),
            )
            db.add(project)
            db.commit()
            db.refresh(project)

    # WorkflowBuilder로 변환
    builder = WorkflowBuilder()
    definition, variables = builder.build(template)

    # 워크플로우 저장
    workflow = database.Workflow(
        id=str(uuid.uuid4()),
        project_id=project.id,
        name=template["name"],
        description=template["description"],
        definition=definition,
        variables=variables,
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )
    db.add(workflow)
    db.commit()
    db.refresh(workflow)

    return {
        "message": f"템플릿 '{template['name']}'이(가) 워크플로우로 생성되었습니다",
        "workflow_id": workflow.id,
        "project_id": project.id,
        "project_name": project.name,
    }
