from alembic import op
import sqlalchemy as sa
revision='0027_soundscape'
down_revision='0026_automatic_events'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('world_soundtracks',
        sa.Column('world_id',sa.String(32),sa.ForeignKey('world_runs.id'),primary_key=True),
        sa.Column('id',sa.String(32),primary_key=True),
        sa.Column('definition',sa.Text,nullable=False),
        sa.Column('enabled',sa.Boolean,nullable=False),
        sa.Column('revision',sa.Integer,nullable=False),
        sa.Column('audio',sa.LargeBinary),
        sa.Column('sha256',sa.String(64)),
        sa.Column('duration_ms',sa.Integer),
        sa.CheckConstraint('revision >= 1'))

def downgrade():
    op.drop_table('world_soundtracks')
