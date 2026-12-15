from alembic import op
import sqlalchemy as sa

revision = '0007_world_state'
down_revision = '0006_audio_cues'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('world_runs', sa.Column('id', sa.String(32), primary_key=True),
                    sa.Column('name', sa.String(100), nullable=False))
    op.create_table('world_actors',
                    sa.Column('world_id', sa.String(32), sa.ForeignKey('world_runs.id'), primary_key=True),
                    sa.Column('id', sa.String(32), primary_key=True),
                    sa.Column('name', sa.String(100), nullable=False),
                    sa.Column('kind', sa.String(8), nullable=False),
                    sa.Column('initial_knowledge', sa.Text(), nullable=False),
                    sa.CheckConstraint("kind IN ('pc','npc')"))
    op.create_table('world_items',
                    sa.Column('world_id', sa.String(32), sa.ForeignKey('world_runs.id'), primary_key=True),
                    sa.Column('id', sa.String(32), primary_key=True),
                    sa.Column('name', sa.String(100), nullable=False))
    op.create_table('world_inventory',
                    sa.Column('world_id', sa.String(32), primary_key=True),
                    sa.Column('actor_id', sa.String(32), primary_key=True),
                    sa.Column('item_id', sa.String(32), primary_key=True),
                    sa.Column('quantity', sa.Integer(), nullable=False),
                    sa.ForeignKeyConstraint(['world_id','actor_id'], ['world_actors.world_id','world_actors.id']),
                    sa.ForeignKeyConstraint(['world_id','item_id'], ['world_items.world_id','world_items.id']),
                    sa.CheckConstraint('quantity >= 0 AND quantity <= 1000000'))
    op.create_table('world_events',
                    sa.Column('world_id', sa.String(32), sa.ForeignKey('world_runs.id'), primary_key=True),
                    sa.Column('request_id', sa.String(36), primary_key=True),
                    sa.Column('sequence', sa.Integer(), nullable=False),
                    sa.Column('payload', sa.Text(), nullable=False),
                    sa.UniqueConstraint('world_id','sequence'), sa.CheckConstraint('sequence > 0'))
    op.create_table('world_perceptions',
                    sa.Column('world_id', sa.String(32), primary_key=True),
                    sa.Column('actor_id', sa.String(32), primary_key=True),
                    sa.Column('request_id', sa.String(36), primary_key=True),
                    sa.Column('description', sa.Text(), nullable=False),
                    sa.ForeignKeyConstraint(['world_id','actor_id'], ['world_actors.world_id','world_actors.id']),
                    sa.ForeignKeyConstraint(['world_id','request_id'], ['world_events.world_id','world_events.request_id']))


def downgrade():
    for name in ('world_perceptions','world_events','world_inventory','world_items','world_actors','world_runs'):
        op.drop_table(name)
