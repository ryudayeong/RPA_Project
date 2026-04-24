<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { schedulesApi, projectsApi, workflowsApi } from '@/api'
import { useNotificationStore } from '@/stores/notifications'
import type { ScheduleResponse } from '@/api'
import type { ProjectResponse, WorkflowResponse } from '@/types/api'

const toast = useNotificationStore()

// ── State ──

const schedules = ref<ScheduleResponse[]>([])
const loading = ref(true)
const error = ref<string | null>(null)
const actionLoading = ref<string | null>(null)

// Scheduler status
const schedulerStatus = ref<{ running: boolean; job_count: number }>({ running: false, job_count: 0 })
const statusLoading = ref(true)

// Create form state
const showCreateModal = ref(false)
const createLoading = ref(false)
const createError = ref<string | null>(null)

const projects = ref<ProjectResponse[]>([])
const workflows = ref<WorkflowResponse[]>([])
const selectedProjectId = ref('')
const workflowsLoading = ref(false)

const form = ref({
  workflow_id: '',
  schedule_type: 'once' as 'once' | 'interval' | 'cron',
  run_at: '',
  interval_minutes: 60,
  cron_expression: '0 9 * * *',
  max_runs: null as number | null,
})

// Delete confirmation
const deleteTarget = ref<ScheduleResponse | null>(null)
const deleteLoading = ref(false)

// Auto-refresh timer
let refreshTimer: ReturnType<typeof setInterval> | null = null

// ── Computed ──

const activeCount = computed(() => schedules.value.filter(s => s.is_active).length)
const inactiveCount = computed(() => schedules.value.filter(s => !s.is_active).length)
const totalRuns = computed(() => schedules.value.reduce((sum, s) => sum + s.run_count, 0))

// ── Helpers ──

/**
 * Format a date string as a relative time description.
 * e.g., "2 minutes ago", "in 3 hours", "5 days ago"
 */
function formatRelativeTime(dateStr: string | null): string {
  if (!dateStr) return '-'
  const now = Date.now()
  const target = new Date(dateStr).getTime()
  if (isNaN(target)) return '-'
  const diff = target - now
  const absDiff = Math.abs(diff)
  const isFuture = diff > 0

  if (absDiff < 30000) return isFuture ? 'in a moment' : 'just now'
  if (absDiff < 60000) {
    const secs = Math.floor(absDiff / 1000)
    return isFuture ? `in ${secs}s` : `${secs}s ago`
  }
  if (absDiff < 3600000) {
    const mins = Math.floor(absDiff / 60000)
    return isFuture ? `in ${mins}m` : `${mins}m ago`
  }
  if (absDiff < 86400000) {
    const hrs = Math.floor(absDiff / 3600000)
    return isFuture ? `in ${hrs}h` : `${hrs}h ago`
  }
  if (absDiff < 2592000000) {
    const days = Math.floor(absDiff / 86400000)
    return isFuture ? `in ${days}d` : `${days}d ago`
  }
  // Fall back to absolute date for very old/far dates
  return new Date(dateStr).toLocaleDateString('ko-KR', {
    year: 'numeric', month: 'short', day: 'numeric',
  })
}

/**
 * Return badge color + label for a schedule type.
 */
function getTypeBadge(type: string): { label: string; bg: string; text: string; dot: string } {
  const config: Record<string, { label: string; bg: string; text: string; dot: string }> = {
    once:     { label: 'Once',     bg: 'bg-sky-50',    text: 'text-sky-700',    dot: 'bg-sky-500' },
    interval: { label: 'Interval', bg: 'bg-amber-50',  text: 'text-amber-700',  dot: 'bg-amber-500' },
    cron:     { label: 'Cron',     bg: 'bg-violet-50', text: 'text-violet-700', dot: 'bg-violet-500' },
  }
  return config[type] ?? config.once
}

/**
 * Basic human-readable description of common cron expressions.
 */
function cronDescription(expr: string | null): string {
  if (!expr) return ''
  const parts = expr.trim().split(/\s+/)
  if (parts.length < 5) return expr

  const [minute, hour, dayOfMonth, month, dayOfWeek] = parts

  // Every minute
  if (minute === '*' && hour === '*' && dayOfMonth === '*' && month === '*' && dayOfWeek === '*') {
    return 'Every minute'
  }

  // Every N minutes (*/N * * * *)
  const everyNMin = minute.match(/^\*\/(\d+)$/)
  if (everyNMin && hour === '*' && dayOfMonth === '*' && month === '*' && dayOfWeek === '*') {
    return `Every ${everyNMin[1]} minutes`
  }

  // Every hour at :MM
  if (minute !== '*' && hour === '*' && dayOfMonth === '*' && month === '*' && dayOfWeek === '*') {
    return `Every hour at :${minute.padStart(2, '0')}`
  }

  // Every N hours (0 */N * * *)
  const everyNHr = hour.match(/^\*\/(\d+)$/)
  if (everyNHr && dayOfMonth === '*' && month === '*' && dayOfWeek === '*') {
    return `Every ${everyNHr[1]} hours`
  }

  // Daily at HH:MM
  if (minute !== '*' && hour !== '*' && dayOfMonth === '*' && month === '*' && dayOfWeek === '*') {
    return `Daily at ${hour.padStart(2, '0')}:${minute.padStart(2, '0')}`
  }

  // Weekdays only (Mon-Fri)
  if (minute !== '*' && hour !== '*' && dayOfMonth === '*' && month === '*' && (dayOfWeek === '1-5' || dayOfWeek === 'MON-FRI')) {
    return `Weekdays at ${hour.padStart(2, '0')}:${minute.padStart(2, '0')}`
  }

  // Weekends only (Sat-Sun)
  if (minute !== '*' && hour !== '*' && dayOfMonth === '*' && month === '*' && (dayOfWeek === '0,6' || dayOfWeek === '6,0' || dayOfWeek === 'SAT,SUN')) {
    return `Weekends at ${hour.padStart(2, '0')}:${minute.padStart(2, '0')}`
  }

  // Weekly (specific day)
  const dayNames: Record<string, string> = { '0': 'Sunday', '1': 'Monday', '2': 'Tuesday', '3': 'Wednesday', '4': 'Thursday', '5': 'Friday', '6': 'Saturday', '7': 'Sunday' }
  if (minute !== '*' && hour !== '*' && dayOfMonth === '*' && month === '*' && dayNames[dayOfWeek]) {
    return `Every ${dayNames[dayOfWeek]} at ${hour.padStart(2, '0')}:${minute.padStart(2, '0')}`
  }

  // Monthly (specific day of month)
  if (minute !== '*' && hour !== '*' && dayOfMonth !== '*' && month === '*' && dayOfWeek === '*') {
    return `Monthly on day ${dayOfMonth} at ${hour.padStart(2, '0')}:${minute.padStart(2, '0')}`
  }

  // Fallback: return raw expression
  return expr
}

/**
 * Build a schedule description string from the schedule data.
 */
function scheduleDescription(s: ScheduleResponse): string {
  if (s.schedule_type === 'once' && s.run_at) {
    return `Run once at ${formatDateTime(s.run_at)}`
  }
  if (s.schedule_type === 'interval' && s.interval_minutes) {
    if (s.interval_minutes < 60) return `Every ${s.interval_minutes} minutes`
    if (s.interval_minutes === 60) return 'Every hour'
    if (s.interval_minutes % 60 === 0) return `Every ${s.interval_minutes / 60} hours`
    const hrs = Math.floor(s.interval_minutes / 60)
    const mins = s.interval_minutes % 60
    return `Every ${hrs}h ${mins}m`
  }
  if (s.schedule_type === 'cron' && s.cron_expression) {
    const desc = cronDescription(s.cron_expression)
    if (desc !== s.cron_expression) return desc
    return `Cron: ${s.cron_expression}`
  }
  return '-'
}

function formatDateTime(d: string | null): string {
  if (!d) return '-'
  return new Date(d).toLocaleString('ko-KR', {
    year: 'numeric', month: '2-digit', day: '2-digit',
    hour: '2-digit', minute: '2-digit',
  })
}

// ── API calls ──

async function loadSchedules() {
  try {
    error.value = null
    const res = await schedulesApi.getAll()
    schedules.value = res.schedules
  } catch (e: any) {
    error.value = e.response?.data?.detail ?? 'Failed to load schedules'
  } finally {
    loading.value = false
  }
}

async function loadSchedulerStatus() {
  try {
    const res = await schedulesApi.getStatus()
    schedulerStatus.value = { running: res.running, job_count: res.job_count }
  } catch {
    // Silently fail; status indicator will show unknown
  } finally {
    statusLoading.value = false
  }
}

async function loadProjects() {
  try {
    projects.value = await projectsApi.getAll()
  } catch {
    projects.value = []
  }
}

async function loadWorkflows(projectId: string) {
  if (!projectId) {
    workflows.value = []
    return
  }
  workflowsLoading.value = true
  try {
    workflows.value = await workflowsApi.getByProject(projectId)
  } catch {
    workflows.value = []
  } finally {
    workflowsLoading.value = false
  }
}

async function onProjectChange() {
  form.value.workflow_id = ''
  workflows.value = []
  if (selectedProjectId.value) {
    await loadWorkflows(selectedProjectId.value)
  }
}

async function createSchedule() {
  createError.value = null

  if (!form.value.workflow_id) {
    createError.value = 'Please select a workflow'
    return
  }
  if (form.value.schedule_type === 'once' && !form.value.run_at) {
    createError.value = 'Please set a run time'
    return
  }
  if (form.value.schedule_type === 'interval' && (!form.value.interval_minutes || form.value.interval_minutes < 1)) {
    createError.value = 'Interval must be at least 1 minute'
    return
  }
  if (form.value.schedule_type === 'cron' && !form.value.cron_expression.trim()) {
    createError.value = 'Please enter a cron expression'
    return
  }

  createLoading.value = true
  try {
    const payload: Record<string, any> = {
      workflow_id: form.value.workflow_id,
      schedule_type: form.value.schedule_type,
    }
    if (form.value.schedule_type === 'once') {
      payload.run_at = new Date(form.value.run_at).toISOString()
    } else if (form.value.schedule_type === 'interval') {
      payload.interval_minutes = form.value.interval_minutes
    } else if (form.value.schedule_type === 'cron') {
      payload.cron_expression = form.value.cron_expression.trim()
    }
    if (form.value.max_runs !== null && form.value.max_runs > 0) {
      payload.max_runs = form.value.max_runs
    }

    await schedulesApi.create(payload as any)
    showCreateModal.value = false
    resetForm()
    toast.success('스케줄 생성 완료', '새 스케줄이 등록되었습니다')
    await Promise.all([loadSchedules(), loadSchedulerStatus()])
  } catch (e: any) {
    createError.value = e.response?.data?.detail ?? 'Failed to create schedule'
  } finally {
    createLoading.value = false
  }
}

async function toggleActive(schedule: ScheduleResponse) {
  actionLoading.value = schedule.id
  try {
    const updated = await schedulesApi.update(schedule.id, { is_active: !schedule.is_active })
    const idx = schedules.value.findIndex(s => s.id === schedule.id)
    if (idx !== -1) {
      schedules.value[idx] = updated
    }
    toast.info(updated.is_active ? '스케줄 활성화' : '스케줄 비활성화')
    await loadSchedulerStatus()
  } catch {
    toast.error('스케줄 상태 변경 실패')
  } finally {
    actionLoading.value = null
  }
}

async function confirmDelete() {
  if (!deleteTarget.value) return
  deleteLoading.value = true
  try {
    await schedulesApi.delete(deleteTarget.value.id)
    schedules.value = schedules.value.filter(s => s.id !== deleteTarget.value!.id)
    deleteTarget.value = null
    toast.success('스케줄 삭제 완료')
    await loadSchedulerStatus()
  } catch (e: any) {
    toast.error('스케줄 삭제 실패', e.response?.data?.detail ?? '알 수 없는 오류')
  } finally {
    deleteLoading.value = false
  }
}

function resetForm() {
  form.value = {
    workflow_id: '',
    schedule_type: 'once',
    run_at: '',
    interval_minutes: 60,
    cron_expression: '0 9 * * *',
    max_runs: null,
  }
  selectedProjectId.value = ''
  workflows.value = []
  createError.value = null
}

function openCreateModal() {
  resetForm()
  showCreateModal.value = true
  loadProjects()
}

// ── Lifecycle ──

onMounted(async () => {
  await Promise.all([loadSchedules(), loadSchedulerStatus()])
  // Auto-refresh every 30 seconds
  refreshTimer = setInterval(async () => {
    await Promise.all([loadSchedules(), loadSchedulerStatus()])
  }, 30000)
})

onUnmounted(() => {
  if (refreshTimer) {
    clearInterval(refreshTimer)
    refreshTimer = null
  }
})
</script>

<template>
  <div>
    <!-- ═══════════════ Scheduler Status Banner ═══════════════ -->
    <div v-if="!statusLoading" class="mb-6">
      <div
        :class="[
          'flex items-center justify-between rounded-xl border px-5 py-3.5 transition-colors',
          schedulerStatus.running
            ? 'bg-emerald-50 border-emerald-200'
            : 'bg-red-50 border-red-200',
        ]"
      >
        <div class="flex items-center gap-3">
          <!-- Status dot with pulse animation -->
          <span class="relative flex h-3 w-3">
            <span
              v-if="schedulerStatus.running"
              class="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"
            />
            <span
              :class="[
                'relative inline-flex rounded-full h-3 w-3',
                schedulerStatus.running ? 'bg-emerald-500' : 'bg-red-500',
              ]"
            />
          </span>

          <div class="flex items-center gap-2">
            <!-- Running icon -->
            <svg v-if="schedulerStatus.running" class="w-5 h-5 text-emerald-600" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" d="M5 3l14 9-14 9V3z" />
            </svg>
            <!-- Stopped icon -->
            <svg v-else class="w-5 h-5 text-red-600" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24">
              <rect x="6" y="6" width="12" height="12" rx="1" />
            </svg>

            <span :class="['text-sm font-semibold', schedulerStatus.running ? 'text-emerald-800' : 'text-red-800']">
              Scheduler {{ schedulerStatus.running ? 'Running' : 'Stopped' }}
            </span>
          </div>
        </div>

        <div class="flex items-center gap-4">
          <div class="flex items-center gap-2">
            <svg class="w-4 h-4" :class="schedulerStatus.running ? 'text-emerald-500' : 'text-red-400'" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" d="M19.5 14.25v-2.625a3.375 3.375 0 00-3.375-3.375h-1.5A1.125 1.125 0 0113.5 7.125v-1.5a3.375 3.375 0 00-3.375-3.375H8.25m0 12.75h7.5m-7.5 3H12M10.5 2.25H5.625c-.621 0-1.125.504-1.125 1.125v17.25c0 .621.504 1.125 1.125 1.125h12.75c.621 0 1.125-.504 1.125-1.125V11.25a9 9 0 00-9-9z" />
            </svg>
            <span :class="['text-sm font-medium tabular-nums', schedulerStatus.running ? 'text-emerald-700' : 'text-red-600']">
              {{ schedulerStatus.job_count }} {{ schedulerStatus.job_count === 1 ? 'job' : 'jobs' }} registered
            </span>
          </div>
        </div>
      </div>
    </div>

    <!-- ═══════════════ Header ═══════════════ -->
    <div class="flex items-center justify-between mb-6">
      <div>
        <h2 class="text-xl font-bold text-gray-900">Schedules</h2>
        <p class="text-sm text-gray-500 mt-1">Manage automated workflow execution schedules</p>
      </div>
      <button
        class="inline-flex items-center gap-2 px-4 py-2.5 bg-blue-600 text-white text-sm font-medium rounded-xl hover:bg-blue-700 shadow-sm shadow-blue-600/20 transition-colors"
        @click="openCreateModal"
      >
        <svg class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" d="M12 4v16m8-8H4" />
        </svg>
        New Schedule
      </button>
    </div>

    <!-- ═══════════════ Stats Cards ═══════════════ -->
    <div v-if="!loading && !error" class="grid grid-cols-1 sm:grid-cols-4 gap-4 mb-6">
      <div class="bg-white rounded-xl border border-gray-200 shadow-sm px-5 py-4">
        <div class="flex items-center gap-3">
          <div class="w-10 h-10 rounded-lg bg-blue-50 flex items-center justify-center">
            <svg class="w-5 h-5 text-blue-600" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
          </div>
          <div>
            <p class="text-xs text-gray-500">Total Schedules</p>
            <p class="text-lg font-bold text-gray-900 tabular-nums">{{ schedules.length }}</p>
          </div>
        </div>
      </div>
      <div class="bg-white rounded-xl border border-gray-200 shadow-sm px-5 py-4">
        <div class="flex items-center gap-3">
          <div class="w-10 h-10 rounded-lg bg-emerald-50 flex items-center justify-center">
            <svg class="w-5 h-5 text-emerald-600" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
          </div>
          <div>
            <p class="text-xs text-gray-500">Active</p>
            <p class="text-lg font-bold text-gray-900 tabular-nums">{{ activeCount }}</p>
          </div>
        </div>
      </div>
      <div class="bg-white rounded-xl border border-gray-200 shadow-sm px-5 py-4">
        <div class="flex items-center gap-3">
          <div class="w-10 h-10 rounded-lg bg-gray-100 flex items-center justify-center">
            <svg class="w-5 h-5 text-gray-500" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" d="M18.364 18.364A9 9 0 005.636 5.636m12.728 12.728A9 9 0 015.636 5.636m12.728 12.728L5.636 5.636" />
            </svg>
          </div>
          <div>
            <p class="text-xs text-gray-500">Inactive</p>
            <p class="text-lg font-bold text-gray-900 tabular-nums">{{ inactiveCount }}</p>
          </div>
        </div>
      </div>
      <div class="bg-white rounded-xl border border-gray-200 shadow-sm px-5 py-4">
        <div class="flex items-center gap-3">
          <div class="w-10 h-10 rounded-lg bg-violet-50 flex items-center justify-center">
            <svg class="w-5 h-5 text-violet-600" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
            </svg>
          </div>
          <div>
            <p class="text-xs text-gray-500">Total Runs</p>
            <p class="text-lg font-bold text-gray-900 tabular-nums">{{ totalRuns }}</p>
          </div>
        </div>
      </div>
    </div>

    <!-- ═══════════════ Loading State ═══════════════ -->
    <div v-if="loading" class="flex items-center justify-center py-32">
      <svg class="animate-spin h-8 w-8 text-blue-600" viewBox="0 0 24 24">
        <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4" fill="none" />
        <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
      </svg>
    </div>

    <!-- ═══════════════ Error State ═══════════════ -->
    <div v-else-if="error" class="flex items-start gap-3 rounded-xl bg-red-50 border border-red-100 px-5 py-4">
      <svg class="w-5 h-5 text-red-500 shrink-0 mt-0.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
        <path stroke-linecap="round" stroke-linejoin="round" d="M12 9v2m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
      </svg>
      <div class="flex-1">
        <p class="text-sm font-medium text-red-700">{{ error }}</p>
        <button
          class="mt-2 text-xs font-medium text-red-600 hover:text-red-800 underline underline-offset-2 transition-colors"
          @click="loading = true; loadSchedules()"
        >
          Retry
        </button>
      </div>
    </div>

    <!-- ═══════════════ Empty State ═══════════════ -->
    <div v-else-if="schedules.length === 0" class="text-center py-24">
      <div class="w-16 h-16 mx-auto rounded-2xl bg-gray-100 flex items-center justify-center mb-4">
        <svg class="w-8 h-8 text-gray-400" fill="none" stroke="currentColor" stroke-width="1.5" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
        </svg>
      </div>
      <h3 class="text-base font-semibold text-gray-900 mb-1">No schedules yet</h3>
      <p class="text-sm text-gray-500 mb-6 max-w-sm mx-auto">
        Create your first schedule to automate workflow executions. Schedules can run once, at intervals, or on a cron pattern.
      </p>
      <button
        class="inline-flex items-center gap-2 px-4 py-2.5 bg-blue-600 text-white text-sm font-medium rounded-xl hover:bg-blue-700 shadow-sm shadow-blue-600/20 transition-colors"
        @click="openCreateModal"
      >
        <svg class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" d="M12 4v16m8-8H4" />
        </svg>
        Create Schedule
      </button>
    </div>

    <!-- ═══════════════ Schedule List ═══════════════ -->
    <div v-else class="space-y-3">
      <div
        v-for="schedule in schedules"
        :key="schedule.id"
        :class="[
          'bg-white rounded-xl border shadow-sm hover:shadow-md transition-all',
          schedule.is_active ? 'border-gray-200 hover:border-gray-300' : 'border-gray-200 hover:border-gray-300 opacity-75',
        ]"
      >
        <div class="px-5 py-4">
          <div class="flex items-start justify-between gap-4">
            <!-- Left: info -->
            <div class="flex-1 min-w-0">
              <div class="flex items-center gap-3 mb-2 flex-wrap">
                <h3 class="text-sm font-semibold text-gray-900 truncate max-w-xs">
                  {{ schedule.workflow_name || '(Deleted workflow)' }}
                </h3>

                <!-- Type badge -->
                <span :class="[
                  'inline-flex items-center gap-1.5 px-2 py-0.5 rounded-md text-[11px] font-semibold uppercase tracking-wider',
                  getTypeBadge(schedule.schedule_type).bg,
                  getTypeBadge(schedule.schedule_type).text,
                ]">
                  <span :class="['w-1.5 h-1.5 rounded-full', getTypeBadge(schedule.schedule_type).dot]" />
                  {{ getTypeBadge(schedule.schedule_type).label }}
                </span>

                <!-- Active/Inactive badge -->
                <span :class="[
                  'inline-flex items-center gap-1.5 px-2 py-0.5 rounded-md text-[11px] font-medium',
                  schedule.is_active
                    ? 'bg-emerald-50 text-emerald-700'
                    : 'bg-gray-100 text-gray-500',
                ]">
                  <span :class="[
                    'w-1.5 h-1.5 rounded-full',
                    schedule.is_active ? 'bg-emerald-500' : 'bg-gray-400',
                  ]" />
                  {{ schedule.is_active ? 'Active' : 'Inactive' }}
                </span>
              </div>

              <!-- Schedule description -->
              <p class="text-xs text-gray-500 mb-3">{{ scheduleDescription(schedule) }}</p>

              <!-- Meta grid -->
              <div class="flex items-center gap-6 text-xs flex-wrap">
                <!-- Next run -->
                <div class="flex items-center gap-1.5 text-gray-500">
                  <svg class="w-3.5 h-3.5 text-gray-400" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
                  </svg>
                  <span>Next: <span class="font-medium text-gray-700">{{ schedule.is_active ? formatRelativeTime(schedule.next_run_at) : '-' }}</span></span>
                </div>

                <!-- Last run -->
                <div class="flex items-center gap-1.5 text-gray-500">
                  <svg class="w-3.5 h-3.5 text-gray-400" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" d="M5 13l4 4L19 7" />
                  </svg>
                  <span>Last: <span class="font-medium text-gray-700">{{ formatRelativeTime(schedule.last_run_at) }}</span></span>
                </div>

                <!-- Run count -->
                <div class="flex items-center gap-1.5 text-gray-500">
                  <svg class="w-3.5 h-3.5 text-gray-400" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
                  </svg>
                  <span>Runs: <span class="font-medium text-gray-700 tabular-nums">{{ schedule.run_count }}{{ schedule.max_runs ? ` / ${schedule.max_runs}` : '' }}</span></span>
                </div>
              </div>
            </div>

            <!-- Right: actions -->
            <div class="flex items-center gap-2 shrink-0 pt-0.5">
              <!-- Toggle switch -->
              <button
                class="relative inline-flex h-6 w-11 items-center rounded-full transition-colors focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:ring-offset-1"
                :class="schedule.is_active ? 'bg-blue-600' : 'bg-gray-300'"
                :disabled="actionLoading === schedule.id"
                :title="schedule.is_active ? 'Deactivate schedule' : 'Activate schedule'"
                @click="toggleActive(schedule)"
              >
                <span
                  class="inline-block h-4 w-4 rounded-full bg-white shadow-sm transition-transform"
                  :class="schedule.is_active ? 'translate-x-6' : 'translate-x-1'"
                />
              </button>

              <!-- Delete button -->
              <button
                class="p-2 rounded-lg text-gray-400 hover:text-red-600 hover:bg-red-50 transition-colors"
                title="Delete schedule"
                @click="deleteTarget = schedule"
              >
                <svg class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                  <path stroke-linecap="round" stroke-linejoin="round" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                </svg>
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- ═══════════════ Create Modal ═══════════════ -->
    <Teleport to="body">
      <Transition
        enter-active-class="transition duration-200 ease-out"
        enter-from-class="opacity-0"
        enter-to-class="opacity-100"
        leave-active-class="transition duration-150 ease-in"
        leave-from-class="opacity-100"
        leave-to-class="opacity-0"
      >
        <div
          v-if="showCreateModal"
          class="fixed inset-0 z-50 flex items-center justify-center"
        >
          <!-- Backdrop -->
          <div
            class="absolute inset-0 bg-gray-900/50 backdrop-blur-sm"
            @click="showCreateModal = false"
          />

          <!-- Modal -->
          <div class="relative bg-white rounded-2xl shadow-2xl w-full max-w-lg mx-4 max-h-[90vh] overflow-y-auto">
            <!-- Header -->
            <div class="flex items-center justify-between px-6 py-4 border-b border-gray-100">
              <div class="flex items-center gap-3">
                <div class="w-9 h-9 rounded-lg bg-blue-50 flex items-center justify-center">
                  <svg class="w-5 h-5 text-blue-600" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
                  </svg>
                </div>
                <h3 class="text-base font-semibold text-gray-900">New Schedule</h3>
              </div>
              <button
                class="p-1.5 rounded-lg text-gray-400 hover:text-gray-600 hover:bg-gray-100 transition-colors"
                @click="showCreateModal = false"
              >
                <svg class="w-5 h-5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                  <path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12" />
                </svg>
              </button>
            </div>

            <!-- Body -->
            <div class="px-6 py-5 space-y-5">
              <!-- Error banner -->
              <div v-if="createError" class="flex items-start gap-2 rounded-lg bg-red-50 border border-red-100 px-3 py-2.5">
                <svg class="w-4 h-4 text-red-500 shrink-0 mt-0.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                  <path stroke-linecap="round" stroke-linejoin="round" d="M12 9v2m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
                </svg>
                <span class="text-sm text-red-700">{{ createError }}</span>
              </div>

              <!-- Project select -->
              <div>
                <label class="block text-sm font-medium text-gray-700 mb-1.5">Project</label>
                <div class="relative">
                  <select
                    v-model="selectedProjectId"
                    class="w-full px-3 py-2.5 bg-white border border-gray-300 rounded-lg text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 transition-colors appearance-none pr-10"
                    @change="onProjectChange"
                  >
                    <option value="" disabled>Select a project</option>
                    <option v-for="p in projects" :key="p.id" :value="p.id">{{ p.name }}</option>
                  </select>
                  <svg class="absolute right-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400 pointer-events-none" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" d="M19 9l-7 7-7-7" />
                  </svg>
                </div>
              </div>

              <!-- Workflow select -->
              <div>
                <label class="block text-sm font-medium text-gray-700 mb-1.5">Workflow</label>
                <div class="relative">
                  <select
                    v-model="form.workflow_id"
                    :disabled="!selectedProjectId || workflowsLoading"
                    class="w-full px-3 py-2.5 bg-white border border-gray-300 rounded-lg text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 transition-colors disabled:bg-gray-50 disabled:text-gray-400 appearance-none pr-10"
                  >
                    <option value="" disabled>
                      {{ !selectedProjectId ? 'Select a project first' : workflowsLoading ? 'Loading workflows...' : workflows.length === 0 ? 'No workflows in this project' : 'Select a workflow' }}
                    </option>
                    <option v-for="w in workflows" :key="w.id" :value="w.id">{{ w.name }}</option>
                  </select>
                  <svg
                    v-if="workflowsLoading"
                    class="animate-spin absolute right-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400"
                    viewBox="0 0 24 24"
                  >
                    <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4" fill="none" />
                    <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
                  </svg>
                  <svg v-else class="absolute right-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400 pointer-events-none" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" d="M19 9l-7 7-7-7" />
                  </svg>
                </div>
              </div>

              <!-- Schedule type -->
              <div>
                <label class="block text-sm font-medium text-gray-700 mb-1.5">Schedule Type</label>
                <div class="grid grid-cols-3 gap-2">
                  <button
                    v-for="t in ([
                      { key: 'once', label: 'Once', desc: 'Run one time', icon: 'M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z' },
                      { key: 'interval', label: 'Interval', desc: 'Repeat periodically', icon: 'M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15' },
                      { key: 'cron', label: 'Cron', desc: 'Cron expression', icon: 'M10 20l4-16m4 4l4 4-4 4M6 16l-4-4 4-4' },
                    ] as const)"
                    :key="t.key"
                    :class="[
                      'px-3 py-3 rounded-lg border text-left transition-all',
                      form.schedule_type === t.key
                        ? 'border-blue-500 bg-blue-50 ring-1 ring-blue-500/20'
                        : 'border-gray-200 hover:border-gray-300 bg-white',
                    ]"
                    @click="form.schedule_type = t.key"
                  >
                    <div class="flex items-center gap-2 mb-1">
                      <svg :class="['w-4 h-4', form.schedule_type === t.key ? 'text-blue-600' : 'text-gray-400']" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" :d="t.icon" />
                      </svg>
                      <p :class="[
                        'text-sm font-medium',
                        form.schedule_type === t.key ? 'text-blue-700' : 'text-gray-900',
                      ]">{{ t.label }}</p>
                    </div>
                    <p class="text-[11px] text-gray-500 ml-6">{{ t.desc }}</p>
                  </button>
                </div>
              </div>

              <!-- ── Conditional fields based on schedule type ── -->

              <!-- Once: datetime picker -->
              <div v-if="form.schedule_type === 'once'">
                <label class="block text-sm font-medium text-gray-700 mb-1.5">Run At</label>
                <input
                  v-model="form.run_at"
                  type="datetime-local"
                  class="w-full px-3 py-2.5 bg-white border border-gray-300 rounded-lg text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 transition-colors"
                />
                <p class="mt-1.5 text-xs text-gray-400">The workflow will execute once at the specified date and time.</p>
              </div>

              <!-- Interval: minutes input -->
              <div v-if="form.schedule_type === 'interval'">
                <label class="block text-sm font-medium text-gray-700 mb-1.5">Interval (minutes)</label>
                <input
                  v-model.number="form.interval_minutes"
                  type="number"
                  min="1"
                  max="525600"
                  placeholder="60"
                  class="w-full px-3 py-2.5 bg-white border border-gray-300 rounded-lg text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 transition-colors"
                />
                <div class="mt-2 flex flex-wrap gap-1.5">
                  <button
                    v-for="preset in [
                      { label: '15m', value: 15 },
                      { label: '30m', value: 30 },
                      { label: '1h', value: 60 },
                      { label: '2h', value: 120 },
                      { label: '6h', value: 360 },
                      { label: '12h', value: 720 },
                      { label: '24h', value: 1440 },
                    ]"
                    :key="preset.value"
                    :class="[
                      'px-2.5 py-1 rounded-md text-xs font-medium transition-colors',
                      form.interval_minutes === preset.value
                        ? 'bg-blue-100 text-blue-700'
                        : 'bg-gray-100 text-gray-600 hover:bg-gray-200',
                    ]"
                    @click="form.interval_minutes = preset.value"
                  >
                    {{ preset.label }}
                  </button>
                </div>
              </div>

              <!-- Cron: expression input -->
              <div v-if="form.schedule_type === 'cron'">
                <label class="block text-sm font-medium text-gray-700 mb-1.5">Cron Expression</label>
                <input
                  v-model="form.cron_expression"
                  type="text"
                  placeholder="0 9 * * *"
                  class="w-full px-3 py-2.5 bg-white border border-gray-300 rounded-lg text-sm font-mono text-gray-900 focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 transition-colors"
                />
                <!-- Live cron description preview -->
                <div v-if="form.cron_expression.trim()" class="mt-2 flex items-center gap-2 px-3 py-2 bg-violet-50 border border-violet-100 rounded-lg">
                  <svg class="w-4 h-4 text-violet-500 shrink-0" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
                  </svg>
                  <span class="text-xs text-violet-700">{{ cronDescription(form.cron_expression) }}</span>
                </div>
                <p class="mt-1.5 text-xs text-gray-400">
                  Format: minute hour day month weekday
                </p>
                <div class="mt-2 flex flex-wrap gap-1.5">
                  <button
                    v-for="preset in [
                      { label: 'Every hour', value: '0 * * * *' },
                      { label: 'Daily 9AM', value: '0 9 * * *' },
                      { label: 'Weekdays 9AM', value: '0 9 * * 1-5' },
                      { label: 'Every 6h', value: '0 */6 * * *' },
                      { label: 'Monthly 1st', value: '0 0 1 * *' },
                    ]"
                    :key="preset.value"
                    :class="[
                      'px-2.5 py-1 rounded-md text-xs font-medium transition-colors',
                      form.cron_expression === preset.value
                        ? 'bg-violet-100 text-violet-700'
                        : 'bg-gray-100 text-gray-600 hover:bg-gray-200',
                    ]"
                    @click="form.cron_expression = preset.value"
                  >
                    {{ preset.label }}
                  </button>
                </div>
              </div>

              <!-- Max runs (optional) -->
              <div>
                <label class="block text-sm font-medium text-gray-700 mb-1.5">
                  Max Runs
                  <span class="font-normal text-gray-400">(optional)</span>
                </label>
                <input
                  v-model.number="form.max_runs"
                  type="number"
                  min="1"
                  placeholder="Unlimited"
                  class="w-full px-3 py-2.5 bg-white border border-gray-300 rounded-lg text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 transition-colors"
                />
                <p class="mt-1.5 text-xs text-gray-400">Leave empty for unlimited executions. The schedule will be deactivated after reaching the max run count.</p>
              </div>
            </div>

            <!-- Footer -->
            <div class="flex items-center justify-end gap-3 px-6 py-4 border-t border-gray-100 bg-gray-50/50 rounded-b-2xl">
              <button
                class="px-4 py-2 text-sm font-medium text-gray-700 bg-white border border-gray-300 rounded-lg hover:bg-gray-50 transition-colors"
                :disabled="createLoading"
                @click="showCreateModal = false"
              >
                Cancel
              </button>
              <button
                class="inline-flex items-center gap-2 px-4 py-2 text-sm font-medium text-white bg-blue-600 rounded-lg hover:bg-blue-700 shadow-sm shadow-blue-600/20 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
                :disabled="createLoading || !form.workflow_id"
                @click="createSchedule"
              >
                <svg
                  v-if="createLoading"
                  class="animate-spin w-4 h-4"
                  viewBox="0 0 24 24"
                >
                  <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4" fill="none" />
                  <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
                </svg>
                {{ createLoading ? 'Creating...' : 'Create Schedule' }}
              </button>
            </div>
          </div>
        </div>
      </Transition>
    </Teleport>

    <!-- ═══════════════ Delete Confirmation Modal ═══════════════ -->
    <Teleport to="body">
      <Transition
        enter-active-class="transition duration-200 ease-out"
        enter-from-class="opacity-0"
        enter-to-class="opacity-100"
        leave-active-class="transition duration-150 ease-in"
        leave-from-class="opacity-100"
        leave-to-class="opacity-0"
      >
        <div
          v-if="deleteTarget"
          class="fixed inset-0 z-50 flex items-center justify-center"
        >
          <div
            class="absolute inset-0 bg-gray-900/50 backdrop-blur-sm"
            @click="deleteTarget = null"
          />
          <div class="relative bg-white rounded-2xl shadow-2xl w-full max-w-sm mx-4">
            <div class="px-6 py-5">
              <div class="flex items-center gap-3 mb-4">
                <div class="w-10 h-10 rounded-lg bg-red-50 flex items-center justify-center">
                  <svg class="w-5 h-5 text-red-600" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                  </svg>
                </div>
                <div>
                  <h3 class="text-base font-semibold text-gray-900">Delete Schedule</h3>
                  <p class="text-sm text-gray-500">This action cannot be undone.</p>
                </div>
              </div>
              <p class="text-sm text-gray-600">
                Are you sure you want to delete the schedule for
                <span class="font-medium text-gray-900">{{ deleteTarget.workflow_name || '(Deleted workflow)' }}</span>?
              </p>
              <div v-if="deleteTarget.run_count > 0" class="mt-3 flex items-center gap-2 px-3 py-2 bg-amber-50 border border-amber-100 rounded-lg">
                <svg class="w-4 h-4 text-amber-500 shrink-0" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                  <path stroke-linecap="round" stroke-linejoin="round" d="M12 9v2m0 4h.01M10.29 3.86l-8.6 14.86A1 1 0 002.54 20h18.92a1 1 0 00.85-1.28l-8.6-14.86a1 1 0 00-1.72 0z" />
                </svg>
                <span class="text-xs text-amber-700">This schedule has executed {{ deleteTarget.run_count }} time{{ deleteTarget.run_count !== 1 ? 's' : '' }}.</span>
              </div>
            </div>
            <div class="flex items-center justify-end gap-3 px-6 py-4 border-t border-gray-100 bg-gray-50/50 rounded-b-2xl">
              <button
                class="px-4 py-2 text-sm font-medium text-gray-700 bg-white border border-gray-300 rounded-lg hover:bg-gray-50 transition-colors"
                :disabled="deleteLoading"
                @click="deleteTarget = null"
              >
                Cancel
              </button>
              <button
                class="inline-flex items-center gap-2 px-4 py-2 text-sm font-medium text-white bg-red-600 rounded-lg hover:bg-red-700 transition-colors disabled:opacity-50"
                :disabled="deleteLoading"
                @click="confirmDelete"
              >
                <svg
                  v-if="deleteLoading"
                  class="animate-spin w-4 h-4"
                  viewBox="0 0 24 24"
                >
                  <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4" fill="none" />
                  <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
                </svg>
                {{ deleteLoading ? 'Deleting...' : 'Delete' }}
              </button>
            </div>
          </div>
        </div>
      </Transition>
    </Teleport>
  </div>
</template>
