"""dns record

Revision ID: 91bd4c0fe358
Revises: 5f03e9ab6c1d
Create Date: 2018-12-15 22:31:09.415583

"""

revision = '91bd4c0fe358'
down_revision = '5f03e9ab6c1d'

from alembic import op
import sqlalchemy as sa


def upgrade():
    op.add_column('sites', sa.Column('record', sa.String(length=10),
                                     nullable=False, server_default='A'))


def downgrade():
    with op.batch_alter_table('sites') as batch_op:
        batch_op.drop_column('record')
