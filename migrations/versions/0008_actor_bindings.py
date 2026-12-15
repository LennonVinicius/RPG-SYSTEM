from alembic import op
import sqlalchemy as sa

revision = '0008_actor_bindings'
down_revision = '0007_world_state'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('world_actor_bindings',
                    sa.Column('world_id', sa.String(32), primary_key=True),
                    sa.Column('actor_id', sa.String(32), primary_key=True),
                    sa.Column('template_id', sa.String(32), sa.ForeignKey('character_templates.id'), nullable=False),
                    sa.ForeignKeyConstraint(['world_id', 'actor_id'], ['world_actors.world_id', 'world_actors.id']))


def downgrade():
    op.drop_table('world_actor_bindings')
