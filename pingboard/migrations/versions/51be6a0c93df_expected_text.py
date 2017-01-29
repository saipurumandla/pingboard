"""expected text

Revision ID: 51be6a0c93df
Revises: 9c44e0f1d7a2
Create Date: 2017-01-28 20:33:10.640021

"""

revision = '51be6a0c93df'
down_revision = '9c44e0f1d7a2'

from alembic import op
import sqlalchemy as sa


def upgrade():
    op.add_column('sites', sa.Column('expect_text', sa.String(length=200)))


def downgrade():
    with op.batch_alter_table('sites') as batch_op:
        batch_op.drop_column('expect_text')
