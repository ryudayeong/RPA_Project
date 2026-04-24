from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func
from uuid import uuid4
from datetime import datetime
import database
from schemas.models import ProjectCreate, ProjectUpdate, ProjectResponse
from dependencies import get_db, get_current_user

router = APIRouter(prefix="/api/projects", tags=["📁 Projects"])


def _with_count(project, db: Session) -> dict:
    """프로젝트 ORM 객체에 workflows_count를 붙여 dict로 반환"""
    count = (
        db.query(func.count(database.Workflow.id))
        .filter(database.Workflow.project_id == project.id)
        .scalar()
    )
    return {
        "id": project.id,
        "name": project.name,
        "description": project.description,
        "status": project.status,
        "owner_id": project.owner_id,
        "workflows_count": count,
        "created_at": project.created_at,
        "updated_at": project.updated_at,
    }


@router.get("", response_model=list[ProjectResponse])
async def get_projects(
    current_user: database.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    projects = (
        db.query(database.Project)
        .filter(database.Project.owner_id == current_user.id)
        .all()
    )
    return [_with_count(p, db) for p in projects]


@router.post("", response_model=ProjectResponse, status_code=201)
async def create_project(
    data: ProjectCreate,
    current_user: database.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    new_proj = database.Project(
        id=str(uuid4()),
        name=data.name,
        description=data.description,
        owner_id=current_user.id,
    )
    db.add(new_proj)
    db.commit()
    db.refresh(new_proj)
    return _with_count(new_proj, db)


@router.get("/{project_id}", response_model=ProjectResponse)
async def get_project(
    project_id: str,
    current_user: database.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = (
        db.query(database.Project)
        .filter(database.Project.id == project_id, database.Project.owner_id == current_user.id)
        .first()
    )
    if not project:
        raise HTTPException(status_code=404, detail="프로젝트를 찾을 수 없습니다")
    return _with_count(project, db)


@router.put("/{project_id}", response_model=ProjectResponse)
async def update_project(
    project_id: str,
    data: ProjectUpdate,
    current_user: database.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = (
        db.query(database.Project)
        .filter(database.Project.id == project_id, database.Project.owner_id == current_user.id)
        .first()
    )
    if not project:
        raise HTTPException(status_code=404, detail="프로젝트를 찾을 수 없습니다")

    if data.name is not None:
        project.name = data.name
    if data.description is not None:
        project.description = data.description
    if data.status is not None:
        project.status = data.status
    project.updated_at = datetime.utcnow()

    db.commit()
    db.refresh(project)
    return _with_count(project, db)


@router.delete("/{project_id}", status_code=204)
async def delete_project(
    project_id: str,
    current_user: database.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = (
        db.query(database.Project)
        .filter(database.Project.id == project_id, database.Project.owner_id == current_user.id)
        .first()
    )
    if not project:
        raise HTTPException(status_code=404, detail="프로젝트를 찾을 수 없습니다")

    db.delete(project)
    db.commit()
