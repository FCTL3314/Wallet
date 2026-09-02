export const REPO_URL = 'https://github.com/FCTL3314/Wallet'
export const APP_COMMIT = __APP_COMMIT__
export const APP_BUILT_AT = __APP_BUILT_AT__

const UNRELEASED = 'dev'

export function shortCommit(commit: string): string {
  return commit === UNRELEASED ? UNRELEASED : commit.slice(0, 7)
}

export function commitUrl(commit: string): string {
  return commit === UNRELEASED ? REPO_URL : `${REPO_URL}/commit/${commit}`
}

export function releaseMismatch(app: string, api: string | null): boolean {
  if (api === null || app === UNRELEASED || api === UNRELEASED) return false
  return app !== api
}
