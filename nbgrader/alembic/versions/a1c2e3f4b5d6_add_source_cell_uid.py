"""add cell_uid column to source_cell

Revision ID: a1c2e3f4b5d6
Revises: e43177bfe90b
Create Date: 2026-12-01 17:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'a1c2e3f4b5d6'
down_revision = 'e43177bfe90b'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('source_cell') as batch_op:
        batch_op.add_column(sa.Column('cell_uid', sa.String(length=64), nullable=True))


def downgrade():
    with op.batch_alter_table('source_cell') as batch_op:
        batch_op.drop_column('cell_uid')
