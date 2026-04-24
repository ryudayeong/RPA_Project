<script setup lang="ts">
import { ref, reactive, nextTick, onMounted, computed, watch } from 'vue'
import { useRouter } from 'vue-router'
import { agentApi } from '@/api'
import type { AgentEvent, AgentSessionResponse, VariableMetadata } from '@/types/api'

// ── Screenshot Fullscreen State ──
const screenshotFullscreen = ref<string | null>(null)

const router = useRouter()

// ── State ──
const instruction = ref('')
const currentInstruction = ref('')
const isProcessing = ref(false)
const events = ref<AgentEvent[]>([])
const sessions = ref<AgentSessionResponse[]>([])
const currentSessionId = ref<string | null>(null)
const currentExecutionId = ref<string | null>(null)
const isVerifying = ref(false)
const verifyResult = ref<{ verdict: string; reasoning: string } | null>(null)
const errorMessage = ref('')
const chatContainer = ref<HTMLElement | null>(null)
const showHistory = ref(false)
const showLiveView = ref(false)
const liveViewUrl = `${window.location.origin}/vnc/vnc.html?autoconnect=true&resize=scale&reconnect=true&reconnect_delay=1000`

// ── File Attachment State ──
const attachedFiles = ref<File[]>([])
const isUploading = ref(false)
const fileInputRef = ref<HTMLInputElement | null>(null)
const isDragOver = ref(false)

const ALLOWED_EXTENSIONS = ['.xlsx', '.xls', '.csv', '.pdf', '.txt', '.doc', '.docx', '.png', '.jpg', '.jpeg', '.json', '.xml']
const MAX_FILE_SIZE = 10 * 1024 * 1024  // 10MB
const MAX_FILE_COUNT = 5

function addFiles(fileList: FileList | File[]) {
  const newFiles = Array.from(fileList)
  for (const f of newFiles) {
    const ext = '.' + (f.name.split('.').pop() || '').toLowerCase()
    if (!ALLOWED_EXTENSIONS.includes(ext)) {
      errorMessage.value = `허용되지 않는 파일 형식: ${ext}`
      return
    }
    if (f.size > MAX_FILE_SIZE) {
      errorMessage.value = `파일 크기 초과: ${f.name} (${(f.size / 1024 / 1024).toFixed(1)}MB > 10MB)`
      return
    }
  }
  if (attachedFiles.value.length + newFiles.length > MAX_FILE_COUNT) {
    errorMessage.value = `최대 ${MAX_FILE_COUNT}개 파일까지 첨부 가능합니다.`
    return
  }
  errorMessage.value = ''
  attachedFiles.value.push(...newFiles)
}

function removeFile(index: number) {
  attachedFiles.value.splice(index, 1)
}

function handleFileSelect(event: Event) {
  const input = event.target as HTMLInputElement
  if (input.files && input.files.length > 0) {
    addFiles(input.files)
    input.value = ''
  }
}

function handleDragOver(event: DragEvent) {
  event.preventDefault()
  isDragOver.value = true
}

function handleDragLeave() {
  isDragOver.value = false
}

function handleDrop(event: DragEvent) {
  event.preventDefault()
  isDragOver.value = false
  if (event.dataTransfer?.files && event.dataTransfer.files.length > 0) {
    addFiles(event.dataTransfer.files)
  }
}

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return bytes + 'B'
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + 'KB'
  return (bytes / 1024 / 1024).toFixed(1) + 'MB'
}

// ── Parameter Confirmation State (Phase 2) ──
const pendingParams = reactive<Record<string, any>>({})
const paramMetadata = ref<VariableMetadata[]>([])
const awaitingParamConfirmation = ref(false)
const passwordVisible = reactive<Record<string, boolean>>({})

// ── Step Configuration (SVG icon names instead of emojis) ──
const stepConfig: Record<string, { icon: string; color: string; label: string }> = {
  analyzing:     { icon: 'cpu',           color: 'blue',   label: 'AI 분석' },
  matching:      { icon: 'search',        color: 'blue',   label: '매칭 중' },
  matched:       { icon: 'clipboard',     color: 'emerald', label: '매칭 완료' },
  no_match:      { icon: 'alert-triangle', color: 'amber',  label: '매칭 실패' },
  extracting:    { icon: 'settings',      color: 'violet', label: '파라미터' },
  extracted:     { icon: 'sliders',       color: 'violet', label: '추출 완료' },
  executing:     { icon: 'zap',           color: 'amber',  label: '준비 중' },
  started:       { icon: 'play',          color: 'blue',   label: '실행 시작' },
  execution_log: { icon: 'terminal',      color: 'slate',  label: '실행 로그' },
  done:          { icon: 'check-circle',  color: 'emerald', label: '완료' },
  error:         { icon: 'x-circle',      color: 'rose',   label: '오류' },
  create_offer:  { icon: 'lightbulb',     color: 'amber',  label: '생성 제안' },
  creating:      { icon: 'hammer',        color: 'blue',   label: '생성 중' },
  create_plan:   { icon: 'map',           color: 'violet', label: '설계 완료' },
  created:       { icon: 'package',       color: 'emerald', label: '생성 완료' },
  create_failed:        { icon: 'x-circle',      color: 'rose',   label: '생성 실패' },
  parameters_required:  { icon: 'edit',           color: 'amber',  label: '파라미터 확인' },
  uploading:            { icon: 'upload',         color: 'blue',   label: '업로드' },
  uploaded:             { icon: 'check-circle',   color: 'emerald', label: '업로드 완료' },
}

// ── Color Mappings ──
const colorMap: Record<string, { bg: string; border: string; text: string; iconBg: string; dot: string }> = {
  blue:    { bg: 'bg-blue-50/70',   border: 'border-blue-200/60',   text: 'text-blue-800',   iconBg: 'bg-blue-100 text-blue-600',   dot: 'bg-blue-500' },
  emerald: { bg: 'bg-emerald-50/70', border: 'border-emerald-200/60', text: 'text-emerald-800', iconBg: 'bg-emerald-100 text-emerald-600', dot: 'bg-emerald-500' },
  amber:   { bg: 'bg-amber-50/70',  border: 'border-amber-200/60',  text: 'text-amber-800',  iconBg: 'bg-amber-100 text-amber-600',  dot: 'bg-amber-500' },
  violet:  { bg: 'bg-violet-50/70', border: 'border-violet-200/60', text: 'text-violet-800', iconBg: 'bg-violet-100 text-violet-600', dot: 'bg-violet-500' },
  slate:   { bg: 'bg-slate-50/70',  border: 'border-slate-200/60',  text: 'text-slate-700',  iconBg: 'bg-slate-100 text-slate-500',  dot: 'bg-slate-400' },
  rose:    { bg: 'bg-rose-50/70',   border: 'border-rose-200/60',   text: 'text-rose-800',   iconBg: 'bg-rose-100 text-rose-600',    dot: 'bg-rose-500' },
  gray:    { bg: 'bg-gray-50/70',   border: 'border-gray-200/60',   text: 'text-gray-700',   iconBg: 'bg-gray-100 text-gray-500',    dot: 'bg-gray-400' },
}

function getStepColors(step: string) {
  const c = stepConfig[step]?.color || 'gray'
  return colorMap[c] || colorMap.gray
}

function getStepLabel(step: string): string {
  return stepConfig[step]?.label || step
}

function getStepIconName(step: string): string {
  return stepConfig[step]?.icon || 'info'
}

// ── Computed: active session has completion ──
const hasCompleted = computed(() => events.value.some(e => e.step === 'done'))

// ── Computed: credential validation (빈 자격증명 필드가 있으면 실행 차단) ──
const hasEmptyCredentials = computed(() => {
  return paramMetadata.value.some(
    meta => meta.is_credential && !pendingParams[meta.name]
  )
})

// ── Computed: parameter fill rate (진행률) ──
const paramFillProgress = computed(() => {
  const total = paramMetadata.value.length
  if (total === 0) return { filled: 0, total: 0, percent: 0 }
  const filled = paramMetadata.value.filter(meta => !!pendingParams[meta.name]).length
  return { filled, total, percent: Math.round((filled / total) * 100) }
})

// ── Computed: grouped parameters (credentials first, then general) ──
const credentialParams = computed(() =>
  paramMetadata.value.filter(m => m.is_credential)
)
const generalParams = computed(() =>
  paramMetadata.value.filter(m => !m.is_credential)
)

// ── Example Workflows ──
const exampleWorkflows = [
  { label: '네이버 메일 발송', description: '네이버 로그인 후 메일 작성 및 발송', instruction: '네이버에 로그인하고 test@example.com으로 테스트 메일을 보내줘', icon: 'mail' },
  { label: '쿠팡 상품 분석', description: '인기 상품 정보를 엑셀로 정리', instruction: '쿠팡에서 사료 20위까지 엑셀로 정리해줘', icon: 'cart' },
  { label: '네이버 뉴스 수집', description: '최신 뉴스 헤드라인을 수집하여 정리', instruction: '네이버 뉴스 헤드라인 10개 수집해줘', icon: 'newspaper' },
  { label: '웹페이지 스크린샷', description: '특정 사이트 화면을 캡처하여 저장', instruction: '구글 메인 페이지 스크린샷 찍어줘', icon: 'camera' },
]

// ── Suggestion Chips (동적 추천 질문) ──
const suggestionChips = computed(() => {
  // 처리 중이면 비표시
  if (isProcessing.value) return []
  // 이벤트 없으면 비표시 (빈 상태에서는 exampleWorkflows 카드가 표시됨)
  if (events.value.length === 0) return []

  const lastEvent = events.value[events.value.length - 1]
  const chips: { label: string; instruction: string }[] = []

  if (lastEvent?.step === 'done' && lastEvent.execution_status === 'success') {
    chips.push(
      { label: '결과를 메일로 전송', instruction: '방금 실행한 결과를 이메일로 보내줘' },
      { label: '다른 사이트에서 반복', instruction: '같은 작업을 다른 사이트에서 해줘' },
      { label: '결과를 엑셀로 저장', instruction: '수집한 데이터를 엑셀 파일로 저장해줘' },
    )
  } else if (lastEvent?.step === 'done' && lastEvent.execution_status === 'failed') {
    chips.push(
      { label: '다시 시도', instruction: currentInstruction.value || '이전 작업을 다시 실행해줘' },
      { label: '다른 방법으로 시도', instruction: '다른 방식으로 같은 작업을 해줘' },
    )
  } else if (lastEvent?.step === 'error' || lastEvent?.step === 'create_failed') {
    chips.push(
      { label: '더 구체적으로 지시', instruction: '' },
      { label: '간단한 작업부터', instruction: '구글 메인 페이지 스크린샷 찍어줘' },
    )
  }

  return chips
})

function applySuggestion(chip: { label: string; instruction: string }) {
  if (chip.instruction) {
    instruction.value = chip.instruction
    handleSubmit()
  }
}

// ── Auto-focus on first empty credential field ──
watch(awaitingParamConfirmation, (val) => {
  if (val) {
    nextTick(() => {
      // 첫 번째 빈 필드 (자격증명 우선)
      const firstEmpty = paramMetadata.value.find(
        meta => !pendingParams[meta.name]
      )
      if (firstEmpty) {
        const el = document.querySelector(`[data-param-name="${firstEmpty.name}"]`) as HTMLInputElement
        el?.focus()
      }
    })
  }
})

// ── Password visibility toggle ──
function togglePasswordVisibility(name: string) {
  passwordVisible[name] = !passwordVisible[name]
}

function getInputType(meta: VariableMetadata): string {
  if (meta.is_password) {
    return passwordVisible[meta.name] ? 'text' : 'password'
  }
  return 'text'
}

// ── Helper text for field types ──
function getFieldHelperText(meta: VariableMetadata): string {
  if (meta.source === 'auto_extracted') return '지시문에서 자동으로 추출된 값입니다'
  if (meta.source === 'ai_generated' && !meta.is_credential) return 'AI가 생성한 값입니다. 필요시 수정하세요'
  const name = meta.name.toLowerCase()
  if (/password|passwd|pw|비밀번호|패스워드|secret/.test(name)) return '비밀번호를 입력하세요'
  if (/id|user_?id|user_?name|아이디|계정|account|login/.test(name)) return '아이디를 입력하세요'
  if (/recipient|receiver|받는|수신|to_?email/.test(name)) return '수신자 이메일을 입력하세요'
  if (/email|이메일/.test(name)) return '이메일 주소를 입력하세요'
  if (/subject|제목/.test(name)) return '제목을 입력하세요'
  if (/body|본문|content|내용/.test(name)) return '내용을 입력하세요'
  if (meta.is_credential) return '자격증명 값을 입력하세요'
  return ''
}

// ── Source badge info ──
function getSourceBadge(meta: VariableMetadata): { label: string; class: string } | null {
  if (meta.source === 'auto_extracted') {
    return { label: '자동추출', class: 'bg-emerald-100 text-emerald-600 border-emerald-200' }
  }
  if (meta.source === 'ai_generated' && !meta.is_credential) {
    return { label: 'AI 생성', class: 'bg-blue-100 text-blue-600 border-blue-200' }
  }
  return null
}

// ── Enter key in form submits ──
function handleParamKeydown(e: KeyboardEvent) {
  if (e.key === 'Enter' && !hasEmptyCredentials.value) {
    e.preventDefault()
    handleExecuteWithParams()
  }
}

// ── Actions ──
async function handleSubmit() {
  if (!instruction.value.trim() || isProcessing.value) return

  const userInstruction = instruction.value.trim()
  currentInstruction.value = userInstruction
  instruction.value = ''
  events.value = []
  currentSessionId.value = null
  currentExecutionId.value = null
  verifyResult.value = null
  errorMessage.value = ''
  isProcessing.value = true
  showHistory.value = false
  awaitingParamConfirmation.value = false
  paramMetadata.value = []
  Object.keys(pendingParams).forEach(k => delete pendingParams[k])
  Object.keys(passwordVisible).forEach(k => delete passwordVisible[k])

  // 파일 첨부 처리: 먼저 업로드 → upload_id 획득
  let uploadId: string | undefined
  if (attachedFiles.value.length > 0) {
    try {
      isUploading.value = true
      events.value.push({
        step: 'uploading',
        message: `파일 ${attachedFiles.value.length}개 업로드 중...`,
      } as AgentEvent)
      const uploadResult = await agentApi.uploadFiles(attachedFiles.value)
      uploadId = uploadResult.upload_id
      events.value.push({
        step: 'uploaded',
        message: `파일 업로드 완료: ${uploadResult.files.map(f => f.name).join(', ')}`,
      } as AgentEvent)
    } catch (e: any) {
      errorMessage.value = e.message || '파일 업로드 실패'
      isProcessing.value = false
      isUploading.value = false
      return
    } finally {
      isUploading.value = false
    }
  }
  attachedFiles.value = []

  const maxRetries = 2
  let attempt = 0

  while (attempt <= maxRetries) {
    try {
      if (attempt > 0) {
        events.value.push({
          step: 'retry',
          message: `재연결 시도 중... (${attempt + 1}/${maxRetries + 1})`,
        } as AgentEvent)
      }
      await agentApi.run(userInstruction, (event: AgentEvent) => {
        events.value.push(event)

        if (event.session_id) {
          currentSessionId.value = event.session_id
        }
        if (event.execution_id) {
          currentExecutionId.value = event.execution_id
        }

        // Phase 1 종료: 파라미터 확인 요청
        if (event.step === 'parameters_required') {
          awaitingParamConfirmation.value = true
          if (event.variable_metadata) {
            paramMetadata.value = event.variable_metadata
          }
          if (event.parameters) {
            Object.keys(pendingParams).forEach(k => delete pendingParams[k])
            Object.assign(pendingParams, event.parameters)
          }
        }

        nextTick(() => {
          chatContainer.value?.scrollTo({
            top: chatContainer.value.scrollHeight,
            behavior: 'smooth',
          })
        })
      }, uploadId)
      break
    } catch (e: any) {
      attempt++
      if (attempt > maxRetries) {
        errorMessage.value = e.message || '에이전트 실행 중 오류가 발생했습니다. 네트워크 연결을 확인해 주세요.'
      } else {
        await new Promise(r => setTimeout(r, 2000))
      }
    }
  }

  isProcessing.value = false
  loadSessions()
}

async function submitExample(text: string) {
  instruction.value = text
  await handleSubmit()
}

async function handleVerify() {
  if (!currentSessionId.value || isVerifying.value) return
  isVerifying.value = true
  try {
    const result = await agentApi.verify(currentSessionId.value)
    verifyResult.value = result
  } catch (e: any) {
    verifyResult.value = { verdict: 'failed', reasoning: e.message || '검증 실패' }
  } finally {
    isVerifying.value = false
  }
}

async function handleExecuteWithParams() {
  if (!currentSessionId.value || isProcessing.value) return
  awaitingParamConfirmation.value = false
  isProcessing.value = true

  const maxRetries = 2
  let attempt = 0

  while (attempt <= maxRetries) {
    try {
      if (attempt > 0) {
        events.value.push({
          step: 'retry',
          message: `재연결 시도 중... (${attempt + 1}/${maxRetries + 1})`,
        } as AgentEvent)
      }
      await agentApi.executeSession(currentSessionId.value, { ...pendingParams }, (event: AgentEvent) => {
        events.value.push(event)

        if (event.execution_id) {
          currentExecutionId.value = event.execution_id
        }

        nextTick(() => {
          chatContainer.value?.scrollTo({
            top: chatContainer.value.scrollHeight,
            behavior: 'smooth',
          })
        })
      })
      break
    } catch (e: any) {
      attempt++
      if (attempt > maxRetries) {
        errorMessage.value = e.message || '실행 중 오류가 발생했습니다.'
      } else {
        await new Promise(r => setTimeout(r, 2000))
      }
    }
  }

  isProcessing.value = false
  loadSessions()
}

function goToExecution(id: string) {
  router.push(`/executions/${id}`)
}

function goToWorkflow(id: string) {
  router.push(`/workflows/${id}/editor`)
}

function openLiveView() {
  window.open(
    liveViewUrl,
    'rpa-live-view',
    'width=1280,height=800,menubar=no,toolbar=no,location=no,status=no',
  )
}

function toggleLiveView() {
  showLiveView.value = !showLiveView.value
}

async function loadSessions() {
  try {
    const data = await agentApi.getSessions({ limit: 10 })
    sessions.value = data.sessions
  } catch {
    // silent
  }
}

function loadSession(session: AgentSessionResponse) {
  currentSessionId.value = session.id
  currentExecutionId.value = session.execution_id
  currentInstruction.value = session.instruction || ''
  verifyResult.value = session.verification_result
    ? { verdict: session.verification_result, reasoning: session.verification_reasoning || '' }
    : null

  events.value = (session.agent_log || []).map((log) => ({
    step: log.step,
    message: log.message,
    ...log.data,
  })) as AgentEvent[]

  // parameters_required 세션 복원: 파라미터 확인 폼 재표시
  if (session.status === 'parameters_required') {
    awaitingParamConfirmation.value = true
    Object.keys(pendingParams).forEach(k => delete pendingParams[k])
    if (session.extracted_params) {
      Object.assign(pendingParams, session.extracted_params)
    }
    // 이벤트에서 variable_metadata 복원
    const paramEvent = events.value.find(e => e.step === 'parameters_required')
    if (paramEvent?.variable_metadata) {
      paramMetadata.value = paramEvent.variable_metadata
    } else if (session.extracted_params) {
      // variable_metadata가 로그에 없으면 extracted_params에서 기본 메타데이터 생성
      paramMetadata.value = Object.entries(session.extracted_params).map(([name, value]) => {
        const isCredential = /password|passwd|pw|비밀번호|패스워드|secret|id|user_?id|user_?name|아이디|계정|account|login|email|이메일/i.test(name)
        return {
          name,
          value: value as any,
          type: isCredential ? 'credential' as const : 'general' as const,
          is_credential: isCredential,
          needs_input: value === '' || value === null || isCredential,
        }
      })
    }
  } else {
    awaitingParamConfirmation.value = false
    paramMetadata.value = []
    Object.keys(pendingParams).forEach(k => delete pendingParams[k])
  }

  showHistory.value = false
}

function handleKeydown(e: KeyboardEvent) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    handleSubmit()
  }
}

function getLogLevelStyle(level?: string): string {
  switch (level) {
    case 'error': return 'bg-rose-100 text-rose-700 border-rose-200'
    case 'warn':  return 'bg-amber-100 text-amber-700 border-amber-200'
    default:      return 'bg-blue-100 text-blue-700 border-blue-200'
  }
}

function getActionBadge(session: AgentSessionResponse): string {
  if (session.action_type === 'create') return 'CREATE'
  if (session.action_type === 'match') return 'MATCH'
  return ''
}

function formatTimestamp(ts: string | null): string {
  if (!ts) return ''
  const d = new Date(ts)
  const now = new Date()
  const diff = now.getTime() - d.getTime()
  const mins = Math.floor(diff / 60000)
  if (mins < 1) return '방금 전'
  if (mins < 60) return `${mins}분 전`
  const hours = Math.floor(mins / 60)
  if (hours < 24) return `${hours}시간 전`
  const days = Math.floor(hours / 24)
  return `${days}일 전`
}

function clearSession() {
  events.value = []
  currentInstruction.value = ''
  currentSessionId.value = null
  currentExecutionId.value = null
  verifyResult.value = null
  errorMessage.value = ''
  awaitingParamConfirmation.value = false
  paramMetadata.value = []
  Object.keys(pendingParams).forEach(k => delete pendingParams[k])
  Object.keys(passwordVisible).forEach(k => delete passwordVisible[k])
  screenshotFullscreen.value = null
}

// ── Screenshot Helpers ──
function getScreenshotFullUrl(relativePath: string): string {
  return agentApi.getScreenshotUrl(relativePath)
}

function openScreenshotFullscreen(url: string) {
  screenshotFullscreen.value = getScreenshotFullUrl(url)
}

function closeScreenshotFullscreen() {
  screenshotFullscreen.value = null
}

// 최신 스크린샷 (실시간 모니터링용 — 템플릿에서 참조)
const latestScreenshot = computed(() => {
  for (let i = events.value.length - 1; i >= 0; i--) {
    if (events.value[i].screenshot_url) {
      return events.value[i].screenshot_url
    }
  }
  return null
})
void latestScreenshot

onMounted(loadSessions)
</script>

<template>
  <div class="flex flex-col h-[calc(100vh-7rem)] max-w-5xl mx-auto">

    <!-- ═══════ Top Bar ═══════ -->
    <div class="flex items-center justify-between pb-4 border-b border-slate-200/80 mb-0">
      <div class="flex items-center gap-3">
        <!-- Agent Icon -->
        <div class="w-9 h-9 rounded-lg bg-gradient-to-br from-blue-600 to-indigo-600 flex items-center justify-center shadow-sm">
          <svg class="w-5 h-5 text-white" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
            <path d="M12 2a4 4 0 0 1 4 4v2a4 4 0 0 1-8 0V6a4 4 0 0 1 4-4z"/>
            <path d="M16 14H8a4 4 0 0 0-4 4v2h16v-2a4 4 0 0 0-4-4z"/>
            <circle cx="9" cy="7" r="0.5" fill="currentColor" stroke="none"/>
            <circle cx="15" cy="7" r="0.5" fill="currentColor" stroke="none"/>
          </svg>
        </div>
        <div>
          <h2 class="text-sm font-semibold text-slate-800 tracking-tight">RPA Command Center</h2>
          <p class="text-[11px] text-slate-400 font-medium">Intelligent Workflow Automation</p>
        </div>
      </div>
      <div class="flex items-center gap-2">
        <!-- Session History Toggle -->
        <button
          v-if="sessions.length > 0"
          class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium transition-all duration-150"
          :class="showHistory
            ? 'bg-slate-800 text-white shadow-sm'
            : 'bg-slate-100 text-slate-600 hover:bg-slate-200'"
          @click="showHistory = !showHistory"
        >
          <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <circle cx="12" cy="12" r="10"/>
            <polyline points="12 6 12 12 16 14"/>
          </svg>
          History
        </button>
        <!-- Clear Session -->
        <button
          v-if="events.length > 0 && !isProcessing"
          class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium bg-slate-100 text-slate-600 hover:bg-slate-200 transition-all duration-150"
          @click="clearSession"
        >
          <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M3 6h18"/>
            <path d="M8 6V4h8v2"/>
            <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6"/>
          </svg>
          Clear
        </button>
      </div>
    </div>

    <!-- ═══════ Session History Drawer ═══════ -->
    <Transition
      enter-active-class="transition-all duration-200 ease-out"
      enter-from-class="opacity-0 -translate-y-2 max-h-0"
      enter-to-class="opacity-100 translate-y-0 max-h-60"
      leave-active-class="transition-all duration-150 ease-in"
      leave-from-class="opacity-100 translate-y-0 max-h-60"
      leave-to-class="opacity-0 -translate-y-2 max-h-0"
    >
      <div v-if="showHistory && sessions.length > 0" class="overflow-hidden border-b border-slate-200/80">
        <div class="py-3 space-y-1.5 max-h-56 overflow-y-auto">
          <button
            v-for="s in sessions"
            :key="s.id"
            class="w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-left hover:bg-slate-50 transition-colors group"
            @click="loadSession(s)"
          >
            <div class="w-8 h-8 rounded-md bg-slate-100 flex items-center justify-center shrink-0 group-hover:bg-slate-200 transition-colors">
              <svg class="w-4 h-4 text-slate-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <polyline points="9 18 15 12 9 6"/>
              </svg>
            </div>
            <div class="flex-1 min-w-0">
              <div class="flex items-center gap-2">
                <p class="text-sm font-medium text-slate-700 truncate">{{ s.instruction }}</p>
                <span
                  v-if="getActionBadge(s)"
                  class="shrink-0 px-1.5 py-0.5 rounded text-[9px] font-bold tracking-wider uppercase"
                  :class="s.action_type === 'create'
                    ? 'bg-violet-100 text-violet-600 border border-violet-200'
                    : 'bg-blue-100 text-blue-600 border border-blue-200'"
                >
                  {{ getActionBadge(s) }}
                </span>
              </div>
              <div class="flex items-center gap-2 mt-0.5">
                <span class="text-[10px] font-mono text-slate-400">{{ s.status }}</span>
                <span v-if="s.created_at" class="text-[10px] text-slate-300">{{ formatTimestamp(s.created_at) }}</span>
              </div>
            </div>
          </button>
        </div>
      </div>
    </Transition>

    <!-- ═══════ Main Event Stream ═══════ -->
    <div ref="chatContainer" class="flex-1 overflow-y-auto pt-4 pb-4 scroll-smooth">

      <!-- ─── Empty State ─── -->
      <div v-if="events.length === 0 && !isProcessing" class="flex flex-col items-center justify-center h-full">
        <div class="text-center max-w-md">
          <!-- Illustration: Automation Circuit -->
          <div class="mx-auto w-20 h-20 rounded-2xl bg-gradient-to-br from-slate-100 to-slate-50 border border-slate-200/80 flex items-center justify-center mb-6 shadow-sm">
            <svg class="w-10 h-10 text-slate-400" viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
              <rect x="8" y="8" width="12" height="12" rx="2"/>
              <rect x="28" y="8" width="12" height="12" rx="2"/>
              <rect x="18" y="28" width="12" height="12" rx="2"/>
              <line x1="20" y1="14" x2="28" y2="14"/>
              <line x1="24" y1="28" x2="24" y2="20"/>
              <line x1="24" y1="20" x2="34" y2="20"/>
              <line x1="14" y1="20" x2="24" y2="20"/>
              <circle cx="24" cy="20" r="2" fill="currentColor" stroke="none" opacity="0.3"/>
            </svg>
          </div>
          <h3 class="text-base font-semibold text-slate-700 mb-1">Workflow Automation Agent</h3>
          <p class="text-sm text-slate-400 mb-8 leading-relaxed">
            자연어로 지시하면 AI가 워크플로우를 자동으로 매칭하거나 생성하여 실행합니다.
          </p>

          <!-- Example Workflow Cards -->
          <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <button
              v-for="ex in exampleWorkflows"
              :key="ex.label"
              class="group text-left p-4 rounded-xl border border-slate-200/80 bg-white hover:border-blue-300 hover:shadow-md hover:shadow-blue-500/5 transition-all duration-200"
              @click="submitExample(ex.instruction)"
            >
              <div class="w-8 h-8 rounded-lg bg-slate-100 group-hover:bg-blue-50 flex items-center justify-center mb-3 transition-colors">
                <!-- Mail Icon -->
                <svg v-if="ex.icon === 'mail'" class="w-4 h-4 text-slate-400 group-hover:text-blue-500 transition-colors" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                  <path d="M4 4h16c1.1 0 2 .9 2 2v12c0 1.1-.9 2-2 2H4c-1.1 0-2-.9-2-2V6c0-1.1.9-2 2-2z"/>
                  <polyline points="22,6 12,13 2,6"/>
                </svg>
                <!-- Newspaper Icon -->
                <svg v-if="ex.icon === 'newspaper'" class="w-4 h-4 text-slate-400 group-hover:text-blue-500 transition-colors" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                  <path d="M4 22h16a2 2 0 0 0 2-2V4a2 2 0 0 0-2-2H8a2 2 0 0 0-2 2v16a2 2 0 0 1-2 2zm0 0a2 2 0 0 1-2-2v-9c0-1.1.9-2 2-2h2"/>
                  <line x1="10" y1="6" x2="18" y2="6"/>
                  <line x1="10" y1="10" x2="18" y2="10"/>
                  <line x1="10" y1="14" x2="14" y2="14"/>
                </svg>
                <!-- Cart Icon -->
                <svg v-if="ex.icon === 'cart'" class="w-4 h-4 text-slate-400 group-hover:text-blue-500 transition-colors" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                  <circle cx="9" cy="21" r="1"/><circle cx="20" cy="21" r="1"/>
                  <path d="M1 1h4l2.68 13.39a2 2 0 0 0 2 1.61h9.72a2 2 0 0 0 2-1.61L23 6H6"/>
                </svg>
                <!-- Camera Icon -->
                <svg v-if="ex.icon === 'camera'" class="w-4 h-4 text-slate-400 group-hover:text-blue-500 transition-colors" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                  <path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"/>
                  <circle cx="12" cy="13" r="4"/>
                </svg>
              </div>
              <p class="text-xs font-semibold text-slate-700 mb-0.5">{{ ex.label }}</p>
              <p class="text-[11px] text-slate-400 leading-relaxed">{{ ex.description }}</p>
            </button>
          </div>
        </div>
      </div>

      <!-- ─── Event Timeline ─── -->
      <div v-if="events.length > 0 || isProcessing" class="space-y-0">

        <!-- User Instruction Banner -->
        <div v-if="currentInstruction" class="flex gap-4 items-start relative mb-0">
          <div class="flex flex-col items-center shrink-0" style="width: 36px;">
            <div class="w-9 h-9 rounded-lg flex items-center justify-center shrink-0 bg-slate-800 text-white">
              <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/>
                <circle cx="12" cy="7" r="4"/>
              </svg>
            </div>
            <div v-if="events.length > 0 || isProcessing" class="w-px flex-1 min-h-[12px] bg-slate-400" style="opacity: 0.2;"/>
          </div>
          <div class="flex-1 pb-4 min-w-0">
            <div class="flex items-center gap-2 mb-1.5">
              <span class="inline-flex items-center px-2 py-0.5 rounded text-[10px] font-bold uppercase tracking-wider bg-slate-100 text-slate-500">
                MY INSTRUCTION
              </span>
            </div>
            <div class="px-4 py-3 rounded-lg border bg-slate-50/70 border-slate-200/60 text-sm leading-relaxed text-slate-800">
              <p class="font-medium">{{ currentInstruction }}</p>
            </div>
          </div>
        </div>

        <div
          v-for="(event, idx) in events"
          :key="idx"
          class="agent-event-row flex gap-4 items-start relative"
        >
          <!-- Timeline connector -->
          <div class="flex flex-col items-center shrink-0" style="width: 36px;">
            <div
              class="w-9 h-9 rounded-lg flex items-center justify-center shrink-0 transition-colors"
              :class="getStepColors(event.step).iconBg"
            >
              <!-- cpu / analyzing -->
              <svg v-if="getStepIconName(event.step) === 'cpu'" class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <rect x="4" y="4" width="16" height="16" rx="2"/>
                <rect x="9" y="9" width="6" height="6"/>
                <line x1="9" y1="1" x2="9" y2="4"/><line x1="15" y1="1" x2="15" y2="4"/>
                <line x1="9" y1="20" x2="9" y2="23"/><line x1="15" y1="20" x2="15" y2="23"/>
                <line x1="20" y1="9" x2="23" y2="9"/><line x1="20" y1="14" x2="23" y2="14"/>
                <line x1="1" y1="9" x2="4" y2="9"/><line x1="1" y1="14" x2="4" y2="14"/>
              </svg>
              <!-- search -->
              <svg v-else-if="getStepIconName(event.step) === 'search'" class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/>
              </svg>
              <!-- clipboard -->
              <svg v-else-if="getStepIconName(event.step) === 'clipboard'" class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2"/>
                <rect x="8" y="2" width="8" height="4" rx="1"/>
                <path d="M9 14l2 2 4-4"/>
              </svg>
              <!-- alert-triangle -->
              <svg v-else-if="getStepIconName(event.step) === 'alert-triangle'" class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/>
                <line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/>
              </svg>
              <!-- settings -->
              <svg v-else-if="getStepIconName(event.step) === 'settings'" class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <circle cx="12" cy="12" r="3"/>
                <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.68a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>
              </svg>
              <!-- sliders -->
              <svg v-else-if="getStepIconName(event.step) === 'sliders'" class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <line x1="4" y1="21" x2="4" y2="14"/><line x1="4" y1="10" x2="4" y2="3"/>
                <line x1="12" y1="21" x2="12" y2="12"/><line x1="12" y1="8" x2="12" y2="3"/>
                <line x1="20" y1="21" x2="20" y2="16"/><line x1="20" y1="12" x2="20" y2="3"/>
                <line x1="1" y1="14" x2="7" y2="14"/><line x1="9" y1="8" x2="15" y2="8"/><line x1="17" y1="16" x2="23" y2="16"/>
              </svg>
              <!-- zap -->
              <svg v-else-if="getStepIconName(event.step) === 'zap'" class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/>
              </svg>
              <!-- play -->
              <svg v-else-if="getStepIconName(event.step) === 'play'" class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <polygon points="5 3 19 12 5 21 5 3"/>
              </svg>
              <!-- terminal -->
              <svg v-else-if="getStepIconName(event.step) === 'terminal'" class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <polyline points="4 17 10 11 4 5"/><line x1="12" y1="19" x2="20" y2="19"/>
              </svg>
              <!-- check-circle -->
              <svg v-else-if="getStepIconName(event.step) === 'check-circle'" class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/>
              </svg>
              <!-- x-circle -->
              <svg v-else-if="getStepIconName(event.step) === 'x-circle'" class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <circle cx="12" cy="12" r="10"/><line x1="15" y1="9" x2="9" y2="15"/><line x1="9" y1="9" x2="15" y2="15"/>
              </svg>
              <!-- lightbulb -->
              <svg v-else-if="getStepIconName(event.step) === 'lightbulb'" class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <path d="M9 18h6"/><path d="M10 22h4"/>
                <path d="M12 2a7 7 0 0 0-4 12.7V17h8v-2.3A7 7 0 0 0 12 2z"/>
              </svg>
              <!-- hammer -->
              <svg v-else-if="getStepIconName(event.step) === 'hammer'" class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <path d="M15 12l-8.5 8.5c-.83.83-2.17.83-3 0 0 0 0 0 0 0a2.12 2.12 0 0 1 0-3L12 9"/>
                <path d="M17.64 15L22 10.64"/><path d="M20.91 11.7l-1.25-1.25c-.6-.6-.93-1.4-.93-2.25V6.5L14.5 4 9.2 9.3l2.77 2.77a3.18 3.18 0 0 0 2.25.93h1.76l1.25 1.25"/>
              </svg>
              <!-- map -->
              <svg v-else-if="getStepIconName(event.step) === 'map'" class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <polygon points="1 6 1 22 8 18 16 22 23 18 23 2 16 6 8 2 1 6"/>
                <line x1="8" y1="2" x2="8" y2="18"/><line x1="16" y1="6" x2="16" y2="22"/>
              </svg>
              <!-- package -->
              <svg v-else-if="getStepIconName(event.step) === 'package'" class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <line x1="16.5" y1="9.4" x2="7.5" y2="4.21"/>
                <path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/>
                <polyline points="3.27 6.96 12 12.01 20.73 6.96"/><line x1="12" y1="22.08" x2="12" y2="12"/>
              </svg>
              <!-- edit (parameters_required) -->
              <svg v-else-if="getStepIconName(event.step) === 'edit'" class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/>
                <path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/>
              </svg>
              <!-- info (fallback) -->
              <svg v-else class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <circle cx="12" cy="12" r="10"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/>
              </svg>
            </div>
            <!-- Vertical connector line -->
            <div
              v-if="idx < events.length - 1 || isProcessing || awaitingParamConfirmation"
              class="w-px flex-1 min-h-[12px]"
              :class="getStepColors(event.step).dot"
              style="opacity: 0.2;"
            />
          </div>

          <!-- Event Content Card -->
          <div class="flex-1 pb-4 min-w-0">
            <!-- Step Label -->
            <div class="flex items-center gap-2 mb-1.5">
              <span
                class="inline-flex items-center px-2 py-0.5 rounded text-[10px] font-bold uppercase tracking-wider"
                :class="[getStepColors(event.step).iconBg]"
              >
                {{ getStepLabel(event.step) }}
              </span>
            </div>

            <!-- Message Card -->
            <div
              class="px-4 py-3 rounded-lg border text-sm leading-relaxed"
              :class="[getStepColors(event.step).bg, getStepColors(event.step).border, getStepColors(event.step).text]"
            >
              <p>{{ event.message }}</p>

              <!-- Matching Detail -->
              <div v-if="event.step === 'matched' && event.reasoning" class="mt-2 pt-2 border-t border-current/10">
                <p class="text-xs opacity-70 font-mono leading-relaxed">{{ event.reasoning }}</p>
              </div>

              <!-- Parameter Display -->
              <div v-if="event.step === 'extracted' && event.parameters" class="mt-2 pt-2 border-t border-current/10">
                <div class="bg-black/5 rounded-md p-2.5 space-y-1">
                  <div v-for="(val, key) in event.parameters" :key="key" class="flex items-baseline gap-2 text-xs font-mono">
                    <span class="text-current/50 shrink-0">{{ key }}:</span>
                    <span class="font-semibold">{{ val }}</span>
                  </div>
                </div>
              </div>

              <!-- Execution Link + Live View -->
              <div v-if="event.step === 'started' && event.execution_id" class="mt-3 flex items-center gap-3">
                <button
                  class="inline-flex items-center gap-1.5 text-xs font-semibold text-blue-600 hover:text-blue-800 transition-colors"
                  @click="goToExecution(event.execution_id!)"
                >
                  <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                    <path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>
                    <polyline points="15 3 21 3 21 9"/><line x1="10" y1="14" x2="21" y2="3"/>
                  </svg>
                  실행 상세 보기
                </button>
                <button
                  class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200 hover:bg-emerald-100 transition-colors"
                  @click="openLiveView()"
                >
                  <span class="relative flex h-2 w-2">
                    <span class="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"></span>
                    <span class="relative inline-flex rounded-full h-2 w-2 bg-emerald-500"></span>
                  </span>
                  실시간 브라우저 보기
                </button>
                <button
                  class="inline-flex items-center gap-1.5 text-xs font-medium text-slate-500 hover:text-slate-700 transition-colors"
                  @click="toggleLiveView()"
                >
                  <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                    <rect x="2" y="3" width="20" height="14" rx="2" ry="2"/><line x1="8" y1="21" x2="16" y2="21"/><line x1="12" y1="17" x2="12" y2="21"/>
                  </svg>
                  {{ showLiveView ? '모니터 숨기기' : '여기서 보기' }}
                </button>
              </div>

              <!-- Embedded Live View -->
              <div v-if="event.step === 'started' && showLiveView" class="mt-3 rounded-lg overflow-hidden border border-slate-200 shadow-sm">
                <div class="bg-slate-800 px-3 py-1.5 flex items-center justify-between">
                  <div class="flex items-center gap-2">
                    <span class="relative flex h-2 w-2">
                      <span class="animate-ping absolute inline-flex h-full w-full rounded-full bg-red-400 opacity-75"></span>
                      <span class="relative inline-flex rounded-full h-2 w-2 bg-red-500"></span>
                    </span>
                    <span class="text-xs font-medium text-slate-300">LIVE</span>
                  </div>
                  <button @click="showLiveView = false" class="text-slate-400 hover:text-white transition-colors">
                    <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                      <path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12"/>
                    </svg>
                  </button>
                </div>
                <iframe
                  :src="liveViewUrl"
                  class="w-full border-0"
                  style="height: 500px;"
                  allow="clipboard-read; clipboard-write"
                />
              </div>

              <!-- Execution Log Level + Node ID -->
              <div v-if="event.step === 'execution_log'" class="mt-2 flex items-center gap-2">
                <span
                  class="px-1.5 py-0.5 rounded text-[10px] font-bold uppercase tracking-wide border"
                  :class="getLogLevelStyle(event.log_level)"
                >
                  {{ event.log_level || 'info' }}
                </span>
                <span v-if="event.node_id" class="text-[10px] font-mono text-slate-400 bg-slate-100 px-1.5 py-0.5 rounded">
                  {{ event.node_id.slice(0, 8) }}
                </span>
              </div>

              <!-- Step Screenshot (실시간 모니터링) -->
              <div v-if="event.step === 'execution_log' && event.screenshot_url" class="mt-3">
                <div class="rounded-lg overflow-hidden border border-slate-200 shadow-sm">
                  <div class="bg-slate-800 px-3 py-1 flex items-center gap-2">
                    <svg class="w-3 h-3 text-emerald-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                      <path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"/>
                      <circle cx="12" cy="13" r="4"/>
                    </svg>
                    <span class="text-[10px] font-medium text-slate-300">STEP SCREENSHOT</span>
                  </div>
                  <img
                    :src="getScreenshotFullUrl(event.screenshot_url)"
                    :alt="event.message"
                    class="w-full max-h-80 object-contain bg-slate-50 cursor-pointer hover:opacity-90 transition-opacity"
                    loading="lazy"
                    @click="openScreenshotFullscreen(event.screenshot_url!)"
                  />
                </div>
              </div>

              <!-- Workflow Creation Plan -->
              <div v-if="event.step === 'create_plan' && event.plan" class="mt-3 pt-2 border-t border-current/10">
                <p class="text-xs font-bold mb-2">{{ event.plan.name }}</p>
                <div class="space-y-1.5">
                  <div
                    v-for="(step, i) in event.plan.steps"
                    :key="i"
                    class="flex items-center gap-2 text-xs"
                  >
                    <span class="w-5 h-5 rounded bg-black/5 flex items-center justify-center text-[10px] font-bold shrink-0">
                      {{ i + 1 }}
                    </span>
                    <span>{{ step.label }}</span>
                    <span class="font-mono text-[10px] opacity-50 ml-auto">{{ step.type }}</span>
                  </div>
                </div>
              </div>

              <!-- Workflow Created Link -->
              <div v-if="event.step === 'created' && event.workflow_id" class="mt-3">
                <button
                  class="inline-flex items-center gap-1.5 text-xs font-semibold text-violet-600 hover:text-violet-800 transition-colors"
                  @click="goToWorkflow(event.workflow_id!)"
                >
                  <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                    <path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>
                    <polyline points="15 3 21 3 21 9"/><line x1="10" y1="14" x2="21" y2="3"/>
                  </svg>
                  워크플로우 에디터에서 보기
                </button>
              </div>

              <!-- Parameter Confirmation Form -->
              <div v-if="event.step === 'parameters_required' && awaitingParamConfirmation" class="mt-3 pt-3 border-t border-current/10">
                <!-- Progress Bar -->
                <div class="mb-4">
                  <div class="flex items-center justify-between mb-1.5">
                    <span class="text-xs font-semibold text-slate-600">
                      파라미터 입력 현황
                    </span>
                    <span class="text-xs font-bold" :class="paramFillProgress.percent === 100 ? 'text-emerald-600' : 'text-amber-600'">
                      {{ paramFillProgress.filled }}/{{ paramFillProgress.total }}
                    </span>
                  </div>
                  <div class="w-full h-1.5 bg-slate-200 rounded-full overflow-hidden">
                    <div
                      class="h-full rounded-full transition-all duration-300"
                      :class="paramFillProgress.percent === 100 ? 'bg-emerald-500' : 'bg-amber-500'"
                      :style="{ width: paramFillProgress.percent + '%' }"
                    />
                  </div>
                </div>

                <!-- Credential Fields Section -->
                <div v-if="credentialParams.length > 0" class="mb-4">
                  <div class="flex items-center gap-2 mb-2.5">
                    <svg class="w-3.5 h-3.5 text-rose-500" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                      <rect x="3" y="11" width="18" height="11" rx="2" ry="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/>
                    </svg>
                    <span class="text-[11px] font-bold text-slate-500 uppercase tracking-wider">자격증명</span>
                  </div>
                  <div class="space-y-3">
                    <div
                      v-for="meta in credentialParams"
                      :key="meta.name"
                      class="flex flex-col gap-1"
                    >
                      <div class="flex items-center gap-2">
                        <label class="text-xs font-semibold text-slate-700">{{ meta.name }}</label>
                        <span
                          v-if="getSourceBadge(meta)"
                          class="px-1.5 py-0.5 rounded text-[9px] font-bold tracking-wider border"
                          :class="getSourceBadge(meta)!.class"
                        >
                          {{ getSourceBadge(meta)!.label }}
                        </span>
                      </div>
                      <div class="relative">
                        <input
                          :type="getInputType(meta)"
                          :value="pendingParams[meta.name]"
                          :data-param-name="meta.name"
                          @input="(e: Event) => pendingParams[meta.name] = (e.target as HTMLInputElement).value"
                          @keydown="handleParamKeydown"
                          class="w-full px-3 py-2 rounded-md border text-sm font-mono transition-all duration-150 outline-none"
                          :class="!pendingParams[meta.name]
                            ? 'border-rose-300 bg-rose-50/50 focus:border-rose-500 focus:ring-2 focus:ring-rose-500/20'
                            : 'border-slate-300 bg-white focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20'"
                          :style="meta.is_password ? 'padding-right: 2.5rem' : ''"
                          :placeholder="'값을 입력하세요 (필수)'"
                        />
                        <!-- Password visibility toggle -->
                        <button
                          v-if="meta.is_password"
                          type="button"
                          class="absolute right-2 top-1/2 -translate-y-1/2 p-1 rounded text-slate-400 hover:text-slate-600 transition-colors"
                          @click="togglePasswordVisibility(meta.name)"
                        >
                          <!-- Eye open -->
                          <svg v-if="!passwordVisible[meta.name]" class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                            <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/>
                          </svg>
                          <!-- Eye closed -->
                          <svg v-else class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                            <path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19m-6.72-1.07a3 3 0 1 1-4.24-4.24"/>
                            <line x1="1" y1="1" x2="23" y2="23"/>
                          </svg>
                        </button>
                      </div>
                      <p v-if="getFieldHelperText(meta)" class="text-[10px] text-slate-400 pl-1">
                        {{ getFieldHelperText(meta) }}
                      </p>
                    </div>
                  </div>
                </div>

                <!-- General Fields Section -->
                <div v-if="generalParams.length > 0">
                  <div v-if="credentialParams.length > 0" class="flex items-center gap-2 mb-2.5">
                    <svg class="w-3.5 h-3.5 text-blue-500" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                      <line x1="4" y1="21" x2="4" y2="14"/><line x1="4" y1="10" x2="4" y2="3"/>
                      <line x1="12" y1="21" x2="12" y2="12"/><line x1="12" y1="8" x2="12" y2="3"/>
                      <line x1="20" y1="21" x2="20" y2="16"/><line x1="20" y1="12" x2="20" y2="3"/>
                      <line x1="1" y1="14" x2="7" y2="14"/><line x1="9" y1="8" x2="15" y2="8"/><line x1="17" y1="16" x2="23" y2="16"/>
                    </svg>
                    <span class="text-[11px] font-bold text-slate-500 uppercase tracking-wider">일반 파라미터</span>
                  </div>
                  <div class="space-y-3">
                    <div
                      v-for="meta in generalParams"
                      :key="meta.name"
                      class="flex flex-col gap-1"
                    >
                      <div class="flex items-center gap-2">
                        <label class="text-xs font-semibold text-slate-700">{{ meta.name }}</label>
                        <span
                          v-if="getSourceBadge(meta)"
                          class="px-1.5 py-0.5 rounded text-[9px] font-bold tracking-wider border"
                          :class="getSourceBadge(meta)!.class"
                        >
                          {{ getSourceBadge(meta)!.label }}
                        </span>
                      </div>
                      <input
                        :type="'text'"
                        :value="pendingParams[meta.name]"
                        :data-param-name="meta.name"
                        @input="(e: Event) => pendingParams[meta.name] = (e.target as HTMLInputElement).value"
                        @keydown="handleParamKeydown"
                        class="w-full px-3 py-2 rounded-md border text-sm font-mono transition-all duration-150 outline-none"
                        :class="!pendingParams[meta.name]
                          ? 'border-amber-300 bg-amber-50/50 focus:border-amber-500 focus:ring-2 focus:ring-amber-500/20'
                          : 'border-slate-300 bg-white focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20'"
                        :placeholder="meta.value || '값을 입력하세요'"
                      />
                      <p v-if="getFieldHelperText(meta)" class="text-[10px] text-slate-400 pl-1">
                        {{ getFieldHelperText(meta) }}
                      </p>
                    </div>
                  </div>
                </div>

                <!-- Execute Button -->
                <button
                  class="mt-4 w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-lg text-sm font-semibold transition-all duration-150"
                  :class="hasEmptyCredentials
                    ? 'bg-slate-200 text-slate-400 cursor-not-allowed'
                    : 'bg-blue-600 text-white hover:bg-blue-700 shadow-sm shadow-blue-600/20'"
                  :disabled="hasEmptyCredentials"
                  @click="handleExecuteWithParams"
                >
                  <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
                    <polygon points="5 3 19 12 5 21 5 3"/>
                  </svg>
                  {{ hasEmptyCredentials ? '자격증명을 모두 입력하세요' : '실행하기' }}
                </button>
                <p v-if="!hasEmptyCredentials" class="text-center text-[10px] text-slate-400 mt-1.5">Enter 키로도 실행할 수 있습니다</p>
              </div>

              <!-- Execution Final Status Badge -->
              <div v-if="event.step === 'done' && event.execution_status" class="mt-3 flex items-center gap-3">
                <span
                  class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-bold border"
                  :class="{
                    'bg-emerald-50 text-emerald-700 border-emerald-200': event.execution_status === 'success',
                    'bg-rose-50 text-rose-700 border-rose-200': event.execution_status === 'failed',
                  }"
                >
                  <svg v-if="event.execution_status === 'success'" class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
                    <polyline points="20 6 9 17 4 12"/>
                  </svg>
                  <svg v-else class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
                    <line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>
                  </svg>
                  {{ event.execution_status === 'success' ? '실행 성공' : '실행 실패' }}
                </span>
                <button
                  v-if="event.execution_id"
                  class="inline-flex items-center gap-1 text-xs font-semibold text-blue-600 hover:text-blue-800 transition-colors"
                  @click="goToExecution(event.execution_id!)"
                >
                  상세 보기
                  <svg class="w-3 h-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
                    <polyline points="9 18 15 12 9 6"/>
                  </svg>
                </button>
              </div>
            </div>
          </div>
        </div>

        <!-- ─── Processing Indicator ─── -->
        <div v-if="isProcessing" class="flex gap-4 items-start">
          <div class="flex flex-col items-center shrink-0" style="width: 36px;">
            <div class="w-9 h-9 rounded-lg bg-slate-100 flex items-center justify-center">
              <!-- Animated SVG Spinner -->
              <svg class="w-4.5 h-4.5 text-blue-600 animate-spin" viewBox="0 0 24 24" fill="none">
                <circle cx="12" cy="12" r="10" stroke="currentColor" stroke-width="2.5" opacity="0.2"/>
                <path d="M12 2a10 10 0 0 1 10 10" stroke="currentColor" stroke-width="2.5" stroke-linecap="round"/>
              </svg>
            </div>
          </div>
          <div class="flex-1 pb-4">
            <div class="px-4 py-3 rounded-lg border border-slate-200/60 bg-slate-50/70">
              <div class="flex items-center gap-3">
                <div class="flex gap-1">
                  <span class="w-1.5 h-1.5 rounded-full bg-blue-500 animate-bounce" style="animation-delay: 0ms;"/>
                  <span class="w-1.5 h-1.5 rounded-full bg-blue-500 animate-bounce" style="animation-delay: 150ms;"/>
                  <span class="w-1.5 h-1.5 rounded-full bg-blue-500 animate-bounce" style="animation-delay: 300ms;"/>
                </div>
                <span class="text-sm text-slate-500 font-medium">처리 중...</span>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- ─── Error Message ─── -->
      <div v-if="errorMessage" class="flex gap-4 items-start mt-2">
        <div class="flex flex-col items-center shrink-0" style="width: 36px;">
          <div class="w-9 h-9 rounded-lg bg-rose-100 flex items-center justify-center">
            <svg class="w-4 h-4 text-rose-600" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/>
            </svg>
          </div>
        </div>
        <div class="flex-1 pb-4">
          <div class="px-4 py-3 rounded-lg border border-rose-200/60 bg-rose-50/70 text-sm text-rose-800">
            <div class="flex items-start gap-2">
              <span class="font-semibold shrink-0">Error:</span>
              <span>{{ errorMessage }}</span>
            </div>
          </div>
        </div>
      </div>

      <!-- ─── Verification Section ─── -->
      <div v-if="currentExecutionId && !isProcessing && hasCompleted" class="flex gap-4 items-start mt-2">
        <div class="flex flex-col items-center shrink-0" style="width: 36px;">
          <div class="w-9 h-9 rounded-lg bg-slate-100 flex items-center justify-center">
            <svg class="w-4 h-4 text-slate-500" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>
              <polyline points="9 12 11 14 15 10"/>
            </svg>
          </div>
        </div>
        <div class="flex-1 pb-4">
          <div class="px-4 py-3 rounded-lg border border-slate-200/60 bg-white">
            <div v-if="!verifyResult">
              <p class="text-sm text-slate-600 mb-3">실행이 완료되었습니다. AI를 통해 결과의 정확성을 검증할 수 있습니다.</p>
              <button
                class="inline-flex items-center gap-2 px-4 py-2 rounded-md text-sm font-semibold transition-all duration-150"
                :class="isVerifying
                  ? 'bg-slate-100 text-slate-400 cursor-wait'
                  : 'bg-slate-800 text-white hover:bg-slate-700 shadow-sm'"
                :disabled="isVerifying"
                @click="handleVerify"
              >
                <svg v-if="!isVerifying" class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                  <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>
                </svg>
                <svg v-else class="w-4 h-4 animate-spin" viewBox="0 0 24 24" fill="none">
                  <circle cx="12" cy="12" r="10" stroke="currentColor" stroke-width="2.5" opacity="0.2"/>
                  <path d="M12 2a10 10 0 0 1 10 10" stroke="currentColor" stroke-width="2.5" stroke-linecap="round"/>
                </svg>
                {{ isVerifying ? '검증 중...' : '결과 검증 실행' }}
              </button>
            </div>
            <div v-else>
              <div class="flex items-center gap-2.5 mb-2">
                <span
                  class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-bold border"
                  :class="{
                    'bg-emerald-50 text-emerald-700 border-emerald-200': verifyResult.verdict === 'success',
                    'bg-amber-50 text-amber-700 border-amber-200': verifyResult.verdict === 'partial',
                    'bg-rose-50 text-rose-700 border-rose-200': verifyResult.verdict === 'failed',
                  }"
                >
                  <svg v-if="verifyResult.verdict === 'success'" class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
                    <polyline points="20 6 9 17 4 12"/>
                  </svg>
                  <svg v-else-if="verifyResult.verdict === 'partial'" class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
                    <path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/>
                    <line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/>
                  </svg>
                  <svg v-else class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
                    <line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>
                  </svg>
                  {{ verifyResult.verdict === 'success' ? 'VERIFIED' : verifyResult.verdict === 'partial' ? 'PARTIAL' : 'FAILED' }}
                </span>
              </div>
              <p class="text-xs text-slate-500 leading-relaxed font-mono">{{ verifyResult.reasoning }}</p>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- ═══════ Suggestion Chips ═══════ -->
    <div v-if="suggestionChips.length > 0" class="flex flex-wrap gap-2 pb-3 px-1">
      <button
        v-for="chip in suggestionChips"
        :key="chip.label"
        class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-medium border border-blue-200 bg-blue-50/70 text-blue-700 hover:bg-blue-100 hover:border-blue-300 transition-all duration-150"
        @click="applySuggestion(chip)"
      >
        <svg class="w-3 h-3 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/>
        </svg>
        {{ chip.label }}
      </button>
    </div>

    <!-- ═══════ Command Input Area ═══════ -->
    <div
      class="border-t border-slate-200/80 pt-4 pb-1 transition-colors duration-150"
      :class="{ 'bg-blue-50/50 border-blue-300': isDragOver }"
      @dragover="handleDragOver"
      @dragleave="handleDragLeave"
      @drop="handleDrop"
    >
      <!-- 드래그앤드롭 오버레이 -->
      <div v-if="isDragOver" class="flex items-center justify-center py-4 mb-2">
        <div class="flex items-center gap-2 text-blue-500 text-sm font-medium">
          <svg class="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/>
          </svg>
          파일을 여기에 놓으세요
        </div>
      </div>

      <!-- 첨부 파일 칩 -->
      <div v-if="attachedFiles.length > 0" class="flex flex-wrap gap-1.5 mb-2 px-1">
        <span
          v-for="(file, idx) in attachedFiles"
          :key="idx"
          class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-medium bg-blue-50 text-blue-700 border border-blue-200"
        >
          <svg class="w-3 h-3 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/>
          </svg>
          {{ file.name }}
          <span class="text-blue-400">({{ formatFileSize(file.size) }})</span>
          <button
            class="ml-0.5 text-blue-400 hover:text-blue-600 transition-colors"
            @click="removeFile(idx)"
            :disabled="isProcessing"
          >
            <svg class="w-3 h-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
              <line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>
            </svg>
          </button>
        </span>
      </div>

      <div class="flex gap-2 items-end">
        <!-- 파일 첨부 버튼 -->
        <button
          class="inline-flex items-center justify-center w-11 h-11 rounded-lg border transition-all duration-150 shrink-0"
          :class="isProcessing
            ? 'bg-slate-50 text-slate-300 border-slate-200 cursor-not-allowed'
            : 'bg-white text-slate-500 border-slate-300 hover:text-blue-600 hover:border-blue-400 hover:bg-blue-50'"
          :disabled="isProcessing"
          @click="fileInputRef?.click()"
          title="파일 첨부"
        >
          <svg class="w-4.5 h-4.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M21.44 11.05l-9.19 9.19a6 6 0 0 1-8.49-8.49l9.19-9.19a4 4 0 0 1 5.66 5.66l-9.2 9.19a2 2 0 0 1-2.83-2.83l8.49-8.48"/>
          </svg>
        </button>
        <input
          ref="fileInputRef"
          type="file"
          multiple
          class="hidden"
          :accept="ALLOWED_EXTENSIONS.join(',')"
          @change="handleFileSelect"
        />

        <div class="flex-1 relative">
          <div class="absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none">
            <svg class="w-4 h-4 text-slate-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <polyline points="4 17 10 11 4 5"/><line x1="12" y1="19" x2="20" y2="19"/>
            </svg>
          </div>
          <input
            v-model="instruction"
            type="text"
            placeholder="자연어로 RPA 작업을 지시하세요..."
            class="w-full pl-10 pr-4 py-3 rounded-lg border border-slate-300 bg-white text-sm font-mono text-slate-800 placeholder:text-slate-400 placeholder:font-sans focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20 outline-none transition-all duration-150"
            :disabled="isProcessing"
            @keydown="handleKeydown"
          />
        </div>
        <button
          class="inline-flex items-center gap-2 px-5 py-3 rounded-lg text-sm font-semibold transition-all duration-150 shrink-0"
          :class="isProcessing || !instruction.trim()
            ? 'bg-slate-100 text-slate-400 cursor-not-allowed border border-slate-200'
            : 'bg-blue-600 text-white hover:bg-blue-700 shadow-sm shadow-blue-600/20 border border-blue-600'"
          :disabled="isProcessing || !instruction.trim()"
          @click="handleSubmit"
        >
          <svg v-if="!isProcessing && !isUploading" class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
            <line x1="22" y1="2" x2="11" y2="13"/><polygon points="22 2 15 22 11 13 2 9 22 2"/>
          </svg>
          <svg v-else class="w-4 h-4 animate-spin" viewBox="0 0 24 24" fill="none">
            <circle cx="12" cy="12" r="10" stroke="currentColor" stroke-width="2.5" opacity="0.3"/>
            <path d="M12 2a10 10 0 0 1 10 10" stroke="currentColor" stroke-width="2.5" stroke-linecap="round"/>
          </svg>
          {{ isUploading ? '업로드 중' : isProcessing ? '실행 중' : '실행' }}
        </button>
      </div>
      <div class="flex items-center justify-between mt-2 px-1">
        <p class="text-[11px] text-slate-400">
          AI가 지시에 맞는 워크플로우를 자동 생성하거나 매칭하여 실행합니다
          <span v-if="attachedFiles.length > 0" class="text-blue-400 ml-1">({{ attachedFiles.length }}개 파일 첨부됨)</span>
        </p>
        <div class="flex items-center gap-1 text-[10px] text-slate-300 font-mono">
          <svg class="w-3 h-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M9 10l-5 5 5 5"/><path d="M20 4v7a4 4 0 0 1-4 4H4"/>
          </svg>
          Enter to execute
        </div>
      </div>
    </div>

    <!-- ═══════ Screenshot Fullscreen Overlay ═══════ -->
    <Teleport to="body">
      <Transition
        enter-active-class="transition-opacity duration-200"
        enter-from-class="opacity-0"
        enter-to-class="opacity-100"
        leave-active-class="transition-opacity duration-150"
        leave-from-class="opacity-100"
        leave-to-class="opacity-0"
      >
        <div
          v-if="screenshotFullscreen"
          class="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-sm"
          @click.self="closeScreenshotFullscreen"
        >
          <div class="relative max-w-[90vw] max-h-[90vh]">
            <button
              class="absolute -top-10 right-0 text-white/80 hover:text-white transition-colors"
              @click="closeScreenshotFullscreen"
            >
              <svg class="w-6 h-6" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>
              </svg>
            </button>
            <img
              :src="screenshotFullscreen"
              alt="Screenshot fullscreen"
              class="max-w-[90vw] max-h-[90vh] rounded-lg shadow-2xl object-contain"
            />
          </div>
        </div>
      </Transition>
    </Teleport>
  </div>
</template>

<style scoped>
/* ── Event Row Animations ── */
.agent-event-row {
  animation: eventSlideIn 0.3s ease-out both;
}

@keyframes eventSlideIn {
  from {
    opacity: 0;
    transform: translateY(8px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

/* ── Smooth scrollbar styling ── */
div[ref="chatContainer"]::-webkit-scrollbar {
  width: 4px;
}
div[ref="chatContainer"]::-webkit-scrollbar-track {
  background: transparent;
}
div[ref="chatContainer"]::-webkit-scrollbar-thumb {
  background-color: rgba(148, 163, 184, 0.3);
  border-radius: 4px;
}
div[ref="chatContainer"]::-webkit-scrollbar-thumb:hover {
  background-color: rgba(148, 163, 184, 0.5);
}

/* ── Custom bounce animation for loading dots ── */
@keyframes bounce {
  0%, 100% {
    transform: translateY(0);
  }
  50% {
    transform: translateY(-4px);
  }
}

.animate-bounce {
  animation: bounce 0.6s ease-in-out infinite;
}
</style>
