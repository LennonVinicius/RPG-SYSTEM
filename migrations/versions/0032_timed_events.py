from alembic import op
import sqlalchemy as sa

revision = '0032_timed_events'
down_revision = '0031_npc_needs'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('world_timed_events',
        sa.Column('world_id',sa.String(32),primary_key=True),
        sa.Column('event_id',sa.String(32),primary_key=True),
        sa.Column('definition',sa.Text,nullable=False),
        sa.ForeignKeyConstraint(['world_id','event_id'],['world_story_events.world_id','world_story_events.id']))


def downgrade():
    op.drop_table('world_timed_events')
