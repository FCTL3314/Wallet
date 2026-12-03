import api from './client'
import type { Reconciliation, ReconciliationInput } from '../types/reconciliation'

export interface BalanceSnapshot {
  id: number
  storage_account_id: number
  date: string
  amount: number
}

export interface BalanceSnapshotCreate {
  storage_account_id: number
  date: string
  amount: number | string
}

export const balanceSnapshotsApi = {
  reconciliation: (date?: string, previousDate?: string, convertTo?: string) =>
    api.get<Reconciliation | null>('/balance-snapshots/reconciliation', {
      params: { date, previous_date: previousDate, convert_to: convertTo },
    }),
  reconcile: (date: string, accounts: ReconciliationInput[]) =>
    api.put<Reconciliation>('/balance-snapshots/reconciliation', { date, accounts }),
  list: (params?: {
    storage_account_id?: number
    date_from?: string
    date_to?: string
    limit?: number
  }) =>
    api.get<BalanceSnapshot[]>('/balance-snapshots/', { params }),
  create: (data: BalanceSnapshotCreate) => api.post<BalanceSnapshot>('/balance-snapshots/', data),
  update: (id: number, data: Partial<BalanceSnapshotCreate>) =>
    api.put<BalanceSnapshot>(`/balance-snapshots/${id}`, data),
  delete: (id: number) => api.delete(`/balance-snapshots/${id}`),
}
