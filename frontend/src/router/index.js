import { createRouter, createWebHistory } from 'vue-router'

import { getMyProfile } from '../api'
import { useAuthStore } from '../stores/auth'

const routes = [
  {
    path: '/',
    name: 'home',
    component: () => import('../views/HomeView.vue'),
    meta: { requiresAuth: true, tab: true }
  },
  {
    path: '/projects',
    name: 'projects',
    component: () => import('../views/ProjectListView.vue'),
    meta: { requiresAuth: true, tab: true }
  },
  {
    path: '/coach',
    name: 'coach',
    component: () => import('../views/CoachView.vue'),
    meta: { requiresAuth: true, tab: true }
  },
  {
    path: '/coach/:planId',
    name: 'coachPlan',
    component: () => import('../views/PlanMarketDetailView.vue'),
    meta: { requiresAuth: true }
  },
  {
    path: '/messages',
    name: 'messages',
    component: () => import('../views/MessagesView.vue'),
    meta: { requiresAuth: true, tab: true }
  },
  {
    path: '/messages/:userId',
    name: 'message',
    component: () => import('../views/MessageChatView.vue'),
    meta: { requiresAuth: true }
  },
  {
    path: '/places',
    name: 'places',
    component: () => import('../views/PlacesView.vue'),
    meta: { requiresAuth: true, tab: true }
  },
  {
    path: '/places/:id',
    name: 'placeDetail',
    component: () => import('../views/PlaceDetailView.vue'),
    meta: { requiresAuth: true }
  },
  {
    path: '/booking',
    name: 'booking',
    component: () => import('../views/BookingView.vue'),
    meta: { requiresAuth: true, tab: true }
  },
  {
    path: '/community',
    name: 'community',
    component: () => import('../views/CommunityView.vue'),
    meta: { requiresAuth: true, tab: true }
  },
  {
    path: '/me',
    name: 'profile',
    component: () => import('../views/ProfileView.vue'),
    meta: { requiresAuth: true, tab: true }
  },
  {
    path: '/u/:userId',
    name: 'user',
    component: () => import('../views/UserProfileView.vue'),
    meta: { requiresAuth: true }
  },
  {
    path: '/post/:postId',
    name: 'post',
    component: () => import('../views/PostDetailView.vue'),
    meta: { requiresAuth: true }
  },
  {
    path: '/admin',
    name: 'admin',
    component: () => import('../views/AdminView.vue'),
    meta: { requiresAuth: true, admin: true }
  },
  {
    path: '/legal/:doc(privacy|terms)',
    name: 'legal',
    component: () => import('../views/LegalView.vue')
  },
  {
    path: '/login',
    name: 'login',
    component: () => import('../views/LoginView.vue')
  },
  {
    path: '/register',
    name: 'register',
    component: () => import('../views/RegisterView.vue')
  },
  {
    path: '/project/:projectId/chat',
    name: 'chat',
    component: () => import('../views/ChatView.vue'),
    meta: { requiresAuth: true }
  },
  {
    path: '/project/:projectId/plan',
    name: 'plan',
    component: () => import('../views/PlanView.vue'),
    meta: { requiresAuth: true }
  },
  {
    path: '/:pathMatch(.*)*',
    redirect: '/'
  }
]

const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior: () => ({ top: 0 })
})

router.beforeEach(async (to) => {
  const token = localStorage.getItem('fitness_token')

  if (to.meta.requiresAuth && !token) {
    return { name: 'login', query: { redirect: to.fullPath } }
  }

  if ((to.name === 'login' || to.name === 'register') && token) {
    return { name: 'home' }
  }

  if (to.meta.admin) {
    const auth = useAuthStore()
    // 只查一次：ProfileView 或本守卫拿到 is_admin 后会缓存到 store
    if (!auth.adminChecked) {
      try {
        const profile = await getMyProfile()
        auth.setAdmin(Boolean(profile?.is_admin))
      } catch {
        return { name: 'home' }
      }
    }
    if (!auth.isAdmin) {
      return { name: 'home' }
    }
  }

  return true
})

export default router