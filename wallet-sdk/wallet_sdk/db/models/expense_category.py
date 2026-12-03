from decimal import Decimal

from sqlalchemy import (
    ForeignKey,
    ForeignKeyConstraint,
    JSON,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from wallet_sdk.db.base import Base


class ExpenseCategory(Base):
    __tablename__ = "expense_categories"
    __table_args__ = (
        UniqueConstraint("name", "user_id", name="uq_expense_category_name_user"),
        ForeignKeyConstraint(
            ["currency_code", "user_id"],
            ["currencies.code", "currencies.user_id"],
            name="fk_expense_category_currency",
            onupdate="CASCADE",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    budgeted_amount: Mapped[Decimal] = mapped_column(
        Numeric(28, 8), default=Decimal("0")
    )
    currency_code: Mapped[str | None] = mapped_column(String(10))
    tags: Mapped[list] = mapped_column(JSON, default=list)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))

    user = relationship("User", back_populates="expense_categories")
    transactions = relationship("Transaction", back_populates="expense_category")

    def __str__(self) -> str:
        return self.name
