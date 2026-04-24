// ============================================================
// src/api/index.ts
// Axios 인스턴스 + 인터셉터 + 인증 API
// ============================================================

import axios from 'axios'
import type {
  LoginRequest, RegisterRequest, TokenResponse,
  DashboardSummary,
  ProjectCreate, ProjectUpdate, ProjectResponse,
  WorkflowCreate, WorkflowUpdate, WorkflowResponse,
  ExecutionResponse, ExecutionListResponse,
  LogsResponse, FilesResponse,
  ExecutionFilterParams, LogFilterParams,
  AgentEvent, AgentSessionResponse, AgentSessionListResponse, AgentVerifyResponse,
} from '@/types/api'

// ── Axios 인스턴스 ──
// 배포 환경: nginx가 /api/ → backend:8000 프록시하므로 baseURL은 빈 문자열(상대경로)
// 로컬 개발: VITE_API_URL=http://localhost:8000 설정 시 직접 호출
// ⚠️ 빈 문자열("")은 falsy이므로 || 대신 조건문 사용

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL !== undefined && import.meta.env.VITE_API_URL !== ''
    ? import.meta.env.VITE_API_URL
    : '',
  headers: {
    'Content-Type': 'application/json',
  },
})

// ── Request 인터셉터: 토큰 자동 주입 ──

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('access_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

// ── Response 인터셉터: 401 → 로그인 리다이렉트, 네트워크 에러 알림 ──

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem('access_token')
      localStorage.removeItem('user')
      window.location.href = '/login'
    }
    // 네트워크 에러 (서버 다운 등) 감지 → 글로벌 토스트
    if (!error.response && error.code === 'ERR_NETWORK') {
      try {
        const { useNotificationStore } = require('@/stores/notifications')
        const notifications = useNotificationStore()
        notifications.error('서버 연결 실패', '백엔드 서버에 연결할 수 없습니다. 네트워크를 확인해주세요.')
      } catch {
        // 스토어 초기화 전이면 무시
      }
    }
    return Promise.reject(error)
  },
)

// ── Auth API ──

export const authApi = {
  login: async (data: LoginRequest): Promise<TokenResponse> => {
    const res = await api.post<TokenResponse>('/api/auth/login', data)
    // 토큰 + 유저 정보 저장
    localStorage.setItem('access_token', res.data.access_token)
    localStorage.setItem('user', JSON.stringify(res.data.user))
    return res.data
  },

  register: async (data: RegisterRequest): Promise<TokenResponse> => {
    const res = await api.post<TokenResponse>('/api/auth/register', data)
    localStorage.setItem('access_token', res.data.access_token)
    localStorage.setItem('user', JSON.stringify(res.data.user))
    return res.data
  },

  getMe: async () => {
    const res = await api.get('/api/auth/me')
    return res.data
  },

  logout: () => {
    localStorage.removeItem('access_token')
    localStorage.removeItem('user')
    window.location.href = '/login'
  },
}

// ── Dashboard API ──

export interface DashboardStats {
  daily_trend: Array<{ date: string; success: number; failed: number; cancelled: number; total: number }>
  status_breakdown: Record<string, number>
  top_workflows: Array<{ name: string; id: string; count: number }>
  running_count: number
  active_schedules: number
  performance: { avg_duration_sec: number; min_duration_sec: number; max_duration_sec: number; sample_count: number }
  slowest_workflows: Array<{ name: string; avg_sec: number; count: number }>
  hourly_distribution: Array<{ hour: number; count: number }>
}

export const dashboardApi = {
  getSummary: async (): Promise<DashboardSummary> => {
    const res = await api.get<DashboardSummary>('/api/dashboard/summary')
    return res.data
  },
  getStats: async (): Promise<DashboardStats> => {
    const res = await api.get<DashboardStats>('/api/dashboard/stats')
    return res.data
  },
}

// ── Projects API ──

export const projectsApi = {
  getAll: async (): Promise<ProjectResponse[]> => {
    const res = await api.get<ProjectResponse[]>('/api/projects')
    return res.data
  },
  create: async (data: ProjectCreate): Promise<ProjectResponse> => {
    const res = await api.post<ProjectResponse>('/api/projects', data)
    return res.data
  },
  update: async (id: string, data: ProjectUpdate): Promise<ProjectResponse> => {
    const res = await api.put<ProjectResponse>(`/api/projects/${id}`, data)
    return res.data
  },
  delete: async (id: string): Promise<void> => {
    await api.delete(`/api/projects/${id}`)
  },
}

// ── Workflows API ──

export const workflowsApi = {
  getByProject: async (projectId: string): Promise<WorkflowResponse[]> => {
    const res = await api.get<WorkflowResponse[]>(`/api/projects/${projectId}/workflows`)
    return res.data
  },
  get: async (workflowId: string): Promise<WorkflowResponse> => {
    const res = await api.get<WorkflowResponse>(`/api/workflows/${workflowId}`)
    return res.data
  },
  create: async (projectId: string, data: WorkflowCreate): Promise<WorkflowResponse> => {
    const res = await api.post<WorkflowResponse>(`/api/projects/${projectId}/workflows`, data)
    return res.data
  },
  update: async (workflowId: string, data: WorkflowUpdate): Promise<WorkflowResponse> => {
    const res = await api.put<WorkflowResponse>(`/api/workflows/${workflowId}`, data)
    return res.data
  },
  delete: async (workflowId: string): Promise<void> => {
    await api.delete(`/api/workflows/${workflowId}`)
  },
  execute: async (workflowId: string): Promise<ExecutionResponse> => {
    const res = await api.post<ExecutionResponse>(`/api/workflows/${workflowId}/execute`)
    return res.data
  },
  clone: async (workflowId: string): Promise<WorkflowResponse> => {
    const res = await api.post<WorkflowResponse>(`/api/workflows/${workflowId}/clone`)
    return res.data
  },
  export: async (workflowId: string): Promise<any> => {
    const res = await api.get(`/api/workflows/${workflowId}/export`)
    return res.data
  },
  import: async (projectId: string, workflowJson: any): Promise<WorkflowResponse> => {
    const res = await api.post<WorkflowResponse>('/api/workflows/import', {
      project_id: projectId,
      workflow_json: workflowJson,
    })
    return res.data
  },
  validate: async (workflowId: string): Promise<{
    valid: boolean
    errors: string[]
    warnings: string[]
    node_count: number
    edge_count: number
  }> => {
    const res = await api.post(`/api/workflows/${workflowId}/validate`)
    return res.data
  },
}

// ── Executions API ──

export const executionsApi = {
  getAll: async (params?: ExecutionFilterParams): Promise<ExecutionListResponse> => {
    const res = await api.get<ExecutionListResponse>('/api/executions', { params })
    return res.data
  },
  get: async (id: string): Promise<ExecutionResponse> => {
    const res = await api.get<ExecutionResponse>(`/api/executions/${id}`)
    return res.data
  },
  getLogs: async (id: string, params?: LogFilterParams): Promise<LogsResponse> => {
    const res = await api.get<LogsResponse>(`/api/executions/${id}/logs`, { params })
    return res.data
  },
  getFiles: async (id: string): Promise<FilesResponse> => {
    const res = await api.get<FilesResponse>(`/api/executions/${id}/files`)
    return res.data
  },
  cancel: async (id: string): Promise<any> => {
    const res = await api.post(`/api/executions/${id}/cancel`)
    return res.data
  },
  rerun: async (id: string): Promise<ExecutionResponse> => {
    const res = await api.post<ExecutionResponse>(`/api/executions/${id}/rerun`)
    return res.data
  },
  bulkDelete: async (ids: string[]): Promise<{ deleted: number }> => {
    const res = await api.post('/api/executions/bulk-delete', { execution_ids: ids })
    return res.data
  },

  /**
   * SSE 스트림으로 실행 상태와 로그를 실시간 수신.
   * onEvent 콜백으로 각 이벤트(status / log / done)를 전달.
   */
  stream: async (
    id: string,
    onEvent: (event: { type: string; [key: string]: any }) => void,
    signal?: AbortSignal,
  ): Promise<void> => {
    const baseURL = import.meta.env.VITE_API_URL !== undefined && import.meta.env.VITE_API_URL !== ''
      ? import.meta.env.VITE_API_URL
      : ''
    const token = localStorage.getItem('access_token')

    const response = await fetch(`${baseURL}/api/executions/${id}/stream`, {
      headers: {
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      signal,
    })

    if (!response.ok) throw new Error(`Stream error: ${response.status}`)

    const reader = response.body!.getReader()
    const decoder = new TextDecoder()
    let buffer = ''

    while (true) {
      const { done, value } = await reader.read()
      if (done) break

      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop() || ''

      for (const line of lines) {
        if (line.startsWith('data: ')) {
          try {
            const event = JSON.parse(line.slice(6))
            onEvent(event)
          } catch (parseErr) {
            console.warn('[SSE] JSON parse error:', line.slice(6, 100), parseErr)
          }
        }
      }
    }
  },
}

// ── Agent API ──

export const agentApi = {
  /**
   * 파일 업로드 — multipart/form-data로 전송, upload_id 반환
   */
  uploadFiles: async (files: File[]): Promise<{ upload_id: string; files: { name: string; size: number; type: string }[] }> => {
    const formData = new FormData()
    files.forEach(f => formData.append('files', f))
    const token = localStorage.getItem('access_token')
    const baseURL = import.meta.env.VITE_API_URL !== undefined && import.meta.env.VITE_API_URL !== ''
      ? import.meta.env.VITE_API_URL
      : ''
    const res = await fetch(`${baseURL}/api/agent/upload`, {
      method: 'POST',
      headers: { ...(token ? { Authorization: `Bearer ${token}` } : {}) },
      body: formData,
    })
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: 'Upload failed' }))
      throw new Error(err.detail)
    }
    return res.json()
  },

  /**
   * SSE 스트림으로 에이전트 실행.
   * onEvent 콜백으로 각 이벤트를 실시간 수신.
   */
  run: async (
    instruction: string,
    onEvent: (event: AgentEvent) => void,
    uploadId?: string,
  ): Promise<void> => {
    const baseURL = import.meta.env.VITE_API_URL !== undefined && import.meta.env.VITE_API_URL !== ''
      ? import.meta.env.VITE_API_URL
      : ''
    const token = localStorage.getItem('access_token')

    const response = await fetch(`${baseURL}/api/agent/run`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify({ instruction, ...(uploadId ? { upload_id: uploadId } : {}) }),
    })

    if (!response.ok) {
      throw new Error(`Agent API error: ${response.status}`)
    }

    const reader = response.body!.getReader()
    const decoder = new TextDecoder()
    let buffer = ''

    while (true) {
      const { done, value } = await reader.read()
      if (done) break

      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop() || ''

      for (const line of lines) {
        if (line.startsWith('data: ')) {
          try {
            const event: AgentEvent = JSON.parse(line.slice(6))
            onEvent(event)
          } catch (parseErr) {
            console.warn('[SSE] JSON parse error:', line.slice(6, 100), parseErr)
          }
        }
      }
    }
  },

  /**
   * Phase 2: 파라미터 확인 후 워크플로우 실행 (SSE 스트림).
   */
  executeSession: async (
    sessionId: string,
    params: Record<string, any>,
    onEvent: (event: AgentEvent) => void,
  ): Promise<void> => {
    const baseURL = import.meta.env.VITE_API_URL !== undefined && import.meta.env.VITE_API_URL !== ''
      ? import.meta.env.VITE_API_URL
      : ''
    const token = localStorage.getItem('access_token')

    const response = await fetch(`${baseURL}/api/agent/sessions/${sessionId}/execute`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify({ params }),
    })

    if (!response.ok) {
      throw new Error(`Agent Execute API error: ${response.status}`)
    }

    const reader = response.body!.getReader()
    const decoder = new TextDecoder()
    let buffer = ''

    while (true) {
      const { done, value } = await reader.read()
      if (done) break

      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop() || ''

      for (const line of lines) {
        if (line.startsWith('data: ')) {
          try {
            const event: AgentEvent = JSON.parse(line.slice(6))
            onEvent(event)
          } catch (parseErr) {
            console.warn('[SSE] JSON parse error:', line.slice(6, 100), parseErr)
          }
        }
      }
    }
  },

  getSessions: async (params?: { limit?: number; offset?: number }): Promise<AgentSessionListResponse> => {
    const res = await api.get<AgentSessionListResponse>('/api/agent/sessions', { params })
    return res.data
  },

  getSession: async (id: string): Promise<AgentSessionResponse> => {
    const res = await api.get<AgentSessionResponse>(`/api/agent/sessions/${id}`)
    return res.data
  },

  verify: async (sessionId: string): Promise<AgentVerifyResponse> => {
    const res = await api.post<AgentVerifyResponse>(`/api/agent/sessions/${sessionId}/verify`)
    return res.data
  },

  /**
   * AI를 사용하여 에디터에 추가할 노드를 생성한다 (하이브리드 모드).
   */
  generateNodes: async (instruction: string, startId: number = 1): Promise<{
    nodes: any[]
    edges: any[]
    plan_name: string
    plan_description: string
    variables: Record<string, any>
  }> => {
    const res = await api.post('/api/agent/generate-nodes', {
      instruction,
      start_id: startId,
    })
    return res.data
  },

  /**
   * 실행 스크린샷 URL을 절대 경로로 변환.
   * 백엔드에서 반환하는 /api/agent/executions/{id}/screenshots/{filename} 경로에
   * baseURL과 인증 토큰을 포함한 완전한 URL을 생성한다.
   */
  getScreenshotUrl: (relativePath: string): string => {
    const baseURL = import.meta.env.VITE_API_URL !== undefined && import.meta.env.VITE_API_URL !== ''
      ? import.meta.env.VITE_API_URL
      : ''
    return `${baseURL}${relativePath}`
  },
}

// ── Schedules API ──

export interface ScheduleResponse {
  id: string
  workflow_id: string
  workflow_name: string | null
  schedule_type: 'once' | 'interval' | 'cron'
  run_at: string | null
  interval_minutes: number | null
  cron_expression: string | null
  max_runs: number | null
  run_count: number
  is_active: boolean
  next_run_at: string | null
  last_run_at: string | null
  created_at: string
  updated_at: string
}

export interface ScheduleCreate {
  workflow_id: string
  schedule_type: 'once' | 'interval' | 'cron'
  run_at?: string
  interval_minutes?: number
  cron_expression?: string
  max_runs?: number
}

export interface ScheduleUpdate {
  is_active?: boolean
  interval_minutes?: number
  cron_expression?: string
  max_runs?: number
}

export const schedulesApi = {
  getAll: async (): Promise<{ schedules: ScheduleResponse[] }> => {
    const res = await api.get<{ schedules: ScheduleResponse[] }>('/api/schedules')
    return res.data
  },
  getStatus: async (): Promise<{ running: boolean; job_count: number; jobs: any[] }> => {
    const res = await api.get('/api/schedules/status')
    return res.data
  },
  create: async (data: ScheduleCreate): Promise<ScheduleResponse> => {
    const res = await api.post<ScheduleResponse>('/api/schedules', data)
    return res.data
  },
  update: async (id: string, data: ScheduleUpdate): Promise<ScheduleResponse> => {
    const res = await api.put<ScheduleResponse>(`/api/schedules/${id}`, data)
    return res.data
  },
  delete: async (id: string): Promise<void> => {
    await api.delete(`/api/schedules/${id}`)
  },
}

// ── Templates API ──

export interface TemplateInfo {
  id: string
  category: string
  name: string
  description: string
  difficulty: string
  estimated_time: string
  tags: string[]
  variables: Record<string, string>
}

export interface TemplateDetail extends TemplateInfo {
  steps: Array<{
    type: string
    label: string
    params: Record<string, any>
    body?: any[]
    body_true?: any[]
    body_false?: any[]
  }>
}

export const templatesApi = {
  getAll: async (category?: string): Promise<{ categories: string[]; templates: TemplateInfo[] }> => {
    const params = category ? { category } : {}
    const res = await api.get('/api/templates', { params })
    return res.data
  },

  getCategories: async (): Promise<{ categories: string[] }> => {
    const res = await api.get('/api/templates/categories')
    return res.data
  },

  getDetail: async (templateId: string): Promise<TemplateDetail> => {
    const res = await api.get(`/api/templates/${templateId}`)
    return res.data
  },

  deploy: async (templateId: string, projectId?: string): Promise<{
    message: string
    workflow_id: string
    project_id: string
    project_name: string
  }> => {
    const params = projectId ? { project_id: projectId } : {}
    const res = await api.post(`/api/templates/${templateId}/deploy`, null, { params })
    return res.data
  },
}

export default api
