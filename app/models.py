from datetime import datetime
from typing import Optional

from sqlmodel import Field, SQLModel


class RawEvent(SQLModel, table=True):
    __tablename__ = "raw_events"

    id: Optional[int] = Field(default=None, primary_key=True)
    chat_id: int = Field(index=True)
    message_id: int = Field(index=True)
    telegram_timestamp: datetime
    received_at: datetime = Field(default_factory=datetime.utcnow)
    message_type: str  # "text" or "voice"
    raw_text: Optional[str] = None
    transcript: Optional[str] = None
    audio_file_path: Optional[str] = None
    audio_duration: Optional[float] = None
    transcription_status: Optional[str] = None  # "ok", "failed", "pending"
    update_id: Optional[int] = Field(default=None, index=True)


class DiaryEntry(SQLModel, table=True):
    __tablename__ = "diary_entries"

    id: Optional[int] = Field(default=None, primary_key=True)
    date: str = Field(unique=True, index=True)  # "YYYY-MM-DD"
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    markdown_text: str
    event_count: int = 0
    markdown_file_path: Optional[str] = None
