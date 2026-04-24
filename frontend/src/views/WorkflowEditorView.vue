<script setup lang="ts">
import { ref, onMounted, onUnmounted, markRaw } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { VueFlow, useVueFlow } from '@vue-flow/core'
import { Background } from '@vue-flow/background'
import { Controls } from '@vue-flow/controls'
import { workflowsApi } from '@/api'
import type { WorkflowResponse, WorkflowEdge } from '@/types/api'
import ActionNode from '@/components/editor/ActionNode.vue'
import NodeConfigPanel from '@/components/editor/NodeConfigPanel.vue'
import AiAssistPanel from '@/components/editor/AiAssistPanel.vue'

const route = useRoute()
const router = useRouter()
const workflowId = route.params.workflowId as string

const workflow = ref<WorkflowResponse | null>(null)
const loading = ref(true)
const saving = ref(false)
const saved = ref(false)
const executing = ref(false)
const error = ref<string | null>(null)
const selectedNode = ref<any>(null)
const validationResult = ref<{ valid: boolean; errors: string[]; warnings: string[] } | null>(null)
const validating = ref(false)
const cloning = ref(false)
const exporting = ref(false)
const showImportDialog = ref(false)
const importFile = ref<File | null>(null)
const importing = ref(false)
const hasUnsavedChanges = ref(false)
const autoSaveTimer = ref<ReturnType<typeof setInterval> | null>(null)
const lastAutoSave = ref<string | null>(null)
const autoSaveStatus = ref<'idle' | 'saving' | 'saved' | 'failed'>('idle')
const showAiPanel = ref(false)

const { onConnect, addEdges, onNodeClick, onPaneClick, getNodes, getEdges, setNodes, setEdges } = useVueFlow()

const nodeTypes = { action: markRaw(ActionNode) } as any

/* ── SVG icon definitions (inline, 18x18 viewBox) ── */
const icons: Record<string, string> = {
  /* Trigger: lightning bolt */
  manual_trigger: `<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M13 2L3 14h9l-1 8 10-12h-9l1-8z"/></svg>`,

  /* Browser: globe */
  url_navigate: `<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><path d="M2 12h20"/><path d="M12 2a15.3 15.3 0 014 10 15.3 15.3 0 01-4 10 15.3 15.3 0 01-4-10 15.3 15.3 0 014-10z"/></svg>`,

  /* Click: cursor pointer */
  click: `<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 4l7.07 17 2.51-7.39L21 11.07z"/></svg>`,

  /* Text input: keyboard */
  text_input: `<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="4" width="20" height="16" rx="2"/><path d="M6 8h.01M10 8h.01M14 8h.01M18 8h.01M6 12h.01M10 12h.01M14 12h.01M18 12h.01M8 16h8"/></svg>`,

  /* Text extract: clipboard with text */
  text_extract: `<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M16 4h2a2 2 0 012 2v14a2 2 0 01-2 2H6a2 2 0 01-2-2V6a2 2 0 012-2h2"/><rect x="8" y="2" width="8" height="4" rx="1"/><path d="M8 12h8M8 16h5"/></svg>`,

  /* Screenshot: camera */
  screenshot: `<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M23 19a2 2 0 01-2 2H3a2 2 0 01-2-2V8a2 2 0 012-2h4l2-3h6l2 3h4a2 2 0 012 2z"/><circle cx="12" cy="13" r="4"/></svg>`,

  /* Wait: clock */
  wait: `<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>`,

  /* File download: arrow-down into tray */
  file_download: `<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>`,

  /* File upload: arrow-up from tray */
  file_upload: `<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/></svg>`,

  /* Excel read: table / spreadsheet */
  excel_read: `<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 9h18M3 15h18M9 3v18M15 3v18"/></svg>`,

  /* Excel write: pencil on table */
  excel_write: `<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 9h18M3 15h12M9 3v18"/><path d="M17 16l3-3-1.5-1.5L15 15v2h2z"/></svg>`,

  /* CSV read: document with lines */
  csv_read: `<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="8" y1="13" x2="16" y2="13"/><line x1="8" y1="17" x2="16" y2="17"/></svg>`,

  /* Condition: git-branch / fork */
  condition: `<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="6" y1="3" x2="6" y2="15"/><circle cx="18" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><path d="M18 9a9 9 0 01-9 9"/></svg>`,

  /* Loop: refresh / repeat arrows */
  loop: `<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="17 1 21 5 17 9"/><path d="M3 11V9a4 4 0 014-4h14"/><polyline points="7 23 3 19 7 15"/><path d="M21 13v2a4 4 0 01-4 4H3"/></svg>`,

  /* Save JSON: hard drive / disk */
  save_json: `<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M19 21H5a2 2 0 01-2-2V5a2 2 0 012-2h11l5 5v11a2 2 0 01-2 2z"/><polyline points="17 21 17 13 7 13 7 21"/><polyline points="7 3 7 8 15 8"/></svg>`,

  /* Save TXT: file-text */
  save_txt: `<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="8" y1="13" x2="16" y2="13"/><line x1="8" y1="17" x2="12" y2="17"/></svg>`,

  /* Log: scroll / terminal */
  log: `<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="4 17 10 11 4 5"/><line x1="12" y1="19" x2="20" y2="19"/></svg>`,

  /* ── Advanced Browser ── */
  keyboard: `<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="4" width="20" height="16" rx="2"/><path d="M6 8h.01M10 8h.01M14 8h.01M18 8h.01M8 16h8"/></svg>`,
  select_option: `<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="18" height="18" rx="2"/><polyline points="8 10 12 14 16 10"/></svg>`,
  hover: `<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 8V6a2 2 0 00-2-2H4a2 2 0 00-2 2v7a2 2 0 002 2h8"/><path d="M14 13l3.5 7 1.5-3 3 1.5-3.5-7"/></svg>`,
  scroll: `<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v18M8 7l4-4 4 4M8 17l4 4 4-4"/></svg>`,
  iframe: `<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="3" width="20" height="18" rx="2"/><path d="M2 9h20M9 21V9"/></svg>`,
  element_exists: `<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/><path d="M8 11l2 2 4-4"/></svg>`,
  alert_handle: `<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 8A6 6 0 006 8c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 01-3.46 0"/></svg>`,
  tab_manage: `<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="3" width="20" height="18" rx="2"/><path d="M2 7h20M8 3v4"/></svg>`,

  /* ── Data / Network ── */
  http_request: `<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><path d="M2 12h20"/><path d="M12 2a15.3 15.3 0 014 10"/><path d="M17 7l3-3m0 0l-3-3m3 3h-6"/></svg>`,
  js_execute: `<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/></svg>`,
  cookie: `<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2a10 10 0 1010 10 4 4 0 01-5-5 4 4 0 01-5-5"/><path d="M8.5 8.5v.01M16 15.5v.01M12 12v.01M11 17v.01M7 14v.01"/></svg>`,

  /* ── Communication ── */
  email_send: `<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 4h16c1.1 0 2 .9 2 2v12c0 1.1-.9 2-2 2H4c-1.1 0-2-.9-2-2V6c0-1.1.9-2 2-2z"/><polyline points="22,6 12,13 2,6"/></svg>`,
  smart_email_send: `<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 4h16c1.1 0 2 .9 2 2v12c0 1.1-.9 2-2 2H4c-1.1 0-2-.9-2-2V6c0-1.1.9-2 2-2z"/><polyline points="22,6 12,13 2,6"/><circle cx="19" cy="19" r="4" fill="#ec4899" stroke="#ec4899"/><path d="M17.5 19l1 1 2-2" stroke="white" stroke-width="1.5"/></svg>`,
}

/* ── Category accent colors ── */
const categoryColors: Record<string, { bg: string; border: string; text: string; iconColor: string }> = {
  trigger:  { bg: 'bg-amber-50',  border: 'border-amber-200', text: 'text-amber-600',  iconColor: 'text-amber-500' },
  browser:  { bg: 'bg-blue-50',   border: 'border-blue-200',  text: 'text-blue-600',   iconColor: 'text-blue-500' },
  advanced: { bg: 'bg-indigo-50', border: 'border-indigo-200',text: 'text-indigo-600', iconColor: 'text-indigo-500' },
  data:     { bg: 'bg-cyan-50',   border: 'border-cyan-200',  text: 'text-cyan-600',   iconColor: 'text-cyan-500' },
  file:     { bg: 'bg-emerald-50',border: 'border-emerald-200',text: 'text-emerald-600',iconColor: 'text-emerald-500' },
  logic:    { bg: 'bg-violet-50', border: 'border-violet-200',text: 'text-violet-600', iconColor: 'text-violet-500' },
  output:   { bg: 'bg-rose-50',   border: 'border-rose-200',  text: 'text-rose-600',   iconColor: 'text-rose-500' },
  comm:     { bg: 'bg-pink-50',   border: 'border-pink-200',  text: 'text-pink-600',   iconColor: 'text-pink-500' },
}

const toolbox = [
  { category: 'trigger', label: '트리거', items: [
    { type: 'manual_trigger', label: '수동 시작' },
  ]},
  { category: 'browser', label: '브라우저', items: [
    { type: 'url_navigate', label: 'URL 이동' },
    { type: 'click', label: '클릭' },
    { type: 'text_input', label: '텍스트 입력' },
    { type: 'text_extract', label: '텍스트 추출' },
    { type: 'screenshot', label: '스크린샷' },
    { type: 'wait', label: '대기' },
  ]},
  { category: 'advanced', label: '고급 브라우저', items: [
    { type: 'keyboard', label: '키보드 입력' },
    { type: 'select_option', label: '드롭다운 선택' },
    { type: 'hover', label: '마우스 호버' },
    { type: 'scroll', label: '스크롤' },
    { type: 'iframe', label: 'iframe 전환' },
    { type: 'element_exists', label: '요소 존재 확인' },
    { type: 'alert_handle', label: '알림/팝업 처리' },
    { type: 'tab_manage', label: '탭 관리' },
  ]},
  { category: 'data', label: '데이터/네트워크', items: [
    { type: 'http_request', label: 'HTTP 요청' },
    { type: 'js_execute', label: 'JavaScript 실행' },
    { type: 'cookie', label: '쿠키 관리' },
  ]},
  { category: 'file', label: '파일', items: [
    { type: 'file_download', label: '파일 다운로드' },
    { type: 'file_upload', label: '파일 업로드' },
    { type: 'excel_read', label: 'Excel 읽기' },
    { type: 'excel_write', label: 'Excel 쓰기' },
    { type: 'csv_read', label: 'CSV 읽기' },
  ]},
  { category: 'logic', label: '로직', items: [
    { type: 'condition', label: '조건 분기' },
    { type: 'loop', label: '반복' },
  ]},
  { category: 'output', label: '출력', items: [
    { type: 'save_json', label: 'JSON 저장' },
    { type: 'save_txt', label: 'TXT 저장' },
    { type: 'log', label: '로그 기록' },
  ]},
  { category: 'comm', label: '커뮤니케이션', items: [
    { type: 'email_send', label: '이메일 전송' },
    { type: 'smart_email_send', label: 'AI 스마트 메일' },
  ]},
]

let nodeIdCounter = 1

onMounted(async () => {
  try {
    workflow.value = await workflowsApi.get(workflowId)
    const def = workflow.value.definition as any
    if (def?.nodes?.length) {
      setNodes(def.nodes.map((n: any) => ({
        ...n,
        type: 'action',  // Vue Flow 렌더링용 타입 (ActionNode 컴포넌트)
        data: {
          label: n.data?.label ?? n.type ?? '알 수 없음',
          type: n.data?.type ?? n.type,
          params: n.data?.params ?? {},
        },
      })))
      setEdges((def.edges || []).map((e: any) => {
        const edge: any = {
          ...e,
          animated: true,
          style: { stroke: '#94a3b8', strokeWidth: 2 },
        }
        if (e.sourceHandle === 'true') {
          edge.label = 'True'
          edge.labelStyle = { fill: '#059669', fontWeight: 600, fontSize: 11 }
          edge.labelBgStyle = { fill: '#ecfdf5', fillOpacity: 0.9 }
          edge.style = { stroke: '#10b981', strokeWidth: 2 }
        } else if (e.sourceHandle === 'false') {
          edge.label = 'False'
          edge.labelStyle = { fill: '#dc2626', fontWeight: 600, fontSize: 11 }
          edge.labelBgStyle = { fill: '#fef2f2', fillOpacity: 0.9 }
          edge.style = { stroke: '#ef4444', strokeWidth: 2 }
        }
        return edge
      }))
      const maxId = Math.max(0, ...def.nodes.map((n: any) => {
        const num = parseInt(n.id.replace('node_', ''))
        return isNaN(num) ? 0 : num
      }))
      nodeIdCounter = maxId + 1
    }
  } catch (e: any) {
    error.value = e.response?.data?.detail ?? '워크플로우를 불러올 수 없습니다'
  } finally {
    loading.value = false
  }

  // 자동저장 타이머 시작 (30초마다)
  autoSaveTimer.value = setInterval(async () => {
    if (hasUnsavedChanges.value && !saving.value && workflow.value) {
      await handleAutoSave()
    }
  }, 30000)

  // 페이지 떠날 때 경고
  window.addEventListener('beforeunload', handleBeforeUnload)
  // 키보드 단축키
  window.addEventListener('keydown', handleKeyboard)
})

onUnmounted(() => {
  if (autoSaveTimer.value) {
    clearInterval(autoSaveTimer.value)
    autoSaveTimer.value = null
  }
  window.removeEventListener('beforeunload', handleBeforeUnload)
  window.removeEventListener('keydown', handleKeyboard)
})

function handleBeforeUnload(e: BeforeUnloadEvent) {
  if (hasUnsavedChanges.value) {
    e.preventDefault()
    e.returnValue = '저장되지 않은 변경사항이 있습니다. 페이지를 떠나시겠습니까?'
  }
}

function handleKeyboard(e: KeyboardEvent) {
  // input/textarea 내에서는 무시
  const tag = (e.target as HTMLElement).tagName
  if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return

  const isCtrl = e.ctrlKey || e.metaKey

  // Ctrl+S: 저장
  if (isCtrl && e.key === 's') {
    e.preventDefault()
    handleSave()
    return
  }

  // Delete/Backspace: 선택된 노드 삭제
  if ((e.key === 'Delete' || e.key === 'Backspace') && selectedNode.value) {
    e.preventDefault()
    handleNodeDelete(selectedNode.value.id)
    return
  }

  // Ctrl+D: 선택된 노드 복제
  if (isCtrl && e.key === 'd' && selectedNode.value) {
    e.preventDefault()
    duplicateNode(selectedNode.value)
    return
  }

  // Escape: 선택 해제
  if (e.key === 'Escape') {
    selectedNode.value = null
    return
  }
}

function duplicateNode(node: any) {
  const id = `node_${nodeIdCounter++}`
  const newNode = {
    id,
    type: 'action' as const,
    position: { x: node.position.x + 40, y: node.position.y + 60 },
    data: { label: node.data.label, type: node.data.type, params: { ...node.data.params } },
  }
  setNodes([...getNodes.value, newNode])
  markDirty()
}

async function handleAutoSave() {
  if (!workflow.value || saving.value) return
  autoSaveStatus.value = 'saving'
  try {
    const nodes = getNodes.value.map((n) => ({
      id: n.id,
      type: n.data.type,
      position: { x: n.position.x, y: n.position.y },
      data: { label: n.data.label, type: n.data.type, params: n.data.params ?? {} },
    }))
    const edges: WorkflowEdge[] = getEdges.value.map((e) => {
      const edge: WorkflowEdge = { id: e.id, source: e.source, target: e.target }
      if (e.sourceHandle) edge.sourceHandle = e.sourceHandle
      if (e.targetHandle) edge.targetHandle = e.targetHandle
      return edge
    })
    await workflowsApi.update(workflowId, { definition: { nodes, edges } })
    hasUnsavedChanges.value = false
    lastAutoSave.value = new Date().toLocaleTimeString('ko-KR', { hour: '2-digit', minute: '2-digit', second: '2-digit' })
    autoSaveStatus.value = 'saved'
    setTimeout(() => { if (autoSaveStatus.value === 'saved') autoSaveStatus.value = 'idle' }, 3000)
  } catch {
    autoSaveStatus.value = 'failed'
    setTimeout(() => { if (autoSaveStatus.value === 'failed') autoSaveStatus.value = 'idle' }, 5000)
  }
}

function markDirty() {
  hasUnsavedChanges.value = true
}

onConnect((params) => {
  const edge: any = {
    ...params,
    id: `edge_${params.source}_${params.target}${params.sourceHandle ? '_' + params.sourceHandle : ''}`,
    animated: true,
    style: { stroke: '#94a3b8', strokeWidth: 2 },
  }
  // Condition 노드의 True/False 핸들에 라벨 추가
  if (params.sourceHandle === 'true') {
    edge.label = 'True'
    edge.labelStyle = { fill: '#059669', fontWeight: 600, fontSize: 11 }
    edge.labelBgStyle = { fill: '#ecfdf5', fillOpacity: 0.9 }
    edge.style = { stroke: '#10b981', strokeWidth: 2 }
  } else if (params.sourceHandle === 'false') {
    edge.label = 'False'
    edge.labelStyle = { fill: '#dc2626', fontWeight: 600, fontSize: 11 }
    edge.labelBgStyle = { fill: '#fef2f2', fillOpacity: 0.9 }
    edge.style = { stroke: '#ef4444', strokeWidth: 2 }
  }
  addEdges([edge])
  markDirty()
})

onNodeClick(({ node }) => { selectedNode.value = node })
onPaneClick(() => { selectedNode.value = null })

function addNode(type: string, label: string) {
  const id = `node_${nodeIdCounter++}`
  const existing = getNodes.value
  const y = existing.length > 0 ? Math.max(...existing.map((n) => n.position.y)) + 100 : 50
  setNodes([...existing, { id, type: 'action', position: { x: 300, y }, data: { label, type, params: {} } }])
  markDirty()
}

function handleNodeUpdate(nodeId: string, params: Record<string, any>) {
  setNodes(getNodes.value.map((n) =>
    n.id === nodeId ? { ...n, data: { ...n.data, params } } : n
  ))
  markDirty()
}

function handleNodeDelete(nodeId: string) {
  setNodes(getNodes.value.filter((n) => n.id !== nodeId))
  setEdges(getEdges.value.filter((e) => e.source !== nodeId && e.target !== nodeId))
  selectedNode.value = null
}

/**
 * AI가 생성한 노드/엣지를 기존 캔버스에 병합한다.
 * 기존 마지막 노드의 아래에 위치시키고, 마지막 노드와 첫 AI 노드를 연결한다.
 */
function handleAiAddNodes(nodes: any[], edges: any[]) {
  const existing = getNodes.value
  const existingEdges = getEdges.value

  // Y 오프셋 계산: 기존 노드 중 최대 Y + 120
  const baseY = existing.length > 0
    ? Math.max(...existing.map((n) => n.position.y)) + 120
    : 50

  // 기존 마지막 노드 (edge에서 source로만 사용되고 target으로는 사용되지 않는 노드)
  const sourceIds = new Set(existingEdges.map(e => e.source))
  const leafNodes = existing.filter(n => sourceIds.has(n.id) ? false : true)
    .filter(n => n.id !== existing[0]?.id || existing.length === 1)
  const lastNode = leafNodes.length > 0 ? leafNodes[leafNodes.length - 1] : existing[existing.length - 1]

  // AI 노드들에 Y 오프셋 적용
  const adjustedNodes = nodes.map((n: any) => ({
    ...n,
    position: {
      x: n.position.x,
      y: n.position.y + baseY,
    },
  }))

  // nodeIdCounter 업데이트 (ID 충돌 방지)
  for (const n of adjustedNodes) {
    const match = n.id.match(/^node_(\d+)$/)
    if (match) {
      const num = parseInt(match[1], 10) + 1
      if (num > nodeIdCounter) nodeIdCounter = num
    }
  }

  // 새 엣지: 기존 마지막 노드 → AI 첫 노드 연결
  const newEdges = [...edges]
  if (lastNode && adjustedNodes.length > 0) {
    newEdges.unshift({
      id: `edge_${lastNode.id}_${adjustedNodes[0].id}`,
      source: lastNode.id,
      target: adjustedNodes[0].id,
      animated: true,
      style: { stroke: '#94a3b8', strokeWidth: 2 },
    })
  }

  setNodes([...existing, ...adjustedNodes])
  setEdges([...existingEdges, ...newEdges.map(e => ({ ...e, animated: true, style: e.style || { stroke: '#94a3b8', strokeWidth: 2 } }))])
  markDirty()
  showAiPanel.value = false
}

async function handleSave() {
  if (!workflow.value) return
  saving.value = true
  saved.value = false
  try {
    // 노드: DB에는 data.type을 type으로 저장 (Vue Flow용 'action'은 프론트 전용)
    const nodes = getNodes.value.map((n) => ({
      id: n.id,
      type: n.data.type,                         // 백엔드 엔진이 참조하는 실제 노드 타입
      position: { x: n.position.x, y: n.position.y }, // 순수 좌표만 저장
      data: {
        label: n.data.label,
        type: n.data.type,
        params: n.data.params ?? {},
      },
    }))
    // 엣지: sourceHandle + targetHandle 모두 보존 (조건 분기 true/false 핸들)
    const edges: WorkflowEdge[] = getEdges.value.map((e) => {
      const edge: WorkflowEdge = { id: e.id, source: e.source, target: e.target }
      if (e.sourceHandle) edge.sourceHandle = e.sourceHandle
      if (e.targetHandle) edge.targetHandle = e.targetHandle
      return edge
    })
    await workflowsApi.update(workflowId, { definition: { nodes, edges } })
    saved.value = true
    hasUnsavedChanges.value = false
    lastAutoSave.value = new Date().toLocaleTimeString('ko-KR', { hour: '2-digit', minute: '2-digit', second: '2-digit' })
    setTimeout(() => { saved.value = false }, 2000)
  } catch (e: any) {
    error.value = e.response?.data?.detail ?? '저장 실패'
  } finally {
    saving.value = false
  }
}

const errorNodeIds = ref<Set<string>>(new Set())

function applyValidationHighlights(nodeIds: Set<string>) {
  errorNodeIds.value = nodeIds
  // 노드 data에 hasError 플래그 주입 → ActionNode에서 빨간 테두리 표시
  for (const node of getNodes.value) {
    node.data = { ...node.data, hasError: nodeIds.has(node.id) }
  }
}

function parseErrorNodeIds(errors: string[]): Set<string> {
  const ids = new Set<string>()
  for (const err of errors) {
    // "node_3" 같은 패턴 추출
    const match = err.match(/node_\d+/)
    if (match) ids.add(match[0])
  }
  return ids
}

async function handleValidate() {
  validating.value = true
  validationResult.value = null
  error.value = null
  applyValidationHighlights(new Set())  // 이전 하이라이트 제거
  try {
    await handleSave()
    if (error.value) return
    const result = await workflowsApi.validate(workflowId)
    validationResult.value = result
    if (result.valid && result.warnings.length === 0) {
      setTimeout(() => { validationResult.value = null }, 4000)
    } else {
      // 에러 노드 시각적 강조
      const allMessages = [...(result.errors || []), ...(result.warnings || [])]
      applyValidationHighlights(parseErrorNodeIds(allMessages))
    }
  } catch (e: any) {
    error.value = e.response?.data?.detail ?? '검증 실패'
  } finally {
    validating.value = false
  }
}

async function handleExecute() {
  executing.value = true
  error.value = null
  try {
    await handleSave()
    if (error.value) return
    const exec = await workflowsApi.execute(workflowId)
    router.push(`/executions/${exec.id}`)
  } catch (e: any) {
    error.value = e.response?.data?.detail ?? '실행 실패'
  } finally {
    executing.value = false
  }
}

async function handleClone() {
  cloning.value = true
  error.value = null
  try {
    const cloned = await workflowsApi.clone(workflowId)
    router.push(`/workflows/${cloned.id}/editor`)
  } catch (e: any) {
    error.value = e.response?.data?.detail ?? '복제 실패'
  } finally {
    cloning.value = false
  }
}

async function handleExport() {
  exporting.value = true
  error.value = null
  try {
    await handleSave()
    if (error.value) return
    const data = await workflowsApi.export(workflowId)
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `${workflow.value?.name || 'workflow'}.json`
    a.click()
    URL.revokeObjectURL(url)
  } catch (e: any) {
    error.value = e.response?.data?.detail ?? '내보내기 실패'
  } finally {
    exporting.value = false
  }
}

function handleImportFileChange(e: Event) {
  const input = e.target as HTMLInputElement
  if (input.files?.length) {
    importFile.value = input.files[0]
  }
}

async function handleImport() {
  if (!importFile.value || !workflow.value) return
  importing.value = true
  error.value = null
  try {
    const text = await importFile.value.text()
    const json = JSON.parse(text)
    const imported = await workflowsApi.import(workflow.value.project_id, json)
    showImportDialog.value = false
    importFile.value = null
    router.push(`/workflows/${imported.id}/editor`)
  } catch (e: any) {
    error.value = e.response?.data?.detail ?? (e.message || '가져오기 실패')
  } finally {
    importing.value = false
  }
}
</script>

<template>
  <div v-if="loading" class="flex items-center justify-center h-[calc(100vh-8rem)]">
    <svg class="animate-spin h-8 w-8 text-blue-600" viewBox="0 0 24 24">
      <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4" fill="none" />
      <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
    </svg>
  </div>

  <div v-else class="flex flex-col h-[calc(100vh-8rem)] -m-6">
    <!-- Toolbar -->
    <div class="flex items-center justify-between px-4 py-2.5 bg-white border-b border-gray-200">
      <div class="flex items-center gap-3">
        <button class="p-1.5 rounded-lg text-gray-400 hover:bg-gray-100 hover:text-gray-600 transition-colors" @click="router.back()">
          <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 19l-7-7 7-7" />
          </svg>
        </button>
        <div>
          <h2 class="text-sm font-semibold text-gray-900">{{ workflow?.name }}</h2>
          <p class="text-xs text-gray-400 flex items-center gap-1">
            노드 {{ getNodes.length }}개 · 연결 {{ getEdges.length }}개
            <!-- Auto-save status indicator -->
            <span v-if="autoSaveStatus === 'saving'" class="ml-1 inline-flex items-center gap-1 text-blue-500 font-medium">
              <svg class="animate-spin w-3 h-3" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4" fill="none"/><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"/></svg>
              자동저장 중...
            </span>
            <span v-else-if="autoSaveStatus === 'saved'" class="ml-1 inline-flex items-center gap-1 text-green-500 font-medium">
              <svg class="w-3 h-3" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24"><polyline points="20 6 9 17 4 12"/></svg>
              자동저장 완료
            </span>
            <span v-else-if="autoSaveStatus === 'failed'" class="ml-1 inline-flex items-center gap-1 text-red-500 font-medium">
              <svg class="w-3 h-3" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24"><circle cx="12" cy="12" r="10"/><path d="M15 9l-6 6M9 9l6 6"/></svg>
              자동저장 실패
            </span>
            <span v-else-if="hasUnsavedChanges" class="ml-1 inline-flex items-center gap-1 text-amber-500 font-medium">
              <span class="w-1.5 h-1.5 rounded-full bg-amber-400"></span>
              미저장
            </span>
            <span v-else-if="lastAutoSave" class="ml-1 text-gray-300">· {{ lastAutoSave }} 저장</span>
          </p>
        </div>
      </div>
      <div class="flex items-center gap-2">
        <span v-if="error" class="text-xs text-red-500">{{ error }}</span>
        <Transition enter-active-class="transition duration-200" enter-from-class="opacity-0" enter-to-class="opacity-100" leave-active-class="transition duration-200" leave-from-class="opacity-100" leave-to-class="opacity-0">
          <span v-if="saved" class="inline-flex items-center gap-1 text-xs text-green-600 font-medium">
            <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24"><polyline points="20 6 9 17 4 12"/></svg>
            저장됨
          </span>
        </Transition>
        <!-- Save -->
        <button :disabled="saving" class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-gray-200 text-sm font-medium text-gray-700 hover:bg-gray-50 active:scale-[0.98] disabled:opacity-50 transition-all" @click="handleSave">
          {{ saving ? '저장 중...' : '저장' }}
        </button>
        <!-- Validate -->
        <button :disabled="validating" class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-amber-300 bg-amber-50 text-sm font-medium text-amber-700 hover:bg-amber-100 active:scale-[0.98] disabled:opacity-50 transition-all" @click="handleValidate">
          <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"/></svg>
          {{ validating ? '검증 중...' : '검증' }}
        </button>
        <!-- Divider -->
        <div class="w-px h-6 bg-gray-200"></div>
        <!-- Clone -->
        <button :disabled="cloning" class="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border border-gray-200 text-sm text-gray-600 hover:bg-gray-50 active:scale-[0.98] disabled:opacity-50 transition-all" @click="handleClone" title="복제">
          <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 01-2-2V4a2 2 0 012-2h9a2 2 0 012 2v1"/></svg>
        </button>
        <!-- Export -->
        <button :disabled="exporting" class="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border border-gray-200 text-sm text-gray-600 hover:bg-gray-50 active:scale-[0.98] disabled:opacity-50 transition-all" @click="handleExport" title="내보내기 (JSON)">
          <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>
        </button>
        <!-- Import -->
        <button class="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border border-gray-200 text-sm text-gray-600 hover:bg-gray-50 active:scale-[0.98] transition-all" @click="showImportDialog = true" title="가져오기 (JSON)">
          <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/></svg>
        </button>
        <!-- AI Assist Toggle -->
        <button
          class="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-sm font-medium transition-all active:scale-[0.98]"
          :class="showAiPanel
            ? 'bg-violet-600 text-white shadow-sm hover:bg-violet-700 border border-violet-600'
            : 'border border-violet-300 bg-violet-50 text-violet-700 hover:bg-violet-100'"
          @click="showAiPanel = !showAiPanel"
          title="AI 어시스턴트"
        >
          <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/>
          </svg>
          AI
        </button>
        <!-- Divider -->
        <div class="w-px h-6 bg-gray-200"></div>
        <!-- Execute -->
        <button :disabled="executing" class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-green-600 text-sm font-medium text-white shadow-sm hover:bg-green-700 active:scale-[0.98] disabled:opacity-50 transition-all" @click="handleExecute">
          <svg v-if="executing" class="animate-spin w-3.5 h-3.5" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4" fill="none"/><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"/></svg>
          <svg v-else class="w-3.5 h-3.5" fill="currentColor" viewBox="0 0 24 24"><polygon points="5 3 19 12 5 21 5 3"/></svg>
          {{ executing ? '실행 중...' : '실행' }}
        </button>
      </div>
    </div>

    <!-- Validation Result Banner -->
    <Transition enter-active-class="transition duration-200 ease-out" enter-from-class="max-h-0 opacity-0" enter-to-class="max-h-40 opacity-100" leave-active-class="transition duration-150 ease-in" leave-from-class="max-h-40 opacity-100" leave-to-class="max-h-0 opacity-0">
      <div v-if="validationResult" class="overflow-hidden">
        <div :class="['px-4 py-2.5 text-sm flex items-start gap-2 border-b', validationResult.valid ? 'bg-emerald-50 border-emerald-200 text-emerald-700' : 'bg-red-50 border-red-200 text-red-700']">
          <svg v-if="validationResult.valid" class="w-4 h-4 mt-0.5 shrink-0" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M5 13l4 4L19 7"/></svg>
          <svg v-else class="w-4 h-4 mt-0.5 shrink-0" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><circle cx="12" cy="12" r="10"/><path stroke-linecap="round" stroke-linejoin="round" d="M15 9l-6 6M9 9l6 6"/></svg>
          <div class="flex-1">
            <span v-if="validationResult.valid && validationResult.warnings.length === 0" class="font-medium">워크플로우 검증 통과</span>
            <div v-else>
              <p v-for="err in validationResult.errors" :key="err" class="font-medium">{{ err }}</p>
              <p v-for="warn in validationResult.warnings" :key="warn" class="text-amber-600">{{ warn }}</p>
            </div>
          </div>
          <button class="p-0.5 rounded hover:bg-white/50 transition-colors" @click="validationResult = null">
            <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12"/></svg>
          </button>
        </div>
      </div>
    </Transition>

    <!-- Main: toolbox + canvas + config -->
    <div class="flex flex-1 overflow-hidden">
      <!-- Toolbox -->
      <aside class="w-56 bg-gray-50/80 border-r border-gray-200 overflow-y-auto shrink-0">
        <div class="p-3">
          <p class="text-[10px] font-bold text-gray-400 uppercase tracking-widest mb-3 px-1">액션 툴박스</p>

          <div v-for="group in toolbox" :key="group.category" class="mb-3">
            <!-- Category header with colored accent -->
            <div
              class="flex items-center gap-1.5 px-2 py-1 mb-1 rounded-md border"
              :class="[categoryColors[group.category].bg, categoryColors[group.category].border]"
            >
              <span class="text-[10px] font-semibold uppercase tracking-wider" :class="categoryColors[group.category].text">
                {{ group.label }}
              </span>
            </div>

            <!-- Items -->
            <button
              v-for="item in group.items" :key="item.type"
              class="group flex items-center gap-2.5 w-full px-2.5 py-2 rounded-lg text-left text-xs text-gray-700 hover:bg-white hover:shadow-sm hover:text-gray-900 active:scale-[0.97] transition-all"
              @click="addNode(item.type, item.label)"
            >
              <span
                class="toolbox-icon flex-shrink-0 transition-colors"
                :class="[categoryColors[group.category].iconColor, 'group-hover:text-gray-800']"
                v-html="icons[item.type]"
              ></span>
              <span class="font-medium">{{ item.label }}</span>
            </button>
          </div>
        </div>
      </aside>

      <!-- Canvas -->
      <div class="flex-1 relative">
        <VueFlow
          :node-types="nodeTypes"
          :default-edge-options="{ animated: true, style: { stroke: '#94a3b8', strokeWidth: 2 } }"
          :snap-to-grid="true"
          :snap-grid="[20, 20]"
          fit-view-on-init
          class="h-full"
        >
          <Background :gap="20" :size="1" pattern-color="#e5e7eb" />
          <Controls position="bottom-right" />
        </VueFlow>
      </div>

      <!-- Config panel -->
      <NodeConfigPanel
        v-if="selectedNode && !showAiPanel"
        :node="selectedNode"
        @update="handleNodeUpdate"
        @delete="handleNodeDelete"
        @close="selectedNode = null"
      />

      <!-- AI Assist panel -->
      <div v-if="showAiPanel" class="w-80 shrink-0">
        <AiAssistPanel
          :existing-node-count="getNodes.length"
          @add-nodes="handleAiAddNodes"
        />
      </div>
    </div>

    <!-- Import Dialog -->
    <Teleport to="body">
      <Transition enter-active-class="transition duration-200 ease-out" enter-from-class="opacity-0" enter-to-class="opacity-100" leave-active-class="transition duration-150 ease-in" leave-from-class="opacity-100" leave-to-class="opacity-0">
        <div v-if="showImportDialog" class="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm" @click.self="showImportDialog = false">
          <div class="bg-white rounded-xl shadow-2xl w-full max-w-md mx-4 overflow-hidden">
            <div class="flex items-center justify-between px-5 py-4 border-b border-gray-100">
              <h3 class="text-base font-semibold text-gray-900">워크플로우 가져오기</h3>
              <button class="p-1 rounded-lg hover:bg-gray-100 transition-colors" @click="showImportDialog = false">
                <svg class="w-4 h-4 text-gray-400" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12"/></svg>
              </button>
            </div>
            <div class="p-5 space-y-4">
              <p class="text-sm text-gray-500">내보내기한 JSON 파일을 선택하면 새 워크플로우로 가져옵니다.</p>
              <label class="flex flex-col items-center justify-center w-full h-32 border-2 border-dashed rounded-xl cursor-pointer transition-colors" :class="importFile ? 'border-blue-300 bg-blue-50' : 'border-gray-300 hover:border-gray-400 hover:bg-gray-50'">
                <div v-if="importFile" class="text-center">
                  <svg class="w-8 h-8 mx-auto text-blue-500 mb-1" fill="none" stroke="currentColor" stroke-width="1.5" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"/></svg>
                  <span class="text-sm font-medium text-blue-700">{{ importFile.name }}</span>
                  <span class="text-xs text-gray-400 block">{{ (importFile.size / 1024).toFixed(1) }} KB</span>
                </div>
                <div v-else class="text-center">
                  <svg class="w-8 h-8 mx-auto text-gray-400 mb-1" fill="none" stroke="currentColor" stroke-width="1.5" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M3 16.5v2.25A2.25 2.25 0 005.25 21h13.5A2.25 2.25 0 0021 18.75V16.5m-13.5-9L12 3m0 0l4.5 4.5M12 3v13.5"/></svg>
                  <span class="text-sm text-gray-500">클릭하여 JSON 파일 선택</span>
                </div>
                <input type="file" accept=".json" class="hidden" @change="handleImportFileChange" />
              </label>
            </div>
            <div class="flex justify-end gap-2 px-5 py-4 bg-gray-50 border-t border-gray-100">
              <button class="px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-200 rounded-lg transition-colors" @click="showImportDialog = false; importFile = null">취소</button>
              <button :disabled="!importFile || importing" class="px-4 py-2 text-sm font-medium text-white bg-blue-600 hover:bg-blue-700 rounded-lg shadow-sm disabled:opacity-50 transition-all" @click="handleImport">
                {{ importing ? '가져오는 중...' : '가져오기' }}
              </button>
            </div>
          </div>
        </div>
      </Transition>
    </Teleport>
  </div>
</template>

<style>
@import '@vue-flow/core/dist/style.css';
@import '@vue-flow/core/dist/theme-default.css';
@import '@vue-flow/controls/dist/style.css';

.toolbox-icon svg {
  display: block;
  width: 18px;
  height: 18px;
}
</style>
