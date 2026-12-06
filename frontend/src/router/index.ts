import { createRouter, createWebHistory } from 'vue-router'
import type { Component } from 'vue'
import {
  PhSquaresFour,
  PhArrowDownLeft,
  PhWallet,
  PhListBullets,
  PhChartLine,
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
  mobilePrimary: boolean
  onboarding?: string
  description?: string
}

export const NAV_ITEMS: NavItem[] = [
  { path: '/', label: 'Dashboard', shortLabel: 'Home', icon: PhSquaresFour, primary: true, mobilePrimary: true },
  { path: '/transactions', label: 'Income', shortLabel: 'Income', icon: PhArrowDownLeft, primary: true, mobilePrimary: true },
  { path: '/balance-snapshots', label: 'Balances', shortLabel: 'Balances', icon: PhWallet, primary: true, mobilePrimary: true },
  { path: '/expenses', label: 'Budget', shortLabel: 'Budget', icon: PhListBullets, primary: true, mobilePrimary: false, description: 'Plan baseline monthly costs and compare with spending.' },
  { path: '/analytics', label: 'Analytics', shortLabel: 'Analytics', icon: PhChartLine, primary: true, mobilePrimary: true, onboarding: 'open-analytics', description: 'Net worth, trends, forecasts and period breakdowns.' },
  { path: '/references', label: 'Accounts & currencies', shortLabel: 'Accounts', icon: PhBank, primary: false, mobilePrimary: false, description: 'Manage currencies, banks or wallets, tracking and income sources.' },
  { path: '/settings', label: 'Settings', shortLabel: 'Settings', icon: PhGear, primary: false, mobilePrimary: false, description: 'Appearance, base currency, Excel export and sign-in details.' },
]

export const PRIMARY_NAV_ITEMS = NAV_ITEMS.filter((item) => item.primary)
export const SECONDARY_NAV_ITEMS = NAV_ITEMS.filter((item) => !item.primary)
export const MOBILE_PRIMARY_NAV_ITEMS = NAV_ITEMS.filter((item) => item.mobilePrimary)
export const MOBILE_MORE_NAV_ITEMS = NAV_ITEMS.filter((item) => !item.mobilePrimary)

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
    meta: { title: 'Dashboard', description: 'Your savings balance, monthly income and latest balance check.' },
  },
  {
    path: '/analytics',
    name: 'Analytics',
    component: () => import('../views/AnalyticsView.vue'),
    meta: { title: 'Analytics', description: 'Net worth, trends, forecasts and how every period was calculated.' },
  },
  {
    path: '/transactions',
    name: 'Transactions',
    component: () => import('../views/TransactionsView.vue'),
    meta: { title: 'Income', description: 'Log salaries, freelance payouts and reimbursements as they arrive.' },
  },
  {
    path: '/balance-snapshots',
    name: 'BalanceSnapshots',
    component: () => import('../views/BalanceSnapshotsView.vue'),
    meta: { title: 'Balances', description: 'Update account balances to track savings and derive real spending.' },
  },
  {
    path: '/expenses',
    name: 'Expenses',
    component: () => import('../views/ExpensesView.vue'),
    meta: { title: 'Monthly budget', description: 'Plan baseline recurring expenses in their native currencies and compare against actual spending.' },
  },
  {
    path: '/references',
    name: 'References',
    component: () => import('../views/ReferencesView.vue'),
    meta: { title: 'Accounts & currencies', description: 'Each account pairs a bank or wallet with a currency.' },
  },
  {
    path: '/settings',
    name: 'Settings',
    component: () => import('../views/SettingsView.vue'),
    meta: { title: 'Settings', description: 'Appearance, default currency, data export and account security.' },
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
