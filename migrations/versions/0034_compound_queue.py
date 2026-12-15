from alembic import op
import sqlalchemy as sa

revision='0034_compound_queue'
down_revision='0033_npc_goals'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('world_compound_queue',
        sa.Column('world_id',sa.String(32),sa.ForeignKey('world_runs.id'),primary_key=True),
        sa.Column('definition',sa.Text,nullable=False))

def downgrade():
    op.drop_table('world_compound_queue')
