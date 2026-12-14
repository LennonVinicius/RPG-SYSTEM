from alembic import op
import sqlalchemy as sa

revision = '0006_audio_cues'
down_revision = '0005_voice_profiles'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'audio_cues',
        sa.Column('id', sa.String(32), primary_key=True),
        sa.Column('scene_id', sa.String(32), sa.ForeignKey('scene_templates.id'), nullable=False),
        sa.Column('character_id', sa.String(32), sa.ForeignKey('character_templates.id')),
        sa.Column('title', sa.String(100), nullable=False),
        sa.Column('kind', sa.String(24), nullable=False),
        sa.Column('line', sa.Text(), nullable=False),
        sa.Column('condition_note', sa.Text(), nullable=False),
        sa.Column('source', sa.String(24), nullable=False),
        sa.Column('rights_note', sa.Text(), nullable=False),
        sa.Column('once_per_session', sa.Boolean(), nullable=False),
        sa.Column('audio', sa.LargeBinary()),
        sa.Column('sha256', sa.String(64)),
        sa.Column('duration_ms', sa.Integer()),
        sa.CheckConstraint('duration_ms IS NULL OR duration_ms > 0'),
    )
    op.create_table(
        'audio_cue_uses',
        sa.Column('session_id', sa.String(32), sa.ForeignKey('director_sessions.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('cue_id', sa.String(32), sa.ForeignKey('audio_cues.id'), primary_key=True),
        sa.Column('count', sa.Integer(), nullable=False),
        sa.CheckConstraint('count > 0'),
    )


def downgrade():
    op.drop_table('audio_cue_uses')
    op.drop_table('audio_cues')
