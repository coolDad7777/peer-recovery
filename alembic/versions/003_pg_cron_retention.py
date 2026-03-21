"""Add pg_cron retention policies.

Revision ID: 003
Revises: 002
Create Date: 2026-03-21

Implements 90-day data retention for sessions and crisis logs.
Compliance: HIPAA § 164.316(b)(1) - Retained in usable form.
"""
from alembic import op

revision = "003"
down_revision = "002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create pg_cron jobs for data retention."""
    # Create extension if not exists
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_cron;")

    # Schedule deletion of old recovery sessions (90 days)
    op.execute("""
        SELECT cron.schedule(
            'delete-old-recovery-sessions',
            '0 2 * * *',
            $$DELETE FROM recovery_sessions
              WHERE created_at < NOW() - INTERVAL '90 days'$$
        );
    """)

    # Schedule deletion of old, unescalated crisis logs (90 days)
    op.execute("""
        SELECT cron.schedule(
            'delete-old-crisis-logs',
            '5 2 * * *',
            $$DELETE FROM crisis_logs
              WHERE created_at < NOW() - INTERVAL '90 days'
              AND escalation_needed = FALSE$$
        );
    """)

    # Schedule deletion of old training progress (1 year)
    op.execute("""
        SELECT cron.schedule(
            'delete-old-training-progress',
            '10 2 * * *',
            $$DELETE FROM training_progress
              WHERE status = 'completed'
              AND updated_at < NOW() - INTERVAL '365 days'$$
        );
    """)

    # Schedule deletion of revoked consents (2 years)
    op.execute("""
        SELECT cron.schedule(
            'delete-revoked-consents',
            '15 2 * * *',
            $$DELETE FROM consent_records
              WHERE revoked_at IS NOT NULL
              AND revoked_at < NOW() - INTERVAL '730 days'$$
        );
    """)


def downgrade() -> None:
    """Remove pg_cron jobs."""
    op.execute(
        "SELECT cron.unschedule('delete-old-recovery-sessions') ON CONFLICT DO NOTHING;"
    )
    op.execute(
        "SELECT cron.unschedule('delete-old-crisis-logs') ON CONFLICT DO NOTHING;"
    )
    op.execute(
        "SELECT cron.unschedule('delete-old-training-progress') ON CONFLICT DO NOTHING;"
    )
    op.execute(
        "SELECT cron.unschedule('delete-revoked-consents') ON CONFLICT DO NOTHING;"
    )
