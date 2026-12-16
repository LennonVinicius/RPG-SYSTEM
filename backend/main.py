from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from backend.core.config import Settings
from backend.director.demo import router as demo_router
from backend.director.game_frontend import router as game_frontend_router
from backend.director.workbench import router as workbench_router
from backend.director.live import router as live_router
from backend.cinema.library import router as library_router
from backend.characters.studio import router as character_router
from backend.laboratory.actor import router as laboratory_router
from backend.voice.routes import router as voice_router
from backend.voice.speech import router as speech_router
from backend.voice.cues import router as cues_router
from backend.world.sandbox import router as world_router
from backend.world.dialogue import router as dialogue_router
from backend.world.actions import router as actions_router
from backend.combat.tracker import router as combat_router
from backend.maps.tracker import router as map_router
from backend.cinema.art import router as art_router
from backend.world.clock import router as clock_router
from backend.world.journey import router as journey_router
from backend.events.story import router as story_router
from backend.campaigns.quests import router as quest_router
from backend.documents.handouts import router as document_router
from backend.campaigns.sessions import router as campaign_router
from backend.campaigns.rewards import router as rewards_router
from backend.inventory.equipment import router as equipment_router
from backend.inventory.workshop import router as workshop_router
from backend.director.dashboard import router as dashboard_router
from backend.director.operator import router as operator_router
from backend.rules.group_routes import router as group_router
from backend.director.rehearsal import router as rehearsal_router
from backend.documents.printables import router as print_router
from backend.director.guided import router as guided_router
from backend.director.guided_combat import router as guided_combat_router
from backend.director.private_cues import router as private_cues_router
from backend.events.automatic import router as automatic_router
from backend.voice.soundscape import router as soundscape_router
from backend.maps.floor_art import router as floor_art_router
from backend.director.table import router as table_router
from backend.director.shops import router as shops_router
from backend.campaigns.importer import router as importer_router
from backend.director.recovery import router as recovery_router
from backend.core.database import make_engine, schema_ready

logger = logging.getLogger("bebox")


def create_app(settings: Settings | None = None):
    settings = settings or Settings.from_env()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.settings = settings
        app.state.engine = make_engine(settings)
        try:
            yield
        finally:
            app.state.engine.dispose()

    app = FastAPI(title="Bebox RPG", version="0.1.0", lifespan=lifespan)

    app.include_router(game_frontend_router)
    app.include_router(workbench_router)
    app.include_router(demo_router)
    app.include_router(live_router)
    app.include_router(library_router)
    app.include_router(character_router)
    app.include_router(laboratory_router)
    app.include_router(voice_router)
    app.include_router(speech_router)
    app.include_router(cues_router)
    app.include_router(world_router)
    app.include_router(dialogue_router)
    app.include_router(actions_router)
    app.include_router(combat_router)
    app.include_router(map_router)
    app.include_router(art_router)
    app.include_router(clock_router)
    app.include_router(journey_router)
    app.include_router(story_router)
    app.include_router(quest_router)
    app.include_router(document_router)
    app.include_router(campaign_router)
    app.include_router(rewards_router)
    app.include_router(equipment_router)
    app.include_router(workshop_router)
    app.include_router(dashboard_router)
    app.include_router(operator_router)
    app.include_router(group_router)
    app.include_router(rehearsal_router)
    app.include_router(print_router)
    app.include_router(guided_router)
    app.include_router(guided_combat_router)
    app.include_router(private_cues_router)
    app.include_router(automatic_router)
    app.include_router(soundscape_router)
    app.include_router(floor_art_router)
    app.include_router(table_router)
    app.include_router(shops_router)
    app.include_router(importer_router)
    app.include_router(recovery_router)

    @app.get("/health/live")
    def live():
        return {"status": "ok"}

    @app.get("/health/ready")
    def ready():
        try:
            if settings.database.is_file() and schema_ready(app.state.engine):
                return {"status": "ready"}
        except SQLAlchemyError:
            logger.warning("Database readiness check failed")
        return JSONResponse(status_code=503, content={"status": "not_ready"})

    return app


app = create_app()

