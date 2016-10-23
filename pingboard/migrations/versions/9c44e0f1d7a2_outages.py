"""outages

Revision ID: 9c44e0f1d7a2
Revises: 3d1c07ab52e8
Create Date: 2016-10-22 21:12:55.201877

"""

revision = '9c44e0f1d7a2'
down_revision = '3d1c07ab52e8'

from alembic import op
import sqlalchemy as sa


def upgrade():
    op.create_table(
        'outages',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('site_id', sa.Integer(), nullable=False),
        sa.Column('started_at', sa.DateTime(), nullable=False),
        sa.Column('ended_at', sa.DateTime(), nullable=True),
        sa.Column('reason', sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(['site_id'], ['sites.id']),
        sa.PrimaryKeyConstraint('id')
    )


def downgrade():
    op.drop_table('outages')
