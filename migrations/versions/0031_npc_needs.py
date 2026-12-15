from alembic import op
import sqlalchemy as sa

revision = '0031_npc_needs'
down_revision = '0030_npc_relationships'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('world_npc_needs',
        sa.Column('world_id',sa.String(32),primary_key=True),
        sa.Column('npc_id',sa.String(32),primary_key=True),
        sa.Column('revision',sa.Integer,nullable=False),
        sa.Column('minute',sa.Integer,nullable=False),
        sa.Column('hunger',sa.Integer,nullable=False),
        sa.Column('fatigue',sa.Integer,nullable=False),
        sa.Column('social',sa.Integer,nullable=False),
        sa.ForeignKeyConstraint(['world_id','npc_id'],['world_actors.world_id','world_actors.id']),
        sa.CheckConstraint('revision > 0 AND minute >= 0'),
        sa.CheckConstraint('hunger BETWEEN 0 AND 100 AND fatigue BETWEEN 0 AND 100 AND social BETWEEN 0 AND 100'))


def downgrade():
    op.drop_table('world_npc_needs')
