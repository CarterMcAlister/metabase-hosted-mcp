"""Initial migration - create all tables.

Revision ID: 001
Revises: None
Create Date: 2024-01-01

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = '001'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # OAuth Clients table
    op.create_table(
        'oauth_clients',
        sa.Column('client_id', sa.String(36), primary_key=True),
        sa.Column('client_secret_hash', sa.String(128), nullable=False),
        sa.Column('redirect_uris', sa.Text(), nullable=False),
        sa.Column('client_name', sa.String(255), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
    )

    # OAuth Codes table
    op.create_table(
        'oauth_codes',
        sa.Column('code', sa.String(64), primary_key=True),
        sa.Column('client_id', sa.String(36), sa.ForeignKey('oauth_clients.client_id', ondelete='CASCADE'), nullable=False),
        sa.Column('claude_user_id', sa.String(255), nullable=False),
        sa.Column('code_challenge', sa.String(128), nullable=False),
        sa.Column('code_challenge_method', sa.String(10), nullable=False, default='S256'),
        sa.Column('redirect_uri', sa.Text(), nullable=False),
        sa.Column('scopes', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('expires_at', sa.DateTime(), nullable=False),
        sa.Column('used', sa.Boolean(), nullable=False, default=False),
    )

    # OAuth Tokens table
    op.create_table(
        'oauth_tokens',
        sa.Column('token_id', sa.String(36), primary_key=True),
        sa.Column('client_id', sa.String(36), sa.ForeignKey('oauth_clients.client_id', ondelete='CASCADE'), nullable=False),
        sa.Column('claude_user_id', sa.String(255), nullable=False, index=True),
        sa.Column('access_token_hash', sa.String(64), nullable=False),
        sa.Column('refresh_token_hash', sa.String(64), nullable=True),
        sa.Column('scopes', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('expires_at', sa.DateTime(), nullable=False),
        sa.Column('revoked', sa.Boolean(), nullable=False, default=False),
    )

    # Metabase Credentials table
    op.create_table(
        'metabase_credentials',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('claude_user_id', sa.String(255), nullable=False, unique=True, index=True),
        sa.Column('api_key_hash', sa.String(64), nullable=False),
        sa.Column('api_key_encrypted', sa.LargeBinary(), nullable=False),
        sa.Column('display_name', sa.String(255), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('last_used_at', sa.DateTime(), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False, default=True),
    )

    # Audit Logs table
    op.create_table(
        'audit_logs',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('claude_user_id', sa.String(255), nullable=False, index=True),
        sa.Column('action', sa.String(64), nullable=False),
        sa.Column('tool_name', sa.String(64), nullable=True),
        sa.Column('resource_type', sa.String(64), nullable=True),
        sa.Column('resource_id_hash', sa.String(64), nullable=True),
        sa.Column('timestamp', sa.DateTime(), nullable=False, index=True),
        sa.Column('success', sa.Boolean(), nullable=False),
        sa.Column('error_code', sa.String(64), nullable=True),
    )


def downgrade() -> None:
    op.drop_table('audit_logs')
    op.drop_table('metabase_credentials')
    op.drop_table('oauth_tokens')
    op.drop_table('oauth_codes')
    op.drop_table('oauth_clients')
