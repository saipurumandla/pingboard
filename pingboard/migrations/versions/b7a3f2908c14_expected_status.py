"""expected status

Revision ID: b7a3f2908c14
Revises: 51be6a0c93df
Create Date: 2017-02-04 19:20:31.118402

"""

revision = 'b7a3f2908c14'
down_revision = '51be6a0c93df'

from alembic import op
import sqlalchemy as sa


def upgrade():
    op.add_column('sites', sa.Column('expect_status', sa.String(length=50),
                                     nullable=False, server_default='200'))


def downgrade():
    with op.batch_alter_table('sites') as batch_op:
        batch_op.drop_column('expect_status')
