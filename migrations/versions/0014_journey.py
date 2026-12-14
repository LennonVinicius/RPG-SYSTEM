from alembic import op
import sqlalchemy as sa

revision = '0014_journey'
down_revision = '0013_world_clock'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('world_locations',
        sa.Column('world_id', sa.String(32), sa.ForeignKey('world_runs.id'), primary_key=True),
        sa.Column('id', sa.String(32), primary_key=True),
        sa.Column('scene_id', sa.String(32), sa.ForeignKey('scene_templates.id'), nullable=False),
        sa.Column('name', sa.String(100), nullable=False))
    op.create_table('world_visits',
        sa.Column('world_id', sa.String(32), primary_key=True),
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('location_id', sa.String(32), nullable=False),
        sa.Column('entered', sa.Integer, nullable=False),
        sa.Column('departed', sa.Integer),
        sa.ForeignKeyConstraint(['world_id','location_id'], ['world_locations.world_id','world_locations.id']),
        sa.CheckConstraint('departed IS NULL OR departed >= entered'))
    op.create_index('one_active_visit', 'world_visits', ['world_id'], unique=True, sqlite_where=sa.text('departed IS NULL'))
    op.create_table('world_encounters',
        sa.Column('world_id', sa.String(32), primary_key=True),
        sa.Column('actor_id', sa.String(32), primary_key=True),
        sa.Column('visit_id', sa.String(36), nullable=False),
        sa.Column('minute', sa.Integer, nullable=False),
        sa.ForeignKeyConstraint(['world_id','actor_id'], ['world_actors.world_id','world_actors.id']),
        sa.ForeignKeyConstraint(['world_id','visit_id'], ['world_visits.world_id','world_visits.id']))
    op.create_table('world_cue_uses',
        sa.Column('world_id', sa.String(32), sa.ForeignKey('world_runs.id'), primary_key=True),
        sa.Column('scope', sa.String(80), primary_key=True),
        sa.Column('cue_id', sa.String(32), sa.ForeignKey('audio_cues.id'), nullable=False),
        sa.Column('visit_id', sa.String(36), nullable=False),
        sa.ForeignKeyConstraint(['world_id','visit_id'], ['world_visits.world_id','world_visits.id']))


def downgrade():
    for table in ('world_cue_uses','world_encounters','world_visits','world_locations'):
        op.drop_table(table)
