"""indexes

Revision ID: 0a7d52c9e36f
Revises: f5c8206e9b1d
Create Date: 2017-08-26 16:04:21.225518

"""

revision = '0a7d52c9e36f'
down_revision = 'f5c8206e9b1d'

from alembic import op
import sqlalchemy as sa


def upgrade():
    op.create_index('checks_site', 'checks', ['site_id'])
    op.create_index('checks_site_at', 'checks', ['site_id', 'at'])
    op.create_index('outages_site', 'outages', ['site_id'])
    op.create_index('maintenance_site', 'maintenance', ['site_id'])


def downgrade():
    op.drop_index('maintenance_site', 'maintenance')
    op.drop_index('outages_site', 'outages')
    op.drop_index('checks_site_at', 'checks')
    op.drop_index('checks_site', 'checks')
