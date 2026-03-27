import logging
from datetime import datetime, timezone
from pathlib import Path

import httpx
from fastapi import APIRouter, Request, Response
from sqlmodel import select

from app.config import settings
from app.database import get_session
from app.models import RawEvent
from app.transcriber import transcribe_audio

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/webhook")
async def telegram_webhook(request: Request):
    # Validate secret token if configured
    if settings.telegram_secret_token:
        header_token = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
        if header_token != settings.telegram_secret_token:
            logger.warning("Invalid secret token in webhook request")
            return Response(status_code=403)

    update = await request.json()
    update_id = update.get("update_id")

    message = update.get("message")
    if not message:
        logger.debug("Update %s has no message, ignoring", update_id)
        return {"ok": True}

    chat_id = message["chat"]["id"]

    # Check allowed chat IDs
    if settings.allowed_chat_ids and chat_id not in settings.allowed_chat_ids:
        logger.warning("Message from unauthorized chat_id=%d, ignoring", chat_id)
        return {"ok": True}

    message_id = message["message_id"]

    # Deduplicate by update_id
    with get_session() as session:
        existing = session.exec(
            select(RawEvent).where(RawEvent.update_id == update_id)
        ).first()
        if existing:
            logger.debug("Duplicate update_id=%d, skipping", update_id)
            return {"ok": True}

    telegram_ts = datetime.fromtimestamp(message["date"], tz=timezone.utc)
    received_at = datetime.now(tz=timezone.utc)

    if "text" in message:
        _handle_text(update_id, chat_id, message_id, telegram_ts, received_at, message["text"])
    elif "voice" in message:
        await _handle_voice(update_id, chat_id, message_id, telegram_ts, received_at, message["voice"])
    else:
        logger.info("Unsupported message type in update %s, ignoring", update_id)

    return {"ok": True}


def _handle_text(
    update_id: int,
    chat_id: int,
    message_id: int,
    telegram_ts: datetime,
    received_at: datetime,
    text: str,
):
    event = RawEvent(
        chat_id=chat_id,
        message_id=message_id,
        telegram_timestamp=telegram_ts,
        received_at=received_at,
        message_type="text",
        raw_text=text,
        update_id=update_id,
    )
    with get_session() as session:
        session.add(event)
        session.commit()
    logger.info("Stored text event: chat=%d msg=%d", chat_id, message_id)


async def _handle_voice(
    update_id: int,
    chat_id: int,
    message_id: int,
    telegram_ts: datetime,
    received_at: datetime,
    voice: dict,
):
    file_id = voice["file_id"]
    duration = voice.get("duration", 0)

    # Download the voice file
    audio_path = await _download_telegram_file(file_id, chat_id, message_id)

    # Attempt transcription
    transcript = None
    status = "pending"
    if audio_path:
        transcript, status = _try_transcribe(audio_path)

    event = RawEvent(
        chat_id=chat_id,
        message_id=message_id,
        telegram_timestamp=telegram_ts,
        received_at=received_at,
        message_type="voice",
        raw_text=transcript,
        transcript=transcript,
        audio_file_path=str(audio_path) if audio_path else None,
        audio_duration=float(duration),
        transcription_status=status,
        update_id=update_id,
    )
    with get_session() as session:
        session.add(event)
        session.commit()
    logger.info(
        "Stored voice event: chat=%d msg=%d status=%s",
        chat_id, message_id, status,
    )


def _try_transcribe(audio_path: Path) -> tuple[str | None, str]:
    """Try transcription up to 2 times. Returns (transcript, status)."""
    for attempt in range(2):
        try:
            transcript = transcribe_audio(str(audio_path))
            if transcript:
                return transcript, "ok"
        except Exception:
            logger.exception("Transcription attempt %d failed for %s", attempt + 1, audio_path)
    return None, "failed"


async def _download_telegram_file(file_id: str, chat_id: int, message_id: int) -> Path | None:
    """Download a Telegram file and return the local path."""
    token = settings.telegram_bot_token
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            # Get file info
            resp = await client.get(
                f"https://api.telegram.org/bot{token}/getFile",
                params={"file_id": file_id},
            )
            resp.raise_for_status()
            file_info = resp.json()
            file_path = file_info["result"]["file_path"]

            # Download the file
            download_url = f"https://api.telegram.org/file/bot{token}/{file_path}"
            resp = await client.get(download_url)
            resp.raise_for_status()

            # Save with a meaningful name
            ext = Path(file_path).suffix or ".ogg"
            local_dir = Path(settings.audio_dir)
            local_dir.mkdir(parents=True, exist_ok=True)
            local_path = local_dir / f"{chat_id}_{message_id}{ext}"
            local_path.write_bytes(resp.content)
            logger.info("Downloaded voice file to %s", local_path)
            return local_path
    except Exception:
        logger.exception("Failed to download Telegram file %s", file_id)
        return None
