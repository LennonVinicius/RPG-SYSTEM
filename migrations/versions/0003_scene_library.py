from alembic import op
import sqlalchemy as sa
import json

revision = "0003_scene_library"
down_revision = "0002_displays"
branch_labels = None
depends_on = None

SEEDS = [
    ("tavern", "Taverna do Reino Doce", "Reino Doce", "shop", "tavern"),
    ("bakery", "Padaria do Reino Doce", "Reino Doce", "shop", "bakery"),
    ("market", "Mercado do Reino Doce", "Reino Doce", "shop", "tavern"),
    ("sweets", "Loja de doces", "Reino Doce", "shop", "bakery"),
    ("grimoires", "Loja de grimórios", "Cidade dos Magos", "shop", "tavern"),
    ("smith", "Ferreiro", "Reino Doce", "shop", "tavern"),
    ("square", "Praça central", "Reino Doce", "scene", "forest"),
    ("forest", "Floresta dos Cogumelos", "Terras selvagens", "scene", "forest"),
    ("road", "Estrada", "Terras selvagens", "scene", "forest"),
    ("camp", "Acampamento", "Terras selvagens", "scene", "camp"),
    ("ruins", "Ruínas antigas", "Terras selvagens", "scene", "ruins"),
    ("arena", "Arena", "Terras selvagens", "combat", "ruins"),
]


def upgrade():
    table = op.create_table(
        "scene_templates",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("region", sa.String(100), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("art", sa.String(16), nullable=False),
        sa.Column("npc", sa.String(100), nullable=False),
        sa.Column("line", sa.Text(), nullable=False),
        sa.Column("items", sa.Text(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.CheckConstraint("revision >= 1"),
    )
    shops = {
        "tavern": ("Ambrósio", "A sopa está quente!", ["Sopa · 5", "Quarto · 20"]),
        "bakery": ("Biscoitão", "Pão quentinho!", ["Pão · 3", "Cookie · 2"]),
        "market": ("Mercador", "O que procura?", ["Corda · 10"]),
        "sweets": ("Doceiro", "Escolha seu doce!", ["Bala · 1"]),
        "grimoires": ("Livreiro", "Procura algum grimório?", ["Grimório · 40"]),
        "smith": ("Ferreiro", "Precisa de um reparo?", ["Espada · 30"]),
    }
    for i, n, r, k, a in SEEDS:
        npc, line, items = shops.get(i, ("", "", []))
        op.bulk_insert(table, [dict(id=i, name=n, region=r, kind=k, art=a, npc=npc, line=line, items=json.dumps(items, ensure_ascii=False), revision=1)])


def downgrade():
    op.drop_table("scene_templates")
