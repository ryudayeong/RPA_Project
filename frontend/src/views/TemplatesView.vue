<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { useRouter } from 'vue-router'
import { templatesApi } from '@/api'
import { useNotificationStore } from '@/stores/notifications'
import type { TemplateInfo } from '@/api'

const router = useRouter()
const toast = useNotificationStore()

const templates = ref<TemplateInfo[]>([])
const categories = ref<string[]>([])
const selectedCategory = ref<string>('')
const loading = ref(false)
const deploying = ref<string | null>(null)
const successMessage = ref('')

const difficultyConfig: Record<string, { label: string; color: string }> = {
  beginner: { label: 'Beginner', color: 'bg-emerald-100 text-emerald-700' },
  intermediate: { label: 'Intermediate', color: 'bg-amber-100 text-amber-700' },
  advanced: { label: 'Advanced', color: 'bg-rose-100 text-rose-700' },
}


const filteredTemplates = computed(() => {
  if (!selectedCategory.value) return templates.value
  return templates.value.filter(t => t.category === selectedCategory.value)
})

async function loadTemplates() {
  loading.value = true
  try {
    const data = await templatesApi.getAll()
    templates.value = data.templates
    categories.value = data.categories
  } catch (e) {
    console.error('Failed to load templates:', e)
  } finally {
    loading.value = false
  }
}

async function deployTemplate(templateId: string) {
  deploying.value = templateId
  successMessage.value = ''
  try {
    const result = await templatesApi.deploy(templateId)
    toast.success('템플릿 배포 완료', result.message)
    setTimeout(() => {
      router.push(`/workflows/${result.workflow_id}/editor`)
    }, 1500)
  } catch (e: any) {
    toast.error('템플릿 배포 실패', e.response?.data?.detail ?? '알 수 없는 오류')
  } finally {
    deploying.value = null
  }
}

onMounted(loadTemplates)
</script>

<template>
  <div class="max-w-7xl mx-auto px-6 py-8">
    <!-- Header -->
    <div class="mb-8">
      <h1 class="text-2xl font-bold text-gray-900">Workflow Templates</h1>
      <p class="mt-1 text-sm text-gray-500">
        Production-ready workflow templates. Deploy instantly and customize as needed.
      </p>
    </div>

    <!-- Success Message -->
    <div v-if="successMessage" class="mb-6 rounded-lg bg-emerald-50 border border-emerald-200 p-4">
      <div class="flex items-center gap-2">
        <svg class="w-5 h-5 text-emerald-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7" />
        </svg>
        <p class="text-sm font-medium text-emerald-800">{{ successMessage }}</p>
      </div>
    </div>

    <!-- Category Filter -->
    <div class="flex gap-2 mb-6 flex-wrap">
      <button
        class="px-3 py-1.5 rounded-lg text-sm font-medium transition-colors"
        :class="selectedCategory === '' ? 'bg-gray-900 text-white' : 'bg-gray-100 text-gray-600 hover:bg-gray-200'"
        @click="selectedCategory = ''"
      >
        All
      </button>
      <button
        v-for="cat in categories"
        :key="cat"
        class="px-3 py-1.5 rounded-lg text-sm font-medium transition-colors"
        :class="selectedCategory === cat ? 'bg-gray-900 text-white' : 'bg-gray-100 text-gray-600 hover:bg-gray-200'"
        @click="selectedCategory = cat"
      >
        {{ cat }}
      </button>
    </div>

    <!-- Loading -->
    <div v-if="loading" class="flex justify-center py-20">
      <div class="animate-spin rounded-full h-8 w-8 border-2 border-gray-300 border-t-gray-900"></div>
    </div>

    <!-- Templates Grid -->
    <div v-else class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
      <div
        v-for="tmpl in filteredTemplates"
        :key="tmpl.id"
        class="bg-white rounded-xl border border-gray-200 p-5 hover:shadow-md transition-shadow group"
      >
        <!-- Category & Difficulty -->
        <div class="flex items-center justify-between mb-3">
          <span class="text-xs font-medium text-gray-400 uppercase tracking-wider">
            {{ tmpl.category }}
          </span>
          <span
            class="text-xs font-medium px-2 py-0.5 rounded-full"
            :class="difficultyConfig[tmpl.difficulty]?.color || 'bg-gray-100 text-gray-600'"
          >
            {{ difficultyConfig[tmpl.difficulty]?.label || tmpl.difficulty }}
          </span>
        </div>

        <!-- Name & Description -->
        <h3 class="text-base font-semibold text-gray-900 mb-1">{{ tmpl.name }}</h3>
        <p class="text-sm text-gray-500 mb-3 line-clamp-2">{{ tmpl.description }}</p>

        <!-- Tags -->
        <div class="flex flex-wrap gap-1.5 mb-4">
          <span
            v-for="tag in tmpl.tags"
            :key="tag"
            class="text-xs bg-gray-100 text-gray-500 px-2 py-0.5 rounded"
          >
            {{ tag }}
          </span>
        </div>

        <!-- Estimated Time -->
        <div class="flex items-center gap-1.5 mb-4 text-xs text-gray-400">
          <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
          </svg>
          {{ tmpl.estimated_time }}
        </div>

        <!-- Variables Preview -->
        <div v-if="Object.keys(tmpl.variables).length > 0" class="mb-4 p-2.5 rounded-lg bg-gray-50 border border-gray-100">
          <p class="text-xs font-medium text-gray-400 mb-1.5">Parameters</p>
          <div v-for="(val, key) in tmpl.variables" :key="key" class="flex items-center gap-2 text-xs">
            <span class="font-mono text-gray-500">{{ key }}:</span>
            <span class="text-gray-700 truncate">{{ val }}</span>
          </div>
        </div>

        <!-- Deploy Button -->
        <button
          class="w-full rounded-lg px-4 py-2 text-sm font-medium transition-all"
          :class="deploying === tmpl.id
            ? 'bg-gray-100 text-gray-400 cursor-not-allowed'
            : 'bg-gray-900 text-white hover:bg-gray-800 active:bg-gray-950'"
          :disabled="deploying === tmpl.id"
          @click="deployTemplate(tmpl.id)"
        >
          <span v-if="deploying === tmpl.id" class="flex items-center justify-center gap-2">
            <div class="animate-spin rounded-full h-4 w-4 border-2 border-gray-300 border-t-gray-600"></div>
            Deploying...
          </span>
          <span v-else>Deploy Workflow</span>
        </button>
      </div>
    </div>

    <!-- Empty State -->
    <div v-if="!loading && filteredTemplates.length === 0" class="text-center py-20">
      <p class="text-gray-400 text-sm">No templates found for this category.</p>
    </div>
  </div>
</template>
