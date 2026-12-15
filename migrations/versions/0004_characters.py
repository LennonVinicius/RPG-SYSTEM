from alembic import op
import sqlalchemy as sa
import json

revision = "0004_characters"
down_revision = "0003_scene_library"
branch_labels = None
depends_on = None


def upgrade():
    table = op.create_table(
        "character_templates",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("profile", sa.Text(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.CheckConstraint("revision >= 1"),
    )
    for key, name, occupation, traits, style, goal in [
        ("baker", "Biscoitão", "Padeiro", ["vaidoso", "brincalhão"], "Piadas curtas", "Melhorar suas receitas"),
        ("innkeeper", "Ambrósio", "Taverneiro", ["acolhedor", "curioso"], "Calmo e cordial", "Receber viajantes"),
        ("smith", "Ferrugem", "Ferreiro", ["reservado", "prático"], "Direto e breve", "Consertar ferramentas"),
    ]:
        profile = dict(name=name, occupation=occupation, traits=traits, speech_style=style, goals=[goal])
        op.bulk_insert(table, [dict(id=key, profile=json.dumps(profile, ensure_ascii=False), revision=1)])


def downgrade():
    op.drop_table("character_templates")
