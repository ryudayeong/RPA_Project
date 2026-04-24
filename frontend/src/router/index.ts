import { createRouter, createWebHistory } from 'vue-router'
import type { RouteRecordRaw } from 'vue-router'

const routes: RouteRecordRaw[] = [
  // ── Public ──
  {
    path: '/login',
    name: 'Login',
    component: () => import('@/views/LoginView.vue'),
    meta: { guest: true },
  },
  {
    path: '/register',
    name: 'Register',
    component: () => import('@/views/RegisterView.vue'),
    meta: { guest: true },
  },

  // ── Protected (MainLayout 래퍼) ──
  {
    path: '/',
    component: () => import('@/layouts/MainLayout.vue'),
    meta: { requiresAuth: true },
    children: [
      {
        path: '',
        name: 'Dashboard',
        component: () => import('@/views/DashboardView.vue'),
        meta: { title: '대시보드' },
      },
      {
        path: 'projects',
        name: 'Projects',
        component: () => import('@/views/ProjectsView.vue'),
        meta: { title: '프로젝트' },
      },
      {
        path: 'projects/:projectId/workflows',
        name: 'Workflows',
        component: () => import('@/views/WorkflowsView.vue'),
        meta: { title: '워크플로우' },
      },
      {
        path: 'workflows/:workflowId/editor',
        name: 'WorkflowEditor',
        component: () => import('@/views/WorkflowEditorView.vue'),
        meta: { title: '워크플로우 에디터' },
      },
      {
        path: 'executions',
        name: 'Executions',
        component: () => import('@/views/ExecutionsView.vue'),
        meta: { title: '실행 기록' },
      },
      {
        path: 'executions/:executionId',
        name: 'ExecutionDetail',
        component: () => import('@/views/ExecutionDetailView.vue'),
        meta: { title: '실행 상세' },
      },
      {
        path: 'templates',
        name: 'Templates',
        component: () => import('@/views/TemplatesView.vue'),
        meta: { title: '템플릿' },
      },
      {
        path: 'agent',
        name: 'Agent',
        component: () => import('@/views/AgentView.vue'),
        meta: { title: 'AI 에이전트' },
      },
      {
        path: 'schedules',
        name: 'Schedules',
        component: () => import('@/views/SchedulesView.vue'),
        meta: { title: '스케줄' },
      },
    ],
  },

  // ── Catch-all ──
  {
    path: '/:pathMatch(.*)*',
    redirect: '/',
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

// ── Navigation Guard ──
router.beforeEach((to, _from, next) => {
  const token = localStorage.getItem('access_token')

  const requiresAuth = to.matched.some((r) => r.meta.requiresAuth)
  const isGuest = to.meta.guest

  if (requiresAuth && !token) {
    return next({ name: 'Login', query: { redirect: to.fullPath } })
  }

  if (isGuest && token) {
    return next({ name: 'Dashboard' })
  }

  next()
})

export default router
