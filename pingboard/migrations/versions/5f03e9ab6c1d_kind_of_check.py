"""kind of check

Revision ID: 5f03e9ab6c1d
Revises: c48a15d2b7f0
Create Date: 2018-10-12 21:06:33.874120

"""

revision = '5f03e9ab6c1d'
down_revision = 'c48a15d2b7f0'

from alembic import op
import sqlalchemy as sa


def upgrade():
    op.add_column('sites', sa.Column('kind', sa.String(length=10),
                                     nullable=False, server_default='http'))


def downgrade():
    with op.batch_alter_table('sites') as batch_op:
        batch_op.drop_column('kind')
