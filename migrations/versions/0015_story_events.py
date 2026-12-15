from alembic import op
import sqlalchemy as sa

revision = '0015_story_events'
down_revision = '0014_journey'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('world_story_events',
        sa.Column('world_id', sa.String(32), sa.ForeignKey('world_runs.id'), primary_key=True),
        sa.Column('id', sa.String(32), primary_key=True),
        sa.Column('definition', sa.Text(), nullable=False),
        sa.Column('status', sa.String(12), nullable=False),
        sa.Column('resolved_minute', sa.Integer),
        sa.CheckConstraint("status IN ('pending','fired','cancelled')"),
        sa.CheckConstraint("(status='pending' AND resolved_minute IS NULL) OR (status!='pending' AND resolved_minute IS NOT NULL)"))


def downgrade():
    op.drop_table('world_story_events')
