from alembic import op
import sqlalchemy as sa
revision='0026_automatic_events'
down_revision='0025_private_cues'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('world_automatic_events',
        sa.Column('world_id',sa.String(32),sa.ForeignKey('world_runs.id'),primary_key=True),
        sa.Column('definition',sa.Text,nullable=False),
        sa.Column('revision',sa.Integer,nullable=False),
        sa.CheckConstraint('revision >= 1'))

def downgrade():
    op.drop_table('world_automatic_events')
