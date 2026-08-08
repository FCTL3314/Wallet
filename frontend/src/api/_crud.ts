import api from './client'

export function createCrudApi<T, C, P = Record<string, unknown>>(endpoint: string) {
  return {
    list: (params?: P) => api.get<T[]>(`/${endpoint}/`, { params }),
    create: (data: C) => api.post<T>(`/${endpoint}/`, data),
    update: (id: number, data: Partial<C>) => api.put<T>(`/${endpoint}/${id}`, data),
    delete: (id: number) => api.delete(`/${endpoint}/${id}`),
  }
}
