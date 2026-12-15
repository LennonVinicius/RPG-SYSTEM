from alembic import op
import sqlalchemy as sa

revision = '0009_combat'
down_revision = '0008_actor_bindings'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('world_sheets',
                    sa.Column('world_id', sa.String(32), primary_key=True),
                    sa.Column('actor_id', sa.String(32), primary_key=True),
                    sa.Column('profile', sa.Text(), nullable=False),
                    sa.Column('revision', sa.Integer(), nullable=False),
                    sa.ForeignKeyConstraint(['world_id', 'actor_id'], ['world_actors.world_id', 'world_actors.id']),
                    sa.CheckConstraint('revision >= 1'))
    op.create_table('world_combats',
                    sa.Column('world_id', sa.String(32), sa.ForeignKey('world_runs.id'), primary_key=True),
                    sa.Column('state', sa.Text(), nullable=False),
                    sa.Column('revision', sa.Integer(), nullable=False),
                    sa.CheckConstraint('revision >= 1'))


def downgrade():
    op.drop_table('world_combats')
    op.drop_table('world_sheets')
