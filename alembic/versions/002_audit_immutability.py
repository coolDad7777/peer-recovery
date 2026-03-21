"""Add immutability trigger to audit_logs table.

Revision ID: 002
Revises: 001
Create Date: 2026-03-21
"""
from alembic import op
import sqlalchemy as sa

revision = "002"
down_revision = "001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add immutability trigger to audit_logs table."""
    # Create function to prevent modifications
    op.execute("""
        CREATE OR REPLACE FUNCTION audit_logs_immutable()
        RETURNS TRIGGER AS $$
        BEGIN
            RAISE EXCEPTION 'Audit logs cannot be modified or deleted';
        END;
        $$ LANGUAGE plpgsql;
    """)

    # Create trigger on UPDATE
    op.execute("""
        CREATE TRIGGER audit_logs_immutable_update
        BEFORE UPDATE ON audit_logs
        FOR EACH ROW
        EXECUTE FUNCTION audit_logs_immutable();
    """)

    # Create trigger on DELETE
    op.execute("""
        CREATE TRIGGER audit_logs_immutable_delete
        BEFORE DELETE ON audit_logs
        FOR EACH ROW
        EXECUTE FUNCTION audit_logs_immutable();
    """)


def downgrade() -> None:
    """Remove immutability trigger."""
    op.execute("DROP TRIGGER IF EXISTS audit_logs_immutable_delete ON audit_logs;")
    op.execute("DROP TRIGGER IF EXISTS audit_logs_immutable_update ON audit_logs;")
    op.execute("DROP FUNCTION IF EXISTS audit_logs_immutable();")
