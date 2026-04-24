<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { dashboardApi, executionsApi } from '@/api'
import type { DashboardSummary } from '@/types/api'
import type { DashboardStats } from '@/api'

const router = useRouter()

const loading = ref(true)
const summary = ref<DashboardSummary | null>(null)
const stats = ref<DashboardStats | null>(null)
const error = ref<string | null>(null)

let pollTimer: ReturnType<typeof setInterval> | null = null

onMounted(async () => {
  await loadDashboard()
  startSmartPoll()
})

onUnmounted(() => { stopPoll() })

function startSmartPoll() {
  stopPoll()
  pollTimer = setInterval(async () => {
    const hasActive = summary.value?.recent_executions?.some(
      (e) => e.status === 'running' || e.status === 'pending'
    )
    if (hasActive) {
      await loadDashboard()
    }
  }, 5000)
}

function stopPoll() {
  if (pollTimer) { clearInterval(pollTimer); pollTimer = null }
}

async function loadDashboard() {
  try {
    const [s, st] = await Promise.all([
      dashboardApi.getSummary(),
      dashboardApi.getStats().catch(() => null),
    ])
    summary.value = s
    stats.value = st
  } catch (e: any) {
    error.value = e.response?.data?.detail ?? '대시보드를 불러올 수 없습니다'
  } finally {
    loading.value = false
  }
}

function statusBadge(status: string) {
  const map: Record<string, string> = {
    success: 'bg-green-50 text-green-700 ring-green-600/20',
    failed: 'bg-red-50 text-red-700 ring-red-600/20',
    running: 'bg-blue-50 text-blue-700 ring-blue-600/20',
    pending: 'bg-yellow-50 text-yellow-700 ring-yellow-600/20',
    cancelled: 'bg-gray-50 text-gray-600 ring-gray-500/20',
  }
  return map[status] || map.pending
}

function statusLabel(status: string) {
  const map: Record<string, string> = {
    success: '성공', failed: '실패', running: '실행 중', pending: '대기', cancelled: '취소',
  }
  return map[status] || status
}

function timeAgo(dateStr: string | null): string {
  if (!dateStr) return '-'
  const diff = Date.now() - new Date(dateStr).getTime()
  const min = Math.floor(diff / 60000)
  if (min < 1) return '방금 전'
  if (min < 60) return `${min}분 전`
  const hr = Math.floor(min / 60)
  if (hr < 24) return `${hr}시간 전`
  return `${Math.floor(hr / 24)}일 전`
}

/* ── Trend chart helpers ── */
const trendMax = computed(() => {
  if (!stats.value?.daily_trend) return 1
  return Math.max(1, ...stats.value.daily_trend.map(d => d.total))
})

function barHeight(val: number): string {
  return `${Math.max(2, (val / trendMax.value) * 100)}%`
}

function formatDate(d: string): string {
  const date = new Date(d)
  return `${date.getMonth() + 1}/${date.getDate()}`
}

function dayLabel(d: string): string {
  const days = ['일', '월', '화', '수', '목', '금', '토']
  return days[new Date(d).getDay()]
}

/* ── Performance metrics helpers ── */
function formatDuration(sec: number): string {
  if (sec < 1) return '< 1초'
  if (sec < 60) return `${Math.round(sec)}초`
  const min = Math.floor(sec / 60)
  const s = Math.round(sec % 60)
  if (min < 60) return `${min}분 ${s}초`
  const hr = Math.floor(min / 60)
  return `${hr}시간 ${min % 60}분`
}

const hourlyMax = computed(() => {
  if (!stats.value?.hourly_distribution) return 1
  return Math.max(1, ...stats.value.hourly_distribution.map((h: any) => h.count))
})

function hourlyBarHeight(count: number): string {
  return `${Math.max(2, (count / hourlyMax.value) * 100)}%`
}

const recentFailures = computed(() => {
  if (!summary.value?.recent_executions) return []
  return summary.value.recent_executions.filter(e => e.status === 'failed').slice(0, 5)
})

const rerunningId = ref<string | null>(null)

async function handleQuickRerun(execId: string) {
  rerunningId.value = execId
  try {
    const newExec = await executionsApi.rerun(execId)
    router.push(`/executions/${newExec.id}`)
  } catch {
    rerunningId.value = null
  }
}
</script>

<template>
  <!-- Loading Skeleton -->
  <div v-if="loading" class="animate-pulse">
    <!-- Stats cards skeleton -->
    <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4 mb-6">
      <div v-for="i in 5" :key="i" class="bg-white rounded-2xl border border-gray-200 p-5">
        <div class="flex items-center justify-between mb-3">
          <div class="h-3 w-16 bg-gray-200 rounded" />
          <div class="w-8 h-8 rounded-lg bg-gray-100" />
        </div>
        <div class="h-7 w-12 bg-gray-200 rounded" />
      </div>
    </div>
    <!-- Chart area skeleton -->
    <div class="grid grid-cols-1 lg:grid-cols-3 gap-5 mb-6">
      <div class="lg:col-span-2 bg-white rounded-2xl border border-gray-200 p-5">
        <div class="h-4 w-32 bg-gray-200 rounded mb-4" />
        <div class="flex items-end gap-2 h-36">
          <div v-for="j in 7" :key="j" class="flex-1 flex justify-center">
            <div class="w-5 bg-gray-100 rounded-t" :style="{ height: (20 + Math.random() * 60) + '%' }" />
          </div>
        </div>
      </div>
      <div class="bg-white rounded-2xl border border-gray-200 p-5">
        <div class="h-4 w-36 bg-gray-200 rounded mb-4" />
        <div class="space-y-3">
          <div v-for="j in 5" :key="j" class="flex items-center gap-3">
            <div class="w-6 h-6 rounded-lg bg-gray-100" />
            <div class="flex-1 h-3 bg-gray-100 rounded" />
            <div class="w-8 h-3 bg-gray-100 rounded" />
          </div>
        </div>
      </div>
    </div>
    <!-- Table skeleton -->
    <div class="bg-white rounded-2xl border border-gray-200 p-5">
      <div class="h-4 w-28 bg-gray-200 rounded mb-4" />
      <div class="space-y-3">
        <div v-for="j in 5" :key="j" class="flex items-center gap-4">
          <div class="flex-1 h-3 bg-gray-100 rounded" />
          <div class="w-16 h-5 bg-gray-100 rounded-full" />
          <div class="w-16 h-3 bg-gray-100 rounded" />
          <div class="w-16 h-3 bg-gray-100 rounded" />
        </div>
      </div>
    </div>
  </div>

  <!-- Error -->
  <div v-else-if="error" class="max-w-md mx-auto mt-20 text-center">
    <div class="w-14 h-14 mx-auto rounded-full bg-red-50 flex items-center justify-center mb-4">
      <svg class="w-7 h-7 text-red-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 9v2m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
      </svg>
    </div>
    <p class="text-sm text-gray-600">{{ error }}</p>
    <button class="mt-3 text-sm text-blue-600 hover:text-blue-800 font-medium" @click="loading = true; loadDashboard()">다시 시도</button>
  </div>

  <!-- Dashboard content -->
  <div v-else-if="summary">
    <!-- Stats cards row 1 -->
    <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4 mb-6">
      <!-- Total projects -->
      <div class="relative bg-white rounded-2xl border border-gray-200/80 p-5 shadow-sm hover:shadow-md transition-all duration-200 overflow-hidden group">
        <div class="absolute inset-0 bg-gradient-to-br from-blue-500/5 to-transparent opacity-0 group-hover:opacity-100 transition-opacity" />
        <div class="relative flex items-center justify-between mb-3">
          <span class="text-xs font-medium text-gray-500">총 프로젝트</span>
          <div class="w-8 h-8 rounded-lg bg-gradient-to-br from-blue-100 to-blue-50 flex items-center justify-center">
            <svg class="w-4 h-4 text-blue-600" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" d="M3 7v10a2 2 0 002 2h14a2 2 0 002-2V9a2 2 0 00-2-2h-6l-2-2H5a2 2 0 00-2 2z" />
            </svg>
          </div>
        </div>
        <p class="relative text-2xl font-bold text-gray-900">{{ summary.total_projects }}</p>
      </div>

      <!-- Total workflows -->
      <div class="relative bg-white rounded-2xl border border-gray-200/80 p-5 shadow-sm hover:shadow-md transition-all duration-200 overflow-hidden group">
        <div class="absolute inset-0 bg-gradient-to-br from-violet-500/5 to-transparent opacity-0 group-hover:opacity-100 transition-opacity" />
        <div class="relative flex items-center justify-between mb-3">
          <span class="text-xs font-medium text-gray-500">총 워크플로우</span>
          <div class="w-8 h-8 rounded-lg bg-gradient-to-br from-violet-100 to-violet-50 flex items-center justify-center">
            <svg class="w-4 h-4 text-violet-600" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" d="M4 5a1 1 0 011-1h14a1 1 0 011 1v2a1 1 0 01-1 1H5a1 1 0 01-1-1V5zm0 8a1 1 0 011-1h6a1 1 0 011 1v6a1 1 0 01-1 1H5a1 1 0 01-1-1v-6z" />
            </svg>
          </div>
        </div>
        <p class="relative text-2xl font-bold text-gray-900">{{ summary.total_workflows }}</p>
      </div>

      <!-- Executions today -->
      <div class="relative bg-white rounded-2xl border border-gray-200/80 p-5 shadow-sm hover:shadow-md transition-all duration-200 overflow-hidden group">
        <div class="absolute inset-0 bg-gradient-to-br from-amber-500/5 to-transparent opacity-0 group-hover:opacity-100 transition-opacity" />
        <div class="relative flex items-center justify-between mb-3">
          <span class="text-xs font-medium text-gray-500">오늘 실행</span>
          <div class="w-8 h-8 rounded-lg bg-gradient-to-br from-amber-100 to-amber-50 flex items-center justify-center">
            <svg class="w-4 h-4 text-amber-600" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" d="M13 10V3L4 14h7v7l9-11h-7z" />
            </svg>
          </div>
        </div>
        <p class="relative text-2xl font-bold text-gray-900">{{ summary.executions_today }}</p>
      </div>

      <!-- Success rate -->
      <div class="relative bg-white rounded-2xl border border-gray-200/80 p-5 shadow-sm hover:shadow-md transition-all duration-200 overflow-hidden group">
        <div class="absolute inset-0 bg-gradient-to-br from-emerald-500/5 to-transparent opacity-0 group-hover:opacity-100 transition-opacity" />
        <div class="relative flex items-center justify-between mb-3">
          <span class="text-xs font-medium text-gray-500">성공률</span>
          <div class="w-8 h-8 rounded-lg bg-gradient-to-br from-emerald-100 to-emerald-50 flex items-center justify-center">
            <svg class="w-4 h-4 text-emerald-600" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
          </div>
        </div>
        <p class="relative text-2xl font-bold text-gray-900">{{ summary.success_rate }}%</p>
        <div class="relative mt-2 w-full h-1.5 bg-gray-100 rounded-full overflow-hidden">
          <div class="h-full bg-gradient-to-r from-emerald-400 to-emerald-500 rounded-full transition-all duration-500" :style="{ width: summary.success_rate + '%' }" />
        </div>
      </div>

      <!-- Running / Schedules -->
      <div class="relative bg-white rounded-2xl border border-gray-200/80 p-5 shadow-sm hover:shadow-md transition-all duration-200 overflow-hidden group">
        <div class="absolute inset-0 bg-gradient-to-br from-rose-500/5 to-transparent opacity-0 group-hover:opacity-100 transition-opacity" />
        <div class="relative flex items-center justify-between mb-3">
          <span class="text-xs font-medium text-gray-500">실행 중 / 스케줄</span>
          <div class="w-8 h-8 rounded-lg bg-gradient-to-br from-rose-100 to-rose-50 flex items-center justify-center">
            <svg class="w-4 h-4 text-rose-600" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
          </div>
        </div>
        <div class="relative flex items-baseline gap-2">
          <p class="text-2xl font-bold text-gray-900">{{ stats?.running_count ?? 0 }}</p>
          <span class="text-xs text-gray-400">/</span>
          <p class="text-lg font-semibold text-gray-500">{{ stats?.active_schedules ?? 0 }}</p>
          <span class="text-xs text-gray-400">스케줄</span>
        </div>
      </div>
    </div>

    <!-- Row 2: Trend Chart + Top Workflows -->
    <div v-if="stats" class="grid grid-cols-1 lg:grid-cols-3 gap-5 mb-6">
      <!-- 7-day trend chart -->
      <div class="lg:col-span-2 bg-white rounded-2xl border border-gray-200 shadow-sm p-5">
        <h3 class="text-sm font-semibold text-gray-900 mb-4">최근 7일 실행 추이</h3>
        <div class="flex items-end gap-2 h-36">
          <div
            v-for="day in stats.daily_trend"
            :key="day.date"
            class="flex-1 flex flex-col items-center gap-1"
          >
            <!-- Stacked bars -->
            <div class="relative w-full flex flex-col items-center justify-end h-28">
              <div
                v-if="day.total > 0"
                class="w-full max-w-[28px] rounded-t-md flex flex-col justify-end overflow-hidden transition-all duration-300"
                :style="{ height: barHeight(day.total) }"
              >
                <div class="bg-emerald-400" :style="{ height: day.total > 0 ? (day.success / day.total * 100) + '%' : '0%' }" />
                <div class="bg-red-400" :style="{ height: day.total > 0 ? (day.failed / day.total * 100) + '%' : '0%' }" />
                <div class="bg-gray-300" :style="{ height: day.total > 0 ? (day.cancelled / day.total * 100) + '%' : '0%' }" />
              </div>
              <div v-else class="w-full max-w-[28px] h-1 bg-gray-100 rounded" />
              <span class="text-[10px] text-gray-500 font-medium mt-1">{{ day.total }}</span>
            </div>
            <span class="text-[10px] text-gray-400">{{ formatDate(day.date) }}</span>
            <span class="text-[9px] text-gray-300">{{ dayLabel(day.date) }}</span>
          </div>
        </div>
        <!-- Legend -->
        <div class="flex items-center gap-4 mt-3 pt-3 border-t border-gray-100">
          <span class="flex items-center gap-1.5 text-[10px] text-gray-500"><span class="w-2 h-2 rounded-sm bg-emerald-400" />성공</span>
          <span class="flex items-center gap-1.5 text-[10px] text-gray-500"><span class="w-2 h-2 rounded-sm bg-red-400" />실패</span>
          <span class="flex items-center gap-1.5 text-[10px] text-gray-500"><span class="w-2 h-2 rounded-sm bg-gray-300" />취소</span>
        </div>
      </div>

      <!-- Top workflows -->
      <div class="bg-white rounded-2xl border border-gray-200 shadow-sm p-5">
        <h3 class="text-sm font-semibold text-gray-900 mb-4">인기 워크플로우 Top 5</h3>
        <div v-if="stats.top_workflows.length === 0" class="text-center py-8">
          <p class="text-xs text-gray-400">실행 기록이 없습니다</p>
        </div>
        <div v-else class="space-y-3">
          <div
            v-for="(wf, i) in stats.top_workflows"
            :key="wf.id"
            class="flex items-center gap-3"
          >
            <span :class="[
              'w-6 h-6 rounded-lg flex items-center justify-center text-[10px] font-bold',
              i === 0 ? 'bg-amber-100 text-amber-700' : i === 1 ? 'bg-gray-200 text-gray-600' : 'bg-gray-100 text-gray-500'
            ]">{{ i + 1 }}</span>
            <div class="flex-1 min-w-0">
              <p class="text-sm font-medium text-gray-900 truncate">{{ wf.name }}</p>
              <div class="mt-1 w-full h-1 bg-gray-100 rounded-full overflow-hidden">
                <div class="h-full bg-blue-400 rounded-full" :style="{ width: (wf.count / stats.top_workflows[0].count * 100) + '%' }" />
              </div>
            </div>
            <span class="text-xs font-semibold text-gray-500 tabular-nums">{{ wf.count }}회</span>
          </div>
        </div>
      </div>
    </div>

    <!-- Row 3: Performance + Hourly Distribution -->
    <div v-if="stats?.performance" class="grid grid-cols-1 lg:grid-cols-3 gap-5 mb-6">
      <!-- Performance metrics -->
      <div class="bg-white rounded-2xl border border-gray-200 shadow-sm p-5">
        <h3 class="text-sm font-semibold text-gray-900 mb-4">실행 성능</h3>
        <div class="space-y-4">
          <div class="flex items-center justify-between">
            <span class="text-xs text-gray-500">평균 실행 시간</span>
            <span class="text-sm font-bold text-gray-900">{{ formatDuration(stats.performance.avg_duration_sec) }}</span>
          </div>
          <div class="flex items-center justify-between">
            <span class="text-xs text-gray-500">최소</span>
            <span class="text-sm font-semibold text-emerald-600">{{ formatDuration(stats.performance.min_duration_sec) }}</span>
          </div>
          <div class="flex items-center justify-between">
            <span class="text-xs text-gray-500">최대</span>
            <span class="text-sm font-semibold text-red-500">{{ formatDuration(stats.performance.max_duration_sec) }}</span>
          </div>
          <div class="pt-3 border-t border-gray-100">
            <span class="text-[10px] text-gray-400">최근 {{ stats.performance.sample_count }}건 기준</span>
          </div>
        </div>
      </div>

      <!-- Slowest workflows -->
      <div v-if="stats.slowest_workflows?.length > 0" class="bg-white rounded-2xl border border-gray-200 shadow-sm p-5">
        <h3 class="text-sm font-semibold text-gray-900 mb-4">가장 느린 워크플로우</h3>
        <div class="space-y-3">
          <div v-for="(wf, i) in stats.slowest_workflows" :key="i" class="flex items-center gap-3">
            <div :class="[
              'w-6 h-6 rounded-lg flex items-center justify-center text-[10px] font-bold',
              i === 0 ? 'bg-red-100 text-red-700' : i === 1 ? 'bg-orange-100 text-orange-600' : 'bg-gray-100 text-gray-500'
            ]">{{ i + 1 }}</div>
            <div class="flex-1 min-w-0">
              <p class="text-xs font-medium text-gray-900 truncate">{{ wf.name }}</p>
              <div class="mt-1 w-full h-1 bg-gray-100 rounded-full overflow-hidden">
                <div class="h-full bg-orange-400 rounded-full" :style="{ width: (wf.avg_sec / stats.slowest_workflows[0].avg_sec * 100) + '%' }" />
              </div>
            </div>
            <span class="text-xs font-semibold text-gray-500 tabular-nums whitespace-nowrap">{{ formatDuration(wf.avg_sec) }}</span>
          </div>
        </div>
      </div>

      <!-- Hourly distribution -->
      <div v-if="stats.hourly_distribution" class="bg-white rounded-2xl border border-gray-200 shadow-sm p-5">
        <h3 class="text-sm font-semibold text-gray-900 mb-4">시간대별 실행 분포</h3>
        <div class="flex items-end gap-px h-24">
          <div
            v-for="h in stats.hourly_distribution"
            :key="h.hour"
            class="flex-1 flex flex-col items-center justify-end"
            :title="`${h.hour}시: ${h.count}건`"
          >
            <div
              :class="[
                'w-full rounded-t-sm transition-all duration-300',
                h.count > 0 ? 'bg-blue-400 hover:bg-blue-500' : 'bg-gray-100',
              ]"
              :style="{ height: hourlyBarHeight(h.count), minHeight: '2px' }"
            />
          </div>
        </div>
        <div class="flex justify-between mt-1.5">
          <span class="text-[9px] text-gray-400">0시</span>
          <span class="text-[9px] text-gray-400">6시</span>
          <span class="text-[9px] text-gray-400">12시</span>
          <span class="text-[9px] text-gray-400">18시</span>
          <span class="text-[9px] text-gray-400">24시</span>
        </div>
        <p class="text-[10px] text-gray-400 mt-2">최근 7일 기준</p>
      </div>
    </div>

    <!-- Recent failures -->
    <div v-if="recentFailures.length > 0" class="bg-white rounded-2xl border border-red-100 shadow-sm mb-6">
      <div class="px-5 py-3.5 border-b border-red-50 flex items-center gap-2">
        <svg class="w-4 h-4 text-red-500" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
          <circle cx="12" cy="12" r="10" /><path stroke-linecap="round" stroke-linejoin="round" d="M15 9l-6 6M9 9l6 6" />
        </svg>
        <h3 class="text-sm font-semibold text-red-700">최근 실패한 실행</h3>
        <span class="text-[10px] text-red-400 ml-auto">{{ recentFailures.length }}건</span>
      </div>
      <div class="divide-y divide-red-50">
        <div
          v-for="exec in recentFailures"
          :key="exec.id"
          class="flex items-center gap-4 px-5 py-3 hover:bg-red-50/30 transition-colors cursor-pointer"
          @click="router.push(`/executions/${exec.id}`)"
        >
          <div class="flex-1 min-w-0">
            <p class="text-sm font-medium text-gray-900 truncate">{{ exec.workflow_name || '(삭제됨)' }}</p>
            <p v-if="exec.error_message" class="text-xs text-red-500 truncate mt-0.5 max-w-md">{{ exec.error_message }}</p>
          </div>
          <span class="text-xs text-gray-400 shrink-0">{{ timeAgo(exec.started_at) }}</span>
          <button
            class="inline-flex items-center gap-1 px-2.5 py-1.5 text-xs font-medium text-blue-600 bg-blue-50 rounded-lg hover:bg-blue-100 transition-colors disabled:opacity-50 shrink-0"
            :disabled="rerunningId === exec.id"
            @click.stop="handleQuickRerun(exec.id)"
          >
            <svg v-if="rerunningId === exec.id" class="animate-spin w-3 h-3" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4" fill="none"/><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"/></svg>
            <svg v-else class="w-3 h-3" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"/></svg>
            재실행
          </button>
        </div>
      </div>
    </div>

    <!-- Recent executions table -->
    <div class="bg-white rounded-2xl border border-gray-200 shadow-sm">
      <div class="px-6 py-4 border-b border-gray-100 flex items-center justify-between">
        <h2 class="text-sm font-semibold text-gray-900">최근 실행 기록</h2>
        <span class="text-xs text-gray-400">총 {{ summary.total_executions }}건</span>
      </div>

      <!-- Empty state -->
      <div v-if="summary.recent_executions.length === 0" class="py-16 text-center">
        <div class="w-12 h-12 mx-auto rounded-full bg-gray-100 flex items-center justify-center mb-3">
          <svg class="w-6 h-6 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8" d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2" />
          </svg>
        </div>
        <p class="text-sm text-gray-500">아직 실행 기록이 없습니다</p>
        <p class="text-xs text-gray-400 mt-1">워크플로우를 실행하면 여기에 표시됩니다</p>
      </div>

      <!-- Table -->
      <table v-else class="w-full">
        <thead>
          <tr class="text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
            <th class="px-6 py-3">워크플로우</th>
            <th class="px-6 py-3">상태</th>
            <th class="px-6 py-3">시작 시간</th>
            <th class="px-6 py-3">실행 ID</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-gray-100">
          <tr
            v-for="exec in summary.recent_executions"
            :key="exec.id"
            class="hover:bg-gray-50/50 transition-colors cursor-pointer"
            @click="$router.push(`/executions/${exec.id}`)"
          >
            <td class="px-6 py-3.5">
              <span class="text-sm font-medium text-gray-900">{{ exec.workflow_name || '이름 없음' }}</span>
            </td>
            <td class="px-6 py-3.5">
              <span
                class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ring-1 ring-inset"
                :class="statusBadge(exec.status)"
              >
                {{ statusLabel(exec.status) }}
              </span>
            </td>
            <td class="px-6 py-3.5 text-sm text-gray-500">
              {{ timeAgo(exec.started_at) }}
            </td>
            <td class="px-6 py-3.5">
              <code class="text-xs text-gray-400 font-mono">{{ exec.id.slice(0, 8) }}</code>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>
