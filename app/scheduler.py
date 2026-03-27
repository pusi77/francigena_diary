import logging
from datetime import datetime, timedelta

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from pytz import timezone as pytz_timezone

from app.config import settings
from app.diary import generate_diary_for_date

logger = logging.getLogger(__name__)

_scheduler: BackgroundScheduler | None = None


def _nightly_job():
    """Generate diary for yesterday (in configured timezone)."""
    tz = pytz_timezone(settings.diary_timezone)
    today = datetime.now(tz).date()
    yesterday = today - timedelta(days=1)
    date_str = yesterday.isoformat()
    logger.info("Nightly job: generating diary for %s", date_str)
    try:
        generate_diary_for_date(date_str)
    except Exception:
        logger.exception("Nightly diary generation failed for %s", date_str)


def start_scheduler():
    global _scheduler
    if _scheduler is not None:
        return

    _scheduler = BackgroundScheduler()
    trigger = CronTrigger(
        hour=settings.diary_cron_hour,
        minute=settings.diary_cron_minute,
        timezone=pytz_timezone(settings.diary_timezone),
    )
    _scheduler.add_job(_nightly_job, trigger, id="nightly_diary", replace_existing=True)
    _scheduler.start()
    logger.info(
        "Scheduler started: diary job at %02d:%02d %s",
        settings.diary_cron_hour,
        settings.diary_cron_minute,
        settings.diary_timezone,
    )


def stop_scheduler():
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None
        logger.info("Scheduler stopped")
