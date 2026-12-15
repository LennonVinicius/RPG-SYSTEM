from alembic import op
import sqlalchemy as sa

revision = '0011_map_layout'
down_revision = '0010_world_maps'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('world_maps', sa.Column('layout', sa.Text(), nullable=True))


def downgrade():
    op.drop_column('world_maps', 'layout')
