"""Initial schema with all tables.

Revision ID: 001
Revises:
Create Date: 2026-03-21
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create initial schema."""
    # Users table
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("username", sa.String(255), nullable=False),
        sa.Column("email", sa.Text(), nullable=False),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("role", sa.String(50), nullable=False, server_default="peer"),
        sa.Column("totp_secret", sa.Text(), nullable=True),
        sa.Column("totp_enrolled", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("username"),
    )
    op.create_index("ix_users_username", "users", ["username"])
    op.create_index("ix_users_username_active", "users", ["username", "is_active"])
    op.create_index("ix_users_role_active", "users", ["role", "is_active"])
    op.create_index("ix_users_is_active", "users", ["is_active"])
    op.create_index("ix_users_created_at", "users", ["created_at"])

    # Clients table
    op.create_table(
        "clients",
        sa.Column("id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("date_of_birth", sa.Date(), nullable=True),
        sa.Column("contact_info", sa.Text(), nullable=True),
        sa.Column("recovery_start", sa.DateTime(timezone=True), nullable=True),
        sa.Column("risk_level", sa.String(50), nullable=False, server_default="low"),
        sa.Column("last_contact", sa.DateTime(timezone=True), nullable=True),
        sa.Column("assigned_peer_id", postgresql.UUID(as_uuid=False), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.ForeignKeyConstraint(["assigned_peer_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_clients_name", "clients", ["name"])
    op.create_index("ix_clients_risk_active", "clients", ["risk_level", "is_active"])
    op.create_index("ix_clients_peer_active", "clients", ["assigned_peer_id", "is_active"])
    op.create_index("ix_clients_is_active", "clients", ["is_active"])
    op.create_index("ix_clients_recovery_start", "clients", ["recovery_start"])
    op.create_index("ix_clients_last_contact", "clients", ["last_contact"])
    op.create_index("ix_clients_created_at", "clients", ["created_at"])

    # Consent records table
    op.create_table(
        "consent_records",
        sa.Column("id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("client_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("consented_to", sa.String(255), nullable=False),
        sa.Column("consented_by", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("consent_given", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consent_method", sa.String(100), nullable=False),
        sa.Column("valid_from", sa.DateTime(timezone=True), nullable=False),
        sa.Column("valid_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["client_id"], ["clients.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["consented_by"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_consent_client_id", "consent_records", ["client_id"])
    op.create_index("ix_consent_consented_by", "consent_records", ["consented_by"])
    op.create_index("ix_consent_consent_given", "consent_records", ["consent_given"])
    op.create_index("ix_consent_client_valid", "consent_records", ["client_id", "valid_until"])
    op.create_index("ix_consent_active", "consent_records", ["revoked_at", "valid_until"])
    op.create_index("ix_consent_created_at", "consent_records", ["created_at"])

    # Recovery sessions table
    op.create_table(
        "recovery_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("client_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("peer_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("session_type", sa.String(100), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("soap_note", sa.Text(), nullable=True),
        sa.Column("billing_code", sa.String(20), nullable=True),
        sa.Column("risk_score", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("audio_path", sa.Text(), nullable=True),
        sa.Column("session_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["client_id"], ["clients.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["peer_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_sessions_client_id", "recovery_sessions", ["client_id"])
    op.create_index("ix_sessions_peer_id", "recovery_sessions", ["peer_id"])
    op.create_index("ix_sessions_billing_code", "recovery_sessions", ["billing_code"])
    op.create_index("ix_sessions_risk_score", "recovery_sessions", ["risk_score"])
    op.create_index("ix_sessions_client_timestamp", "recovery_sessions", ["client_id", "session_timestamp"])
    op.create_index("ix_sessions_peer_timestamp", "recovery_sessions", ["peer_id", "session_timestamp"])
    op.create_index("ix_sessions_created_at", "recovery_sessions", ["created_at"])

    # Crisis logs table
    op.create_table(
        "crisis_logs",
        sa.Column("id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("client_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("peer_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("contact_text", sa.Text(), nullable=False),
        sa.Column("risk_score", sa.Integer(), nullable=False, server_default="5"),
        sa.Column("risk_level", sa.String(50), nullable=False, server_default="medium"),
        sa.Column("action_taken", sa.Text(), nullable=True),
        sa.Column("escalated_to", postgresql.UUID(as_uuid=False), nullable=True),
        sa.Column("escalation_needed", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("escalated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("contact_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["client_id"], ["clients.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["peer_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["escalated_to"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_crisis_client_id", "crisis_logs", ["client_id"])
    op.create_index("ix_crisis_peer_id", "crisis_logs", ["peer_id"])
    op.create_index("ix_crisis_risk_score", "crisis_logs", ["risk_score"])
    op.create_index("ix_crisis_client_timestamp", "crisis_logs", ["client_id", "contact_timestamp"])
    op.create_index("ix_crisis_escalation_needed", "crisis_logs", ["escalation_needed", "contact_timestamp"])
    op.create_index("ix_crisis_created_at", "crisis_logs", ["created_at"])

    # Training progress table
    op.create_table(
        "training_progress",
        sa.Column("id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("module_id", sa.String(100), nullable=False),
        sa.Column("module_name", sa.String(255), nullable=False),
        sa.Column("progress", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(50), nullable=False, server_default="not_started"),
        sa.Column("last_completed", sa.DateTime(timezone=True), nullable=True),
        sa.Column("score", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_training_user_id", "training_progress", ["user_id"])
    op.create_index("ix_training_status", "training_progress", ["status", "user_id"])
    op.create_unique_constraint("ix_training_user_module", "training_progress", ["user_id", "module_id"])
    op.create_index("ix_training_created_at", "training_progress", ["created_at"])

    # Audit logs table (immutable)
    op.create_table(
        "audit_logs",
        sa.Column("id", sa.BigInteger(), nullable=False, autoincrement=True),
        sa.Column("event_time", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("actor_id", postgresql.UUID(as_uuid=False), nullable=True),
        sa.Column("actor_role", sa.String(50), nullable=True),
        sa.Column("action", sa.String(50), nullable=False),
        sa.Column("resource_type", sa.String(100), nullable=False),
        sa.Column("resource_id", sa.String(255), nullable=True),
        sa.Column("client_id", sa.String(255), nullable=True),
        sa.Column("ip_address", sa.String(45), nullable=True),
        sa.Column("user_agent", sa.Text(), nullable=True),
        sa.Column("outcome", sa.String(50), nullable=False),
        sa.Column("detail", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("session_token_hash", sa.String(255), nullable=True),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_audit_actor_time", "audit_logs", ["actor_id", "event_time"])
    op.create_index("ix_audit_resource_time", "audit_logs", ["resource_type", "resource_id", "event_time"])
    op.create_index("ix_audit_client_time", "audit_logs", ["client_id", "event_time"])
    op.create_index("ix_audit_action_time", "audit_logs", ["action", "event_time"])
    op.create_index("ix_audit_event_time", "audit_logs", ["event_time"])


def downgrade() -> None:
    """Drop all tables."""
    op.drop_table("audit_logs")
    op.drop_table("training_progress")
    op.drop_table("crisis_logs")
    op.drop_table("recovery_sessions")
    op.drop_table("consent_records")
    op.drop_table("clients")
    op.drop_table("users")
