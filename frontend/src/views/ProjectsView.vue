<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { projectsApi } from '@/api'
import { useNotificationStore } from '@/stores/notifications'
import type { ProjectResponse } from '@/types/api'

const router = useRouter()
const toast = useNotificationStore()
const projects = ref<ProjectResponse[]>([])
const loading = ref(true)
const error = ref<string | null>(null)
const searchQuery = ref('')

// 생성 모달
const showModal = ref(false)
const newName = ref('')
const newDesc = ref('')
const creating = ref(false)

// 수정 모달
const showEditModal = ref(false)
const editId = ref('')
const editName = ref('')
const editDesc = ref('')
const editing = ref(false)

// 삭제 확인 모달
const deleteTarget = ref<ProjectResponse | null>(null)
const deleting = ref(false)

const filteredProjects = computed(() => {
  if (!searchQuery.value.trim()) return projects.value
  const q = searchQuery.value.toLowerCase()
  return projects.value.filter(
    (p) => p.name.toLowerCase().includes(q) || (p.description || '').toLowerCase().includes(q)
  )
})

onMounted(async () => {
  await loadProjects()
})

async function loadProjects() {
  loading.value = true
  error.value = null
  try {
    projects.value = await projectsApi.getAll()
  } catch (e: any) {
    error.value = e.response?.data?.detail ?? '프로젝트 목록을 불러올 수 없습니다'
  } finally {
    loading.value = false
  }
}

async function handleCreate() {
  if (!newName.value.trim()) return
  creating.value = true
  try {
    const created = await projectsApi.create({ name: newName.value.trim(), description: newDesc.value.trim() || undefined })
    showModal.value = false
    newName.value = ''
    newDesc.value = ''
    toast.success('프로젝트 생성 완료', `"${created.name}" 프로젝트가 생성되었습니다`)
    await loadProjects()
  } catch (e: any) {
    toast.error('프로젝트 생성 실패', e.response?.data?.detail ?? '알 수 없는 오류')
  } finally {
    creating.value = false
  }
}

function openEdit(project: ProjectResponse) {
  editId.value = project.id
  editName.value = project.name
  editDesc.value = project.description || ''
  showEditModal.value = true
}

async function handleEdit() {
  if (!editName.value.trim()) return
  editing.value = true
  try {
    await projectsApi.update(editId.value, {
      name: editName.value.trim(),
      description: editDesc.value.trim() || undefined,
    })
    showEditModal.value = false
    toast.success('프로젝트 수정 완료', `"${editName.value}" 수정이 저장되었습니다`)
    await loadProjects()
  } catch (e: any) {
    toast.error('프로젝트 수정 실패', e.response?.data?.detail ?? '알 수 없는 오류')
  } finally {
    editing.value = false
  }
}

async function handleDelete() {
  if (!deleteTarget.value) return
  deleting.value = true
  try {
    const name = deleteTarget.value.name
    await projectsApi.delete(deleteTarget.value.id)
    deleteTarget.value = null
    toast.success('프로젝트 삭제 완료', `"${name}" 프로젝트가 삭제되었습니다`)
    await loadProjects()
  } catch (e: any) {
    toast.error('프로젝트 삭제 실패', e.response?.data?.detail ?? '알 수 없는 오류')
  } finally {
    deleting.value = false
  }
}

function timeFormat(d: string) {
  return new Date(d).toLocaleDateString('ko-KR', { year: 'numeric', month: 'short', day: 'numeric' })
}
</script>

<template>
  <div>
    <!-- Header -->
    <div class="flex items-center justify-between mb-6">
      <div>
        <h2 class="text-xl font-bold text-gray-900">프로젝트</h2>
        <p class="text-sm text-gray-500 mt-0.5">RPA 자동화 프로젝트를 관리합니다</p>
      </div>
      <button
        class="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-blue-600 text-sm font-semibold text-white shadow-md shadow-blue-600/25 hover:bg-blue-700 active:scale-[0.98] transition-all"
        @click="showModal = true"
      >
        <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4" />
        </svg>
        새 프로젝트
      </button>
    </div>

    <!-- Search -->
    <div class="mb-5">
      <div class="relative max-w-sm">
        <svg class="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
        </svg>
        <input
          v-model="searchQuery"
          type="text"
          placeholder="프로젝트 검색..."
          class="w-full pl-10 pr-4 py-2.5 rounded-xl border border-gray-200 bg-white text-sm shadow-sm hover:border-gray-300 focus:outline-none focus:ring-2 focus:ring-blue-500/40 focus:border-blue-500 transition-all"
        />
      </div>
    </div>

    <!-- Error -->
    <div v-if="error" class="mb-4 flex items-start gap-3 rounded-xl bg-red-50 border border-red-100 px-4 py-3.5">
      <svg class="w-5 h-5 text-red-500 shrink-0 mt-0.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 9v2m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
      </svg>
      <span class="text-sm text-red-700">{{ error }}</span>
      <button class="ml-auto text-red-400 hover:text-red-600" @click="error = null">
        <svg class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12"/></svg>
      </button>
    </div>

    <!-- Loading -->
    <div v-if="loading" class="flex items-center justify-center h-64">
      <svg class="animate-spin h-8 w-8 text-blue-600" viewBox="0 0 24 24">
        <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4" fill="none" />
        <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
      </svg>
    </div>

    <!-- Empty -->
    <div v-else-if="projects.length === 0" class="text-center py-20">
      <div class="w-14 h-14 mx-auto rounded-full bg-gray-100 flex items-center justify-center mb-4">
        <svg class="w-7 h-7 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8" d="M3 7v10a2 2 0 002 2h14a2 2 0 002-2V9a2 2 0 00-2-2h-6l-2-2H5a2 2 0 00-2 2z" />
        </svg>
      </div>
      <p class="text-sm text-gray-500">아직 프로젝트가 없습니다</p>
      <button class="mt-3 text-sm font-medium text-blue-600 hover:text-blue-500" @click="showModal = true">
        첫 번째 프로젝트 만들기 →
      </button>
    </div>

    <!-- No search results -->
    <div v-else-if="filteredProjects.length === 0" class="text-center py-16">
      <p class="text-sm text-gray-500">"{{ searchQuery }}" 검색 결과가 없습니다</p>
    </div>

    <!-- Project cards -->
    <div v-else class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
      <div
        v-for="project in filteredProjects"
        :key="project.id"
        class="bg-white rounded-2xl border border-gray-200 p-5 shadow-sm hover:shadow-md hover:border-gray-300 transition-all cursor-pointer group"
        @click="router.push(`/projects/${project.id}/workflows`)"
      >
        <div class="flex items-start justify-between">
          <div class="w-10 h-10 rounded-xl bg-blue-50 flex items-center justify-center shrink-0">
            <svg class="w-5 h-5 text-blue-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8" d="M3 7v10a2 2 0 002 2h14a2 2 0 002-2V9a2 2 0 00-2-2h-6l-2-2H5a2 2 0 00-2 2z" />
            </svg>
          </div>
          <div class="flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
            <button
              class="p-1.5 rounded-lg text-gray-400 hover:bg-blue-50 hover:text-blue-500 transition-all"
              title="수정"
              @click.stop="openEdit(project)"
            >
              <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
              </svg>
            </button>
            <button
              class="p-1.5 rounded-lg text-gray-400 hover:bg-red-50 hover:text-red-500 transition-all"
              title="삭제"
              @click.stop="deleteTarget = project"
            >
              <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
              </svg>
            </button>
          </div>
        </div>

        <h3 class="mt-3 text-base font-semibold text-gray-900 group-hover:text-blue-600 transition-colors">
          {{ project.name }}
        </h3>
        <p class="mt-1 text-sm text-gray-500 line-clamp-2">
          {{ project.description || '설명 없음' }}
        </p>

        <div class="mt-4 flex items-center justify-between text-xs text-gray-400">
          <span class="flex items-center gap-1">
            <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 5a1 1 0 011-1h14a1 1 0 011 1v2a1 1 0 01-1 1H5a1 1 0 01-1-1V5z" />
            </svg>
            워크플로우 {{ project.workflows_count }}개
          </span>
          <span>{{ timeFormat(project.created_at) }}</span>
        </div>
      </div>
    </div>

    <!-- Create Modal -->
    <Teleport to="body">
      <Transition enter-active-class="transition duration-200 ease-out" enter-from-class="opacity-0" enter-to-class="opacity-100" leave-active-class="transition duration-150 ease-in" leave-from-class="opacity-100" leave-to-class="opacity-0">
        <div v-if="showModal" class="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div class="absolute inset-0 bg-black/40 backdrop-blur-sm" @click="showModal = false" />
          <div class="relative bg-white rounded-2xl shadow-2xl w-full max-w-md p-6">
            <h3 class="text-lg font-bold text-gray-900">새 프로젝트</h3>
            <form class="mt-5 space-y-4" @submit.prevent="handleCreate">
              <div>
                <label class="block text-sm font-medium text-gray-700 mb-1.5">프로젝트 이름</label>
                <input v-model="newName" type="text" required placeholder="예: 네이버 뉴스 수집" class="block w-full rounded-xl border border-gray-200 bg-white px-4 py-3 text-sm shadow-sm hover:border-gray-300 focus:outline-none focus:ring-2 focus:ring-blue-500/40 focus:border-blue-500 transition-all" />
              </div>
              <div>
                <label class="block text-sm font-medium text-gray-700 mb-1.5">설명 (선택)</label>
                <textarea v-model="newDesc" rows="3" placeholder="이 프로젝트에 대한 간단한 설명" class="block w-full rounded-xl border border-gray-200 bg-white px-4 py-3 text-sm shadow-sm hover:border-gray-300 focus:outline-none focus:ring-2 focus:ring-blue-500/40 focus:border-blue-500 transition-all resize-none" />
              </div>
              <div class="flex gap-3 pt-2">
                <button type="button" class="flex-1 rounded-xl border border-gray-200 px-4 py-2.5 text-sm font-medium text-gray-700 hover:bg-gray-50 transition-colors" @click="showModal = false">취소</button>
                <button type="submit" :disabled="creating" class="flex-1 rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white shadow-md shadow-blue-600/25 hover:bg-blue-700 active:scale-[0.98] disabled:opacity-50 transition-all">
                  {{ creating ? '생성 중...' : '생성' }}
                </button>
              </div>
            </form>
          </div>
        </div>
      </Transition>
    </Teleport>

    <!-- Edit Modal -->
    <Teleport to="body">
      <Transition enter-active-class="transition duration-200 ease-out" enter-from-class="opacity-0" enter-to-class="opacity-100" leave-active-class="transition duration-150 ease-in" leave-from-class="opacity-100" leave-to-class="opacity-0">
        <div v-if="showEditModal" class="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div class="absolute inset-0 bg-black/40 backdrop-blur-sm" @click="showEditModal = false" />
          <div class="relative bg-white rounded-2xl shadow-2xl w-full max-w-md p-6">
            <h3 class="text-lg font-bold text-gray-900">프로젝트 수정</h3>
            <form class="mt-5 space-y-4" @submit.prevent="handleEdit">
              <div>
                <label class="block text-sm font-medium text-gray-700 mb-1.5">프로젝트 이름</label>
                <input v-model="editName" type="text" required class="block w-full rounded-xl border border-gray-200 bg-white px-4 py-3 text-sm shadow-sm hover:border-gray-300 focus:outline-none focus:ring-2 focus:ring-blue-500/40 focus:border-blue-500 transition-all" />
              </div>
              <div>
                <label class="block text-sm font-medium text-gray-700 mb-1.5">설명 (선택)</label>
                <textarea v-model="editDesc" rows="3" class="block w-full rounded-xl border border-gray-200 bg-white px-4 py-3 text-sm shadow-sm hover:border-gray-300 focus:outline-none focus:ring-2 focus:ring-blue-500/40 focus:border-blue-500 transition-all resize-none" />
              </div>
              <div class="flex gap-3 pt-2">
                <button type="button" class="flex-1 rounded-xl border border-gray-200 px-4 py-2.5 text-sm font-medium text-gray-700 hover:bg-gray-50 transition-colors" @click="showEditModal = false">취소</button>
                <button type="submit" :disabled="editing" class="flex-1 rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white shadow-md shadow-blue-600/25 hover:bg-blue-700 active:scale-[0.98] disabled:opacity-50 transition-all">
                  {{ editing ? '저장 중...' : '저장' }}
                </button>
              </div>
            </form>
          </div>
        </div>
      </Transition>
    </Teleport>

    <!-- Delete Confirmation Modal -->
    <Teleport to="body">
      <Transition enter-active-class="transition duration-200 ease-out" enter-from-class="opacity-0" enter-to-class="opacity-100" leave-active-class="transition duration-150 ease-in" leave-from-class="opacity-100" leave-to-class="opacity-0">
        <div v-if="deleteTarget" class="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div class="absolute inset-0 bg-black/40 backdrop-blur-sm" @click="deleteTarget = null" />
          <div class="relative bg-white rounded-2xl shadow-2xl w-full max-w-sm p-6 text-center">
            <div class="w-12 h-12 mx-auto rounded-full bg-red-50 flex items-center justify-center mb-4">
              <svg class="w-6 h-6 text-red-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
              </svg>
            </div>
            <h3 class="text-base font-semibold text-gray-900 mb-1">프로젝트 삭제</h3>
            <p class="text-sm text-gray-500 mb-1">"{{ deleteTarget.name }}"을(를) 삭제하시겠습니까?</p>
            <p class="text-xs text-red-500 mb-5">하위 워크플로우와 실행 기록이 모두 삭제됩니다.</p>
            <div class="flex gap-3">
              <button class="flex-1 rounded-xl border border-gray-200 px-4 py-2.5 text-sm font-medium text-gray-700 hover:bg-gray-50 transition-colors" @click="deleteTarget = null">취소</button>
              <button :disabled="deleting" class="flex-1 rounded-xl bg-red-600 px-4 py-2.5 text-sm font-semibold text-white shadow-md shadow-red-600/25 hover:bg-red-700 active:scale-[0.98] disabled:opacity-50 transition-all" @click="handleDelete">
                {{ deleting ? '삭제 중...' : '삭제' }}
              </button>
            </div>
          </div>
        </div>
      </Transition>
    </Teleport>
  </div>
</template>
