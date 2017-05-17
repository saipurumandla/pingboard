"""maintenance

Revision ID: f5c8206e9b1d
Revises: 84f1e3b6d0c7
Create Date: 2017-05-15 21:47:19.560873

"""

revision = 'f5c8206e9b1d'
down_revision = '84f1e3b6d0c7'

from alembic import op
import sqlalchemy as sa


def upgrade():
    op.create_table(
        'maintenance',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('site_id', sa.Integer(), nullable=False),
        sa.Column('starts_at', sa.DateTime(), nullable=False),
        sa.Column('ends_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['site_id'], ['sites.id']),
        sa.PrimaryKeyConstraint('id')
    )
    op.execute("insert into maintenance (site_id, starts_at, ends_at) "
               "select id, datetime('now'), quiet_until from sites "
               "where quiet_until > datetime('now')")
    with op.batch_alter_table('sites') as batch_op:
        batch_op.drop_column('quiet_until')


def downgrade():
    op.add_column('sites', sa.Column('quiet_until', sa.DateTime()))
    op.drop_table('maintenance')
