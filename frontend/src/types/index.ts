export type {
  GroupBy,
  SummaryEntry,
  SummaryResponse,
  SummaryStats,
  GrowthStat,
  BalanceGrowth,
  BalanceGrowthConverted,
  BalanceByStorageEntry,
  ExpenseTemplateItem,
  ExpenseTemplate,
  RateCoverage,
  RateCoverageEntry,
} from '../api/analytics'

export type {
  CatalogCurrency,
  RateInfo,
  UserManualRate,
  ManualRateCreate,
} from '../api/references'

export type Preset = 'All' | 'YTD' | '3M' | '6M' | '12M' | 'custom'

export type AmountDraft<T extends { amount: number }> = Omit<T, 'amount'> & { amount: number | '' }
