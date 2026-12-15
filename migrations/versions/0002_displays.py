from alembic import op
import sqlalchemy as sa

revision = "0002_displays"
down_revision = "0001_foundation"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "director_sessions",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("master_hash", sa.String(64), nullable=False, unique=True),
    )
    op.create_table(
        "director_displays",
        sa.Column("session_id", sa.String(32), sa.ForeignKey("director_sessions.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("target", sa.String(16), primary_key=True),
        sa.Column("viewer_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("revision", sa.Integer, nullable=False),
        sa.Column("snapshot", sa.Text, nullable=False),
        sa.CheckConstraint("target IN ('tv', 'projector')"),
        sa.CheckConstraint("revision >= 0"),
    )


def downgrade():
    op.drop_table("director_displays")
    op.drop_table("director_sessions")
