"""certificates

Revision ID: c48a15d2b7f0
Revises: 0a7d52c9e36f
Create Date: 2018-06-30 20:17:55.301946

"""

revision = 'c48a15d2b7f0'
down_revision = '0a7d52c9e36f'

from alembic import op
import sqlalchemy as sa


def upgrade():
    op.add_column('sites', sa.Column('cert_end', sa.DateTime()))
    op.create_table(
        'cert_warnings',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('site_id', sa.Integer(), nullable=False),
        sa.Column('channel', sa.String(length=20), nullable=False),
        sa.Column('cert_end', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['site_id'], ['sites.id']),
        sa.PrimaryKeyConstraint('id')
    )


def downgrade():
    op.drop_table('cert_warnings')
    with op.batch_alter_table('sites') as batch_op:
        batch_op.drop_column('cert_end')
