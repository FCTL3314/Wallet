import { createApp } from 'vue'
import { createPinia } from 'pinia'

import App from './App.vue'
import router from './router'
import { initApiClient } from './api/client'
import { useAuthStore } from './stores/auth'
import './style.css'

const app = createApp(App)
const pinia = createPinia()
app.use(pinia)

const authStore = useAuthStore()
await authStore.fetchUser()

app.use(router)
app.mount('#app')
initApiClient(() => {
  authStore.user = null
  router.push('/login')
})
