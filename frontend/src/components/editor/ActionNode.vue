<script setup lang="ts">
import { computed } from 'vue'
import { Handle, Position } from '@vue-flow/core'

const props = defineProps<{
  id: string
  data: {
    label: string
    type: string
    params: Record<string, any>
    hasError?: boolean
  }
}>()

const nodeConfig = computed(() => {
  const map: Record<string, { color: string; bg: string }> = {
    manual_trigger:  { color: 'text-amber-700',   bg: 'bg-amber-50 border-amber-200' },
    url_navigate:    { color: 'text-blue-700',     bg: 'bg-blue-50 border-blue-200' },
    click:           { color: 'text-indigo-700',   bg: 'bg-indigo-50 border-indigo-200' },
    text_input:      { color: 'text-violet-700',   bg: 'bg-violet-50 border-violet-200' },
    text_extract:    { color: 'text-cyan-700',     bg: 'bg-cyan-50 border-cyan-200' },
    screenshot:      { color: 'text-pink-700',     bg: 'bg-pink-50 border-pink-200' },
    wait:            { color: 'text-gray-700',     bg: 'bg-gray-50 border-gray-200' },
    condition:       { color: 'text-orange-700',   bg: 'bg-orange-50 border-orange-200' },
    loop:            { color: 'text-teal-700',     bg: 'bg-teal-50 border-teal-200' },
    file_download:   { color: 'text-green-700',    bg: 'bg-green-50 border-green-200' },
    file_upload:     { color: 'text-green-700',    bg: 'bg-green-50 border-green-200' },
    excel_read:      { color: 'text-emerald-700',  bg: 'bg-emerald-50 border-emerald-200' },
    excel_write:     { color: 'text-emerald-700',  bg: 'bg-emerald-50 border-emerald-200' },
    csv_read:        { color: 'text-lime-700',     bg: 'bg-lime-50 border-lime-200' },
    save_json:       { color: 'text-sky-700',      bg: 'bg-sky-50 border-sky-200' },
    save_txt:        { color: 'text-sky-700',      bg: 'bg-sky-50 border-sky-200' },
    log:             { color: 'text-stone-700',    bg: 'bg-stone-50 border-stone-200' },
    keyboard:        { color: 'text-violet-700',   bg: 'bg-violet-50 border-violet-200' },
    select_option:   { color: 'text-indigo-700',   bg: 'bg-indigo-50 border-indigo-200' },
    hover:           { color: 'text-purple-700',   bg: 'bg-purple-50 border-purple-200' },
    scroll:          { color: 'text-slate-700',    bg: 'bg-slate-50 border-slate-200' },
    iframe:          { color: 'text-zinc-700',     bg: 'bg-zinc-50 border-zinc-200' },
    cookie:          { color: 'text-amber-700',    bg: 'bg-amber-50 border-amber-200' },
    http_request:    { color: 'text-sky-700',      bg: 'bg-sky-50 border-sky-200' },
    js_execute:      { color: 'text-yellow-700',   bg: 'bg-yellow-50 border-yellow-200' },
    tab_manage:      { color: 'text-cyan-700',     bg: 'bg-cyan-50 border-cyan-200' },
    alert_handle:    { color: 'text-orange-700',   bg: 'bg-orange-50 border-orange-200' },
    element_exists:  { color: 'text-emerald-700',  bg: 'bg-emerald-50 border-emerald-200' },
    email_send:      { color: 'text-rose-700',      bg: 'bg-rose-50 border-rose-200' },
  }
  return map[props.data.type] || { color: 'text-gray-700', bg: 'bg-gray-50 border-gray-200' }
})

const subtitle = computed(() => {
  const p = props.data.params
  if (!p) return ''
  if (p.url) return p.url.length > 30 ? p.url.slice(0, 30) + '…' : p.url
  if (p.selector) return p.selector.length > 25 ? p.selector.slice(0, 25) + '…' : p.selector
  if (p.text) return p.text.length > 25 ? p.text.slice(0, 25) + '…' : p.text
  if (p.ms) return `${p.ms}ms`
  return ''
})
</script>

<template>
  <div
    class="rounded-xl border shadow-sm min-w-[180px] max-w-[220px] transition-shadow hover:shadow-md"
    :class="[nodeConfig.bg, data.hasError ? 'ring-2 ring-red-500 border-red-400' : '']"
  >
    <!-- Target handle -->
    <Handle v-if="data.type !== 'manual_trigger'" type="target" :position="Position.Top" class="!w-3 !h-3 !bg-gray-400 !border-2 !border-white" />

    <div class="px-3 py-2.5">
      <div class="flex items-center gap-2">
        <span class="inline-flex items-center justify-center w-5 h-5 flex-shrink-0" :class="nodeConfig.color">
          <!-- manual_trigger: lightning bolt -->
          <svg v-if="data.type === 'manual_trigger'" xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2" />
          </svg>

          <!-- url_navigate: globe -->
          <svg v-else-if="data.type === 'url_navigate'" xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <circle cx="12" cy="12" r="10" />
            <line x1="2" y1="12" x2="22" y2="12" />
            <path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z" />
          </svg>

          <!-- click: pointer/cursor click -->
          <svg v-else-if="data.type === 'click'" xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M9 3.5V2m0 1.5A1.5 1.5 0 0 0 7.5 5H3m6-1.5A1.5 1.5 0 0 1 10.5 5H15" />
            <path d="M4 9l-1.5.5M4 9a1.5 1.5 0 0 1-.5-1.5V4m4.5 5a1.5 1.5 0 0 0 1.5 1.5H15" />
            <path d="M14 14l2.5 5.5L18 17l3-1-8.5-8.5v7z" />
          </svg>

          <!-- text_input: keyboard/type -->
          <svg v-else-if="data.type === 'text_input'" xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <rect x="2" y="4" width="20" height="16" rx="2" />
            <path d="M6 8h.001M10 8h.001M14 8h.001M18 8h.001" />
            <path d="M6 12h.001M10 12h.001M14 12h.001M18 12h.001" />
            <path d="M8 16h8" />
          </svg>

          <!-- text_extract: clipboard/copy -->
          <svg v-else-if="data.type === 'text_extract'" xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <rect x="8" y="2" width="8" height="4" rx="1" ry="1" />
            <path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2" />
            <line x1="8" y1="12" x2="16" y2="12" />
            <line x1="8" y1="16" x2="14" y2="16" />
          </svg>

          <!-- screenshot: camera -->
          <svg v-else-if="data.type === 'screenshot'" xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z" />
            <circle cx="12" cy="13" r="4" />
          </svg>

          <!-- wait: clock -->
          <svg v-else-if="data.type === 'wait'" xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <circle cx="12" cy="12" r="10" />
            <polyline points="12 6 12 12 16 14" />
          </svg>

          <!-- condition: git-branch / split -->
          <svg v-else-if="data.type === 'condition'" xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <line x1="6" y1="3" x2="6" y2="15" />
            <circle cx="18" cy="6" r="3" />
            <circle cx="6" cy="18" r="3" />
            <path d="M18 9a9 9 0 0 1-9 9" />
          </svg>

          <!-- loop: repeat/refresh -->
          <svg v-else-if="data.type === 'loop'" xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <polyline points="17 1 21 5 17 9" />
            <path d="M3 11V9a4 4 0 0 1 4-4h14" />
            <polyline points="7 23 3 19 7 15" />
            <path d="M21 13v2a4 4 0 0 1-4 4H3" />
          </svg>

          <!-- file_download: download -->
          <svg v-else-if="data.type === 'file_download'" xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
            <polyline points="7 10 12 15 17 10" />
            <line x1="12" y1="15" x2="12" y2="3" />
          </svg>

          <!-- file_upload: upload -->
          <svg v-else-if="data.type === 'file_upload'" xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
            <polyline points="17 8 12 3 7 8" />
            <line x1="12" y1="3" x2="12" y2="15" />
          </svg>

          <!-- excel_read: table/spreadsheet -->
          <svg v-else-if="data.type === 'excel_read'" xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <rect x="3" y="3" width="18" height="18" rx="2" />
            <line x1="3" y1="9" x2="21" y2="9" />
            <line x1="3" y1="15" x2="21" y2="15" />
            <line x1="9" y1="3" x2="9" y2="21" />
            <line x1="15" y1="3" x2="15" y2="21" />
          </svg>

          <!-- excel_write: edit-table/pencil-line -->
          <svg v-else-if="data.type === 'excel_write'" xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M12 20h9" />
            <path d="M16.5 3.5a2.121 2.121 0 0 1 3 3L7 19l-4 1 1-4L16.5 3.5z" />
          </svg>

          <!-- csv_read: file-text -->
          <svg v-else-if="data.type === 'csv_read'" xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
            <polyline points="14 2 14 8 20 8" />
            <line x1="8" y1="13" x2="16" y2="13" />
            <line x1="8" y1="17" x2="14" y2="17" />
          </svg>

          <!-- save_json: braces/code -->
          <svg v-else-if="data.type === 'save_json'" xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M8 3H7a2 2 0 0 0-2 2v5a2 2 0 0 1-2 2 2 2 0 0 1 2 2v5a2 2 0 0 0 2 2h1" />
            <path d="M16 3h1a2 2 0 0 1 2 2v5a2 2 0 0 0 2 2 2 2 0 0 0-2 2v5a2 2 0 0 1-2 2h-1" />
          </svg>

          <!-- save_txt: file/save -->
          <svg v-else-if="data.type === 'save_txt'" xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z" />
            <polyline points="17 21 17 13 7 13 7 21" />
            <polyline points="7 3 7 8 15 8" />
          </svg>

          <!-- log: scroll-text -->
          <svg v-else-if="data.type === 'log'" xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M8 21h12a2 2 0 0 0 2-2v-2H10v2a2 2 0 1 1-4 0V5a2 2 0 1 0-4 0v3h4" />
            <path d="M19 3H9v7h12V5a2 2 0 0 0-2-2z" />
            <path d="M12 7h6" />
          </svg>

          <!-- keyboard: keyboard shortcut / command key -->
          <svg v-else-if="data.type === 'keyboard'" xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M18 3a3 3 0 0 0-3 3v12a3 3 0 0 0 3 3 3 3 0 0 0 3-3 3 3 0 0 0-3-3H6a3 3 0 0 0-3 3 3 3 0 0 0 3 3 3 3 0 0 0 3-3V6a3 3 0 0 0-3-3 3 3 0 0 0-3 3 3 3 0 0 0 3 3h12a3 3 0 0 0 3-3 3 3 0 0 0-3-3z" />
          </svg>

          <!-- select_option: chevron-down in box / dropdown -->
          <svg v-else-if="data.type === 'select_option'" xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <rect x="3" y="3" width="18" height="18" rx="2" />
            <polyline points="8 10 12 14 16 10" />
          </svg>

          <!-- hover: hand/cursor -->
          <svg v-else-if="data.type === 'hover'" xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M18 11V6a2 2 0 0 0-2-2 2 2 0 0 0-2 2" />
            <path d="M14 10V4a2 2 0 0 0-2-2 2 2 0 0 0-2 2v2" />
            <path d="M10 10.5V6a2 2 0 0 0-2-2 2 2 0 0 0-2 2v8" />
            <path d="M18 8a2 2 0 1 1 4 0v6a8 8 0 0 1-8 8h-2c-2.8 0-4.5-.86-5.99-2.34l-3.6-3.6a2 2 0 0 1 2.83-2.82L7 15" />
          </svg>

          <!-- scroll: arrows-up-down -->
          <svg v-else-if="data.type === 'scroll'" xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M7 3l5-2 5 2" />
            <path d="M12 1v6" />
            <path d="M7 21l5 2 5-2" />
            <path d="M12 23v-6" />
            <line x1="12" y1="7" x2="12" y2="17" />
            <polyline points="8 9 12 5 16 9" />
            <polyline points="8 15 12 19 16 15" />
          </svg>

          <!-- iframe: layers/frame -->
          <svg v-else-if="data.type === 'iframe'" xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <polygon points="12 2 2 7 12 12 22 7 12 2" />
            <polyline points="2 17 12 22 22 17" />
            <polyline points="2 12 12 17 22 12" />
          </svg>

          <!-- cookie: shield -->
          <svg v-else-if="data.type === 'cookie'" xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
            <circle cx="8.5" cy="10.5" r="1" fill="currentColor" />
            <circle cx="14" cy="8" r="1" fill="currentColor" />
            <circle cx="11" cy="14" r="1" fill="currentColor" />
          </svg>

          <!-- http_request: globe with arrow -->
          <svg v-else-if="data.type === 'http_request'" xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <circle cx="12" cy="12" r="10" />
            <line x1="2" y1="12" x2="22" y2="12" />
            <path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z" />
            <path d="M17 8l4-4m0 0h-4m4 0v4" />
          </svg>

          <!-- js_execute: terminal/code -->
          <svg v-else-if="data.type === 'js_execute'" xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <polyline points="4 17 10 11 4 5" />
            <line x1="12" y1="19" x2="20" y2="19" />
          </svg>

          <!-- tab_manage: tabs/columns -->
          <svg v-else-if="data.type === 'tab_manage'" xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <rect x="3" y="3" width="18" height="18" rx="2" />
            <line x1="3" y1="9" x2="21" y2="9" />
            <line x1="9" y1="3" x2="9" y2="9" />
          </svg>

          <!-- alert_handle: bell/alert -->
          <svg v-else-if="data.type === 'alert_handle'" xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9" />
            <path d="M13.73 21a2 2 0 0 1-3.46 0" />
          </svg>

          <!-- element_exists: search-check -->
          <svg v-else-if="data.type === 'element_exists'" xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <circle cx="11" cy="11" r="8" />
            <line x1="21" y1="21" x2="16.65" y2="16.65" />
            <path d="M8 11l2 2 4-4" />
          </svg>

          <!-- email_send: mail -->
          <svg v-else-if="data.type === 'email_send'" xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M4 4h16c1.1 0 2 .9 2 2v12c0 1.1-.9 2-2 2H4c-1.1 0-2-.9-2-2V6c0-1.1.9-2 2-2z" />
            <polyline points="22,6 12,13 2,6" />
          </svg>

          <!-- fallback: gear/settings -->
          <svg v-else xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <circle cx="12" cy="12" r="3" />
            <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.68a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z" />
          </svg>
        </span>
        <span class="text-xs font-semibold truncate" :class="nodeConfig.color">
          {{ data.label }}
        </span>
      </div>
      <p v-if="subtitle" class="mt-1 text-[10px] text-gray-500 truncate">
        {{ subtitle }}
      </p>
    </div>

    <!-- Source handle -->
    <Handle type="source" :position="Position.Bottom" class="!w-3 !h-3 !bg-blue-500 !border-2 !border-white" />

    <!-- Condition node: true/false handles -->
    <Handle
      v-if="data.type === 'condition'"
      type="source"
      id="true"
      :position="Position.Right"
      class="!w-3 !h-3 !bg-green-500 !border-2 !border-white"
    />
    <Handle
      v-if="data.type === 'condition'"
      type="source"
      id="false"
      :position="Position.Left"
      class="!w-3 !h-3 !bg-red-500 !border-2 !border-white"
    />
  </div>
</template>
