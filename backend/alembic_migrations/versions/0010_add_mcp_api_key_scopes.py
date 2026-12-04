"""add_mcp_api_key_scopes

Servidor MCP do ZapVoice: escopos, validade, último uso e revogação nas chaves
de API + tabela de registro de uso (api_key_usage_logs).

Idempotente: o auto_migrate (database.py) também cria essas colunas/tabela no
startup da API, então cada passo verifica se já existe antes de criar.

Revision ID: 0010_mcp_api_key_scopes
Revises: 0009_tune_autovacuum
Create Date: 2026-12-04 19:30:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = '0010_mcp_api_key_scopes'
down_revision: Union[str, None] = '0009_tune_autovacuum'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

NOVAS_COLUNAS = [
    sa.Column("scopes", sa.JSON(), nullable=True),
    sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
    sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
    sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
]


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())

    existentes = {c["name"] for c in inspector.get_columns("api_keys")}
    for coluna in NOVAS_COLUNAS:
        if coluna.name not in existentes:
            op.add_column("api_keys", coluna)

    if "api_key_usage_logs" not in inspector.get_table_names():
        op.create_table(
            "api_key_usage_logs",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("api_key_id", sa.Integer(), sa.ForeignKey("api_keys.id", ondelete="CASCADE"), nullable=False),
            sa.Column("client_id", sa.Integer(), sa.ForeignKey("clients.id", ondelete="CASCADE"), nullable=False),
            sa.Column("tool", sa.String(length=120), nullable=False),
            sa.Column("success", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("error", sa.Text(), nullable=True),
            sa.Column("ip", sa.String(length=64), nullable=True),
            sa.Column("duration_ms", sa.Integer(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )
        op.create_index("ix_api_key_usage_logs_id", "api_key_usage_logs", ["id"])
        op.create_index("ix_api_key_usage_logs_key_created", "api_key_usage_logs", ["api_key_id", "created_at"])
        op.create_index("ix_api_key_usage_logs_client_created", "api_key_usage_logs", ["client_id", "created_at"])


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if "api_key_usage_logs" in inspector.get_table_names():
        op.drop_table("api_key_usage_logs")
    existentes = {c["name"] for c in inspector.get_columns("api_keys")}
    for coluna in reversed(NOVAS_COLUNAS):
        if coluna.name in existentes:
            op.drop_column("api_keys", coluna.name)
