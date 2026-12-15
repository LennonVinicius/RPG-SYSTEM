from alembic import op
import sqlalchemy as sa

revision = '0020_equipment'
down_revision = '0019_rewards'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('world_equipment',
        sa.Column('world_id', sa.String(32), primary_key=True),
        sa.Column('item_id', sa.String(32), primary_key=True),
        sa.Column('definition', sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(['world_id','item_id'], ['world_items.world_id','world_items.id']))
    op.create_table('world_loadout',
        sa.Column('world_id', sa.String(32), primary_key=True),
        sa.Column('actor_id', sa.String(32), primary_key=True),
        sa.Column('slot', sa.String(20), primary_key=True),
        sa.Column('item_id', sa.String(32), nullable=False),
        sa.ForeignKeyConstraint(['world_id','actor_id'], ['world_actors.world_id','world_actors.id']),
        sa.ForeignKeyConstraint(['world_id','item_id'], ['world_equipment.world_id','world_equipment.item_id']),
        sa.UniqueConstraint('world_id','item_id'))
    op.create_table('world_abilities',
        sa.Column('world_id', sa.String(32), primary_key=True),
        sa.Column('actor_id', sa.String(32), primary_key=True),
        sa.Column('id', sa.String(32), primary_key=True),
        sa.Column('definition', sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(['world_id','actor_id'], ['world_actors.world_id','world_actors.id']))
    # Transfers use world_inventory. Removing the last copy also clears its slot.
    op.execute("""CREATE TRIGGER clear_lost_equipment AFTER UPDATE OF quantity ON world_inventory
        WHEN NEW.quantity = 0
        BEGIN DELETE FROM world_loadout WHERE world_id=NEW.world_id AND actor_id=NEW.actor_id AND item_id=NEW.item_id; END""")
    op.execute("""CREATE TRIGGER clear_deleted_equipment AFTER DELETE ON world_inventory
        BEGIN DELETE FROM world_loadout WHERE world_id=OLD.world_id AND actor_id=OLD.actor_id AND item_id=OLD.item_id; END""")


def downgrade():
    op.execute('DROP TRIGGER clear_deleted_equipment')
    op.execute('DROP TRIGGER clear_lost_equipment')
    for name in ('world_abilities','world_loadout','world_equipment'):
        op.drop_table(name)
