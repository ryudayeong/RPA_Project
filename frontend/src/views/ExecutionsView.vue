<script setup lang="ts">
import { ref, computed, watch, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { executionsApi } from '@/api'
import { useNotificationStore } from '@/stores/notifications'
import type { ExecutionResponse } from '@/types/api'

const router = useRouter()
const toast = useNotificationStore()

// ── State ──

const executions = ref<ExecutionResponse[]>([])
const total = ref(0)
const loading = ref(true)
const error = ref<string | null>(null)
const searchQuery = ref('')
const activeStatus = ref<string>('all')
const limit = ref(20)
const offset = ref(0)
const selectedIds = ref<Set<string>>(new Set())
const bulkDeleting = ref(false)
const dateFrom = ref('')
const dateTo = ref('')
const showExportMenu = ref(false)

let autoRefreshTimer: ReturnType<typeof setInterval> | null = null

// ── Status filter config ──

type StatusKey = 'all' | 'running' | 'success' | 'failed' | 'cancelled'

interface StatusFilter {
  key: StatusKey
  label: string
  dotClass: string
  activeClass: string
}

const statusFilters: StatusFilter[] = [
  { key: 'all', label: '전체', dotClass: '', activeClass: 'bg-blue-600 text-white shadow-sm shadow-blue-600/20' },
  { key: 'running', label: '실행 중', dotClass: 'bg-amber-500', activeClass: 'bg-amber-50 text-amber-700 ring-1 ring-amber-200' },
  { key: 'success', label: '성공', dotClass: 'bg-emerald-500', activeClass: 'bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200' },
  { key: 'failed', label: '실패', dotClass: 'bg-rose-500', activeClass: 'bg-rose-50 text-rose-700 ring-1 ring-rose-200' },
  { key: 'cancelled', label: '취소됨', dotClass: 'bg-gray-400', activeClass: 'bg-gray-100 text-gray-700 ring-1 ring-gray-200' },
]

// ── Status counts ──

const statusCounts = ref<Record<string, number>>({
  all: 0,
  running: 0,
  success: 0,
  failed: 0,
  cancelled: 0,
  pending: 0,
})

async function loadStatusCounts() {
  try {
    const res = await executionsApi.getAll({ limit: 1000, offset: 0 })
    const counts: Record<string, number> = {
      all: res.total,
      running: 0,
      success: 0,
      failed: 0,
      cancelled: 0,
      pending: 0,
    }
    for (const exec of res.executions) {
      if (counts[exec.status] !== undefined) {
        counts[exec.status]++
      }
    }
    statusCounts.value = counts
  } catch {
    // Silently fail; counts will remain at 0
  }
}

// ── Computed ──

const hasRunning = computed(() =>
  executions.value.some(e => e.status === 'running' || e.status === 'pending'),
)

const filteredExecutions = computed(() => {
  if (!searchQuery.value.trim()) return executions.value
  const q = searchQuery.value.toLowerCase().trim()
  return executions.value.filter(e =>
    (e.workflow_name ?? '').toLowerCase().includes(q),
  )
})

const totalPages = computed(() => Math.max(1, Math.ceil(total.value / limit.value)))
const currentPage = computed(() => Math.floor(offset.value / limit.value) + 1)

const allSelected = computed(() =>
  filteredExecutions.value.length > 0
  && filteredExecutions.value.every(e => selectedIds.value.has(e.id)),
)

const someSelected = computed(() =>
  filteredExecutions.value.some(e => selectedIds.value.has(e.id)) && !allSelected.value,
)

// ── API ──

async function loadExecutions() {
  try {
    error.value = null
    const params: Record<string, any> = {
      limit: limit.value,
      offset: offset.value,
    }
    if (activeStatus.value !== 'all') {
      params.status = activeStatus.value
    }
    if (dateFrom.value) params.date_from = dateFrom.value
    if (dateTo.value) params.date_to = dateTo.value
    const res = await executionsApi.getAll(params)
    executions.value = res.executions
    total.value = res.total
  } catch (e: any) {
    error.value = e.response?.data?.detail ?? '실행 기록을 불러올 수 없습니다'
  } finally {
    loading.value = false
  }
}

function exportData(format: 'csv' | 'json') {
  showExportMenu.value = false
  const data = filteredExecutions.value.map(e => ({
    id: e.id,
    workflow_name: e.workflow_name || '',
    status: e.status,
    started_at: e.started_at || '',
    finished_at: e.finished_at || '',
    duration: formatDuration(e.started_at, e.finished_at),
    error_message: e.error_message || '',
  }))

  let content: string
  let mimeType: string
  let ext: string

  if (format === 'json') {
    content = JSON.stringify(data, null, 2)
    mimeType = 'application/json'
    ext = 'json'
  } else {
    const headers = ['ID', '워크플로우', '상태', '시작', '종료', '소요시간', '오류']
    const rows = data.map(d => [
      d.id,
      `"${d.workflow_name.replace(/"/g, '""')}"`,
      d.status,
      d.started_at,
      d.finished_at,
      d.duration,
      `"${d.error_message.replace(/"/g, '""')}"`,
    ])
    content = '\uFEFF' + [headers.join(','), ...rows.map(r => r.join(','))].join('\n')
    mimeType = 'text/csv;charset=utf-8'
    ext = 'csv'
  }

  const blob = new Blob([content], { type: mimeType })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `executions_${new Date().toISOString().slice(0, 10)}.${ext}`
  a.click()
  URL.revokeObjectURL(url)
  toast.success('내보내기 완료', `${data.length}건의 실행 기록을 ${ext.toUpperCase()} 파일로 저장했습니다`)
}

function clearDateFilter() {
  dateFrom.value = ''
  dateTo.value = ''
  offset.value = 0
  loading.value = true
  loadExecutions()
}

async function handleBulkDelete() {
  if (selectedIds.value.size === 0) return
  bulkDeleting.value = true
  try {
    const count = selectedIds.value.size
    await executionsApi.bulkDelete(Array.from(selectedIds.value))
    selectedIds.value.clear()
    toast.success('일괄 삭제 완료', `${count}건의 실행 기록이 삭제되었습니다`)
    await Promise.all([loadExecutions(), loadStatusCounts()])
  } catch (e: any) {
    toast.error('일괄 삭제 실패', e.response?.data?.detail ?? '알 수 없는 오류')
  } finally {
    bulkDeleting.value = false
  }
}

// ── Selection ──

function toggleSelect(id: string) {
  const next = new Set(selectedIds.value)
  if (next.has(id)) {
    next.delete(id)
  } else {
    next.add(id)
  }
  selectedIds.value = next
}

function toggleSelectAll() {
  if (allSelected.value) {
    const next = new Set(selectedIds.value)
    for (const e of filteredExecutions.value) {
      next.delete(e.id)
    }
    selectedIds.value = next
  } else {
    const next = new Set(selectedIds.value)
    for (const e of filteredExecutions.value) {
      next.add(e.id)
    }
    selectedIds.value = next
  }
}

// ── Pagination ──

function prevPage() {
  if (currentPage.value > 1) {
    offset.value = (currentPage.value - 2) * limit.value
    selectedIds.value.clear()
    loading.value = true
    loadExecutions()
  }
}

function nextPage() {
  if (currentPage.value < totalPages.value) {
    offset.value = currentPage.value * limit.value
    selectedIds.value.clear()
    loading.value = true
    loadExecutions()
  }
}

// ── Auto-refresh (every 10 seconds when running executions exist) ──

function startAutoRefresh() {
  stopAutoRefresh()
  autoRefreshTimer = setInterval(async () => {
    await loadExecutions()
    if (!hasRunning.value) {
      stopAutoRefresh()
      // Refresh counts when running executions finish
      await loadStatusCounts()
    }
  }, 10000)
}

function stopAutoRefresh() {
  if (autoRefreshTimer) {
    clearInterval(autoRefreshTimer)
    autoRefreshTimer = null
  }
}

watch(hasRunning, (val) => {
  if (val) {
    startAutoRefresh()
  } else {
    stopAutoRefresh()
  }
})

// Watch status filter changes
watch(activeStatus, () => {
  offset.value = 0
  selectedIds.value.clear()
  loading.value = true
  loadExecutions()
})

// Watch date filter changes
watch([dateFrom, dateTo], () => {
  offset.value = 0
  selectedIds.value.clear()
  loading.value = true
  loadExecutions()
})

// ── Helper functions ──

function formatRelativeTime(dateStr: string | null): string {
  if (!dateStr) return '-'
  const now = Date.now()
  const target = new Date(dateStr).getTime()
  const diffMs = now - target
  const absDiff = Math.abs(diffMs)

  if (absDiff < 60000) return '방금 전'
  if (absDiff < 3600000) {
    const mins = Math.floor(absDiff / 60000)
    return `${mins}분 전`
  }
  if (absDiff < 86400000) {
    const hrs = Math.floor(absDiff / 3600000)
    return `${hrs}시간 전`
  }
  if (absDiff < 2592000000) {
    const days = Math.floor(absDiff / 86400000)
    return `${days}일 전`
  }
  const months = Math.floor(absDiff / 2592000000)
  return `${months}개월 전`
}

function formatDuration(startedAt: string | null, finishedAt: string | null): string {
  if (!startedAt) return '-'
  const start = new Date(startedAt).getTime()
  const end = finishedAt ? new Date(finishedAt).getTime() : Date.now()
  const diffMs = Math.max(0, end - start)

  if (diffMs < 1000) return `${diffMs}ms`

  const totalSec = Math.floor(diffMs / 1000)
  const sec = totalSec % 60
  const min = Math.floor(totalSec / 60)

  if (min === 0) return `${sec}초`
  return `${min}분 ${sec}초`
}

interface StatusBadge {
  label: string
  bgClass: string
  textClass: string
  dotClass: string
}

function getStatusBadge(status: string): StatusBadge {
  const config: Record<string, StatusBadge> = {
    success: {
      label: '성공',
      bgClass: 'bg-emerald-50',
      textClass: 'text-emerald-700',
      dotClass: 'bg-emerald-500',
    },
    failed: {
      label: '실패',
      bgClass: 'bg-rose-50',
      textClass: 'text-rose-700',
      dotClass: 'bg-rose-500',
    },
    running: {
      label: '실행 중',
      bgClass: 'bg-amber-50',
      textClass: 'text-amber-700',
      dotClass: 'bg-amber-500',
    },
    pending: {
      label: '대기',
      bgClass: 'bg-slate-50',
      textClass: 'text-slate-700',
      dotClass: 'bg-slate-400',
    },
    cancelled: {
      label: '취소됨',
      bgClass: 'bg-gray-100',
      textClass: 'text-gray-600',
      dotClass: 'bg-gray-400',
    },
  }
  return config[status] ?? config.cancelled
}

// ── Lifecycle ──

function handleClickOutside(e: MouseEvent) {
  if (showExportMenu.value) {
    const target = e.target as HTMLElement
    if (!target.closest('.relative')) {
      showExportMenu.value = false
    }
  }
}

onMounted(async () => {
  document.addEventListener('click', handleClickOutside)
  await Promise.all([loadExecutions(), loadStatusCounts()])
  if (hasRunning.value) {
    startAutoRefresh()
  }
})

onUnmounted(() => {
  stopAutoRefresh()
  document.removeEventListener('click', handleClickOutside)
})
</script>

<template>
  <div>
    <!-- Header -->
    <div class="flex items-center justify-between mb-6">
      <div>
        <h2 class="text-xl font-bold text-gray-900">실행 기록</h2>
        <p class="text-sm text-gray-500 mt-1">워크플로우 실행 이력을 확인하고 관리합니다</p>
      </div>

      <!-- Auto-refresh indicator -->
      <div v-if="hasRunning" class="flex items-center gap-2 text-xs text-amber-600 bg-amber-50 px-3 py-1.5 rounded-lg">
        <svg class="animate-spin w-3.5 h-3.5" viewBox="0 0 24 24">
          <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4" fill="none" />
          <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
        </svg>
        <span class="font-medium">10초마다 자동 새로고침</span>
      </div>
    </div>

    <!-- Status filter pills + Search -->
    <div class="flex items-center justify-between gap-4 mb-5">
      <!-- Status pills -->
      <div class="flex items-center gap-1.5 bg-gray-100 rounded-xl p-1">
        <button
          v-for="filter in statusFilters"
          :key="filter.key"
          :class="[
            'inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition-all',
            activeStatus === filter.key
              ? filter.activeClass
              : 'text-gray-500 hover:text-gray-700 hover:bg-gray-50',
          ]"
          @click="activeStatus = filter.key"
        >
          <span
            v-if="filter.dotClass"
            :class="[
              'w-1.5 h-1.5 rounded-full',
              filter.dotClass,
              filter.key === 'running' && activeStatus === filter.key ? 'animate-pulse' : '',
            ]"
          />
          {{ filter.label }}
          <span
            :class="[
              'ml-0.5 px-1.5 py-0.5 rounded-full text-[10px] tabular-nums',
              activeStatus === filter.key
                ? (filter.key === 'all' ? 'bg-blue-500 text-white' : 'bg-white/60 text-inherit')
                : 'bg-gray-200 text-gray-600',
            ]"
          >
            {{ statusCounts[filter.key] ?? 0 }}
          </span>
        </button>
      </div>

      <!-- Search + Date + Export -->
      <div class="flex items-center gap-2">
        <!-- Date range filter -->
        <div class="flex items-center gap-1.5">
          <input
            v-model="dateFrom"
            type="date"
            class="px-2.5 py-2 bg-white border border-gray-300 rounded-lg text-xs text-gray-700 focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 transition-colors"
            title="시작 날짜"
          />
          <span class="text-xs text-gray-400">~</span>
          <input
            v-model="dateTo"
            type="date"
            class="px-2.5 py-2 bg-white border border-gray-300 rounded-lg text-xs text-gray-700 focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 transition-colors"
            title="종료 날짜"
          />
          <button
            v-if="dateFrom || dateTo"
            class="p-1.5 rounded-lg text-gray-400 hover:text-gray-600 hover:bg-gray-100 transition-colors"
            title="날짜 필터 초기화"
            @click="clearDateFilter"
          >
            <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12" />
            </svg>
          </button>
        </div>

        <div class="w-px h-6 bg-gray-200"></div>

        <!-- Search input -->
        <div class="relative">
          <svg class="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
          </svg>
          <input
            v-model="searchQuery"
            type="text"
            placeholder="워크플로우 이름 검색..."
            class="w-52 pl-9 pr-8 py-2 bg-white border border-gray-300 rounded-lg text-sm text-gray-900 placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 transition-colors"
          />
          <button
            v-if="searchQuery"
            class="absolute right-2.5 top-1/2 -translate-y-1/2 p-0.5 rounded text-gray-400 hover:text-gray-600 transition-colors"
            @click="searchQuery = ''"
          >
            <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12" />
            </svg>
          </button>
        </div>

        <!-- Export button -->
        <div class="relative">
          <button
            class="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-gray-300 text-xs font-medium text-gray-600 bg-white hover:bg-gray-50 transition-colors"
            @click="showExportMenu = !showExportMenu"
          >
            <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" />
            </svg>
            내보내기
          </button>
          <Transition
            enter-active-class="transition duration-100 ease-out"
            enter-from-class="opacity-0 scale-95"
            enter-to-class="opacity-100 scale-100"
            leave-active-class="transition duration-75 ease-in"
            leave-from-class="opacity-100 scale-100"
            leave-to-class="opacity-0 scale-95"
          >
            <div v-if="showExportMenu" class="absolute right-0 top-full mt-1 w-40 bg-white rounded-xl border border-gray-200 shadow-lg z-20 overflow-hidden">
              <button
                class="flex items-center gap-2 w-full px-4 py-2.5 text-xs text-gray-700 hover:bg-gray-50 transition-colors"
                @click="exportData('csv')"
              >
                <svg class="w-4 h-4 text-green-600" fill="none" stroke="currentColor" stroke-width="1.5" viewBox="0 0 24 24">
                  <rect x="3" y="3" width="18" height="18" rx="2" />
                  <path d="M3 9h18M3 15h18M9 3v18" />
                </svg>
                CSV 내보내기
              </button>
              <button
                class="flex items-center gap-2 w-full px-4 py-2.5 text-xs text-gray-700 hover:bg-gray-50 transition-colors border-t border-gray-100"
                @click="exportData('json')"
              >
                <svg class="w-4 h-4 text-blue-600" fill="none" stroke="currentColor" stroke-width="1.5" viewBox="0 0 24 24">
                  <path d="M8 3H7a2 2 0 00-2 2v5a2 2 0 01-2 2 2 2 0 012 2v5a2 2 0 002 2h1" />
                  <path d="M16 3h1a2 2 0 012 2v5a2 2 0 002 2 2 2 0 00-2 2v5a2 2 0 01-2 2h-1" />
                </svg>
                JSON 내보내기
              </button>
            </div>
          </Transition>
        </div>
      </div>
    </div>

    <!-- Bulk action bar -->
    <Transition
      enter-active-class="transition duration-200 ease-out"
      enter-from-class="opacity-0 -translate-y-2"
      enter-to-class="opacity-100 translate-y-0"
      leave-active-class="transition duration-150 ease-in"
      leave-from-class="opacity-100 translate-y-0"
      leave-to-class="opacity-0 -translate-y-2"
    >
      <div
        v-if="selectedIds.size > 0"
        class="flex items-center justify-between bg-blue-50 border border-blue-200 rounded-xl px-4 py-2.5 mb-4"
      >
        <div class="flex items-center gap-2 text-sm text-blue-700">
          <svg class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
          </svg>
          <span class="font-medium">{{ selectedIds.size }}개 선택됨</span>
        </div>
        <div class="flex items-center gap-2">
          <button
            class="px-3 py-1.5 text-xs font-medium text-gray-600 bg-white border border-gray-300 rounded-lg hover:bg-gray-50 transition-colors"
            @click="selectedIds = new Set()"
          >
            선택 해제
          </button>
          <button
            class="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-white bg-rose-600 rounded-lg hover:bg-rose-700 transition-colors disabled:opacity-50"
            :disabled="bulkDeleting"
            @click="handleBulkDelete"
          >
            <svg v-if="bulkDeleting" class="animate-spin w-3 h-3" viewBox="0 0 24 24">
              <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4" fill="none" />
              <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
            </svg>
            <svg v-else class="w-3.5 h-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
            </svg>
            {{ bulkDeleting ? '삭제 중...' : '일괄 삭제' }}
          </button>
        </div>
      </div>
    </Transition>

    <!-- Loading state -->
    <div v-if="loading" class="flex items-center justify-center py-32">
      <svg class="animate-spin h-8 w-8 text-blue-600" viewBox="0 0 24 24">
        <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4" fill="none" />
        <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
      </svg>
    </div>

    <!-- Error state -->
    <div v-else-if="error" class="flex items-start gap-3 rounded-xl bg-red-50 border border-red-100 px-5 py-4">
      <svg class="w-5 h-5 text-red-500 shrink-0 mt-0.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
        <path stroke-linecap="round" stroke-linejoin="round" d="M12 9v2m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
      </svg>
      <div class="flex-1">
        <p class="text-sm font-medium text-red-700">{{ error }}</p>
        <button
          class="mt-2 text-xs font-medium text-red-600 hover:text-red-800 underline underline-offset-2 transition-colors"
          @click="loading = true; error = null; loadExecutions()"
        >
          다시 시도
        </button>
      </div>
    </div>

    <!-- Empty state -->
    <div v-else-if="filteredExecutions.length === 0 && executions.length === 0" class="text-center py-24">
      <div class="w-16 h-16 mx-auto rounded-2xl bg-gray-100 flex items-center justify-center mb-4">
        <svg class="w-8 h-8 text-gray-400" fill="none" stroke="currentColor" stroke-width="1.5" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2" />
        </svg>
      </div>
      <h3 class="text-base font-semibold text-gray-900 mb-1">실행 기록이 없습니다</h3>
      <p class="text-sm text-gray-500 mb-6">
        {{ activeStatus !== 'all' ? '선택한 필터에 해당하는 실행 기록이 없습니다.' : '워크플로우를 실행하면 이곳에 기록이 표시됩니다.' }}
      </p>
      <button
        v-if="activeStatus !== 'all'"
        class="inline-flex items-center gap-2 px-4 py-2.5 text-sm font-medium text-gray-700 bg-white border border-gray-300 rounded-xl hover:bg-gray-50 transition-colors"
        @click="activeStatus = 'all'"
      >
        <svg class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" d="M3 4a1 1 0 011-1h16a1 1 0 011 1v2.586a1 1 0 01-.293.707l-6.414 6.414a1 1 0 00-.293.707V17l-4 4v-6.586a1 1 0 00-.293-.707L3.293 7.293A1 1 0 013 6.586V4z" />
        </svg>
        필터 초기화
      </button>
    </div>

    <!-- Search no results state -->
    <div v-else-if="filteredExecutions.length === 0 && searchQuery.trim()" class="text-center py-16">
      <div class="w-14 h-14 mx-auto rounded-2xl bg-gray-100 flex items-center justify-center mb-4">
        <svg class="w-7 h-7 text-gray-400" fill="none" stroke="currentColor" stroke-width="1.5" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
        </svg>
      </div>
      <h3 class="text-base font-semibold text-gray-900 mb-1">검색 결과가 없습니다</h3>
      <p class="text-sm text-gray-500">"{{ searchQuery }}"에 해당하는 워크플로우를 찾을 수 없습니다.</p>
    </div>

    <!-- Executions table -->
    <div v-else class="bg-white rounded-2xl border border-gray-200 shadow-sm overflow-hidden">
      <div class="overflow-x-auto">
        <table class="w-full">
          <thead>
            <tr class="border-b border-gray-100">
              <!-- Checkbox header -->
              <th class="w-12 px-4 py-3">
                <button
                  class="flex items-center justify-center w-5 h-5 rounded border transition-colors"
                  :class="[
                    allSelected
                      ? 'bg-blue-600 border-blue-600'
                      : someSelected
                        ? 'bg-blue-600 border-blue-600'
                        : 'border-gray-300 hover:border-gray-400',
                  ]"
                  @click="toggleSelectAll"
                >
                  <!-- Checkmark (all selected) -->
                  <svg v-if="allSelected" class="w-3 h-3 text-white" fill="none" stroke="currentColor" stroke-width="3" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" d="M5 13l4 4L19 7" />
                  </svg>
                  <!-- Minus (partial) -->
                  <svg v-else-if="someSelected" class="w-3 h-3 text-white" fill="none" stroke="currentColor" stroke-width="3" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" d="M5 12h14" />
                  </svg>
                </button>
              </th>
              <th class="px-4 py-3 text-left text-[11px] font-semibold text-gray-400 uppercase tracking-wider w-24">상태</th>
              <th class="px-4 py-3 text-left text-[11px] font-semibold text-gray-400 uppercase tracking-wider">워크플로우</th>
              <th class="px-4 py-3 text-left text-[11px] font-semibold text-gray-400 uppercase tracking-wider w-36">시작 시간</th>
              <th class="px-4 py-3 text-left text-[11px] font-semibold text-gray-400 uppercase tracking-wider w-28">소요 시간</th>
              <th class="px-4 py-3 text-right text-[11px] font-semibold text-gray-400 uppercase tracking-wider w-24">액션</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="exec in filteredExecutions"
              :key="exec.id"
              :class="[
                'border-b border-gray-50 last:border-0 transition-colors',
                selectedIds.has(exec.id) ? 'bg-blue-50/50' : 'hover:bg-gray-50/50',
              ]"
            >
              <!-- Checkbox -->
              <td class="w-12 px-4 py-3">
                <button
                  class="flex items-center justify-center w-5 h-5 rounded border transition-colors"
                  :class="[
                    selectedIds.has(exec.id)
                      ? 'bg-blue-600 border-blue-600'
                      : 'border-gray-300 hover:border-gray-400',
                  ]"
                  @click.stop="toggleSelect(exec.id)"
                >
                  <svg v-if="selectedIds.has(exec.id)" class="w-3 h-3 text-white" fill="none" stroke="currentColor" stroke-width="3" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" d="M5 13l4 4L19 7" />
                  </svg>
                </button>
              </td>

              <!-- Status badge -->
              <td class="px-4 py-3">
                <span :class="[
                  'inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium',
                  getStatusBadge(exec.status).bgClass,
                  getStatusBadge(exec.status).textClass,
                ]">
                  <span :class="[
                    'w-1.5 h-1.5 rounded-full',
                    getStatusBadge(exec.status).dotClass,
                    exec.status === 'running' ? 'animate-pulse' : '',
                  ]" />
                  {{ getStatusBadge(exec.status).label }}
                </span>
              </td>

              <!-- Workflow name -->
              <td class="px-4 py-3">
                <div class="flex items-center gap-2 min-w-0">
                  <span class="text-sm font-medium text-gray-900 truncate">
                    {{ exec.workflow_name || '(삭제된 워크플로우)' }}
                  </span>
                  <span class="text-[10px] text-gray-400 font-mono shrink-0">
                    {{ exec.id.slice(0, 8) }}
                  </span>
                </div>
                <p v-if="exec.error_message" class="text-xs text-rose-500 mt-0.5 truncate max-w-sm">
                  {{ exec.error_message }}
                </p>
              </td>

              <!-- Started at (relative time) -->
              <td class="px-4 py-3">
                <span class="text-sm text-gray-600" :title="exec.started_at ?? ''">
                  {{ formatRelativeTime(exec.started_at) }}
                </span>
              </td>

              <!-- Duration -->
              <td class="px-4 py-3">
                <span :class="[
                  'text-sm tabular-nums',
                  exec.status === 'running' ? 'text-amber-600 font-medium' : 'text-gray-600',
                ]">
                  {{ formatDuration(exec.started_at, exec.finished_at) }}
                </span>
              </td>

              <!-- Actions: view detail -->
              <td class="px-4 py-3 text-right">
                <button
                  class="inline-flex items-center gap-1 px-2.5 py-1.5 text-xs font-medium text-blue-600 bg-blue-50 rounded-lg hover:bg-blue-100 transition-colors"
                  @click="router.push(`/executions/${exec.id}`)"
                >
                  상세
                  <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" d="M9 5l7 7-7 7" />
                  </svg>
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- Pagination footer -->
      <div v-if="total > limit" class="flex items-center justify-between px-5 py-3 border-t border-gray-100 bg-gray-50/50">
        <p class="text-xs text-gray-500">
          전체 <span class="font-medium text-gray-700 tabular-nums">{{ total }}</span>건 중
          <span class="font-medium text-gray-700 tabular-nums">{{ offset + 1 }}-{{ Math.min(offset + limit, total) }}</span>
        </p>
        <div class="flex items-center gap-1.5">
          <!-- Previous button -->
          <button
            class="inline-flex items-center gap-1 px-3 py-1.5 text-xs font-medium rounded-lg border transition-colors"
            :class="[
              currentPage <= 1
                ? 'text-gray-300 border-gray-200 cursor-not-allowed'
                : 'text-gray-600 border-gray-300 hover:bg-white hover:text-gray-900',
            ]"
            :disabled="currentPage <= 1"
            @click="prevPage"
          >
            <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" d="M15 19l-7-7 7-7" />
            </svg>
            이전
          </button>

          <!-- Page indicator -->
          <span class="px-3 py-1.5 text-xs font-medium text-gray-700 tabular-nums">
            {{ currentPage }} / {{ totalPages }}
          </span>

          <!-- Next button -->
          <button
            class="inline-flex items-center gap-1 px-3 py-1.5 text-xs font-medium rounded-lg border transition-colors"
            :class="[
              currentPage >= totalPages
                ? 'text-gray-300 border-gray-200 cursor-not-allowed'
                : 'text-gray-600 border-gray-300 hover:bg-white hover:text-gray-900',
            ]"
            :disabled="currentPage >= totalPages"
            @click="nextPage"
          >
            다음
            <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" d="M9 5l7 7-7 7" />
            </svg>
          </button>
        </div>
      </div>
    </div>
  </div>
</template>
