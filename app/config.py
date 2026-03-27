import os
from pathlib import Path
from dataclasses import dataclass, field


@dataclass
class Settings:
    telegram_bot_token: str = ""
    telegram_secret_token: str = ""
    allowed_chat_ids: list[int] = field(default_factory=list)

    # Paths
    data_dir: str = "/data"
    models_dir: str = "/models"

    # Whisper
    whisper_binary: str = "/usr/local/bin/whisper-cli"
    whisper_model: str = ""  # set in __post_init__

    # LLM
    llm_binary: str = "/usr/local/bin/llama-server"
    llm_model: str = ""  # set in __post_init__
    llm_host: str = "127.0.0.1"
    llm_port: int = 8081
    llm_context_size: int = 4096
    llm_gpu_layers: int = 0

    # Scheduler
    diary_cron_hour: int = 23
    diary_cron_minute: int = 30
    diary_timezone: str = "Europe/Rome"

    # App
    host: str = "0.0.0.0"
    port: int = 8000
    log_level: str = "INFO"

    def __post_init__(self):
        self.telegram_bot_token = os.getenv("TELEGRAM_BOT_TOKEN", self.telegram_bot_token)
        self.telegram_secret_token = os.getenv("TELEGRAM_SECRET_TOKEN", self.telegram_secret_token)

        raw_ids = os.getenv("ALLOWED_CHAT_IDS", "")
        if raw_ids:
            self.allowed_chat_ids = [int(x.strip()) for x in raw_ids.split(",") if x.strip()]

        self.data_dir = os.getenv("DATA_DIR", self.data_dir)
        self.models_dir = os.getenv("MODELS_DIR", self.models_dir)

        self.whisper_binary = os.getenv("WHISPER_BINARY", self.whisper_binary)
        self.whisper_model = os.getenv(
            "WHISPER_MODEL",
            str(Path(self.models_dir) / "ggml-small.bin"),
        )

        self.llm_binary = os.getenv("LLM_BINARY", self.llm_binary)
        self.llm_model = os.getenv(
            "LLM_MODEL",
            str(Path(self.models_dir) / "llm.gguf"),
        )
        self.llm_host = os.getenv("LLM_HOST", self.llm_host)
        self.llm_port = int(os.getenv("LLM_PORT", str(self.llm_port)))
        self.llm_context_size = int(os.getenv("LLM_CONTEXT_SIZE", str(self.llm_context_size)))
        self.llm_gpu_layers = int(os.getenv("LLM_GPU_LAYERS", str(self.llm_gpu_layers)))

        self.diary_cron_hour = int(os.getenv("DIARY_CRON_HOUR", str(self.diary_cron_hour)))
        self.diary_cron_minute = int(os.getenv("DIARY_CRON_MINUTE", str(self.diary_cron_minute)))
        self.diary_timezone = os.getenv("DIARY_TIMEZONE", self.diary_timezone)

        self.host = os.getenv("HOST", self.host)
        self.port = int(os.getenv("PORT", str(self.port)))
        self.log_level = os.getenv("LOG_LEVEL", self.log_level)

    @property
    def db_path(self) -> str:
        return str(Path(self.data_dir) / "francigena.db")

    @property
    def audio_dir(self) -> str:
        return str(Path(self.data_dir) / "audio")

    @property
    def diary_dir(self) -> str:
        return str(Path(self.data_dir) / "diary")

    @property
    def llm_url(self) -> str:
        return f"http://{self.llm_host}:{self.llm_port}"

    def ensure_dirs(self):
        for d in [self.data_dir, self.audio_dir, self.diary_dir]:
            Path(d).mkdir(parents=True, exist_ok=True)


settings = Settings()
