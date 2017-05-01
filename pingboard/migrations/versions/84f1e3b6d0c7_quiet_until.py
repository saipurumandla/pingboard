"""quiet until

Revision ID: 84f1e3b6d0c7
Revises: 2b94c7de6a05
Create Date: 2017-04-29 11:52:38.077461

"""

revision = '84f1e3b6d0c7'
down_revision = '2b94c7de6a05'

from alembic import op
import sqlalchemy as sa


def upgrade():
    op.add_column('sites', sa.Column('quiet_until', sa.DateTime()))


def downgrade():
    with op.batch_alter_table('sites') as batch_op:
        batch_op.drop_column('quiet_until')
