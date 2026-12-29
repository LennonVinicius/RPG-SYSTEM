from sqlalchemy import URL, create_engine, event, inspect
from alembic import command
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from backend.core.config import ROOT, Settings


def make_engine(settings: Settings):
    engine = create_engine(URL.create("sqlite", database=str(settings.database)))

    @event.listens_for(engine, "connect")
    def configure(connection, _):
        connection.isolation_level = None
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.close()

    @event.listens_for(engine, "begin")
    def begin(connection):
        connection.exec_driver_sql("BEGIN")

    return engine


def migration_config():
    cfg = Config()
    cfg.set_main_option("script_location", str(ROOT / "migrations").replace("%", "%%"))
    return cfg


def upgrade_database(settings: Settings):
    settings.database.parent.mkdir(parents=True, exist_ok=True)
    engine = make_engine(settings)
    try:
        with engine.begin() as connection:
            cfg = migration_config()
            cfg.attributes["connection"] = connection
            command.upgrade(cfg, "head")
    finally:
        engine.dispose()


def schema_ready(engine):
    with engine.connect() as connection:
        actual = set(MigrationContext.configure(connection).get_current_heads())
        expected = set(ScriptDirectory.from_config(migration_config()).get_heads())
        return (
            bool(expected) and actual == expected
            and {"app_metadata", "director_sessions", "director_displays", "scene_templates", "character_templates", "npc_voice_profiles", "audio_cues", "audio_cue_uses", "world_runs", "world_actors", "world_items", "world_inventory", "world_events", "world_perceptions", "world_actor_bindings", "world_sheets", "world_combats", "world_maps", "art_assets", "world_clocks", "world_locations", "world_visits", "world_encounters", "world_cue_uses", "world_story_events", "world_quests", "world_documents", "world_campaign_sessions", "world_rewards", "world_equipment", "world_loadout", "world_abilities", "director_operators", "director_rehearsals", "world_location_maps", "world_guided_play", "world_private_cues", "world_automatic_events", "world_soundtracks", "world_floor_art", "world_campaign_imports", "world_npc_relationships", "world_npc_moods", "world_npc_needs", "world_timed_events", "world_npc_goals", "world_compound_queue", "workbench_state", "workbench_audio", "world_item_details", "world_inventory_limits", "world_recipes"}.issubset(inspect(connection).get_table_names())
        )

