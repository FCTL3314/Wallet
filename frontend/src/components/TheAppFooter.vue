<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { PhGithubLogo } from '@phosphor-icons/vue'
import { versionApi } from '../api/version'
import type { AppVersion } from '../api/version'
import { fmtDate, fmtDateTime } from '../utils/format'
import { APP_BUILT_AT, APP_COMMIT, REPO_URL, commitUrl, releaseMismatch, shortCommit } from '../utils/version'

const year = new Date().getFullYear()
const apiVersion = ref<AppVersion | null>(null)

onMounted(async () => {
  try {
    apiVersion.value = (await versionApi.get()).data
  } catch {
    apiVersion.value = null
  }
})

const apiCommit = computed(() => apiVersion.value?.commit ?? null)
const apiBehind = computed(() => releaseMismatch(APP_COMMIT, apiCommit.value))

const buildTitle = computed(() => {
  const lines = [`Interface ${shortCommit(APP_COMMIT)}, built ${fmtDateTime(APP_BUILT_AT)}`]
  if (apiVersion.value) {
    lines.push(
      `API ${shortCommit(apiVersion.value.commit)}, running since ${fmtDateTime(apiVersion.value.started_at)}`,
    )
  }
  return lines.join('\n')
})

const apiTitle = computed(() =>
  apiVersion.value
    ? `The API is still serving ${shortCommit(apiVersion.value.commit)}, started ${fmtDateTime(apiVersion.value.started_at)}. Its deploy has not finished.`
    : '',
)
</script>

<template>
  <footer class="app-footer">
    <div class="footer-gradient" />
    <div class="footer-inner">
      <span class="footer-brand">Wallet</span>
      <div class="footer-meta">
        <a class="footer-link" :href="REPO_URL" target="_blank" rel="noopener noreferrer">
          <PhGithubLogo weight="fill" :size="15" aria-hidden="true" />
          GitHub
        </a>
        <a
          class="footer-build"
          :href="commitUrl(APP_COMMIT)"
          target="_blank"
          rel="noopener noreferrer"
          :title="buildTitle"
        >
          <span class="footer-sha">{{ shortCommit(APP_COMMIT) }}</span>
          <span class="footer-built">{{ fmtDate(APP_BUILT_AT) }}</span>
        </a>
        <span v-if="apiBehind" class="footer-api-behind" :title="apiTitle">
          API {{ shortCommit(apiCommit ?? '') }}
        </span>
        <span class="footer-copy">&copy; {{ year }}</span>
      </div>
    </div>
  </footer>
</template>

<style scoped>
.app-footer {
  background: var(--card-bg);
  border: 1px solid var(--card-border);
  border-radius: var(--radius-card);
  box-shadow: var(--shadow-card-solid);
  overflow: hidden;
  margin-top: var(--gap-section);
}

.footer-gradient {
  height: 2px;
  background: linear-gradient(
    90deg,
    var(--color-accent) 0%,
    var(--color-cyan) 50%,
    var(--color-income) 100%
  );
}

.footer-inner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 14px 24px;
}

.footer-brand {
  font-family: var(--font-display);
  font-size: 0.9375rem;
  font-weight: 700;
  letter-spacing: -0.02em;
  color: var(--color-accent);
}

.footer-meta {
  display: flex;
  align-items: center;
  gap: 14px;
  font-family: var(--font-body);
  font-size: 0.75rem;
  color: var(--text-label);
}

.footer-link,
.footer-build,
.footer-api-behind {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 10px;
  border: 1px solid var(--hairline);
  border-radius: var(--r-pill);
  color: var(--text-label);
  text-decoration: none;
  transition: border-color var(--t-fast) var(--ease), color var(--t-fast) var(--ease);
}

.footer-link:hover,
.footer-build:hover {
  border-color: var(--hairline-strong);
  color: var(--text-secondary);
}

.footer-sha {
  font-family: var(--font-mono);
  color: var(--text-secondary);
}

.footer-built {
  border-left: 1px solid var(--hairline);
  padding-left: 6px;
}

.footer-api-behind {
  font-family: var(--font-mono);
  color: var(--warning-ink);
  background: var(--warning-soft);
  border-color: transparent;
}

.footer-copy {
  font-family: var(--font-body);
  font-size: 0.75rem;
  color: var(--text-label);
}

@media (max-width: 640px) {
  .app-footer {
    display: none;
  }
}
</style>
