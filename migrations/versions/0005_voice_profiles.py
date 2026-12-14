from alembic import op
import sqlalchemy as sa

revision = '0005_voice_profiles'
down_revision = '0004_characters'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'npc_voice_profiles',
        sa.Column('character_id', sa.String(32), sa.ForeignKey('character_templates.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('voice', sa.String(40), nullable=False),
        sa.Column('pace', sa.Float(), nullable=False),
        sa.Column('revision', sa.Integer(), nullable=False),
        sa.CheckConstraint('pace >= 0.75 AND pace <= 1.35'),
        sa.CheckConstraint('revision >= 1'),
    )


def downgrade():
    op.drop_table('npc_voice_profiles')
