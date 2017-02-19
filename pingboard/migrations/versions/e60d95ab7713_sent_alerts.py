"""sent alerts

Revision ID: e60d95ab7713
Revises: b7a3f2908c14
Create Date: 2017-02-17 22:08:49.371155

"""

revision = 'e60d95ab7713'
down_revision = 'b7a3f2908c14'

from alembic import op
import sqlalchemy as sa


def upgrade():
    op.create_table(
        'sent_alerts',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('outage_id', sa.Integer(), nullable=False),
        sa.Column('channel', sa.String(length=20), nullable=False),
        sa.Column('kind', sa.String(length=10), nullable=False),
        sa.Column('sent_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['outage_id'], ['outages.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('outage_id', 'channel', 'kind')
    )
    # mail for these is already sent, dont send it again
    op.execute("insert into sent_alerts (outage_id, channel, kind, sent_at) "
               "select outages.id, 'mail', 'down', outages.started_at "
               "from outages join sites on sites.id = outages.site_id "
               "where outages.ended_at is null and sites.alerted = 1")
    with op.batch_alter_table('sites') as batch_op:
        batch_op.drop_column('alerted')


def downgrade():
    op.add_column('sites', sa.Column('alerted', sa.Boolean(), nullable=False,
                                     server_default='0'))
    op.drop_table('sent_alerts')
