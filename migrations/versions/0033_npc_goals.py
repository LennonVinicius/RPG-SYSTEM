from alembic import op
import sqlalchemy as sa

revision = '0033_npc_goals'
down_revision = '0032_timed_events'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('world_npc_goals',
        sa.Column('world_id',sa.String(32),primary_key=True),
        sa.Column('npc_id',sa.String(32),primary_key=True),
        sa.Column('id',sa.String(32),primary_key=True),
        sa.Column('definition',sa.Text,nullable=False),
        sa.ForeignKeyConstraint(['world_id','npc_id'],['world_actors.world_id','world_actors.id']))


def downgrade():
    op.drop_table('world_npc_goals')
