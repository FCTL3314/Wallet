import sqlalchemy as sa
from alembic import op

revision = "wallet_budget_currency"
down_revision = "012"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("expense_categories", sa.Column("currency_code", sa.String(10)))
    op.alter_column(
        "expense_categories",
        "budgeted_amount",
        existing_type=sa.Numeric(12, 2),
        type_=sa.Numeric(28, 8),
        existing_nullable=False,
    )
    op.execute("""
        UPDATE expense_categories AS category
        SET currency_code = (
            SELECT currency.code
            FROM currencies AS currency
            JOIN users AS owner ON owner.id = currency.user_id
            WHERE currency.user_id = category.user_id
            ORDER BY CASE
                WHEN currency.code = owner.base_currency_code THEN 0
                WHEN currency.code = 'USD' THEN 1
                ELSE 2
            END, currency.id
            LIMIT 1
        )
    """)
    op.create_foreign_key(
        "fk_expense_category_currency",
        "expense_categories",
        "currencies",
        ["currency_code", "user_id"],
        ["code", "user_id"],
        onupdate="CASCADE",
    )


def downgrade():
    op.drop_constraint(
        "fk_expense_category_currency", "expense_categories", type_="foreignkey"
    )
    op.drop_column("expense_categories", "currency_code")
    op.alter_column(
        "expense_categories",
        "budgeted_amount",
        existing_type=sa.Numeric(28, 8),
        type_=sa.Numeric(12, 2),
        existing_nullable=False,
    )
