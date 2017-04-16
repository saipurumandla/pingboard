"""alerts for site

Revision ID: 2b94c7de6a05
Revises: e60d95ab7713
Create Date: 2017-04-15 17:26:02.904313

"""

revision = '2b94c7de6a05'
down_revision = 'e60d95ab7713'

from alembic import op
import sqlalchemy as sa


def upgrade():
    for channel in ('mail', 'slack'):
        op.add_column('sites', sa.Column('alert_' + channel, sa.Boolean(),
                                         nullable=False, server_default='1'))


def downgrade():
    with op.batch_alter_table('sites') as batch_op:
        batch_op.drop_column('alert_slack')
        batch_op.drop_column('alert_mail')
