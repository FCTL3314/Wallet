import sqlalchemy as sa
from alembic import op

revision = "014"
down_revision = "wallet_budget_currency"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "storage_accounts",
        sa.Column(
            "track_balance", sa.Boolean(), nullable=False, server_default=sa.true()
        ),
    )


def downgrade():
    op.drop_column("storage_accounts", "track_balance")
