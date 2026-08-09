from datetime import datetime

from sqlalchemy import BigInteger, String, DateTime, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from wallet_sdk.db.base import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    github_id: Mapped[int | None] = mapped_column(
        BigInteger, nullable=True, unique=True, index=True
    )
    google_sub: Mapped[str | None] = mapped_column(
        String(255), nullable=True, unique=True, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    onboarding_completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    base_currency_code: Mapped[str | None] = mapped_column(String(10), nullable=True)

    currencies = relationship(
        "Currency", back_populates="user", cascade="all, delete-orphan"
    )
    storage_locations = relationship(
        "StorageLocation", back_populates="user", cascade="all, delete-orphan"
    )
    storage_accounts = relationship(
        "StorageAccount", back_populates="user", cascade="all, delete-orphan"
    )
    income_sources = relationship(
        "IncomeSource", back_populates="user", cascade="all, delete-orphan"
    )
    expense_categories = relationship(
        "ExpenseCategory", back_populates="user", cascade="all, delete-orphan"
    )
    transactions = relationship(
        "Transaction", back_populates="user", cascade="all, delete-orphan"
    )
    balance_snapshots = relationship(
        "BalanceSnapshot", back_populates="user", cascade="all, delete-orphan"
    )
    refresh_tokens = relationship(
        "RefreshToken", back_populates="user", cascade="all, delete-orphan"
    )

    def __str__(self) -> str:
        return f"#{self.id} {self.email}"
