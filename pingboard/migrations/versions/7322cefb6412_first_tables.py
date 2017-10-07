"""first tables

Revision ID: 7322cefb6412
Revises: None
Create Date: 2016-09-12 18:20:41.138262

"""

# revision identifiers, used by Alembic.
revision = '7322cefb6412'
down_revision = None

from alembic import op
import sqlalchemy as sa


def upgrade():
    # old databases have these tables already
    bind = op.get_bind()
    if bind.dialect.has_table(bind, 'sites'):
        return add_missing_columns(bind)
    op.create_table('sites',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=100), nullable=False),
    sa.Column('url', sa.String(length=500), nullable=False),
    sa.Column('alerted', sa.Boolean(), nullable=False),
    sa.Column('paused', sa.Boolean(), nullable=False),
    sa.Column('public', sa.Boolean(), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('name')
    )
    op.create_table('checks',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('site_id', sa.Integer(), nullable=False),
    sa.Column('at', sa.DateTime(), nullable=False),
    sa.Column('ok', sa.Boolean(), nullable=False),
    sa.Column('status_code', sa.Integer(), nullable=True),
    sa.Column('ms', sa.Integer(), nullable=True),
    sa.Column('error', sa.Text(), nullable=True),
    sa.ForeignKeyConstraint(['site_id'], ['sites.id'], ),
    sa.PrimaryKeyConstraint('id')
    )


def add_missing_columns(bind):
    names = [c['name'] for c in sa.inspect(bind).get_columns('sites')]
    for name in ('alerted', 'paused', 'public'):
        if name not in names:
            op.add_column('sites', sa.Column(name, sa.Boolean(),
                                             nullable=False,
                                             server_default='0'))


def downgrade():
    op.drop_table('checks')
    op.drop_table('sites')
