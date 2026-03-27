import logging
from datetime import datetime, timedelta
from pathlib import Path

from pytz import timezone as pytz_timezone
from sqlmodel import select

from app.config import settings
from app.database import get_session
from app.llm import generate_text, start_llm_server, stop_llm_server
from app.models import DiaryEntry, RawEvent

logger = logging.getLogger(__name__)

DIARY_PROMPT_TEMPLATE = """You are a travel diary ghostwriter. Your task is to rewrite raw notes from a day of walking the Via Francigena into a coherent, first-person diary entry.

Rules:
- Write in Italian
- Write in the first person, as if the hiker is writing their own diary
- Preserve the chronological order of events
- Preserve all factual details: places, names, distances, times, facts
- Preserve the emotional tone — keep it human, reflective, and genuine
- Remove filler words, repetitions, and stuttering artifacts from voice transcriptions
- Do NOT invent events, places, distances, names, or details that are not in the notes
- If the notes are sparse, write a short entry — do not pad with invented detail
- The tone should be that of a personal travel journal: concise but meaningful
- Format the output as clean prose paragraphs, no bullet points
- Do not include any preamble or meta-commentary, just the diary entry

Here are the raw notes for {date}, in chronological order:

{notes}

--- Diary entry for {date} ---
"""


def generate_diary_for_date(date_str: str, force: bool = False) -> bool:
    """
    Generate a diary entry for the given date (YYYY-MM-DD).
    Returns True on success, False on failure.
    """
    with get_session() as session:
        # Check if already generated
        if not force:
            existing = session.exec(
                select(DiaryEntry).where(DiaryEntry.date == date_str)
            ).first()
            if existing:
                logger.info("Diary for %s already exists, skipping (use force=True to regenerate)", date_str)
                return True

        # Fetch events for the date in configured timezone
        tz = pytz_timezone(settings.diary_timezone)
        day_start = tz.localize(datetime.strptime(date_str, "%Y-%m-%d"))
        day_end = day_start + timedelta(days=1)
        events = session.exec(
            select(RawEvent)
            .where(
                RawEvent.telegram_timestamp >= day_start,
                RawEvent.telegram_timestamp < day_end,
            )
            .order_by(RawEvent.telegram_timestamp)
        ).all()

    if not events:
        logger.info("No events for %s, nothing to generate", date_str)
        return True

    # Build notes block
    notes_lines = []
    for ev in events:
        ts = ev.telegram_timestamp.strftime("%H:%M")
        if ev.message_type == "text" and ev.raw_text:
            notes_lines.append(f"[{ts}] {ev.raw_text}")
        elif ev.message_type == "voice":
            text = ev.transcript or ev.raw_text
            if text:
                notes_lines.append(f"[{ts}] (voice) {text}")
            else:
                notes_lines.append(f"[{ts}] (voice, transcription failed)")

    notes_block = "\n".join(notes_lines)
    prompt = DIARY_PROMPT_TEMPLATE.format(date=date_str, notes=notes_block)

    # Start LLM, generate, stop
    logger.info("Starting LLM for diary generation (%s, %d events)", date_str, len(events))
    if not start_llm_server():
        logger.error("Failed to start LLM server")
        return False

    try:
        diary_text = generate_text(prompt)
    finally:
        stop_llm_server()

    if not diary_text:
        logger.error("LLM returned empty diary for %s", date_str)
        return False

    # Build markdown
    md_content = f"# Diario — {date_str}\n\n{diary_text}\n"

    # Save markdown file
    diary_dir = Path(settings.diary_dir)
    diary_dir.mkdir(parents=True, exist_ok=True)
    md_path = diary_dir / f"{date_str}.md"
    md_path.write_text(md_content, encoding="utf-8")
    logger.info("Wrote diary file: %s", md_path)

    # Save to database
    with get_session() as session:
        if force:
            existing = session.exec(
                select(DiaryEntry).where(DiaryEntry.date == date_str)
            ).first()
            if existing:
                existing.markdown_text = diary_text
                existing.generated_at = datetime.now(tz=None)
                existing.event_count = len(events)
                existing.markdown_file_path = str(md_path)
                session.add(existing)
                session.commit()
                logger.info("Updated diary entry in DB for %s", date_str)
                return True

        entry = DiaryEntry(
            date=date_str,
            markdown_text=diary_text,
            event_count=len(events),
            markdown_file_path=str(md_path),
        )
        session.add(entry)
        session.commit()
        logger.info("Saved diary entry to DB for %s", date_str)

    return True
