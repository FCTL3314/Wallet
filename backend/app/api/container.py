from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.analytics.balances import (
    BalanceBreakdownUseCase,
    BalanceByStorageUseCase,
)
from app.application.analytics.converter import ConverterFactory
from app.application.analytics.explain import ExplainPeriodUseCase
from app.application.analytics.income import IncomeBySourceUseCase
from app.application.analytics.reconciliation import ReconciliationUseCase
from app.application.analytics.reference import (
    DateRangeUseCase,
    ExpenseTemplateUseCase,
)
from app.application.analytics.snapshots import SnapshotTimelineUseCase
from app.application.analytics.summary import SummaryUseCase
from app.application.auth import AuthService
from app.application.currencies import CurrencyService
from app.application.expense_categories import ExpenseCategoryService
from app.application.oauth import OAuthSignIn
from app.application.snapshots import BalanceSnapshotService
from app.application.storage import StorageAccountService
from app.application.transactions import TransactionService
from app.core.config import settings
from app.core.database import get_db
from app.infrastructure.db.repositories.auth import (
    SqlRefreshTokenRepository,
    SqlUserRepository,
)
from app.infrastructure.db.repositories.balances import SqlBalanceRepository
from app.infrastructure.db.repositories.catalog import (
    SqlActivityRepository,
    SqlExpenseCategoryRepository,
)
from app.infrastructure.db.repositories.currencies import SqlCurrencyRepository
from app.infrastructure.db.repositories.income import SqlIncomeRepository
from app.infrastructure.db.repositories.rates import SqlRateRepository
from app.infrastructure.db.repositories.snapshots import SqlBalanceSnapshotRepository
from app.infrastructure.db.repositories.storage import SqlStorageAccountRepository
from app.infrastructure.db.repositories.transactions import SqlTransactionRepository
from app.infrastructure.security import (
    BcryptPasswordHasher,
    ConfiguredPasswordPolicy,
    JwtTokenFactory,
)
from app.infrastructure.db.repositories.transactions import TransactionFilters
from app.models import (
    BalanceSnapshot,
    ExpenseCategory,
    StorageAccount,
    Transaction,
)

Db = Annotated[AsyncSession, Depends(get_db)]


def _converters(db: AsyncSession) -> ConverterFactory:
    return ConverterFactory(SqlCurrencyRepository(db), SqlRateRepository(db))


def get_converter_factory(db: Db) -> ConverterFactory:
    return _converters(db)


def get_summary_use_case(db: Db) -> SummaryUseCase:
    return SummaryUseCase(
        SqlBalanceRepository(db), SqlIncomeRepository(db), _converters(db)
    )


def get_explain_use_case(db: Db) -> ExplainPeriodUseCase:
    return ExplainPeriodUseCase(
        SqlBalanceRepository(db), SqlIncomeRepository(db), _converters(db)
    )


def get_income_by_source_use_case(db: Db) -> IncomeBySourceUseCase:
    return IncomeBySourceUseCase(SqlIncomeRepository(db), _converters(db))


def get_balance_by_storage_use_case(db: Db) -> BalanceByStorageUseCase:
    return BalanceByStorageUseCase(SqlBalanceRepository(db))


def get_balance_breakdown_use_case(db: Db) -> BalanceBreakdownUseCase:
    return BalanceBreakdownUseCase(SqlBalanceRepository(db))


def get_snapshot_timeline_use_case(db: Db) -> SnapshotTimelineUseCase:
    return SnapshotTimelineUseCase(SqlBalanceRepository(db))


def get_reconciliation_use_case(db: Db) -> ReconciliationUseCase:
    return ReconciliationUseCase(
        SqlBalanceRepository(db), SqlIncomeRepository(db), _converters(db)
    )


def get_date_range_use_case(db: Db) -> DateRangeUseCase:
    return DateRangeUseCase(SqlActivityRepository(db))


def get_expense_template_use_case(db: Db) -> ExpenseTemplateUseCase:
    return ExpenseTemplateUseCase(
        SqlExpenseCategoryRepository(db),
        SqlCurrencyRepository(db),
        SqlRateRepository(db),
    )


def get_expense_category_service(db: Db) -> ExpenseCategoryService[ExpenseCategory]:
    return ExpenseCategoryService(
        SqlExpenseCategoryRepository(db), SqlCurrencyRepository(db)
    )


def get_transaction_service(
    db: Db,
) -> TransactionService[TransactionFilters]:
    return TransactionService(SqlTransactionRepository(db), Transaction)


def get_storage_account_service(db: Db) -> StorageAccountService[StorageAccount]:
    return StorageAccountService(SqlStorageAccountRepository(db))


def get_balance_snapshot_service(db: Db) -> BalanceSnapshotService[BalanceSnapshot]:
    return BalanceSnapshotService(SqlBalanceSnapshotRepository(db))


def get_currency_service(db: Db) -> CurrencyService:
    return CurrencyService(SqlCurrencyRepository(db))


def get_auth_service(db: Db) -> AuthService:
    return AuthService(
        users=SqlUserRepository(db),
        tokens=SqlRefreshTokenRepository(db),
        hasher=BcryptPasswordHasher(),
        token_factory=JwtTokenFactory(),
        policy=ConfiguredPasswordPolicy(),
        refresh_lifetime_days=settings.REFRESH_TOKEN_EXPIRE_DAYS,
    )


def get_oauth_sign_in(db: Db) -> OAuthSignIn:
    return OAuthSignIn(SqlUserRepository(db), get_auth_service(db))


Converters = Annotated[ConverterFactory, Depends(get_converter_factory)]
Summary = Annotated[SummaryUseCase, Depends(get_summary_use_case)]
Explain = Annotated[ExplainPeriodUseCase, Depends(get_explain_use_case)]
IncomeBySource = Annotated[
    IncomeBySourceUseCase, Depends(get_income_by_source_use_case)
]
BalanceByStorage = Annotated[
    BalanceByStorageUseCase, Depends(get_balance_by_storage_use_case)
]
BalanceBreakdown = Annotated[
    BalanceBreakdownUseCase, Depends(get_balance_breakdown_use_case)
]
SnapshotTimeline = Annotated[
    SnapshotTimelineUseCase, Depends(get_snapshot_timeline_use_case)
]
Reconciliation = Annotated[ReconciliationUseCase, Depends(get_reconciliation_use_case)]
DateRange = Annotated[DateRangeUseCase, Depends(get_date_range_use_case)]
ExpenseTemplate = Annotated[
    ExpenseTemplateUseCase, Depends(get_expense_template_use_case)
]
ExpenseCategories = Annotated[
    ExpenseCategoryService[ExpenseCategory], Depends(get_expense_category_service)
]
Transactions = Annotated[
    TransactionService[TransactionFilters],
    Depends(get_transaction_service),
]
StorageAccounts = Annotated[
    StorageAccountService[StorageAccount], Depends(get_storage_account_service)
]
BalanceSnapshots = Annotated[
    BalanceSnapshotService[BalanceSnapshot], Depends(get_balance_snapshot_service)
]
Currencies = Annotated[CurrencyService, Depends(get_currency_service)]
Auth = Annotated[AuthService, Depends(get_auth_service)]
OAuth = Annotated[OAuthSignIn, Depends(get_oauth_sign_in)]
