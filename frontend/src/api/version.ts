import api from './client'

export interface AppVersion {
  commit: string
  started_at: string
}

export const versionApi = {
  get: () => api.get<AppVersion>('/version'),
}
