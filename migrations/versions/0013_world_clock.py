from alembic import op
import sqlalchemy as sa

revision = '0013_world_clock'
down_revision = '0012_art_assets'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('world_clocks',
                    sa.Column('world_id', sa.String(32), sa.ForeignKey('world_runs.id'), primary_key=True),
                    sa.Column('minute', sa.Integer(), nullable=False),
                    sa.Column('revision', sa.Integer(), nullable=False),
                    sa.Column('schedule', sa.Text(), nullable=False),
                    sa.CheckConstraint('minute >= 0 AND minute <= 100000000'),
                    sa.CheckConstraint('revision >= 1'))


def downgrade():
    op.drop_table('world_clocks')
