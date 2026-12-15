from alembic import op
import sqlalchemy as sa

revision = '0022_rehearsal'
down_revision = '0021_operator'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('director_rehearsals',
        sa.Column('session_id', sa.String(32), sa.ForeignKey('director_operators.session_id', ondelete='CASCADE'), primary_key=True),
        sa.Column('credential_hash', sa.String(64), nullable=False),
        sa.Column('revision', sa.Integer, nullable=False),
        sa.Column('context', sa.Text, nullable=False),
        sa.Column('scene', sa.String(20), nullable=False),
        sa.Column('history', sa.Text, nullable=False),
        sa.Column('pending', sa.Text),
        sa.CheckConstraint('revision >= 1'))


def downgrade():
    op.drop_table('director_rehearsals')
