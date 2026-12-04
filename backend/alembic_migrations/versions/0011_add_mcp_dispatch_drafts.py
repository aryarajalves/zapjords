"""add_mcp_dispatch_drafts

Disparo em massa via MCP: configuração da confirmação automática por chave
(api_keys.dispatch_*) e tabela de rascunhos mcp_dispatch_drafts (fora de
scheduled_triggers, para que o scheduler nunca processe um rascunho).

Idempotente: o auto_migrate (database.py) também cria colunas/tabela no startup.

Revision ID: 0011_mcp_dispatch_drafts
Revises: 0010_mcp_api_key_scopes
Create Date: 2026-12-04 20:30:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '0011_mcp_dispatch_drafts'
down_revision: Union[str, None] = '0010_mcp_api_key_scopes'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

NOVAS_COLUNAS = [
    sa.Column("dispatch_auto_confirm", sa.Boolean(), nullable=False, server_default=sa.false()),
    sa.Column("dispatch_max_contacts", sa.Integer(), nullable=True),
    sa.Column("dispatch_daily_max_contacts", sa.Integer(), nullable=True),
]


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())

    existentes = {c["name"] for c in inspector.get_columns("api_keys")}
    for coluna in NOVAS_COLUNAS:
        if coluna.name not in existentes:
            op.add_column("api_keys", coluna)

    if "mcp_dispatch_drafts" not in inspector.get_table_names():
        op.create_table(
            "mcp_dispatch_drafts",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("client_id", sa.Integer(), sa.ForeignKey("clients.id", ondelete="CASCADE"), nullable=False),
            sa.Column("api_key_id", sa.Integer(), sa.ForeignKey("api_keys.id", ondelete="SET NULL"), nullable=True),
            sa.Column("status", sa.String(length=30), nullable=False, server_default="pending_approval"),
            sa.Column("template_name", sa.String(length=255), nullable=False),
            sa.Column("template_language", sa.String(length=20), nullable=False, server_default="pt_BR"),
            sa.Column("template_category", sa.String(length=40), nullable=True),
            sa.Column("components", sa.JSON(), nullable=True),
            sa.Column("audience", sa.JSON(), nullable=True),
            sa.Column("contacts", sa.JSON(), nullable=True),
            sa.Column("total_contacts", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("excluded", sa.JSON(), nullable=True),
            sa.Column("estimated_cost", sa.Float(), nullable=True),
            sa.Column("cost_per_unit", sa.Float(), nullable=True),
            sa.Column("preview", sa.JSON(), nullable=True),
            sa.Column("schedule_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("delay_seconds", sa.Integer(), nullable=False, server_default="5"),
            sa.Column("concurrency_limit", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("confirmation_hash", sa.String(length=64), nullable=True),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("decided_via", sa.String(length=20), nullable=True),
            sa.Column("decided_by_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("decision_note", sa.Text(), nullable=True),
            sa.Column("trigger_id", sa.Integer(), sa.ForeignKey("scheduled_triggers.id", ondelete="SET NULL"), nullable=True),
        )
        op.create_index("ix_mcp_dispatch_drafts_id", "mcp_dispatch_drafts", ["id"])
        op.create_index("ix_mcp_dispatch_drafts_api_key_id", "mcp_dispatch_drafts", ["api_key_id"])
        op.create_index("ix_mcp_dispatch_drafts_client_status", "mcp_dispatch_drafts", ["client_id", "status", "created_at"])


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if "mcp_dispatch_drafts" in inspector.get_table_names():
        op.drop_table("mcp_dispatch_drafts")
    existentes = {c["name"] for c in inspector.get_columns("api_keys")}
    for coluna in reversed(NOVAS_COLUNAS):
        if coluna.name in existentes:
            op.drop_column("api_keys", coluna.name)
