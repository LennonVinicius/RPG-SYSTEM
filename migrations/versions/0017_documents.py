from alembic import op
import sqlalchemy as sa

revision = '0017_documents'
down_revision = '0016_quests'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('world_documents',
        sa.Column('world_id', sa.String(32), sa.ForeignKey('world_runs.id'), primary_key=True),
        sa.Column('id', sa.String(32), primary_key=True),
        sa.Column('definition', sa.Text(), nullable=False),
        sa.Column('revealed', sa.Text(), nullable=False),
        sa.Column('revision', sa.Integer(), nullable=False),
        sa.CheckConstraint('revision >= 1'))


def downgrade():
    op.drop_table('world_documents')
