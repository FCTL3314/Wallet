import {
  useVueTable,
  getCoreRowModel,
  getSortedRowModel,
  getFilteredRowModel,
  type ColumnDef,
  type SortingState,
  type ColumnFiltersState,
  type Table,
  type RowData,
} from '@tanstack/vue-table'
import { ref, toValue, type MaybeRefOrGetter, type Ref } from 'vue'

export { createColumnHelper } from '@tanstack/vue-table'
export type { ColumnDef, SortingState, Table, RowData }

declare module '@tanstack/table-core' {
  // eslint-disable-next-line @typescript-eslint/no-unused-vars
  interface ColumnMeta<TData extends RowData, TValue> {
    class?: string
    style?: string | Record<string, string>
  }
}

export interface UseTableOptions {
  globalFilter?: boolean
  columnFilters?: boolean
  manualSorting?: boolean
}

export interface UseTableReturn<TData extends RowData> {
  table: Table<TData>
  sortingState: Ref<SortingState>
  globalFilterValue: Ref<string>
  columnFiltersState: Ref<ColumnFiltersState>
}

export function useTable<TData extends RowData>(
  columns: MaybeRefOrGetter<ColumnDef<TData>[]>,
  data: Ref<TData[]>,
  options: UseTableOptions = {},
): UseTableReturn<TData> {
  const sortingState = ref<SortingState>([])
  const globalFilterValue = ref('')
  const columnFiltersState = ref<ColumnFiltersState>([])

  const table = useVueTable({
    get data() {
      return data.value
    },
    get columns() {
      return toValue(columns)
    },
    state: {
      get sorting() {
        return sortingState.value
      },
      get globalFilter() {
        return globalFilterValue.value
      },
      get columnFilters() {
        return columnFiltersState.value
      },
    },
    onSortingChange: (updater) => {
      sortingState.value =
        typeof updater === 'function' ? updater(sortingState.value) : updater
    },
    onGlobalFilterChange: (updater) => {
      globalFilterValue.value =
        typeof updater === 'function' ? updater(globalFilterValue.value) : updater
    },
    onColumnFiltersChange: (updater) => {
      columnFiltersState.value =
        typeof updater === 'function' ? updater(columnFiltersState.value) : updater
    },
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: options.manualSorting ? undefined : getSortedRowModel(),
    getFilteredRowModel:
      options.globalFilter || options.columnFilters ? getFilteredRowModel() : undefined,
    manualSorting: options.manualSorting ?? false,
    enableMultiSort: false,
  })

  return {
    table,
    sortingState,
    globalFilterValue,
    columnFiltersState,
  }
}
