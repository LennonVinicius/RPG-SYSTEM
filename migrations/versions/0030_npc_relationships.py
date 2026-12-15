from alembic import op
import sqlalchemy as sa

revision = '0030_npc_relationships'
down_revision = '0029_campaign_import'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'world_npc_relationships',
        sa.Column('world_id', sa.String(32), primary_key=True),
        sa.Column('npc_id', sa.String(32), primary_key=True),
        sa.Column('subject_id', sa.String(32), primary_key=True),
        sa.Column('trust', sa.Integer, nullable=False),
        sa.Column('affection', sa.Integer, nullable=False),
        sa.Column('fear', sa.Integer, nullable=False),
        sa.Column('resentment', sa.Integer, nullable=False),
        sa.Column('revision', sa.Integer, nullable=False),
        sa.ForeignKeyConstraint(['world_id', 'npc_id'], ['world_actors.world_id', 'world_actors.id']),
        sa.ForeignKeyConstraint(['world_id', 'subject_id'], ['world_actors.world_id', 'world_actors.id']),
        sa.CheckConstraint('npc_id != subject_id'),
        sa.CheckConstraint('trust BETWEEN -100 AND 100 AND affection BETWEEN -100 AND 100'),
        sa.CheckConstraint('fear BETWEEN 0 AND 100 AND resentment BETWEEN 0 AND 100'),
        sa.CheckConstraint('revision > 0'))
    op.create_table(
        'world_npc_moods',
        sa.Column('world_id', sa.String(32), primary_key=True),
        sa.Column('npc_id', sa.String(32), primary_key=True),
        sa.Column('mood', sa.String(20), nullable=False),
        sa.Column('intensity', sa.Integer, nullable=False),
        sa.Column('revision', sa.Integer, nullable=False),
        sa.ForeignKeyConstraint(['world_id', 'npc_id'], ['world_actors.world_id', 'world_actors.id']),
        sa.CheckConstraint("mood IN ('neutral','joy','sadness','anger','fear','anxiety','calm')"),
        sa.CheckConstraint('intensity BETWEEN 0 AND 100'),
        sa.CheckConstraint('revision > 0'))


def downgrade():
    op.drop_table('world_npc_moods')
    op.drop_table('world_npc_relationships')
