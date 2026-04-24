import { createApp } from 'vue'
import { createPinia } from 'pinia'
import router from './router'
import App from './App.vue'
import './assets/main.css'

const app = createApp(App)
app.use(createPinia())
app.use(router)

// ── 전역 에러 핸들러: 예기치 못한 에러로 앱이 멈추지 않도록 방어 ──
app.config.errorHandler = (err, _instance, info) => {
  console.error(`[Global Error] ${info}:`, err)
}

// Promise 미처리 rejection 방어
window.addEventListener('unhandledrejection', (event) => {
  console.error('[Unhandled Promise]', event.reason)
  event.preventDefault()
})

app.mount('#app')
