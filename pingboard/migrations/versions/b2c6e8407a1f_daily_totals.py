"""daily totals

Revision ID: b2c6e8407a1f
Revises: 91bd4c0fe358
Create Date: 2019-01-19 19:42:50.608214

"""

revision = 'b2c6e8407a1f'
down_revision = '91bd4c0fe358'

from alembic import op
import sqlalchemy as sa


def upgrade():
    op.create_table(
        'daily_totals',
        sa.Column('site_id', sa.Integer(), nullable=False),
        sa.Column('day', sa.Date(), nullable=False),
        sa.Column('checks', sa.Integer(), nullable=False),
        sa.Column('failed', sa.Integer(), nullable=False),
        sa.Column('avg_ms', sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(['site_id'], ['sites.id']),
        sa.PrimaryKeyConstraint('site_id', 'day')
    )


def downgrade():
    op.drop_table('daily_totals')
