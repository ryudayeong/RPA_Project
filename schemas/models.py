from pydantic import BaseModel
from typing import Optional, Dict, Any, List
from datetime import datetime


# ── Auth ──
class LoginRequest(BaseModel):
    email: str
    password: str


class RegisterRequest(BaseModel):
    email: str
    password: str
    name: str


# openapi: UserResponse
class UserResponse(BaseModel):
    id: str
    email: str
    name: str
    role: str

    class Config:
        from_attributes = True


# openapi: TokenResponse
class TokenResponse(BaseModel):
    access_token: str
    token_type: str
    user: UserResponse


# ── Project ──


class ProjectCreate(BaseModel):
    name: str
    description: Optional[str] = None


class ProjectUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None


# openapi: ProjectResponse (workflows_count 포함)
class ProjectResponse(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    status: str
    owner_id: str
    workflows_count: int = 0
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# ── Workflow ──


# openapi: WorkflowDefinition
class WorkflowDefinition(BaseModel):
    nodes: List[Dict[str, Any]]
    edges: List[Dict[str, Any]]


class WorkflowCreate(BaseModel):
    name: str
    description: Optional[str] = None
    definition: WorkflowDefinition
    variables: Optional[Dict[str, Any]] = {}


class WorkflowUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    definition: Optional[WorkflowDefinition] = None
    variables: Optional[Dict[str, Any]] = None


class WorkflowResponse(BaseModel):
    id: str
    project_id: str
    name: str
    description: Optional[str] = None
    definition: Dict[str, Any]
    variables: Dict[str, Any] = {}
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# ── Execution ──


# openapi: ExecutionResponse (workflow_name 필수)
class ExecutionResponse(BaseModel):
    id: str
    workflow_id: str
    workflow_name: Optional[str] = None
    status: str
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    current_node_id: Optional[str] = None
    progress: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    output_path: Optional[str] = None

    class Config:
        from_attributes = True


# openapi: ExecutionListResponse (페이지네이션)
class ExecutionListResponse(BaseModel):
    total: int
    limit: int
    offset: int
    executions: List[ExecutionResponse]


# openapi: LogEntry
class LogEntry(BaseModel):
    id: str
    execution_id: str
    node_id: Optional[str] = None
    level: str
    message: str
    details: Optional[Dict[str, Any]] = {}
    timestamp: datetime

    class Config:
        from_attributes = True


# openapi: LogsResponse (페이지네이션)
class LogsResponse(BaseModel):
    total: int
    limit: int
    offset: int
    logs: List[LogEntry]


# openapi: FileInfo
class FileInfo(BaseModel):
    name: str
    path: str
    size: int
    type: str
    created_at: str


# openapi: FilesResponse
class FilesResponse(BaseModel):
    execution_id: str
    files: List[FileInfo]


# ── Dashboard ──


# openapi: DashboardSummary
class DashboardSummary(BaseModel):
    total_projects: int
    total_workflows: int
    total_executions: int
    success_rate: float
    executions_today: int
    recent_executions: List[ExecutionResponse]


# ── Agent ──


class AgentRunRequest(BaseModel):
    instruction: str
    upload_id: Optional[str] = None  # 파일 첨부 시 업로드 ID 참조


class AgentExecuteRequest(BaseModel):
    params: Dict[str, Any]


class AgentSessionResponse(BaseModel):
    id: str
    user_id: str
    instruction: str
    status: str
    matched_workflow_id: Optional[str] = None
    matched_workflow_name: Optional[str] = None
    extracted_params: Optional[Dict[str, Any]] = None
    confidence: Optional[str] = None
    execution_id: Optional[str] = None
    verification_result: Optional[str] = None
    verification_reasoning: Optional[str] = None
    agent_log: Optional[List[Dict[str, Any]]] = None
    llm_mode: Optional[str] = None
    llm_model: Optional[str] = None
    created_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class AgentSessionListResponse(BaseModel):
    total: int
    limit: int
    offset: int
    sessions: List[AgentSessionResponse]
