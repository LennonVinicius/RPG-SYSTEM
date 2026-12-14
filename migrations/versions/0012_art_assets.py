from alembic import op
import sqlalchemy as sa

revision = '0012_art_assets'
down_revision = '0011_map_layout'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('art_assets',
                    sa.Column('id', sa.String(32), primary_key=True),
                    sa.Column('title', sa.String(100), nullable=False),
                    sa.Column('scene_id', sa.String(32), sa.ForeignKey('scene_templates.id')),
                    sa.Column('character_id', sa.String(32), sa.ForeignKey('character_templates.id')),
                    sa.Column('expression', sa.String(100), nullable=False),
                    sa.Column('rights_note', sa.Text(), nullable=False),
                    sa.Column('image', sa.LargeBinary),
                    sa.Column('sha256', sa.String(64)),
                    sa.Column('width', sa.Integer),
                    sa.Column('height', sa.Integer),
                    sa.CheckConstraint('(scene_id IS NOT NULL AND character_id IS NULL) OR (scene_id IS NULL AND character_id IS NOT NULL)'))


def downgrade():
    op.drop_table('art_assets')
