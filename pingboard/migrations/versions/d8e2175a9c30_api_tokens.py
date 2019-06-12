"""api tokens

Revision ID: d8e2175a9c30
Revises: b2c6e8407a1f
Create Date: 2019-06-10 22:05:37.190264

"""

revision = 'd8e2175a9c30'
down_revision = 'b2c6e8407a1f'

from alembic import op
import sqlalchemy as sa


def upgrade():
    op.create_table(
        'api_tokens',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('token_hash', sa.String(length=64), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('used_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('token_hash')
    )


def downgrade():
    op.drop_table('api_tokens')
