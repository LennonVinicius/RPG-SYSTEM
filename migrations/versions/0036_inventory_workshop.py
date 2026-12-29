"""World-local item metadata, optional carrying limits and approved recipes."""
from alembic import op
import sqlalchemy as sa

revision = "0036_inventory_workshop"
down_revision = "0035_workbench"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("world_item_details",
        sa.Column("world_id", sa.String(32), primary_key=True),
        sa.Column("item_id", sa.String(32), primary_key=True),
        sa.Column("category", sa.String(30), nullable=False),
        sa.Column("spaces", sa.Integer, nullable=False),
        sa.Column("definition", sa.Text, nullable=False),
        sa.CheckConstraint("spaces >= 0 AND spaces <= 100"),
        sa.ForeignKeyConstraint(["world_id", "item_id"], ["world_items.world_id", "world_items.id"]))
    op.create_table("world_inventory_limits",
        sa.Column("world_id", sa.String(32), primary_key=True),
        sa.Column("actor_id", sa.String(32), primary_key=True),
        sa.Column("spaces", sa.Integer, nullable=False),
        sa.CheckConstraint("spaces >= 0 AND spaces <= 1000000"),
        sa.ForeignKeyConstraint(["world_id", "actor_id"], ["world_actors.world_id", "world_actors.id"]))
    op.create_table("world_recipes",
        sa.Column("world_id", sa.String(32), sa.ForeignKey("world_runs.id"), primary_key=True),
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("definition", sa.Text(), nullable=False))


def downgrade():
    for name in ("world_recipes", "world_inventory_limits", "world_item_details"):
        op.drop_table(name)
