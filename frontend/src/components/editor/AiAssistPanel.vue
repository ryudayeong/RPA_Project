<script setup lang="ts">
import { ref, computed } from 'vue'
import { agentApi } from '@/api'

const emit = defineEmits<{
  (e: 'add-nodes', nodes: any[], edges: any[]): void
}>()

const props = defineProps<{
  existingNodeCount: number
}>()

const instruction = ref('')
const isGenerating = ref(false)
const error = ref('')
const generatedResult = ref<{
  nodes: any[]
  edges: any[]
  plan_name: string
  plan_description: string
} | null>(null)

const previewSteps = computed(() => {
  if (!generatedResult.value) return []
  return generatedResult.value.nodes.map((n, i) => ({
    index: i + 1,
    label: n.data?.label || n.data?.type || '?',
    type: n.data?.type || '?',
  }))
})

async function handleGenerate() {
  if (!instruction.value.trim() || isGenerating.value) return

  isGenerating.value = true
  error.value = ''
  generatedResult.value = null

  try {
    const result = await agentApi.generateNodes(
      instruction.value.trim(),
      props.existingNodeCount + 1,
    )
    generatedResult.value = result
  } catch (e: any) {
    error.value = e.response?.data?.detail || e.message || 'AI 노드 생성 실패'
  } finally {
    isGenerating.value = false
  }
}

function handleAddToCanvas() {
  if (!generatedResult.value) return
  emit('add-nodes', generatedResult.value.nodes, generatedResult.value.edges)
  generatedResult.value = null
  instruction.value = ''
}

function handleKeydown(e: KeyboardEvent) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    handleGenerate()
  }
}
</script>

<template>
  <div class="flex flex-col h-full bg-white border-l border-gray-200">
    <!-- Header -->
    <div class="px-4 py-3 border-b border-gray-200 bg-gradient-to-r from-violet-50 to-blue-50">
      <div class="flex items-center gap-2">
        <div class="w-7 h-7 rounded-lg bg-gradient-to-br from-violet-500 to-blue-600 flex items-center justify-center">
          <svg class="w-3.5 h-3.5 text-white" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/>
          </svg>
        </div>
        <div>
          <h3 class="text-sm font-semibold text-gray-800">AI Assistant</h3>
          <p class="text-[10px] text-gray-500">자연어로 노드를 생성합니다</p>
        </div>
      </div>
    </div>

    <!-- Body -->
    <div class="flex-1 overflow-y-auto p-4 space-y-4">
      <!-- Input -->
      <div>
        <label class="block text-xs font-medium text-gray-600 mb-1.5">지시사항</label>
        <textarea
          v-model="instruction"
          rows="3"
          class="w-full px-3 py-2 rounded-lg border border-gray-300 text-sm placeholder:text-gray-400 focus:border-violet-500 focus:ring-2 focus:ring-violet-500/20 outline-none transition-all resize-none"
          placeholder="예: 네이버에서 뉴스 검색 후 제목을 추출해줘"
          :disabled="isGenerating"
          @keydown="handleKeydown"
        />
        <button
          class="mt-2 w-full inline-flex items-center justify-center gap-2 px-4 py-2 rounded-lg text-sm font-semibold transition-all duration-150"
          :class="isGenerating || !instruction.trim()
            ? 'bg-gray-100 text-gray-400 cursor-not-allowed'
            : 'bg-gradient-to-r from-violet-600 to-blue-600 text-white hover:from-violet-700 hover:to-blue-700 shadow-sm'"
          :disabled="isGenerating || !instruction.trim()"
          @click="handleGenerate"
        >
          <svg v-if="isGenerating" class="w-4 h-4 animate-spin" viewBox="0 0 24 24" fill="none">
            <circle cx="12" cy="12" r="10" stroke="currentColor" stroke-width="2.5" opacity="0.2"/>
            <path d="M12 2a10 10 0 0 1 10 10" stroke="currentColor" stroke-width="2.5" stroke-linecap="round"/>
          </svg>
          <svg v-else class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/>
          </svg>
          {{ isGenerating ? 'AI가 생성 중...' : '노드 생성' }}
        </button>
      </div>

      <!-- Error -->
      <div v-if="error" class="px-3 py-2.5 rounded-lg bg-rose-50 border border-rose-200 text-xs text-rose-700">
        {{ error }}
      </div>

      <!-- Generated Preview -->
      <div v-if="generatedResult" class="space-y-3">
        <div class="px-3 py-2.5 rounded-lg bg-violet-50 border border-violet-200">
          <p class="text-xs font-bold text-violet-800 mb-1">{{ generatedResult.plan_name }}</p>
          <p v-if="generatedResult.plan_description" class="text-[11px] text-violet-600">{{ generatedResult.plan_description }}</p>
        </div>

        <!-- Steps list -->
        <div class="space-y-1.5">
          <p class="text-[11px] font-bold text-gray-500 uppercase tracking-wider">생성된 노드 ({{ previewSteps.length }}개)</p>
          <div
            v-for="step in previewSteps"
            :key="step.index"
            class="flex items-center gap-2 px-3 py-2 rounded-md bg-gray-50 border border-gray-200"
          >
            <span class="w-5 h-5 rounded bg-violet-100 flex items-center justify-center text-[10px] font-bold text-violet-700 shrink-0">
              {{ step.index }}
            </span>
            <span class="text-xs font-medium text-gray-700 flex-1 truncate">{{ step.label }}</span>
            <span class="text-[10px] font-mono text-gray-400 shrink-0">{{ step.type }}</span>
          </div>
        </div>

        <!-- Add to canvas -->
        <button
          class="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-lg text-sm font-semibold bg-emerald-600 text-white hover:bg-emerald-700 shadow-sm transition-all duration-150"
          @click="handleAddToCanvas"
        >
          <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/>
          </svg>
          캔버스에 추가
        </button>
      </div>

      <!-- Help text (when empty) -->
      <div v-if="!generatedResult && !error && !isGenerating" class="pt-4">
        <p class="text-xs text-gray-400 leading-relaxed">
          AI가 지시에 맞는 워크플로우 노드를 생성합니다.
          생성된 노드는 미리보기 후 캔버스에 추가할 수 있습니다.
        </p>
        <div class="mt-4 space-y-2">
          <p class="text-[10px] font-bold text-gray-400 uppercase tracking-wider">예시</p>
          <button
            v-for="ex in [
              '구글 검색해서 결과를 저장',
              '네이버 뉴스 헤드라인 수집',
              '로그인 후 스크린샷 촬영',
            ]"
            :key="ex"
            class="w-full text-left px-3 py-2 rounded-md text-xs text-gray-500 bg-gray-50 hover:bg-violet-50 hover:text-violet-700 border border-gray-200 hover:border-violet-200 transition-all"
            @click="instruction = ex"
          >
            {{ ex }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>
