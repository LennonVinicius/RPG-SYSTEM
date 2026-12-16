"""Private notebook planning data and reusable audio library."""
from alembic import op
import sqlalchemy as sa

revision = "0035_workbench"
down_revision = "0034_compound_queue"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("workbench_state",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("revision", sa.Integer, nullable=False),
        sa.Column("definition", sa.Text, nullable=False),
        sa.CheckConstraint("id = 1"))
    op.create_table("workbench_audio",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("label", sa.String(180), nullable=False),
        sa.Column("mime", sa.String(40), nullable=False),
        sa.Column("size", sa.Integer, nullable=False),
        sa.Column("content", sa.LargeBinary, nullable=False))


def downgrade():
    op.drop_table("workbench_audio")
    op.drop_table("workbench_state")
