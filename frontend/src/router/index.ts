import { createRouter, createWebHistory } from 'vue-router'
import type { Component } from 'vue'
import {
  PhSquaresFour,
  PhArrowDown,
  PhWallet,
  PhListBullets,
  PhBank,
  PhGear,
} from '@phosphor-icons/vue'
import { useAuthStore } from '../stores/auth'

declare module 'vue-router' {
  interface RouteMeta {
    guest?: boolean
    public?: boolean
    description?: string
    title?: string
  }
}

export const DEFAULT_ROUTE = '/'
export const NOT_FOUND_ROUTE = 'NotFound'

export interface NavItem {
  path: string
  label: string
  shortLabel: string
  icon: Component
  primary: boolean
  description?: string
}

export const NAV_ITEMS: NavItem[] = [
  { path: '/', label: 'Dashboard', shortLabel: 'Dashboard', icon: PhSquaresFour, primary: true },
  { path: '/transactions', label: 'Income', shortLabel: 'Income', icon: PhArrowDown, primary: true },
  { path: '/balance-snapshots', label: 'Balances', shortLabel: 'Balances', icon: PhWallet, primary: true },
  { path: '/expenses', label: 'Budget', shortLabel: 'Budget', icon: PhListBullets, primary: true },
  { path: '/references', label: 'Accounts & currencies', shortLabel: 'Accounts', icon: PhBank, primary: false, description: 'Manage accounts, exchange rates and income sources.' },
  { path: '/settings', label: 'Settings', shortLabel: 'Settings', icon: PhGear, primary: false, description: 'Appearance, data export and sign-in details.' },
]

export const PRIMARY_NAV_ITEMS = NAV_ITEMS.filter((item) => item.primary)
export const SECONDARY_NAV_ITEMS = NAV_ITEMS.filter((item) => !item.primary)

const routes = [
  {
    path: '/login',
    name: 'Login',
    component: () => import('../views/LoginView.vue'),
    meta: { guest: true, title: 'Log in' },
  },
  {
    path: '/register',
    name: 'Register',
    component: () => import('../views/RegisterView.vue'),
    meta: { guest: true, title: 'Create an account' },
  },
  {
    path: '/oauth/callback',
    name: 'OAuthCallback',
    component: () => import('../views/OAuthCallbackView.vue'),
    meta: { public: true, title: 'Signing in' },
  },
  {
    path: '/',
    name: 'Dashboard',
    component: () => import('../views/DashboardView.vue'),
    meta: { title: 'Dashboard' },
  },
  {
    path: '/analytics',
    name: 'Analytics',
    component: () => import('../views/AnalyticsView.vue'),
    meta: { title: 'Analytics' },
  },
  {
    path: '/transactions',
    name: 'Transactions',
    component: () => import('../views/TransactionsView.vue'),
    meta: { title: 'Income' },
  },
  {
    path: '/balance-snapshots',
    name: 'BalanceSnapshots',
    component: () => import('../views/BalanceSnapshotsView.vue'),
    meta: { title: 'Balances', description: 'Reconcile your accounts and review what changed between checks.' },
  },
  {
    path: '/expenses',
    name: 'Expenses',
    component: () => import('../views/ExpensesView.vue'),
    meta: { title: 'Monthly budget', description: 'Plan recurring expenses in their own currencies and see monthly totals by tag.' },
  },
  {
    path: '/references',
    name: 'References',
    component: () => import('../views/ReferencesView.vue'),
    meta: { title: 'Accounts & currencies', description: 'Each account pairs a location with a currency.' },
  },
  {
    path: '/settings',
    name: 'Settings',
    component: () => import('../views/SettingsView.vue'),
    meta: { title: 'Settings' },
  },
  {
    path: '/:pathMatch(.*)*',
    name: NOT_FOUND_ROUTE,
    component: () => import('../views/NotFoundView.vue'),
    meta: { title: 'Page not found' },
  },
]

let pendingScroll: { path: string; position: { left: number; top: number }; entryTop: number | null } | null = null

export function restorePageScroll(path: string, isLoading: boolean, entered = false) {
  if (pendingScroll?.path !== path) return
  if (entered) pendingScroll.entryTop = window.scrollY
  if (pendingScroll.entryTop === null) return
  if (pendingScroll.entryTop !== window.scrollY) {
    pendingScroll = null
    return
  }
  if (isLoading && document.documentElement.scrollHeight - window.innerHeight < pendingScroll.position.top) return
  window.scrollTo(pendingScroll.position)
  pendingScroll = null
}

const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior(to, from, savedPosition) {
    pendingScroll = null
    if (savedPosition && from.name && to.path !== from.path &&
      !from.meta.guest && !from.meta.public && !to.meta.guest && !to.meta.public) {
      pendingScroll = { path: to.path, position: savedPosition, entryTop: null }
      return
    }
    if (savedPosition) return savedPosition
    if (to.path !== from.path) return { top: 0 }
  },
})

router.afterEach((to, _from, failure) => {
  if (!failure) document.title = to.meta.title ? `${to.meta.title} · Wallet` : 'Wallet'
})

router.beforeEach((to) => {
  const auth = useAuthStore()
  if (to.meta.public) {
    return
  }
  if (!to.meta.guest && !auth.isAuthenticated) {
    const worthRestoring = to.name !== NOT_FOUND_ROUTE && to.fullPath !== DEFAULT_ROUTE
    return worthRestoring ? { name: 'Login', query: { redirect: to.fullPath } } : { name: 'Login' }
  }
  if (to.meta.guest && auth.isAuthenticated) {
    return { name: 'Dashboard' }
  }
})

export default router
