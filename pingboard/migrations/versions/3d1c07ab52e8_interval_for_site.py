"""interval for site

Revision ID: 3d1c07ab52e8
Revises: 7322cefb6412
Create Date: 2016-10-07 18:41:07.512034

"""

revision = '3d1c07ab52e8'
down_revision = '7322cefb6412'

from alembic import op
import sqlalchemy as sa


def upgrade():
    op.add_column('sites', sa.Column('interval', sa.Integer(), nullable=False,
                                     server_default='5'))


def downgrade():
    with op.batch_alter_table('sites') as batch_op:
        batch_op.drop_column('interval')
