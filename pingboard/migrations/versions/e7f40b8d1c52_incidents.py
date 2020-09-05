"""incidents

Revision ID: e7f40b8d1c52
Revises: d8e2175a9c30
Create Date: 2020-09-04 20:48:13.552907

"""

revision = 'e7f40b8d1c52'
down_revision = 'd8e2175a9c30'

from alembic import op
import sqlalchemy as sa


def upgrade():
    op.create_table(
        'incidents',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('title', sa.String(length=100), nullable=False),
        sa.Column('solved_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_table(
        'incident_notes',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('incident_id', sa.Integer(), nullable=False),
        sa.Column('at', sa.DateTime(), nullable=False),
        sa.Column('text', sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(['incident_id'], ['incidents.id']),
        sa.PrimaryKeyConstraint('id')
    )


def downgrade():
    op.drop_table('incident_notes')
    op.drop_table('incidents')
