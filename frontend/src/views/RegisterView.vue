<script setup lang="ts">
import { ref, computed } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import type { RegisterRequest } from '@/types/api'

const router = useRouter()
const authStore = useAuthStore()

const form = ref<RegisterRequest>({
  email: '',
  password: '',
  name: '',
})
const passwordConfirm = ref('')
const showPassword = ref(false)
const localError = ref<string | null>(null)

const strength = computed(() => {
  const pw = form.value.password
  if (!pw) return 0
  let s = 0
  if (pw.length >= 8) s++
  if (/[a-z]/.test(pw) && /[A-Z]/.test(pw)) s++
  if (/\d/.test(pw)) s++
  if (/[^a-zA-Z0-9]/.test(pw)) s++
  return s
})

const strengthLabel = computed(() =>
  ['', '약함', '보통', '양호', '강함'][strength.value]
)

const strengthColor = computed(() =>
  ['bg-gray-200', 'bg-red-400', 'bg-orange-400', 'bg-yellow-400', 'bg-green-500'][strength.value]
)

async function handleRegister() {
  localError.value = null
  if (form.value.password.length < 8) {
    localError.value = '비밀번호는 8자 이상이어야 합니다'
    return
  }
  if (form.value.password !== passwordConfirm.value) {
    localError.value = '비밀번호가 일치하지 않습니다'
    return
  }
  try {
    await authStore.register(form.value)
    router.push('/')
  } catch {
    // authStore.error에 서버 에러 저장
  }
}

const displayError = computed(() => localError.value || authStore.error)
</script>

<template>
  <div class="min-h-screen flex bg-gray-50">
    <!-- Left: 브랜드 패널 -->
    <div
      class="hidden lg:flex lg:w-1/2 relative overflow-hidden bg-gradient-to-br from-blue-600 via-blue-700 to-indigo-800">
      <div class="absolute inset-0">
        <div class="absolute top-0 right-0 w-96 h-96 bg-white/5 rounded-full -translate-y-1/2 translate-x-1/3" />
        <div class="absolute bottom-0 left-0 w-80 h-80 bg-white/5 rounded-full translate-y-1/3 -translate-x-1/4" />
        <div class="absolute top-1/2 left-1/2 w-64 h-64 bg-white/5 rounded-full -translate-x-1/2 -translate-y-1/2" />
      </div>

      <div class="relative z-10 flex flex-col justify-center px-16 text-white">
        <div class="w-14 h-14 rounded-2xl bg-white/15 backdrop-blur-sm flex items-center justify-center mb-8 shadow-lg">
          <svg class="w-8 h-8 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8" d="M13 10V3L4 14h7v7l9-11h-7z" />
          </svg>
        </div>
        <h1 class="text-4xl font-bold tracking-tight mb-3">시작하기</h1>
        <p class="text-lg text-blue-100 leading-relaxed max-w-md">
          무료 계정을 만들고<br />
          자동화의 첫 걸음을 내딛으세요.
        </p>

        <div class="mt-12 space-y-4">
          <div class="flex items-center gap-3 text-blue-100">
            <div class="w-8 h-8 rounded-lg bg-white/10 flex items-center justify-center shrink-0">
              <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7" />
              </svg>
            </div>
            <span class="text-sm">설치 없이 브라우저에서 바로 사용</span>
          </div>
          <div class="flex items-center gap-3 text-blue-100">
            <div class="w-8 h-8 rounded-lg bg-white/10 flex items-center justify-center shrink-0">
              <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7" />
              </svg>
            </div>
            <span class="text-sm">코딩 없이 자동화 시나리오 구축</span>
          </div>
          <div class="flex items-center gap-3 text-blue-100">
            <div class="w-8 h-8 rounded-lg bg-white/10 flex items-center justify-center shrink-0">
              <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7" />
              </svg>
            </div>
            <span class="text-sm">실행 결과를 파일로 자동 저장</span>
          </div>
        </div>
      </div>
    </div>

    <!-- Right: 가입 폼 -->
    <div class="flex-1 flex items-center justify-center px-6 py-12">
      <div class="w-full max-w-sm">
        <!-- 모바일 로고 -->
        <div class="lg:hidden text-center mb-10">
          <div
            class="mx-auto w-12 h-12 rounded-xl bg-blue-600 flex items-center justify-center shadow-lg shadow-blue-600/25">
            <svg class="w-7 h-7 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8" d="M13 10V3L4 14h7v7l9-11h-7z" />
            </svg>
          </div>
          <h1 class="mt-3 text-xl font-bold text-gray-900">RPA Lite</h1>
        </div>

        <div>
          <h2 class="text-2xl font-bold text-gray-900">회원가입</h2>
          <p class="mt-1.5 text-sm text-gray-500">아래 정보를 입력하여 계정을 생성하세요</p>
        </div>

        <form class="mt-8 space-y-5" @submit.prevent="handleRegister">
          <!-- Error -->
          <Transition enter-active-class="transition duration-300 ease-out" enter-from-class="opacity-0 -translate-y-2"
            enter-to-class="opacity-100 translate-y-0" leave-active-class="transition duration-200 ease-in"
            leave-from-class="opacity-100 translate-y-0" leave-to-class="opacity-0 -translate-y-2">
            <div v-if="displayError"
              class="flex items-start gap-3 rounded-xl bg-red-50 border border-red-100 px-4 py-3.5">
              <svg class="w-5 h-5 text-red-500 shrink-0 mt-0.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                  d="M12 9v2m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
              </svg>
              <span class="text-sm text-red-700">{{ displayError }}</span>
            </div>
          </Transition>

          <!-- Name -->
          <div>
            <label for="name" class="block text-sm font-medium text-gray-700 mb-1.5">이름</label>
            <input id="name" v-model="form.name" type="text" required autocomplete="name" placeholder="홍길동"
              class="block w-full rounded-xl border border-gray-200 bg-white px-4 py-3 text-sm text-gray-900 placeholder-gray-400 shadow-sm hover:border-gray-300 focus:outline-none focus:ring-2 focus:ring-blue-500/40 focus:border-blue-500 transition-all duration-200" />
          </div>

          <!-- Email -->
          <div>
            <label for="email" class="block text-sm font-medium text-gray-700 mb-1.5">이메일</label>
            <input id="email" v-model="form.email" type="email" required autocomplete="email"
              placeholder="name@company.com"
              class="block w-full rounded-xl border border-gray-200 bg-white px-4 py-3 text-sm text-gray-900 placeholder-gray-400 shadow-sm hover:border-gray-300 focus:outline-none focus:ring-2 focus:ring-blue-500/40 focus:border-blue-500 transition-all duration-200" />
          </div>

          <!-- Password -->
          <div>
            <label for="password" class="block text-sm font-medium text-gray-700 mb-1.5">비밀번호</label>
            <div class="relative">
              <input id="password" v-model="form.password" :type="showPassword ? 'text' : 'password'" required
                autocomplete="new-password" placeholder="8자 이상 입력"
                class="block w-full rounded-xl border border-gray-200 bg-white px-4 py-3 pr-11 text-sm text-gray-900 placeholder-gray-400 shadow-sm hover:border-gray-300 focus:outline-none focus:ring-2 focus:ring-blue-500/40 focus:border-blue-500 transition-all duration-200" />
              <button type="button" tabindex="-1"
                class="absolute right-3.5 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600 transition-colors"
                @click="showPassword = !showPassword">
                <svg v-if="!showPassword" class="w-[18px] h-[18px]" fill="none" stroke="currentColor"
                  viewBox="0 0 24 24">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8"
                    d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8"
                    d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z" />
                </svg>
                <svg v-else class="w-[18px] h-[18px]" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8"
                    d="M13.875 18.825A10.05 10.05 0 0112 19c-4.478 0-8.268-2.943-9.543-7a9.97 9.97 0 011.563-3.029m5.858.908a3 3 0 114.243 4.243M9.878 9.878l4.242 4.242M9.878 9.878L3 3m6.878 6.878L21 21" />
                </svg>
              </button>
            </div>

            <!-- 비밀번호 강도 바 -->
            <Transition enter-active-class="transition duration-300" enter-from-class="opacity-0"
              enter-to-class="opacity-100">
              <div v-if="form.password" class="mt-2.5">
                <div class="flex gap-1.5">
                  <div v-for="i in 4" :key="i" class="h-1 flex-1 rounded-full transition-all duration-300"
                    :class="i <= strength ? strengthColor : 'bg-gray-200'" />
                </div>
                <p class="mt-1 text-xs text-gray-400">
                  비밀번호 강도:
                  <span class="font-medium" :class="{
                    'text-red-500': strength === 1,
                    'text-orange-500': strength === 2,
                    'text-yellow-600': strength === 3,
                    'text-green-600': strength === 4,
                  }">{{ strengthLabel }}</span>
                </p>
              </div>
            </Transition>
          </div>

          <!-- Password Confirm -->
          <div>
            <label for="passwordConfirm" class="block text-sm font-medium text-gray-700 mb-1.5">비밀번호 확인</label>
            <input id="passwordConfirm" v-model="passwordConfirm" :type="showPassword ? 'text' : 'password'" required
              autocomplete="new-password" placeholder="비밀번호를 다시 입력"
              class="block w-full rounded-xl border border-gray-200 bg-white px-4 py-3 text-sm text-gray-900 placeholder-gray-400 shadow-sm hover:border-gray-300 focus:outline-none focus:ring-2 focus:ring-blue-500/40 focus:border-blue-500 transition-all duration-200" />
          </div>

          <!-- Submit -->
          <button type="submit" :disabled="authStore.loading"
            class="w-full rounded-xl bg-blue-600 px-4 py-3 text-sm font-semibold text-white shadow-md shadow-blue-600/25 hover:bg-blue-700 hover:shadow-lg hover:shadow-blue-600/30 active:scale-[0.98] focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2 disabled:opacity-50 disabled:cursor-not-allowed disabled:active:scale-100 transition-all duration-200">
            <span v-if="authStore.loading" class="flex items-center justify-center gap-2">
              <svg class="animate-spin h-4 w-4" viewBox="0 0 24 24">
                <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4" fill="none" />
                <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
              </svg>
              가입 중...
            </span>
            <span v-else>계정 만들기</span>
          </button>
        </form>

        <div class="mt-8 flex items-center gap-3">
          <div class="flex-1 h-px bg-gray-200" />
          <span class="text-xs text-gray-400">또는</span>
          <div class="flex-1 h-px bg-gray-200" />
        </div>

        <p class="mt-6 text-center text-sm text-gray-500">
          이미 계정이 있으신가요?
          <router-link to="/login" class="font-semibold text-blue-600 hover:text-blue-500 transition-colors">
            로그인
          </router-link>
        </p>
      </div>
    </div>
  </div>
</template>
