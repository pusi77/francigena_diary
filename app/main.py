import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import settings
from app.database import init_db
from app.scheduler import start_scheduler, stop_scheduler
from app.telegram import router as telegram_router

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.ensure_dirs()
    init_db()
    start_scheduler()
    logger.info("Francigena Diary Bot started")
    yield
    stop_scheduler()
    logger.info("Francigena Diary Bot stopped")


app = FastAPI(title="Francigena Diary Bot", lifespan=lifespan)
app.include_router(telegram_router)


@app.get("/health")
async def health():
    return {"status": "ok"}
