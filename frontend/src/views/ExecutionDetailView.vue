<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { executionsApi } from '@/api'
import type { ExecutionResponse, LogEntry, FileInfo } from '@/types/api'

const route = useRoute()
const router = useRouter()
const execId = route.params.executionId as string

const execution = ref<ExecutionResponse | null>(null)
const logs = ref<LogEntry[]>([])
const files = ref<FileInfo[]>([])
const loading = ref(true)
const error = ref<string | null>(null)
const activeTab = ref<'timeline' | 'logs' | 'files'>('timeline')
const expandedNode = ref<string | null>(null)
const cancelling = ref(false)
const rerunning = ref(false)
const logLevelFilter = ref<'all' | 'info' | 'warn' | 'error'>('all')
const previewFile = ref<{ name: string; url: string; type: string } | null>(null)
const previewJson = ref<string | null>(null)
const fileLoadingName = ref<string | null>(null)
const showLiveView = ref(false)
const liveViewUrl = `${window.location.origin}/vnc/vnc.html?autoconnect=true&resize=scale&reconnect=true&reconnect_delay=1000`

function openLiveView() {
  window.open(
    liveViewUrl,
    'rpa-live-view',
    'width=1280,height=800,menubar=no,toolbar=no,location=no,status=no',
  )
}

let pollTimer: ReturnType<typeof setInterval> | null = null
let streamAbort: AbortController | null = null
const isTerminal = (s: string) => ['success', 'failed', 'cancelled'].includes(s)

async function downloadFile(fileName: string) {
  const token = localStorage.getItem('access_token')
  // nginx 프록시 사용 시 상대경로, 로컬 개발 시 VITE_API_URL 직접 지정
  const base = import.meta.env.VITE_API_URL || ''
  const res = await fetch(`${base}/api/executions/${execId}/files/${fileName}`, {
    headers: { Authorization: `Bearer ${token}` },
  })
  if (!res.ok) throw new Error('다운로드 실패')
  const blob = await res.blob()
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = fileName
  a.click()
  URL.revokeObjectURL(url)
}

onMounted(async () => {
  await loadAll()
  // 아직 진행 중이면 SSE 스트림 시작 (폴백: polling)
  if (execution.value && !isTerminal(execution.value.status)) {
    startStream()
  }
})

onUnmounted(() => {
  stopPoll()
  stopStream()
})

function startStream() {
  stopStream()
  streamAbort = new AbortController()
  executionsApi.stream(
    execId,
    (event) => {
      if (event.type === 'status' && execution.value) {
        execution.value = {
          ...execution.value,
          status: event.status,
          started_at: event.started_at,
          finished_at: event.finished_at,
          error_message: event.error_message,
          current_node_id: event.current_node_id,
          progress: event.progress ?? execution.value.progress,
        }
      } else if (event.type === 'log') {
        // 중복 방지: 동일 id 로그가 없으면 추가
        if (!logs.value.some(l => l.id === event.id)) {
          logs.value.push({
            id: event.id,
            node_id: event.node_id,
            level: event.level,
            message: event.message,
            details: event.details,
            timestamp: event.timestamp,
          } as LogEntry)
        }
      } else if (event.type === 'done') {
        // 완료 시 파일 목록 갱신
        executionsApi.getFiles(execId).then(res => { files.value = res.files }).catch(() => {})
      }
    },
    streamAbort.signal,
  ).catch(() => {
    // SSE 실패 시 폴링으로 폴백
    if (!isTerminal(execution.value?.status || '')) {
      startPoll()
    }
  })
}

function stopStream() {
  if (streamAbort) { streamAbort.abort(); streamAbort = null }
}

function startPoll() {
  stopPoll()
  pollTimer = setInterval(async () => {
    await loadAll()
    if (execution.value && isTerminal(execution.value.status)) {
      stopPoll()
    }
  }, 3000)
}

function stopPoll() {
  if (pollTimer) { clearInterval(pollTimer); pollTimer = null }
}

async function loadAll() {
  try {
    // 진행 중이면 로그+파일 동시 조회, 완료 상태면 실행정보만 갱신 후 한 번만 전체 로드
    const exec = await executionsApi.get(execId)
    execution.value = exec

    // 항상 로그·파일 로드 (첫 로드 또는 상태 변경 시)
    const [logsRes, filesRes] = await Promise.all([
      executionsApi.getLogs(execId, { limit: 500 }),
      executionsApi.getFiles(execId),
    ])
    logs.value = logsRes.logs
    files.value = filesRes.files
  } catch (e: any) {
    error.value = e.response?.data?.detail ?? '실행 정보를 불러올 수 없습니다'
  } finally {
    loading.value = false
  }
}

/* ── 타임라인: 로그를 노드별로 그루핑 ── */

interface NodeGroup {
  nodeId: string
  logs: LogEntry[]
  hasError: boolean
  firstTime: string
  lastTime: string
}

const nodeTimeline = computed<NodeGroup[]>(() => {
  const map = new Map<string, LogEntry[]>()
  const order: string[] = []
  for (const log of logs.value) {
    const key = log.node_id ?? '_system'
    if (!map.has(key)) {
      map.set(key, [])
      order.push(key)
    }
    map.get(key)!.push(log)
  }
  return order.map((nodeId) => {
    const nodeLogs = map.get(nodeId)!
    return {
      nodeId,
      logs: nodeLogs,
      hasError: nodeLogs.some((l) => l.level === 'error'),
      firstTime: nodeLogs[0].timestamp,
      lastTime: nodeLogs[nodeLogs.length - 1].timestamp,
    }
  })
})

/* ── 상태 설정 ── */

const statusConfig: Record<string, { label: string; bg: string; text: string; dot: string; ring: string }> = {
  success:   { label: '성공',   bg: 'bg-emerald-50',  text: 'text-emerald-700', dot: 'bg-emerald-500', ring: 'ring-emerald-500/20' },
  failed:    { label: '실패',   bg: 'bg-red-50',      text: 'text-red-700',     dot: 'bg-red-500',     ring: 'ring-red-500/20' },
  running:   { label: '진행 중', bg: 'bg-blue-50',     text: 'text-blue-700',    dot: 'bg-blue-500',    ring: 'ring-blue-500/20' },
  pending:   { label: '대기',   bg: 'bg-amber-50',    text: 'text-amber-700',   dot: 'bg-amber-500',   ring: 'ring-amber-500/20' },
  cancelled: { label: '취소됨', bg: 'bg-gray-100',    text: 'text-gray-600',    dot: 'bg-gray-400',    ring: 'ring-gray-400/20' },
}

function getStatus(s: string) {
  return statusConfig[s] ?? statusConfig.cancelled
}

function formatTime(d: string | null) {
  if (!d) return '-'
  return new Date(d).toLocaleString('ko-KR', {
    month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit', second: '2-digit',
  })
}

function formatTimestamp(d: string) {
  return new Date(d).toLocaleTimeString('ko-KR', {
    hour: '2-digit', minute: '2-digit', second: '2-digit', fractionalSecondDigits: 3,
  })
}

function duration(start: string | null, end: string | null): string {
  if (!start) return '-'
  const s = new Date(start).getTime()
  const e = end ? new Date(end).getTime() : Date.now()
  const diff = Math.max(0, e - s)
  if (diff < 1000) return `${diff}ms`
  const sec = Math.floor(diff / 1000)
  if (sec < 60) return `${sec}초`
  const min = Math.floor(sec / 60)
  return `${min}분 ${sec % 60}초`
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

/* ── 로그 레벨 필터링 ── */
const filteredLogs = computed(() => {
  if (logLevelFilter.value === 'all') return logs.value
  return logs.value.filter(l => l.level === logLevelFilter.value)
})

const filteredTimeline = computed<NodeGroup[]>(() => {
  if (logLevelFilter.value === 'all') return nodeTimeline.value
  return nodeTimeline.value.map(group => ({
    ...group,
    logs: group.logs.filter(l => l.level === logLevelFilter.value),
  })).filter(g => g.logs.length > 0)
})

/* ── 파일 미리보기 ── */
function isImageFile(name: string): boolean {
  return /\.(png|jpg|jpeg|gif|webp|bmp|svg)$/i.test(name)
}

function isJsonFile(name: string): boolean {
  return /\.(json)$/i.test(name)
}

function isTextFile(name: string): boolean {
  return /\.(txt|csv|log|md)$/i.test(name)
}

async function previewFileHandler(fileName: string) {
  const token = localStorage.getItem('access_token')
  const base = import.meta.env.VITE_API_URL || ''
  fileLoadingName.value = fileName

  try {
    const res = await fetch(`${base}/api/executions/${execId}/files/${fileName}`, {
      headers: { Authorization: `Bearer ${token}` },
    })
    if (!res.ok) throw new Error('파일 로드 실패')

    if (isImageFile(fileName)) {
      const blob = await res.blob()
      const url = URL.createObjectURL(blob)
      previewFile.value = { name: fileName, url, type: 'image' }
    } else if (isJsonFile(fileName)) {
      const text = await res.text()
      try {
        previewJson.value = JSON.stringify(JSON.parse(text), null, 2)
      } catch {
        previewJson.value = text
      }
      previewFile.value = { name: fileName, url: '', type: 'json' }
    } else if (isTextFile(fileName)) {
      const text = await res.text()
      previewJson.value = text
      previewFile.value = { name: fileName, url: '', type: 'text' }
    }
  } catch (e: any) {
    error.value = e.message
  } finally {
    fileLoadingName.value = null
  }
}

function closePreview() {
  if (previewFile.value?.url) {
    URL.revokeObjectURL(previewFile.value.url)
  }
  previewFile.value = null
  previewJson.value = null
}

/* ── 에러 해결 제안 ── */
function getErrorSuggestion(msg: string): string {
  if (!msg) return ''
  const lower = msg.toLowerCase()
  if (lower.includes('timeout') || lower.includes('시간 초과'))
    return '셀렉터가 올바른지 확인하세요. 페이지 로딩이 느릴 수 있으니 timeout 값을 늘려보세요.'
  if (lower.includes('selector') || lower.includes('셀렉터'))
    return '대상 요소의 CSS 셀렉터가 변경되었을 수 있습니다. 브라우저 개발자 도구에서 셀렉터를 다시 확인하세요.'
  if (lower.includes('frame') || lower.includes('iframe'))
    return 'iframe 내부 요소 접근 시 먼저 iframe(enter) 노드를 추가하세요.'
  if (lower.includes('navigation') || lower.includes('navigate'))
    return 'URL이 올바른지 확인하고, 페이지 이동 후 충분한 대기 시간을 추가하세요.'
  if (lower.includes('login') || lower.includes('로그인'))
    return '로그인 정보가 올바른지 확인하세요. 보안 인증(CAPTCHA)이 필요할 수 있습니다.'
  if (lower.includes('smtp') || lower.includes('email'))
    return 'SMTP 설정을 확인하세요. 네이버는 POP3/SMTP 설정이 활성화되어야 합니다.'
  return ''
}

function toggleNode(nodeId: string) {
  expandedNode.value = expandedNode.value === nodeId ? null : nodeId
}

async function handleCancel() {
  if (!execution.value) return
  cancelling.value = true
  try {
    await executionsApi.cancel(execId)
    await loadAll()
  } catch (e: any) {
    error.value = e.response?.data?.detail ?? '취소 실패'
  } finally {
    cancelling.value = false
  }
}

async function handleRerun() {
  if (!execution.value) return
  rerunning.value = true
  try {
    const newExec = await executionsApi.rerun(execId)
    router.push(`/executions/${newExec.id}`)
  } catch (e: any) {
    error.value = e.response?.data?.detail ?? '재실행 실패'
  } finally {
    rerunning.value = false
  }
}
</script>

<template>
  <div>
    <!-- Loading -->
    <div v-if="loading" class="flex items-center justify-center h-[calc(100vh-8rem)]">
      <svg class="animate-spin h-8 w-8 text-blue-600" viewBox="0 0 24 24">
        <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4" fill="none" />
        <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
      </svg>
    </div>

    <div v-else-if="error" class="flex items-start gap-3 rounded-xl bg-red-50 border border-red-100 px-4 py-3.5">
      <svg class="w-5 h-5 text-red-500 shrink-0 mt-0.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 9v2m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
      </svg>
      <span class="text-sm text-red-700">{{ error }}</span>
    </div>

    <div v-else-if="execution">
      <!-- Header -->
      <div class="flex items-center gap-2 text-sm text-gray-400 mb-1">
        <button class="hover:text-blue-600 transition-colors" @click="router.push('/executions')">실행 기록</button>
        <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7" />
        </svg>
        <span class="text-gray-600">실행 상세</span>
      </div>

      <!-- Summary card -->
      <div class="bg-white rounded-2xl border border-gray-200 shadow-sm p-5 mt-3 mb-6">
        <div class="flex items-center justify-between">
          <div class="flex items-center gap-4">
            <!-- Status circle -->
            <div :class="[
              'w-12 h-12 rounded-xl flex items-center justify-center ring-4',
              getStatus(execution.status).bg, getStatus(execution.status).ring,
            ]">
              <!-- Success: checkmark icon -->
              <svg v-if="execution.status === 'success'" class="w-6 h-6 text-emerald-600" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" d="M5 13l4 4L19 7" />
              </svg>
              <!-- Failed: X icon -->
              <svg v-else-if="execution.status === 'failed'" class="w-6 h-6 text-red-600" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12" />
              </svg>
              <!-- Running: spinner -->
              <svg v-else-if="execution.status === 'running'" class="animate-spin w-5 h-5 text-blue-600" viewBox="0 0 24 24">
                <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4" fill="none" />
                <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
              </svg>
              <!-- Pending/Cancelled/Other: pause icon -->
              <svg v-else class="w-6 h-6 text-gray-500" fill="currentColor" viewBox="0 0 24 24">
                <rect x="6" y="5" width="4" height="14" rx="1" />
                <rect x="14" y="5" width="4" height="14" rx="1" />
              </svg>
            </div>

            <div>
              <h2 class="text-lg font-bold text-gray-900">{{ execution.workflow_name || '(삭제된 워크플로우)' }}</h2>
              <div class="flex items-center gap-3 mt-1">
                <span :class="[
                  'inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium',
                  getStatus(execution.status).bg, getStatus(execution.status).text,
                ]">
                  <span :class="[
                    'w-1.5 h-1.5 rounded-full',
                    getStatus(execution.status).dot,
                    execution.status === 'running' ? 'animate-pulse' : '',
                  ]" />
                  {{ getStatus(execution.status).label }}
                </span>
                <span class="text-xs text-gray-400">ID: {{ execution.id.slice(0, 8) }}...</span>
              </div>
            </div>
          </div>

          <!-- Actions -->
          <div class="flex items-center gap-2 mr-4">
            <button
              v-if="execution.status === 'running'"
              :disabled="cancelling"
              class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-red-200 bg-red-50 text-xs font-medium text-red-700 hover:bg-red-100 disabled:opacity-50 transition-all"
              @click="handleCancel"
            >
              <svg v-if="cancelling" class="animate-spin w-3 h-3" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4" fill="none"/><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"/></svg>
              <svg v-else class="w-3 h-3" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><rect x="3" y="3" width="18" height="18" rx="2"/></svg>
              {{ cancelling ? '취소 중...' : '실행 중지' }}
            </button>
            <button
              v-if="isTerminal(execution.status)"
              :disabled="rerunning"
              class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-blue-200 bg-blue-50 text-xs font-medium text-blue-700 hover:bg-blue-100 disabled:opacity-50 transition-all"
              @click="handleRerun"
            >
              <svg v-if="rerunning" class="animate-spin w-3 h-3" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4" fill="none"/><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"/></svg>
              <svg v-else class="w-3 h-3" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"/></svg>
              {{ rerunning ? '재실행 중...' : '재실행' }}
            </button>
          </div>

          <!-- Stats -->
          <div class="flex items-center gap-6 text-sm">
            <div class="text-center">
              <p class="text-xs text-gray-400">시작</p>
              <p class="font-medium text-gray-700 mt-0.5">{{ formatTime(execution.started_at) }}</p>
            </div>
            <div class="text-center">
              <p class="text-xs text-gray-400">종료</p>
              <p class="font-medium text-gray-700 mt-0.5">{{ formatTime(execution.finished_at) }}</p>
            </div>
            <div class="text-center">
              <p class="text-xs text-gray-400">소요</p>
              <p :class="[
                'font-semibold mt-0.5 tabular-nums',
                execution.status === 'running' ? 'text-blue-600' : 'text-gray-900',
              ]">
                {{ duration(execution.started_at, execution.finished_at) }}
              </p>
            </div>
          </div>
        </div>

        <!-- Progress bar -->
        <div v-if="execution.progress && execution.progress.total_nodes > 0" class="mt-4">
          <div class="flex items-center justify-between mb-1.5">
            <span class="text-xs font-medium text-gray-600">
              진행률: {{ execution.progress.completed_nodes }} / {{ execution.progress.total_nodes }} 노드
            </span>
            <span class="text-xs font-semibold tabular-nums" :class="execution.status === 'running' ? 'text-blue-600' : 'text-gray-700'">
              {{ Math.round((execution.progress.completed_nodes / execution.progress.total_nodes) * 100) }}%
            </span>
          </div>
          <div class="w-full bg-gray-200 rounded-full h-2 overflow-hidden">
            <div
              class="h-2 rounded-full transition-all duration-500"
              :class="[
                execution.status === 'success' ? 'bg-emerald-500' :
                execution.status === 'failed' ? 'bg-red-500' :
                execution.status === 'cancelled' ? 'bg-gray-400' : 'bg-blue-500',
              ]"
              :style="{ width: Math.round((execution.progress.completed_nodes / execution.progress.total_nodes) * 100) + '%' }"
            />
          </div>
        </div>

        <!-- Live Browser View (실행 중일 때만 표시) -->
        <div v-if="execution.status === 'running'" class="mt-4">
          <div class="flex items-center gap-2">
            <button
              class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200 hover:bg-emerald-100 transition-colors"
              @click="openLiveView()"
            >
              <span class="relative flex h-2 w-2">
                <span class="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"></span>
                <span class="relative inline-flex rounded-full h-2 w-2 bg-emerald-500"></span>
              </span>
              실시간 브라우저 보기
            </button>
            <button
              class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium text-gray-500 border border-gray-200 hover:bg-gray-50 transition-colors"
              @click="showLiveView = !showLiveView"
            >
              <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <rect x="2" y="3" width="20" height="14" rx="2" ry="2"/><line x1="8" y1="21" x2="16" y2="21"/><line x1="12" y1="17" x2="12" y2="21"/>
              </svg>
              {{ showLiveView ? '모니터 숨기기' : '여기에서 보기' }}
            </button>
          </div>

          <!-- Embedded Live View -->
          <div v-if="showLiveView" class="mt-3 rounded-xl overflow-hidden border border-gray-200 shadow-sm">
            <div class="bg-gray-800 px-3 py-1.5 flex items-center justify-between">
              <div class="flex items-center gap-2">
                <span class="relative flex h-2 w-2">
                  <span class="animate-ping absolute inline-flex h-full w-full rounded-full bg-red-400 opacity-75"></span>
                  <span class="relative inline-flex rounded-full h-2 w-2 bg-red-500"></span>
                </span>
                <span class="text-xs font-medium text-gray-300">LIVE - RPA Browser</span>
              </div>
              <button @click="showLiveView = false" class="text-gray-400 hover:text-white transition-colors">
                <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                  <path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12"/>
                </svg>
              </button>
            </div>
            <iframe
              :src="liveViewUrl"
              class="w-full border-0"
              style="height: 600px;"
              allow="clipboard-read; clipboard-write"
            />
          </div>
        </div>

        <!-- Error message -->
        <div v-if="execution.error_message" class="mt-4 rounded-xl bg-red-50 border border-red-100 px-4 py-3">
          <div class="flex items-start gap-2">
            <!-- Error X-circle icon -->
            <svg class="w-4 h-4 text-red-500 shrink-0 mt-0.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
              <circle cx="12" cy="12" r="10" />
              <path stroke-linecap="round" stroke-linejoin="round" d="M15 9l-6 6M9 9l6 6" />
            </svg>
            <div class="flex-1 min-w-0">
              <p v-if="execution.current_node_id" class="text-xs text-red-400 mb-1">
                실패 노드: <code class="font-mono bg-red-100 px-1 rounded">{{ execution.current_node_id.slice(0, 8) }}...</code>
              </p>
              <pre class="text-sm text-red-700 whitespace-pre-wrap break-words font-mono">{{ execution.error_message }}</pre>
              <div v-if="getErrorSuggestion(execution.error_message)" class="mt-2 flex items-start gap-2 bg-amber-50 border border-amber-200 rounded-lg px-3 py-2">
                <svg class="w-4 h-4 text-amber-500 shrink-0 mt-0.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                  <path stroke-linecap="round" stroke-linejoin="round" d="M9.663 17h4.673M12 3v1m6.364 1.636l-.707.707M21 12h-1M4 12H3m3.343-5.657l-.707-.707m2.828 9.9a5 5 0 117.072 0l-.548.547A3.374 3.374 0 0014 18.469V19a2 2 0 11-4 0v-.531c0-.895-.356-1.754-.988-2.386l-.548-.547z" />
                </svg>
                <p class="text-xs text-amber-700">{{ getErrorSuggestion(execution.error_message) }}</p>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- Tabs + Log Filter -->
      <div class="flex items-center justify-between mb-5">
        <div class="flex items-center gap-1 bg-gray-100 rounded-xl p-1 w-fit">
          <button
            v-for="tab in ([
              { key: 'timeline', label: '타임라인', count: filteredTimeline.length },
              { key: 'logs', label: '전체 로그', count: filteredLogs.length },
              { key: 'files', label: '파일', count: files.length },
            ] as const)" :key="tab.key"
            :class="[
              'px-4 py-2 rounded-lg text-xs font-medium transition-all',
              activeTab === tab.key
                ? 'bg-white text-gray-900 shadow-sm'
                : 'text-gray-500 hover:text-gray-700',
            ]"
            @click="activeTab = tab.key"
          >
            {{ tab.label }}
            <span v-if="tab.count > 0" :class="[
              'ml-1.5 px-1.5 py-0.5 rounded-full text-[10px]',
              activeTab === tab.key ? 'bg-gray-900 text-white' : 'bg-gray-200 text-gray-600',
            ]">{{ tab.count }}</span>
          </button>
        </div>

        <!-- Log level filter (타임라인/로그 탭에서만 표시) -->
        <div v-if="activeTab !== 'files'" class="flex items-center gap-1 bg-gray-100 rounded-lg p-0.5">
          <button
            v-for="lv in ([
              { key: 'all', label: '전체', color: 'text-gray-600' },
              { key: 'info', label: 'INFO', color: 'text-blue-600' },
              { key: 'warn', label: 'WARN', color: 'text-amber-600' },
              { key: 'error', label: 'ERROR', color: 'text-red-600' },
            ] as const)" :key="lv.key"
            :class="[
              'px-2.5 py-1 rounded-md text-[10px] font-semibold transition-all',
              logLevelFilter === lv.key
                ? 'bg-white shadow-sm ' + lv.color
                : 'text-gray-400 hover:text-gray-600',
            ]"
            @click="logLevelFilter = lv.key"
          >{{ lv.label }}</button>
        </div>
      </div>

      <!-- Tab: Timeline -->
      <div v-if="activeTab === 'timeline'">
        <div v-if="filteredTimeline.length === 0" class="text-center py-16">
          <p class="text-sm text-gray-400">{{ logLevelFilter === 'all' ? '아직 실행 로그가 없습니다' : `${logLevelFilter.toUpperCase()} 레벨 로그가 없습니다` }}</p>
        </div>

        <div v-else class="relative">
          <!-- Vertical line -->
          <div class="absolute left-[23px] top-2 bottom-2 w-0.5 bg-gray-200" />

          <div v-for="group in filteredTimeline" :key="group.nodeId" class="relative pl-14 pb-6 last:pb-0">
            <!-- Node dot -->
            <div :class="[
              'absolute left-3 top-1 w-5 h-5 rounded-full border-2 border-white shadow-sm flex items-center justify-center',
              group.hasError ? 'bg-red-500' : 'bg-emerald-500',
            ]">
              <!-- Error: exclamation mark SVG -->
              <svg v-if="group.hasError" class="w-2.5 h-2.5 text-white" fill="currentColor" viewBox="0 0 24 24">
                <path d="M12 2C12.5523 2 13 2.44772 13 3V15C13 15.5523 12.5523 16 12 16C11.4477 16 11 15.5523 11 15V3C11 2.44772 11.4477 2 12 2ZM12 18C11.4477 18 11 18.4477 11 19V20C11 20.5523 11.4477 21 12 21C12.5523 21 13 20.5523 13 20V19C13 18.4477 12.5523 18 12 18Z" />
              </svg>
              <!-- Success: small checkmark SVG -->
              <svg v-else class="w-2.5 h-2.5 text-white" fill="none" stroke="currentColor" stroke-width="3" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" d="M5 13l4 4L19 7" />
              </svg>
            </div>

            <!-- Node card -->
            <div
              :class="[
                'bg-white rounded-xl border shadow-sm transition-all cursor-pointer',
                group.hasError ? 'border-red-200 hover:border-red-300' : 'border-gray-200 hover:border-gray-300',
              ]"
              @click="toggleNode(group.nodeId)"
            >
              <!-- Header -->
              <div class="flex items-center justify-between px-4 py-3">
                <div class="flex items-center gap-3">
                  <span :class="[
                    'text-xs font-mono px-2 py-0.5 rounded-md',
                    group.hasError ? 'bg-red-50 text-red-600' : 'bg-gray-100 text-gray-600',
                  ]">
                    {{ group.nodeId === '_system' ? 'SYSTEM' : group.nodeId }}
                  </span>
                  <span class="text-xs text-gray-400">
                    {{ group.logs.length }}건 · {{ formatTimestamp(group.firstTime) }}
                  </span>
                </div>
                <svg :class="[
                  'w-4 h-4 text-gray-400 transition-transform',
                  expandedNode === group.nodeId ? 'rotate-180' : '',
                ]" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 9l-7 7-7-7" />
                </svg>
              </div>

              <!-- Expanded detail -->
              <Transition
                enter-active-class="transition-all duration-200 ease-out"
                enter-from-class="max-h-0 opacity-0"
                enter-to-class="max-h-[2000px] opacity-100"
                leave-active-class="transition-all duration-150 ease-in"
                leave-from-class="max-h-[2000px] opacity-100"
                leave-to-class="max-h-0 opacity-0"
              >
                <div v-if="expandedNode === group.nodeId" class="border-t border-gray-100 overflow-hidden">
                  <div v-for="log in group.logs" :key="log.id" :class="[
                    'flex items-start gap-3 px-4 py-2.5 border-b border-gray-50 last:border-0',
                    log.level === 'error' ? 'bg-red-50/50' : '',
                  ]">
                    <!-- Level indicator: inline SVG icons replacing emoji -->
                    <!-- Info icon -->
                    <svg v-if="log.level === 'info'" class="w-4 h-4 text-blue-500 shrink-0 mt-0.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                      <circle cx="12" cy="12" r="10" />
                      <path stroke-linecap="round" stroke-linejoin="round" d="M12 16v-4M12 8h.01" />
                    </svg>
                    <!-- Warn icon -->
                    <svg v-else-if="log.level === 'warn'" class="w-4 h-4 text-amber-500 shrink-0 mt-0.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                      <path stroke-linecap="round" stroke-linejoin="round" d="M12 9v2m0 4h.01M10.29 3.86l-8.6 14.86A1 1 0 002.54 20h18.92a1 1 0 00.85-1.28l-8.6-14.86a1 1 0 00-1.72 0z" />
                    </svg>
                    <!-- Error icon -->
                    <svg v-else-if="log.level === 'error'" class="w-4 h-4 text-red-500 shrink-0 mt-0.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                      <circle cx="12" cy="12" r="10" />
                      <path stroke-linecap="round" stroke-linejoin="round" d="M15 9l-6 6M9 9l6 6" />
                    </svg>
                    <!-- Default/debug icon -->
                    <svg v-else class="w-4 h-4 text-gray-400 shrink-0 mt-0.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                      <path stroke-linecap="round" stroke-linejoin="round" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5M18.5 2.5a2.121 2.121 0 013 3L12 15l-4 1 1-4 9.5-9.5z" />
                    </svg>

                    <!-- Content -->
                    <div class="flex-1 min-w-0">
                      <div class="flex items-center gap-2">
                        <span :class="[
                          'text-[10px] font-semibold uppercase tracking-wider',
                          log.level === 'info' ? 'text-blue-500' : log.level === 'warn' ? 'text-amber-500' : log.level === 'error' ? 'text-red-500' : 'text-gray-400',
                        ]">{{ log.level }}</span>
                        <span class="text-[10px] text-gray-300 font-mono">{{ formatTimestamp(log.timestamp) }}</span>
                      </div>
                      <p :class="[
                        'text-sm mt-0.5 break-words',
                        log.level === 'error' ? 'text-red-700 font-medium' : 'text-gray-700',
                      ]">{{ log.message }}</p>

                      <!-- Details (input/output data) -->
                      <div v-if="log.details && Object.keys(log.details).length > 0" class="mt-2">
                        <pre class="text-xs text-gray-500 bg-gray-50 rounded-lg p-3 overflow-x-auto font-mono leading-relaxed">{{ JSON.stringify(log.details, null, 2) }}</pre>
                      </div>
                    </div>
                  </div>
                </div>
              </Transition>
            </div>
          </div>
        </div>
      </div>

      <!-- Tab: All Logs -->
      <div v-else-if="activeTab === 'logs'">
        <div v-if="filteredLogs.length === 0" class="text-center py-16">
          <p class="text-sm text-gray-400">{{ logLevelFilter === 'all' ? '로그가 없습니다' : `${logLevelFilter.toUpperCase()} 레벨 로그가 없습니다` }}</p>
        </div>

        <div v-else class="bg-white rounded-2xl border border-gray-200 shadow-sm overflow-hidden">
          <div class="max-h-[60vh] overflow-y-auto">
            <table class="w-full">
              <thead class="sticky top-0 bg-white z-10">
                <tr class="border-b border-gray-100">
                  <th class="px-4 py-3 text-left text-[11px] font-semibold text-gray-400 uppercase tracking-wider w-20">레벨</th>
                  <th class="px-4 py-3 text-left text-[11px] font-semibold text-gray-400 uppercase tracking-wider w-24">시간</th>
                  <th class="px-4 py-3 text-left text-[11px] font-semibold text-gray-400 uppercase tracking-wider w-28">노드</th>
                  <th class="px-4 py-3 text-left text-[11px] font-semibold text-gray-400 uppercase tracking-wider">메시지</th>
                </tr>
              </thead>
              <tbody>
                <tr
                  v-for="log in filteredLogs" :key="log.id"
                  :class="[
                    'border-b border-gray-50 last:border-0',
                    log.level === 'error' ? 'bg-red-50/50' : log.level === 'warn' ? 'bg-amber-50/30' : '',
                  ]"
                >
                  <td class="px-4 py-2.5">
                    <span :class="[
                      'inline-flex items-center gap-1 text-xs font-medium',
                      log.level === 'info' ? 'text-blue-500' : log.level === 'warn' ? 'text-amber-500' : log.level === 'error' ? 'text-red-500' : 'text-gray-400',
                    ]">
                      <!-- Info icon -->
                      <svg v-if="log.level === 'info'" class="w-3.5 h-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                        <circle cx="12" cy="12" r="10" />
                        <path stroke-linecap="round" stroke-linejoin="round" d="M12 16v-4M12 8h.01" />
                      </svg>
                      <!-- Warn icon -->
                      <svg v-else-if="log.level === 'warn'" class="w-3.5 h-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" d="M12 9v2m0 4h.01M10.29 3.86l-8.6 14.86A1 1 0 002.54 20h18.92a1 1 0 00.85-1.28l-8.6-14.86a1 1 0 00-1.72 0z" />
                      </svg>
                      <!-- Error icon -->
                      <svg v-else-if="log.level === 'error'" class="w-3.5 h-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                        <circle cx="12" cy="12" r="10" />
                        <path stroke-linecap="round" stroke-linejoin="round" d="M15 9l-6 6M9 9l6 6" />
                      </svg>
                      <!-- Default/debug icon -->
                      <svg v-else class="w-3.5 h-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5M18.5 2.5a2.121 2.121 0 013 3L12 15l-4 1 1-4 9.5-9.5z" />
                      </svg>
                      {{ log.level }}
                    </span>
                  </td>
                  <td class="px-4 py-2.5 text-xs text-gray-400 font-mono">{{ formatTimestamp(log.timestamp) }}</td>
                  <td class="px-4 py-2.5 text-xs text-gray-500 font-mono">{{ log.node_id ?? '-' }}</td>
                  <td class="px-4 py-2.5">
                    <p :class="[
                      'text-sm break-words',
                      log.level === 'error' ? 'text-red-700 font-medium' : 'text-gray-700',
                    ]">{{ log.message }}</p>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <!-- Tab: Files -->
      <div v-else-if="activeTab === 'files'">
        <div v-if="files.length === 0" class="text-center py-16">
          <div class="w-14 h-14 mx-auto rounded-full bg-gray-100 flex items-center justify-center mb-4">
            <svg class="w-7 h-7 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8" d="M7 21h10a2 2 0 002-2V9.414a1 1 0 00-.293-.707l-5.414-5.414A1 1 0 0012.586 3H7a2 2 0 00-2 2v14a2 2 0 002 2z" />
            </svg>
          </div>
          <p class="text-sm text-gray-400">생성된 파일이 없습니다</p>
        </div>

        <div v-else class="grid grid-cols-1 md:grid-cols-2 gap-3">
          <div
            v-for="file in files" :key="file.name"
            :class="[
              'bg-white rounded-xl border border-gray-200 p-4 hover:shadow-md hover:border-gray-300 transition-all group',
              (isImageFile(file.name) || isJsonFile(file.name) || isTextFile(file.name)) ? 'cursor-pointer' : '',
            ]"
            @click="(isImageFile(file.name) || isJsonFile(file.name) || isTextFile(file.name)) && previewFileHandler(file.name)"
          >
            <div class="flex items-center gap-3">
              <div class="w-10 h-10 rounded-lg bg-indigo-50 flex items-center justify-center shrink-0">
                <!-- Image file icon -->
                <svg v-if="file.type.includes('image') || isImageFile(file.name)" class="w-5 h-5 text-indigo-500" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24">
                  <rect x="3" y="3" width="18" height="18" rx="2" ry="2" />
                  <circle cx="8.5" cy="8.5" r="1.5" />
                  <path d="M21 15l-5-5L5 21" />
                </svg>
                <!-- JSON/clipboard file icon -->
                <svg v-else-if="file.type.includes('json') || isJsonFile(file.name)" class="w-5 h-5 text-indigo-500" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24">
                  <path stroke-linecap="round" stroke-linejoin="round" d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2m-6 9l2 2 4-4" />
                </svg>
                <!-- Spreadsheet/chart file icon -->
                <svg v-else-if="file.type.includes('csv') || file.type.includes('excel')" class="w-5 h-5 text-indigo-500" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24">
                  <path stroke-linecap="round" stroke-linejoin="round" d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" />
                </svg>
                <!-- Default document file icon -->
                <svg v-else class="w-5 h-5 text-indigo-500" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24">
                  <path stroke-linecap="round" stroke-linejoin="round" d="M7 21h10a2 2 0 002-2V9.414a1 1 0 00-.293-.707l-5.414-5.414A1 1 0 0012.586 3H7a2 2 0 00-2 2v14a2 2 0 002 2z" />
                  <path stroke-linecap="round" stroke-linejoin="round" d="M13 3v5a2 2 0 002 2h4" />
                </svg>
              </div>
              <div class="flex-1 min-w-0">
                <p class="text-sm font-medium text-gray-900 truncate">{{ file.name }}</p>
                <div class="flex items-center gap-2 mt-0.5">
                  <p class="text-xs text-gray-400">{{ formatBytes(file.size) }} · {{ file.type }}</p>
                  <span v-if="isImageFile(file.name) || isJsonFile(file.name) || isTextFile(file.name)" class="text-[10px] text-blue-500 font-medium">미리보기</span>
                </div>
              </div>
              <div class="flex items-center gap-1">
                <svg v-if="fileLoadingName === file.name" class="animate-spin w-4 h-4 text-blue-500" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4" fill="none"/><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"/></svg>
                <button
                  @click.stop="downloadFile(file.name)"
                  class="opacity-0 group-hover:opacity-100 p-2 rounded-lg text-blue-600 hover:bg-blue-50 transition-all cursor-pointer"
                  title="다운로드"
                >
                  <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" />
                  </svg>
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- File Preview Modal -->
      <Teleport to="body">
        <Transition
          enter-active-class="transition-opacity duration-200"
          enter-from-class="opacity-0"
          enter-to-class="opacity-100"
          leave-active-class="transition-opacity duration-150"
          leave-from-class="opacity-100"
          leave-to-class="opacity-0"
        >
          <div v-if="previewFile" class="fixed inset-0 z-[100] flex items-center justify-center p-4" @click.self="closePreview">
            <div class="absolute inset-0 bg-black/60" @click="closePreview" />
            <div class="relative bg-white rounded-2xl shadow-2xl max-w-4xl max-h-[90vh] w-full overflow-hidden z-10">
              <!-- Modal header -->
              <div class="flex items-center justify-between px-5 py-3 border-b border-gray-100">
                <div class="flex items-center gap-2">
                  <svg v-if="previewFile.type === 'image'" class="w-4 h-4 text-indigo-500" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                    <rect x="3" y="3" width="18" height="18" rx="2" /><circle cx="8.5" cy="8.5" r="1.5" /><path d="M21 15l-5-5L5 21" />
                  </svg>
                  <svg v-else class="w-4 h-4 text-indigo-500" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2" />
                  </svg>
                  <span class="text-sm font-medium text-gray-900">{{ previewFile.name }}</span>
                </div>
                <div class="flex items-center gap-2">
                  <button @click="downloadFile(previewFile.name)" class="p-1.5 rounded-lg text-gray-400 hover:text-blue-600 hover:bg-blue-50 transition-all" title="다운로드">
                    <svg class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                      <path stroke-linecap="round" stroke-linejoin="round" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" />
                    </svg>
                  </button>
                  <button @click="closePreview" class="p-1.5 rounded-lg text-gray-400 hover:text-gray-700 hover:bg-gray-100 transition-all">
                    <svg class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                      <path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12" />
                    </svg>
                  </button>
                </div>
              </div>
              <!-- Modal body -->
              <div class="overflow-auto max-h-[calc(90vh-4rem)]">
                <!-- Image preview -->
                <div v-if="previewFile.type === 'image'" class="flex items-center justify-center p-4 bg-gray-50">
                  <img :src="previewFile.url" :alt="previewFile.name" class="max-w-full max-h-[75vh] object-contain rounded-lg shadow-md" />
                </div>
                <!-- JSON/Text preview -->
                <div v-else class="p-4">
                  <pre class="text-sm text-gray-700 bg-gray-50 rounded-xl p-4 overflow-auto font-mono leading-relaxed max-h-[75vh]">{{ previewJson }}</pre>
                </div>
              </div>
            </div>
          </div>
        </Transition>
      </Teleport>
    </div>
  </div>
</template>
