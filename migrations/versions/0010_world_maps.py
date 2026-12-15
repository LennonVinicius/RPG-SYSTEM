from alembic import op
import sqlalchemy as sa

revision = '0010_world_maps'
down_revision = '0009_combat'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('world_maps',
                    sa.Column('world_id', sa.String(32), sa.ForeignKey('world_runs.id'), primary_key=True),
                    sa.Column('positions', sa.Text(), nullable=False),
                    sa.Column('revision', sa.Integer(), nullable=False),
                    sa.CheckConstraint('revision >= 1'))


def downgrade():
    op.drop_table('world_maps')
