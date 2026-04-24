// ============================================================
// src/stores/notifications.ts
// 글로벌 Toast 알림 Pinia 스토어
// ============================================================

import { defineStore } from 'pinia'
import { ref } from 'vue'

export type ToastType = 'success' | 'error' | 'warning' | 'info'

export interface Toast {
  id: number
  type: ToastType
  title: string
  message?: string
  duration: number  // ms, 0 = 수동 닫기
}

let nextId = 1

export const useNotificationStore = defineStore('notifications', () => {
  const toasts = ref<Toast[]>([])

  function addToast(type: ToastType, title: string, message?: string, duration = 4000) {
    const id = nextId++
    toasts.value.push({ id, type, title, message, duration })

    if (duration > 0) {
      setTimeout(() => removeToast(id), duration)
    }

    // 최대 5개 유지
    if (toasts.value.length > 5) {
      toasts.value.shift()
    }

    return id
  }

  function removeToast(id: number) {
    const idx = toasts.value.findIndex(t => t.id === id)
    if (idx !== -1) toasts.value.splice(idx, 1)
  }

  // 편의 메서드
  const success = (title: string, message?: string) => addToast('success', title, message)
  const error = (title: string, message?: string) => addToast('error', title, message, 6000)
  const warning = (title: string, message?: string) => addToast('warning', title, message, 5000)
  const info = (title: string, message?: string) => addToast('info', title, message)

  return { toasts, addToast, removeToast, success, error, warning, info }
})
