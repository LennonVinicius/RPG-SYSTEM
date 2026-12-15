from alembic import op
import sqlalchemy as sa

revision = '0023_location_maps'
down_revision = '0022_rehearsal'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('world_location_maps',
        sa.Column('world_id',sa.String(32),primary_key=True),
        sa.Column('location_id',sa.String(32),primary_key=True),
        sa.Column('positions',sa.Text,nullable=False),
        sa.Column('revision',sa.Integer,nullable=False),
        sa.Column('layout',sa.Text),
        sa.ForeignKeyConstraint(['world_id','location_id'],['world_locations.world_id','world_locations.id']),
        sa.CheckConstraint('revision >= 1'))


def downgrade():
    op.drop_table('world_location_maps')
