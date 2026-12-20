import sqlalchemy as sa
from alembic import op

revision = "015"
down_revision = "014"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "budget_revisions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("category_id", sa.Integer(), nullable=False),
        sa.Column("category_name", sa.String(100), nullable=False),
        sa.Column("amount", sa.Numeric(28, 8)),
        sa.Column("currency_code", sa.String(10)),
        sa.Column(
            "is_baseline", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
        sa.Column(
            "changed_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("clock_timestamp()"),
        ),
    )
    op.create_index(
        "ix_budget_revisions_user_id_id", "budget_revisions", ["user_id", "id"]
    )
    op.execute("""
        CREATE FUNCTION record_budget_revision() RETURNS trigger AS $$
        BEGIN
            IF TG_OP = 'UPDATE' AND OLD.user_id = NEW.user_id
               AND OLD.budgeted_amount = NEW.budgeted_amount
               AND OLD.currency_code IS NOT DISTINCT FROM NEW.currency_code THEN
                RETURN NULL;
            END IF;

            IF TG_OP = 'DELETE' OR (TG_OP = 'UPDATE' AND OLD.user_id <> NEW.user_id) THEN
                INSERT INTO budget_revisions (user_id, category_id, category_name)
                SELECT OLD.user_id, OLD.id, OLD.name
                WHERE EXISTS (SELECT 1 FROM users WHERE id = OLD.user_id);
            END IF;

            IF TG_OP <> 'DELETE' THEN
                INSERT INTO budget_revisions
                    (user_id, category_id, category_name, amount, currency_code)
                VALUES (NEW.user_id, NEW.id, NEW.name, NEW.budgeted_amount, NEW.currency_code);
            END IF;
            RETURN NULL;
        END;
        $$ LANGUAGE plpgsql
    """)
    op.execute("""
        CREATE TRIGGER budget_revision
        AFTER INSERT OR UPDATE OR DELETE ON expense_categories
        FOR EACH ROW EXECUTE FUNCTION record_budget_revision()
    """)
    op.execute("""
        INSERT INTO budget_revisions
            (user_id, category_id, category_name, amount, currency_code, is_baseline, changed_at)
        SELECT user_id, id, name, budgeted_amount, currency_code, true, statement_timestamp()
        FROM expense_categories
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER budget_revision ON expense_categories")
    op.execute("DROP FUNCTION record_budget_revision()")
    op.drop_table("budget_revisions")
