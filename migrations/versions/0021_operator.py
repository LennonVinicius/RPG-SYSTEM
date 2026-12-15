from alembic import op
import sqlalchemy as sa

revision = '0021_operator'
down_revision = '0020_equipment'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('director_operators',
        sa.Column('session_id', sa.String(32), sa.ForeignKey('director_sessions.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('token_hash', sa.String(64), nullable=False, unique=True),
        sa.Column('revision', sa.Integer, nullable=False),
        sa.Column('handoff', sa.Text),
        sa.Column('used', sa.Text, nullable=False),
        sa.CheckConstraint('revision >= 0'))


def downgrade():
    op.drop_table('director_operators')
