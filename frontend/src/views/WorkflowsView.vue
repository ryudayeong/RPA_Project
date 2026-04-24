<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { workflowsApi } from '@/api'
import { useNotificationStore } from '@/stores/notifications'
import type { WorkflowResponse } from '@/types/api'

const route = useRoute()
const router = useRouter()
const toast = useNotificationStore()
const projectId = route.params.projectId as string

const workflows = ref<WorkflowResponse[]>([])
const loading = ref(true)
const error = ref<string | null>(null)

// 생성 모달
const showModal = ref(false)
const newName = ref('')
const newDesc = ref('')
const creating = ref(false)

onMounted(async () => {
  await loadWorkflows()
})

async function loadWorkflows() {
  loading.value = true
  error.value = null
  try {
    workflows.value = await workflowsApi.getByProject(projectId)
  } catch (e: any) {
    error.value = e.response?.data?.detail ?? '워크플로우를 불러올 수 없습니다'
  } finally {
    loading.value = false
  }
}

async function handleCreate() {
  if (!newName.value.trim()) return
  creating.value = true
  try {
    const wf = await workflowsApi.create(projectId, {
      name: newName.value.trim(),
      description: newDesc.value.trim() || undefined,
      definition: { nodes: [], edges: [] },
    })
    showModal.value = false
    newName.value = ''
    newDesc.value = ''
    toast.success('워크플로우 생성 완료', `"${wf.name}" 에디터로 이동합니다`)
    // 생성 후 에디터로 이동
    router.push(`/workflows/${wf.id}/editor`)
  } catch (e: any) {
    toast.error('워크플로우 생성 실패', e.response?.data?.detail ?? '알 수 없는 오류')
  } finally {
    creating.value = false
  }
}

async function handleExecute(wfId: string, event: Event) {
  event.stopPropagation()
  try {
    const exec = await workflowsApi.execute(wfId)
    toast.success('워크플로우 실행 시작', '실행 상세 페이지로 이동합니다')
    router.push(`/executions/${exec.id}`)
  } catch (e: any) {
    toast.error('워크플로우 실행 실패', e.response?.data?.detail ?? '알 수 없는 오류')
  }
}

async function handleDelete(wfId: string, event: Event) {
  event.stopPropagation()
  if (!confirm('정말 삭제하시겠습니까?')) return
  try {
    await workflowsApi.delete(wfId)
    toast.success('워크플로우 삭제 완료')
    await loadWorkflows()
  } catch (e: any) {
    toast.error('워크플로우 삭제 실패', e.response?.data?.detail ?? '알 수 없는 오류')
  }
}

function timeFormat(d: string) {
  return new Date(d).toLocaleDateString('ko-KR', { year: 'numeric', month: 'short', day: 'numeric' })
}

function nodeCount(wf: WorkflowResponse): number {
  const def = wf.definition as any
  return def?.nodes?.length ?? 0
}
</script>

<template>
  <div>
    <!-- Breadcrumb + Header -->
    <div class="flex items-center gap-2 text-sm text-gray-400 mb-1">
      <router-link to="/projects" class="hover:text-blue-600 transition-colors">프로젝트</router-link>
      <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7" />
      </svg>
      <span class="text-gray-600">워크플로우</span>
    </div>

    <div class="flex items-center justify-between mb-6 mt-2">
      <div>
        <h2 class="text-xl font-bold text-gray-900">워크플로우</h2>
        <p class="text-sm text-gray-500 mt-0.5">RPA 자동화 시나리오를 관리합니다</p>
      </div>
      <button
        class="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-blue-600 text-sm font-semibold text-white shadow-md shadow-blue-600/25 hover:bg-blue-700 active:scale-[0.98] transition-all"
        @click="showModal = true"
      >
        <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4" />
        </svg>
        새 워크플로우
      </button>
    </div>

    <!-- Error -->
    <div v-if="error" class="mb-4 flex items-start gap-3 rounded-xl bg-red-50 border border-red-100 px-4 py-3.5">
      <svg class="w-5 h-5 text-red-500 shrink-0 mt-0.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 9v2m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
      </svg>
      <span class="text-sm text-red-700">{{ error }}</span>
    </div>

    <!-- Loading -->
    <div v-if="loading" class="flex items-center justify-center h-64">
      <svg class="animate-spin h-8 w-8 text-blue-600" viewBox="0 0 24 24">
        <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4" fill="none" />
        <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
      </svg>
    </div>

    <!-- Empty -->
    <div v-else-if="workflows.length === 0" class="text-center py-20">
      <div class="w-14 h-14 mx-auto rounded-full bg-gray-100 flex items-center justify-center mb-4">
        <svg class="w-7 h-7 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8" d="M4 5a1 1 0 011-1h14a1 1 0 011 1v2a1 1 0 01-1 1H5a1 1 0 01-1-1V5zm0 8a1 1 0 011-1h6a1 1 0 011 1v6a1 1 0 01-1 1H5a1 1 0 01-1-1v-6z" />
        </svg>
      </div>
      <p class="text-sm text-gray-500">이 프로젝트에 워크플로우가 없습니다</p>
      <button class="mt-3 text-sm font-medium text-blue-600 hover:text-blue-500" @click="showModal = true">
        첫 번째 워크플로우 만들기 →
      </button>
    </div>

    <!-- Workflow list -->
    <div v-else class="space-y-3">
      <div
        v-for="wf in workflows"
        :key="wf.id"
        class="bg-white rounded-2xl border border-gray-200 p-5 shadow-sm hover:shadow-md hover:border-gray-300 transition-all cursor-pointer group"
        @click="router.push(`/workflows/${wf.id}/editor`)"
      >
        <div class="flex items-center justify-between">
          <div class="flex items-center gap-4">
            <div class="w-10 h-10 rounded-xl bg-violet-50 flex items-center justify-center shrink-0">
              <svg class="w-5 h-5 text-violet-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8" d="M4 5a1 1 0 011-1h14a1 1 0 011 1v2a1 1 0 01-1 1H5a1 1 0 01-1-1V5zm0 8a1 1 0 011-1h6a1 1 0 011 1v6a1 1 0 01-1 1H5a1 1 0 01-1-1v-6z" />
              </svg>
            </div>
            <div>
              <h3 class="text-sm font-semibold text-gray-900 group-hover:text-blue-600 transition-colors">
                {{ wf.name }}
              </h3>
              <p class="text-xs text-gray-400 mt-0.5">
                노드 {{ nodeCount(wf) }}개 · {{ timeFormat(wf.updated_at) }} 수정
              </p>
            </div>
          </div>

          <div class="flex items-center gap-2 opacity-0 group-hover:opacity-100 transition-opacity">
            <!-- 실행 버튼 -->
            <button
              class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-green-50 text-green-700 text-xs font-medium hover:bg-green-100 transition-colors"
              @click="handleExecute(wf.id, $event)"
            >
              <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M14.752 11.168l-3.197-2.132A1 1 0 0010 9.87v4.263a1 1 0 001.555.832l3.197-2.132a1 1 0 000-1.664z" />
              </svg>
              실행
            </button>
            <!-- 삭제 버튼 -->
            <button
              class="p-1.5 rounded-lg text-gray-400 hover:bg-red-50 hover:text-red-500 transition-all"
              @click="handleDelete(wf.id, $event)"
            >
              <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
              </svg>
            </button>
          </div>
        </div>

        <p v-if="wf.description" class="mt-2 ml-14 text-sm text-gray-500 line-clamp-1">
          {{ wf.description }}
        </p>
      </div>
    </div>

    <!-- Create Modal -->
    <Teleport to="body">
      <Transition
        enter-active-class="transition duration-200 ease-out"
        enter-from-class="opacity-0"
        enter-to-class="opacity-100"
        leave-active-class="transition duration-150 ease-in"
        leave-from-class="opacity-100"
        leave-to-class="opacity-0"
      >
        <div v-if="showModal" class="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div class="absolute inset-0 bg-black/40 backdrop-blur-sm" @click="showModal = false" />
          <div class="relative bg-white rounded-2xl shadow-2xl w-full max-w-md p-6">
            <h3 class="text-lg font-bold text-gray-900">새 워크플로우</h3>
            <form class="mt-5 space-y-4" @submit.prevent="handleCreate">
              <div>
                <label class="block text-sm font-medium text-gray-700 mb-1.5">워크플로우 이름</label>
                <input
                  v-model="newName"
                  type="text"
                  required
                  placeholder="예: 매일 뉴스 크롤링"
                  class="block w-full rounded-xl border border-gray-200 bg-white px-4 py-3 text-sm shadow-sm hover:border-gray-300 focus:outline-none focus:ring-2 focus:ring-blue-500/40 focus:border-blue-500 transition-all"
                />
              </div>
              <div>
                <label class="block text-sm font-medium text-gray-700 mb-1.5">설명 (선택)</label>
                <textarea
                  v-model="newDesc"
                  rows="3"
                  placeholder="이 워크플로우가 수행할 작업"
                  class="block w-full rounded-xl border border-gray-200 bg-white px-4 py-3 text-sm shadow-sm hover:border-gray-300 focus:outline-none focus:ring-2 focus:ring-blue-500/40 focus:border-blue-500 transition-all resize-none"
                />
              </div>
              <div class="flex gap-3 pt-2">
                <button
                  type="button"
                  class="flex-1 rounded-xl border border-gray-200 px-4 py-2.5 text-sm font-medium text-gray-700 hover:bg-gray-50 transition-colors"
                  @click="showModal = false"
                >
                  취소
                </button>
                <button
                  type="submit"
                  :disabled="creating"
                  class="flex-1 rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white shadow-md shadow-blue-600/25 hover:bg-blue-700 active:scale-[0.98] disabled:opacity-50 transition-all"
                >
                  {{ creating ? '생성 중...' : '생성 및 편집' }}
                </button>
              </div>
            </form>
          </div>
        </div>
      </Transition>
    </Teleport>
  </div>
</template>
