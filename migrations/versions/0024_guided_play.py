from alembic import op
import sqlalchemy as sa

revision = '0024_guided_play'
down_revision = '0023_location_maps'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('world_guided_play',
        sa.Column('world_id',sa.String(32),sa.ForeignKey('world_runs.id'),primary_key=True),
        sa.Column('session_id',sa.String(32),sa.ForeignKey('director_operators.session_id',ondelete='SET NULL'),unique=True),
        sa.Column('credential_hash',sa.String(64),nullable=False),
        sa.Column('configuration',sa.Text,nullable=False),
        sa.Column('revision',sa.Integer,nullable=False),
        sa.Column('pending',sa.Text),
        sa.CheckConstraint('revision >= 1'))


def downgrade():
    op.drop_table('world_guided_play')
