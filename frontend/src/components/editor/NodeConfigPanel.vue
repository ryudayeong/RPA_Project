<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{
  node: { id: string; data: { label: string; type: string; params: Record<string, any> } } | null
}>()

const emit = defineEmits<{
  (e: 'update', nodeId: string, params: Record<string, any>): void
  (e: 'delete', nodeId: string): void
  (e: 'close'): void
}>()

interface FieldDef {
  key: string
  label: string
  type: string
  placeholder?: string
  required?: boolean
  hint?: string
}

// 노드 타입별 파라미터 필드 정의
const fieldDefs = computed<FieldDef[]>(() => {
  if (!props.node) return []
  const map: Record<string, FieldDef[]> = {
    // ── 브라우저 기본 ──
    url_navigate: [
      { key: 'url', label: 'URL', type: 'text', placeholder: 'https://example.com', required: true, hint: '이동할 웹 페이지 주소' },
    ],
    click: [
      { key: 'selector', label: 'CSS 선택자', type: 'text', placeholder: '#btn-submit', required: true, hint: '클릭할 요소의 CSS 선택자' },
    ],
    text_input: [
      { key: 'selector', label: 'CSS 선택자', type: 'text', placeholder: 'input[name="email"]', required: true, hint: '입력할 필드의 CSS 선택자' },
      { key: 'value', label: '입력 텍스트', type: 'text', placeholder: '입력할 내용', required: true, hint: '{{변수명}} 형식으로 변수 참조 가능' },
    ],
    text_extract: [
      { key: 'selector', label: 'CSS 선택자', type: 'text', placeholder: '.article-title', required: true },
      { key: 'variable_name', label: '저장 변수명', type: 'text', placeholder: 'extracted_text', required: true, hint: '추출된 텍스트를 저장할 변수 이름' },
      { key: 'all', label: '전체 추출 (여러개)', type: 'text', placeholder: 'false (true = 모든 요소)' },
    ],
    screenshot: [
      { key: 'fileName', label: '파일명', type: 'text', placeholder: 'capture.png' },
    ],
    wait: [
      { key: 'selector', label: '대기 CSS 선택자 (선택)', type: 'text', placeholder: '#content (비우면 시간 대기)' },
      { key: 'ms', label: '대기 시간 (ms)', type: 'number', placeholder: '1000' },
    ],

    // ── 브라우저 고급 ──
    keyboard: [
      { key: 'key', label: '키 조합', type: 'text', placeholder: 'Enter, Tab, Control+A, Escape' },
      { key: 'text', label: '타이핑 텍스트 (선택)', type: 'text', placeholder: '입력할 텍스트' },
      { key: 'delay', label: '키 입력 간격 (ms)', type: 'number', placeholder: '50' },
    ],
    select_option: [
      { key: 'selector', label: 'CSS 선택자', type: 'text', placeholder: 'select#country' },
      { key: 'value', label: '옵션 value', type: 'text', placeholder: 'KR' },
      { key: 'label', label: '옵션 텍스트 (value 대신)', type: 'text', placeholder: '대한민국' },
    ],
    hover: [
      { key: 'selector', label: 'CSS 선택자', type: 'text', placeholder: '.dropdown-menu' },
    ],
    scroll: [
      { key: 'direction', label: '방향', type: 'text', placeholder: 'down / up / top / bottom' },
      { key: 'amount', label: '스크롤량 (px)', type: 'number', placeholder: '300' },
      { key: 'selector', label: '요소로 스크롤 (선택)', type: 'text', placeholder: '#target-element' },
    ],
    iframe: [
      { key: 'selector', label: 'iframe 선택자', type: 'text', placeholder: 'iframe#content' },
      { key: 'action', label: '동작', type: 'text', placeholder: 'enter / exit' },
    ],
    element_exists: [
      { key: 'selector', label: 'CSS 선택자', type: 'text', placeholder: '.target-element' },
      { key: 'variable_name', label: '결과 변수명', type: 'text', placeholder: 'element_exists' },
      { key: 'timeout', label: '타임아웃 (ms)', type: 'number', placeholder: '5000' },
    ],
    alert_handle: [
      { key: 'action', label: '동작', type: 'text', placeholder: 'accept / dismiss' },
      { key: 'text', label: '프롬프트 입력값 (선택)', type: 'text', placeholder: '' },
    ],

    // ── 데이터/네트워크 ──
    http_request: [
      { key: 'url', label: 'URL', type: 'text', placeholder: 'https://api.example.com/data', required: true },
      { key: 'method', label: 'HTTP 메서드', type: 'text', placeholder: 'GET / POST / PUT / DELETE', required: true },
      { key: 'headers', label: '헤더 (JSON)', type: 'text', placeholder: '{"Authorization": "Bearer ..."}' },
      { key: 'body', label: '요청 본문 (JSON)', type: 'text', placeholder: '{"key": "value"}' },
      { key: 'variable_name', label: '응답 변수명', type: 'text', placeholder: 'api_response' },
    ],
    js_execute: [
      { key: 'script', label: 'JavaScript 코드', type: 'text', placeholder: 'document.title' },
      { key: 'variable_name', label: '결과 변수명 (선택)', type: 'text', placeholder: 'js_result' },
    ],
    cookie: [
      { key: 'action', label: '동작', type: 'text', placeholder: 'get / set / clear' },
      { key: 'name', label: '쿠키명', type: 'text', placeholder: 'session_id' },
      { key: 'value', label: '쿠키값 (set)', type: 'text', placeholder: '' },
      { key: 'variable_name', label: '결과 변수명 (get)', type: 'text', placeholder: 'cookie_value' },
    ],
    tab_manage: [
      { key: 'action', label: '동작', type: 'text', placeholder: 'new / close / switch' },
      { key: 'url', label: 'URL (new 탭)', type: 'text', placeholder: 'https://example.com' },
      { key: 'index', label: '탭 인덱스 (switch)', type: 'number', placeholder: '0' },
    ],

    // ── 파일 ──
    file_download: [
      { key: 'filePath', label: '파일 경로', type: 'text', placeholder: '{{__output_path__}}/result.json' },
    ],
    file_upload: [
      { key: 'selector', label: '파일 input 선택자', type: 'text', placeholder: 'input[type="file"]' },
      { key: 'filePath', label: '파일 경로', type: 'text', placeholder: 'C:/path/to/file.pdf' },
    ],
    excel_read: [
      { key: 'file_path', label: '파일 경로', type: 'text', placeholder: 'data.xlsx' },
      { key: 'sheet_name', label: '시트명', type: 'text', placeholder: 'Sheet1' },
    ],
    excel_write: [
      { key: 'filePath', label: '파일 경로', type: 'text', placeholder: 'output.xlsx' },
      { key: 'data', label: '데이터 변수', type: 'text', placeholder: '{{excel_data}}' },
      { key: 'sheet', label: '시트명', type: 'text', placeholder: 'Sheet1' },
    ],
    csv_read: [
      { key: 'filePath', label: '파일 경로', type: 'text', placeholder: 'data.csv' },
      { key: 'outputVariable', label: '저장 변수명', type: 'text', placeholder: 'csv_data' },
    ],

    // ── 로직 ──
    condition: [
      { key: 'condition', label: '조건식 (Python)', type: 'text', placeholder: '{{count}} > 10', required: true, hint: '==, !=, >, <, and, or, in 등 사용 가능' },
    ],
    loop: [
      { key: 'items', label: '반복 대상', type: 'text', placeholder: '{{excel_data}} 또는 숫자' },
      { key: 'count', label: '반복 횟수 (items 비우면 사용)', type: 'number', placeholder: '5' },
      { key: 'itemVariable', label: '각 항목 변수명', type: 'text', placeholder: 'currentItem' },
      { key: 'indexVariable', label: '인덱스 변수명', type: 'text', placeholder: 'loopIndex' },
    ],

    // ── 출력 ──
    save_json: [
      { key: 'data', label: '저장할 데이터 변수', type: 'text', placeholder: '{{extracted_text}}' },
      { key: 'filePath', label: '파일 경로', type: 'text', placeholder: 'output/result.json' },
    ],
    save_txt: [
      { key: 'text', label: '저장할 텍스트 변수', type: 'text', placeholder: '{{extracted_text}}' },
      { key: 'filePath', label: '파일 경로', type: 'text', placeholder: 'output/result.txt' },
    ],
    log: [
      { key: 'message', label: '로그 메시지', type: 'text', placeholder: '작업 완료! {{변수명}}' },
      { key: 'level', label: '레벨', type: 'text', placeholder: 'info / warn / error' },
    ],

    // ── 이메일 ──
    email_send: [
      { key: 'to', label: '수신자 이메일', type: 'text', placeholder: 'user@example.com (쉼표로 여러명)', required: true },
      { key: 'subject', label: '제목', type: 'text', placeholder: '[RPA] 자동화 리포트 {{__date__}}', required: true },
      { key: 'body', label: '본문 (HTML 지원)', type: 'text', placeholder: '<h1>리포트</h1><p>{{변수}}</p>' },
      { key: 'attachments', label: '첨부 파일', type: 'text', placeholder: 'report.xlsx, screenshot.png' },
      { key: 'body_type', label: '본문 형식', type: 'text', placeholder: 'html / text (기본: html)' },
    ],
    smart_email_send: [
      { key: 'to', label: '수신자 이메일', type: 'text', placeholder: 'user@example.com (쉼표로 여러명)' },
      { key: 'topic', label: '주제/의도 (AI 생성)', type: 'text', placeholder: '이번 달 뉴스 수집 결과 리포트를 보내줘' },
      { key: 'subject', label: '제목 (직접 지정 시)', type: 'text', placeholder: '비우면 AI가 자동 생성' },
      { key: 'body', label: '본문 (직접 지정 시)', type: 'text', placeholder: '비우면 AI가 자동 생성' },
      { key: 'attachments', label: '첨부 파일', type: 'text', placeholder: 'report.xlsx, screenshot.png' },
      { key: 'attach_all', label: 'output 전체 첨부', type: 'text', placeholder: 'false (true = output 내 모든 파일)' },
      { key: 'tone', label: '톤', type: 'text', placeholder: 'formal / friendly / casual' },
      { key: 'language', label: '언어', type: 'text', placeholder: 'ko / en (기본: ko)' },
    ],
  }
  return map[props.node.data.type] || []
})

function handleParamChange(key: string, value: string) {
  if (!props.node) return
  const params = { ...props.node.data.params, [key]: value }
  emit('update', props.node.id, params)
}
</script>

<template>
  <div v-if="node" class="bg-white border-l border-gray-200 w-72 flex flex-col h-full overflow-hidden">
    <!-- Header -->
    <div class="flex items-center justify-between px-4 py-3 border-b border-gray-100">
      <h3 class="text-sm font-semibold text-gray-900">노드 설정</h3>
      <button class="p-1 rounded-lg text-gray-400 hover:bg-gray-100 hover:text-gray-600 transition-colors" @click="emit('close')">
        <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" />
        </svg>
      </button>
    </div>

    <!-- Body -->
    <div class="flex-1 overflow-y-auto px-4 py-4 space-y-4">
      <!-- Node info -->
      <div class="rounded-xl bg-gray-50 border border-gray-100 px-3 py-2.5">
        <p class="text-xs text-gray-400">타입</p>
        <p class="text-sm font-medium text-gray-900 font-mono">{{ node.data.type }}</p>
      </div>

      <!-- Label -->
      <div>
        <label class="block text-xs font-medium text-gray-500 mb-1">라벨</label>
        <input
          :value="node.data.label"
          class="block w-full rounded-lg border border-gray-200 px-3 py-2 text-sm shadow-sm focus:outline-none focus:ring-2 focus:ring-blue-500/40 focus:border-blue-500 transition-all"
          @input="($event.target as HTMLInputElement).value"
        />
      </div>

      <!-- Dynamic fields -->
      <div v-for="field in fieldDefs" :key="field.key">
        <label class="flex items-center gap-1 text-xs font-medium text-gray-500 mb-1">
          {{ field.label }}
          <span v-if="field.required" class="text-red-400">*</span>
          <span v-if="field.hint" class="relative group">
            <svg class="w-3 h-3 text-gray-300 cursor-help" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
              <circle cx="12" cy="12" r="10" /><path stroke-linecap="round" stroke-linejoin="round" d="M12 16v-4M12 8h.01" />
            </svg>
            <span class="invisible group-hover:visible absolute left-0 top-5 z-10 w-48 px-2.5 py-1.5 bg-gray-900 text-white text-[10px] rounded-lg shadow-lg leading-relaxed">
              {{ field.hint }}
            </span>
          </span>
        </label>
        <input
          :type="field.type"
          :value="node.data.params?.[field.key] ?? ''"
          :placeholder="field.placeholder"
          :class="[
            'block w-full rounded-lg border px-3 py-2 text-sm shadow-sm focus:outline-none focus:ring-2 focus:ring-blue-500/40 focus:border-blue-500 transition-all font-mono',
            field.required && !node.data.params?.[field.key] ? 'border-red-200 bg-red-50/30' : 'border-gray-200',
          ]"
          @input="handleParamChange(field.key, ($event.target as HTMLInputElement).value)"
        />
        <p v-if="field.required && !node.data.params?.[field.key]" class="text-[10px] text-red-400 mt-0.5">필수 입력 항목입니다</p>
      </div>

      <!-- No fields message -->
      <div v-if="fieldDefs.length === 0 && node.data.type !== 'manual_trigger'" class="text-center py-4">
        <p class="text-xs text-gray-400">이 노드에 설정 가능한 파라미터가 없습니다</p>
      </div>
    </div>

    <!-- Footer -->
    <div class="px-4 py-3 border-t border-gray-100">
      <button
        class="w-full rounded-lg border border-red-200 px-3 py-2 text-sm font-medium text-red-600 hover:bg-red-50 transition-colors"
        @click="emit('delete', node.id)"
      >
        노드 삭제
      </button>
    </div>
  </div>
</template>
