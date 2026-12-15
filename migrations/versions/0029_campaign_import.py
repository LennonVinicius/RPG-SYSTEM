from alembic import op
import sqlalchemy as sa

revision='0029_campaign_import'
down_revision='0028_floor_art'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('world_campaign_imports',
        sa.Column('world_id',sa.String(32),sa.ForeignKey('world_runs.id'),primary_key=True),
        sa.Column('request_id',sa.String(36),nullable=False,unique=True),
        sa.Column('digest',sa.String(64),nullable=False),
        sa.Column('initial_stock',sa.Text,nullable=False))

def downgrade():
    op.drop_table('world_campaign_imports')
