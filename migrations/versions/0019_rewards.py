from alembic import op
import sqlalchemy as sa

revision = '0019_rewards'
down_revision = '0018_campaign_sessions'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('world_rewards',
        sa.Column('world_id', sa.String(32), primary_key=True),
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('actor_id', sa.String(32), nullable=False),
        sa.Column('quest_id', sa.String(32)),
        sa.Column('xp', sa.Integer, nullable=False),
        sa.ForeignKeyConstraint(['world_id','actor_id'], ['world_actors.world_id','world_actors.id']),
        sa.ForeignKeyConstraint(['world_id','quest_id'], ['world_quests.world_id','world_quests.id']),
        sa.UniqueConstraint('world_id','actor_id','quest_id'),
        sa.CheckConstraint('xp >= 0 AND xp <= 100000'))


def downgrade():
    op.drop_table('world_rewards')
