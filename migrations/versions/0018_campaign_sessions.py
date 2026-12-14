from alembic import op
import sqlalchemy as sa

revision = '0018_campaign_sessions'
down_revision = '0017_documents'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('world_campaign_sessions',
        sa.Column('world_id', sa.String(32), sa.ForeignKey('world_runs.id'), primary_key=True),
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('number', sa.Integer, nullable=False),
        sa.Column('title', sa.String(100), nullable=False),
        sa.Column('started_minute', sa.Integer, nullable=False),
        sa.Column('ended_minute', sa.Integer),
        sa.Column('public_summary', sa.Text, nullable=False),
        sa.Column('private_notes', sa.Text, nullable=False),
        sa.UniqueConstraint('world_id','number'),
        sa.CheckConstraint('number >= 1 AND (ended_minute IS NULL OR ended_minute >= started_minute)'))
    op.create_index('one_active_campaign_session', 'world_campaign_sessions', ['world_id'], unique=True, sqlite_where=sa.text('ended_minute IS NULL'))


def downgrade():
    op.drop_table('world_campaign_sessions')
