import logging
import subprocess
import tempfile
from pathlib import Path

from app.config import settings

logger = logging.getLogger(__name__)


def transcribe_audio(audio_path: str) -> str | None:
    """
    Transcribe an audio file using whisper.cpp CLI.
    Returns the transcription text or None on failure.

    whisper.cpp expects WAV input. Telegram voice messages are OGG/Opus,
    so we convert with ffmpeg first.
    """
    audio = Path(audio_path)
    if not audio.exists():
        logger.error("Audio file not found: %s", audio_path)
        return None

    # Convert to 16kHz mono WAV (whisper.cpp requirement)
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        wav_path = tmp.name

    try:
        ffmpeg_cmd = [
            "ffmpeg", "-y", "-i", str(audio),
            "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le",
            wav_path,
        ]
        result = subprocess.run(
            ffmpeg_cmd,
            capture_output=True,
            text=True,
            timeout=120,
        )
        if result.returncode != 0:
            logger.error("ffmpeg conversion failed: %s", result.stderr)
            return None

        # Run whisper.cpp
        whisper_cmd = [
            settings.whisper_binary,
            "-m", settings.whisper_model,
            "-l", "it",
            "--no-timestamps",
            "-f", wav_path,
        ]
        result = subprocess.run(
            whisper_cmd,
            capture_output=True,
            text=True,
            timeout=300,
        )
        if result.returncode != 0:
            logger.error("whisper.cpp failed: %s", result.stderr)
            return None

        transcript = result.stdout.strip()
        if not transcript:
            logger.warning("Empty transcription for %s", audio_path)
            return None

        logger.info("Transcribed %s: %d chars", audio_path, len(transcript))
        return transcript

    finally:
        Path(wav_path).unlink(missing_ok=True)
