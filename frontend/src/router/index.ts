import { createRouter, createWebHistory } from 'vue-router'
import LoginView from '../features/auth/LoginView.vue'
import TicketListView from '../features/tickets/TicketListView.vue'
import { useAuthStore } from '../features/auth/store'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/login', component: LoginView, meta: { public: true } },
    { path: '/', component: TicketListView },
  ],
})

router.beforeEach((to) => {
  const auth = useAuthStore()
  if (!to.meta.public && !auth.isAuthenticated) return { path: '/login' }
  if (to.path === '/login' && auth.isAuthenticated) return { path: '/' }
})

export default router
