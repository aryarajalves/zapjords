"""add_api_key_usage_detail

Auditoria da edição de chaves MCP pelo painel: coluna api_key_usage_logs.detail
(quem alterou e o que mudou — nome, escopos antes/depois, validade, opção B).

Idempotente: o auto_migrate (database.py) também cria a coluna no startup.

Revision ID: 0012_api_key_usage_detail
Revises: 0011_mcp_dispatch_drafts
Create Date: 2026-12-04 21:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '0012_api_key_usage_detail'
down_revision: Union[str, None] = '0011_mcp_dispatch_drafts'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    existentes = {c["name"] for c in inspector.get_columns("api_key_usage_logs")}
    if "detail" not in existentes:
        op.add_column("api_key_usage_logs", sa.Column("detail", sa.Text(), nullable=True))


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    existentes = {c["name"] for c in inspector.get_columns("api_key_usage_logs")}
    if "detail" in existentes:
        op.drop_column("api_key_usage_logs", "detail")
