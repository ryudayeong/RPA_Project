import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { authApi } from '@/api'
import type { UserResponse, LoginRequest, RegisterRequest } from '@/types/api'

export const useAuthStore = defineStore('auth', () => {
  // ── State ──
  const user = ref<UserResponse | null>(loadUser())
  const token = ref<string | null>(localStorage.getItem('access_token'))
  const loading = ref(false)
  const error = ref<string | null>(null)

  // ── Getters ──
  const isAuthenticated = computed(() => !!token.value)

  // ── 초기 유저 복원 ──
  function loadUser(): UserResponse | null {
    const raw = localStorage.getItem('user')
    if (!raw) return null
    try {
      return JSON.parse(raw) as UserResponse
    } catch {
      return null
    }
  }

  // ── Actions ──
  async function login(data: LoginRequest) {
    loading.value = true
    error.value = null
    try {
      const res = await authApi.login(data)
      token.value = res.access_token
      user.value = res.user
    } catch (err: any) {
      if (err.response) {
        error.value = err.response.data?.detail ?? `서버 오류 (${err.response.status})`
      } else if (err.request) {
        error.value = '서버에 연결할 수 없습니다. 네트워크 상태를 확인하세요.'
      } else {
        error.value = '로그인에 실패했습니다'
      }
      throw err
    } finally {
      loading.value = false
    }
  }

  async function register(data: RegisterRequest) {
    loading.value = true
    error.value = null
    try {
      const res = await authApi.register(data)
      token.value = res.access_token
      user.value = res.user
    } catch (err: any) {
      if (err.response) {
        // 서버가 응답을 반환한 경우 (4xx, 5xx)
        error.value = err.response.data?.detail ?? `서버 오류 (${err.response.status})`
      } else if (err.request) {
        // 요청은 보냈지만 응답을 받지 못한 경우 (네트워크 에러)
        error.value = '서버에 연결할 수 없습니다. 네트워크 상태를 확인하세요.'
      } else {
        error.value = '회원가입에 실패했습니다'
      }
      throw err
    } finally {
      loading.value = false
    }
  }

  function logout() {
    token.value = null
    user.value = null
    authApi.logout()
  }

  return {
    user,
    token,
    loading,
    error,
    isAuthenticated,
    login,
    register,
    logout,
  }
})
