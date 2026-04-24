// ============================================================
// src/types/api.ts
// OpenAPI 명세 기반 전체 타입 정의
// ============================================================

// ── Auth ──

export interface LoginRequest {
  email: string
  password: string
}

export interface RegisterRequest {
  email: string
  password: string
  name: string
}

export interface UserResponse {
  id: string
  email: string
  name: string
  role: string
}

export interface TokenResponse {
  access_token: string
  token_type: string
  user: UserResponse
}

// ── Project ──

export interface ProjectCreate {
  name: string
  description?: string
}

export interface ProjectUpdate {
  name?: string
  description?: string
  status?: string
}

export interface ProjectResponse {
  id: string
  name: string
  description: string | null
  status: string
  owner_id: string
  workflows_count: number
  created_at: string
  updated_at: string
}

// ── Workflow ──

export interface WorkflowNode {
  id: string
  type: string
  position: { x: number; y: number }
  data: Record<string, any>
  [key: string]: any
}

export interface WorkflowEdge {
  id: string
  source: string
  target: string
  sourceHandle?: string
  [key: string]: any
}

export interface WorkflowDefinition {
  nodes: WorkflowNode[]
  edges: WorkflowEdge[]
}

export interface WorkflowCreate {
  name: string
  description?: string
  definition: WorkflowDefinition
  variables?: Record<string, any>
}

export interface WorkflowUpdate {
  name?: string
  description?: string
  definition?: WorkflowDefinition
  variables?: Record<string, any>
}

export interface WorkflowResponse {
  id: string
  project_id: string
  name: string
  description: string | null
  definition: Record<string, any>
  variables: Record<string, any>
  created_at: string
  updated_at: string
}

// ── Execution ──

export interface ExecutionResponse {
  id: string
  workflow_id: string
  workflow_name: string | null
  status: 'pending' | 'running' | 'success' | 'failed' | 'cancelled'
  started_at: string | null
  finished_at: string | null
  current_node_id: string | null
  progress: Record<string, any> | null
  error_message: string | null
  output_path: string | null
}

export interface ExecutionListResponse {
  total: number
  limit: number
  offset: number
  executions: ExecutionResponse[]
}

// ── Execution Logs ──

export interface LogEntry {
  id: string
  execution_id: string
  node_id: string | null
  level: 'info' | 'warn' | 'error'
  message: string
  details: Record<string, any> | null
  timestamp: string
}

export interface LogsResponse {
  total: number
  limit: number
  offset: number
  logs: LogEntry[]
}

// ── Execution Files ──

export interface FileInfo {
  name: string
  path: string
  size: number
  type: string
  created_at: string
}

export interface FilesResponse {
  execution_id: string
  files: FileInfo[]
}

// ── Dashboard ──

export interface DashboardSummary {
  total_projects: number
  total_workflows: number
  total_executions: number
  success_rate: number
  executions_today: number
  recent_executions: ExecutionResponse[]
}

// ── API Error ──

export interface ApiError {
  detail: string
}

// ── Pagination Params (프론트 유틸) ──

export interface PaginationParams {
  limit?: number
  offset?: number
}

export interface ExecutionFilterParams extends PaginationParams {
  workflow_id?: string
  status?: ExecutionResponse['status']
}

export interface LogFilterParams extends PaginationParams {
  level?: LogEntry['level']
}

// ── Agent ──

export interface AgentRunRequest {
  instruction: string
}

export type AgentStep =
  | 'analyzing' | 'matching' | 'matched' | 'no_match'
  | 'extracting' | 'extracted' | 'executing' | 'started'
  | 'execution_log' | 'done' | 'error' | 'retry'
  // 워크플로우 자동 생성 단계
  | 'create_offer' | 'creating' | 'create_plan' | 'created' | 'create_failed'
  // 파라미터 확인 단계
  | 'parameters_required'
  // 파일 업로드 단계
  | 'uploading' | 'uploaded'

export interface VariableMetadata {
  name: string
  value: any
  type: 'credential' | 'general'
  is_credential: boolean
  is_password?: boolean
  needs_input: boolean
  prefilled?: boolean
  source?: 'auto_extracted' | 'ai_generated' | 'empty'
}

export interface AgentEvent {
  step: AgentStep
  message: string
  session_id?: string
  workflow_id?: string
  workflow_name?: string
  confidence?: string
  reasoning?: string
  parameters?: Record<string, any>
  execution_id?: string
  // execution_log 이벤트 필드
  log_level?: 'info' | 'warn' | 'error'
  node_id?: string
  // 실시간 스크린샷 (headless 모니터링)
  screenshot_url?: string
  // done 이벤트 필드
  execution_status?: string
  // 워크플로우 생성 이벤트 필드
  plan?: { name: string; description?: string; steps: Array<{ type: string; label: string }> }
  project_id?: string
  // 파라미터 확인 이벤트 필드
  variable_metadata?: VariableMetadata[]
}

export interface AgentSessionResponse {
  id: string
  user_id: string
  instruction: string
  status: string
  action_type: string | null
  matched_workflow_id: string | null
  matched_workflow_name: string | null
  extracted_params: Record<string, any> | null
  confidence: string | null
  execution_id: string | null
  verification_result: string | null
  verification_reasoning: string | null
  agent_log: Record<string, any>[] | null
  llm_mode: string | null
  llm_model: string | null
  created_at: string | null
  finished_at: string | null
}

export interface AgentSessionListResponse {
  total: number
  limit: number
  offset: number
  sessions: AgentSessionResponse[]
}

export interface AgentVerifyResponse {
  verdict: 'success' | 'partial' | 'failed'
  reasoning: string
}

// ── Self-Healing ──

export interface SelfHealingRecord {
  timestamp: string
  original_selector: string
  healed_selector: string
  method: 'rule_based' | 'llm' | 'structural_analysis' | 'cache'
  url: string
}

export interface SelfHealingStats {
  total_heals: number
  history: SelfHealingRecord[]
}

// ── Node Types (전체 목록) ──

export type NodeType =
  // Core (16)
  | 'manual_trigger' | 'url_navigate' | 'click' | 'text_input'
  | 'text_extract' | 'screenshot' | 'wait' | 'file_download'
  | 'file_upload' | 'excel_read' | 'excel_write' | 'csv_read'
  | 'condition' | 'loop' | 'save_json' | 'save_txt' | 'log'
  // Advanced (11)
  | 'keyboard' | 'select_option' | 'hover' | 'scroll'
  | 'iframe' | 'cookie' | 'http_request' | 'js_execute'
  | 'tab_manage' | 'alert_handle' | 'element_exists'
  // Communication (1)
  | 'email_send'

// ── Schedule ──

export interface ScheduleCreate {
  workflow_id: string
  schedule_type: 'once' | 'interval' | 'cron'
  run_at?: string
  interval_minutes?: number
  cron_expression?: string
  max_runs?: number
}

export interface ScheduleResponse {
  id: string
  workflow_id: string
  workflow_name: string | null
  user_id: string
  schedule_type: string
  run_at: string | null
  interval_minutes: number | null
  cron_expression: string | null
  is_active: boolean
  last_run_at: string | null
  next_run_at: string | null
  run_count: number
  max_runs: number | null
  created_at: string
  updated_at: string
}

// ── Template ──

export interface TemplateStep {
  type: string
  label: string
  params: Record<string, any>
}

export interface TemplateResponse {
  id: string
  category: string
  name: string
  description: string
  difficulty: 'beginner' | 'intermediate' | 'advanced'
  estimated_time: string
  tags: string[]
  variables: Record<string, any>
  steps?: TemplateStep[]
}
