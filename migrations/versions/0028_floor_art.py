from alembic import op
import sqlalchemy as sa
revision='0028_floor_art'
down_revision='0027_soundscape'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('world_floor_art',
        sa.Column('world_id',sa.String(32),primary_key=True),
        sa.Column('location_id',sa.String(32),primary_key=True),
        sa.Column('asset_id',sa.String(32),sa.ForeignKey('art_assets.id')),
        sa.Column('layout_hash',sa.String(64),nullable=False),
        sa.Column('revision',sa.Integer,nullable=False),
        sa.ForeignKeyConstraint(['world_id','location_id'],['world_locations.world_id','world_locations.id']),
        sa.CheckConstraint('revision >= 1'))

def downgrade():
    op.drop_table('world_floor_art')
