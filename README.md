![Vibe Warning](https://img.shields.io/badge/WARNING-vibe_coded-red?style=for-the-badge&logoColor=white)

# Francigena Diary Bot

A lightweight, self-hosted Telegram bot that collects daily notes (text and voice messages) during a Via Francigena hike and generates polished diary entries every night using local AI.

## Architecture

```
Telegram → FastAPI webhook → SQLite (raw events)
                            ↓
                       Voice messages → ffmpeg → whisper.cpp → transcript
                            ↓
                  Nightly cron (APScheduler)
                            ↓
              Start llama.cpp server → generate diary → stop server
                            ↓
                  Markdown file + DB entry
```

**Key points:**
- whisper.cpp runs as a subprocess per voice message (stateless, lightweight)
- llama.cpp server starts only for nightly diary generation, then stops
- All data in SQLite + filesystem under `./data/`
- Models stored in `./models/`

## Prerequisites

- Docker and Docker Compose
- A Telegram bot token (from [@BotFather](https://t.me/BotFather))
- A public URL or reverse proxy for the webhook (e.g., nginx + Let's Encrypt, or Cloudflare Tunnel)

## Setup

### 1. Clone and configure

```bash
cd francigena_diary
cp .env.example .env
# Edit .env with your values:
#   TELEGRAM_BOT_TOKEN=your-token
#   TELEGRAM_SECRET_TOKEN=a-random-string (optional but recommended)
#   ALLOWED_CHAT_IDS=your-chat-id (optional, comma-separated)
```

### 2. Download models

Create the `models/` directory and download the required model files:

```bash
mkdir -p models

# Whisper multilingual small model (good balance of speed and quality for Italian)
# ~465 MB
wget -O models/ggml-small.bin \
  https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small.bin

# LLM model — any small GGUF model works. Recommended: Qwen2.5-1.5B-Instruct
# ~1.1 GB (Q4_K_M quantization)
wget -O models/llm.gguf \
  https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/qwen2.5-1.5b-instruct-q4_k_m.gguf
```

**Model choice notes:**
- Whisper: `ggml-small.bin` is the multilingual model (NOT the `.en` variant). It handles Italian well. Use `ggml-base.bin` (~140 MB) if RAM is very tight, or `ggml-medium.bin` (~1.5 GB) for better accuracy.
- LLM: Any small instruction-following GGUF model works. Qwen2.5-1.5B is a good fit for low-resource servers. For better quality, try Qwen2.5-3B or Phi-3-mini-4k (both ~2 GB in Q4_K_M).

### 3. Build and start

```bash
docker compose build
docker compose up -d
```

First build takes a while (compiles whisper.cpp and llama.cpp from source).

### 4. Register the Telegram webhook

```bash
# Replace with your actual public URL and secret token
curl -X POST "https://api.telegram.org/bot<YOUR_BOT_TOKEN>/setWebhook" \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://your-domain.com/webhook",
    "secret_token": "your-secret-token-here"
  }'
```

### 5. Test the health endpoint

```bash
curl http://localhost:8000/health
# Expected: {"status":"ok"}
```

## Usage

### During the hike

Just send text or voice messages to your Telegram bot. Everything is stored automatically.

- **Text messages** are stored as-is
- **Voice messages** are downloaded, saved as audio files, and transcribed with whisper.cpp

### Automatic nightly diary

Every night at the configured time (default: 23:30 Europe/Rome), the bot:

1. Collects all messages from yesterday
2. Starts the local LLM server
3. Generates a polished diary entry
4. Saves it as `/data/diary/YYYY-MM-DD.md`
5. Stores it in the database
6. Shuts down the LLM server

### Manual diary generation

To generate (or regenerate) a diary for a specific date:

```bash
docker compose exec bot python scripts/generate_diary.py 2026-04-18

# Force regeneration of an existing entry:
docker compose exec bot python scripts/generate_diary.py 2026-04-18 --force
```

## File Structure

```
francigena_diary/
├── app/
│   ├── __init__.py
│   ├── main.py           # FastAPI app, lifespan, health endpoint
│   ├── config.py          # Settings from environment variables
│   ├── database.py        # SQLite + SQLModel engine setup
│   ├── models.py          # Database tables (RawEvent, DiaryEntry)
│   ├── telegram.py        # Webhook handler, file download
│   ├── transcriber.py     # whisper.cpp subprocess integration
│   ├── llm.py             # LLM lifecycle (start/stop llama.cpp)
│   ├── diary.py           # Nightly diary generation logic
│   └── scheduler.py       # APScheduler cron job
├── scripts/
│   └── generate_diary.py  # CLI tool for manual diary generation
├── data/                  # Bind-mounted, persisted
│   ├── francigena.db      # SQLite database
│   ├── audio/             # Original voice message files
│   └── diary/             # Generated markdown diaries
├── models/                # Bind-mounted: AI model files
│   ├── ggml-small.bin     # Whisper multilingual model
│   └── llm.gguf           # LLM GGUF model
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── .env.example
└── README.md
```

## Configuration

All configuration is via environment variables (see `.env.example`):

| Variable | Default | Description |
|---|---|---|
| `TELEGRAM_BOT_TOKEN` | *(required)* | Your Telegram bot token |
| `TELEGRAM_SECRET_TOKEN` | *(empty)* | Secret token for webhook validation |
| `ALLOWED_CHAT_IDS` | *(empty)* | Comma-separated allowed chat IDs (empty = allow all) |
| `DATA_DIR` | `/data` | Data directory inside container |
| `MODELS_DIR` | `/models` | Models directory inside container |
| `WHISPER_BINARY` | `/usr/local/bin/whisper-cli` | Path to whisper.cpp binary |
| `WHISPER_MODEL` | `/models/ggml-small.bin` | Path to Whisper model file |
| `LLM_BINARY` | `/usr/local/bin/llama-server` | Path to llama.cpp server binary |
| `LLM_MODEL` | `/models/llm.gguf` | Path to LLM GGUF model |
| `LLM_HOST` | `127.0.0.1` | LLM server bind host |
| `LLM_PORT` | `8081` | LLM server port |
| `LLM_CONTEXT_SIZE` | `4096` | LLM context window size |
| `LLM_GPU_LAYERS` | `0` | GPU layers (0 = CPU only) |
| `DIARY_CRON_HOUR` | `23` | Nightly job hour |
| `DIARY_CRON_MINUTE` | `30` | Nightly job minute |
| `DIARY_TIMEZONE` | `Europe/Rome` | Timezone for the scheduler |
| `LOG_LEVEL` | `INFO` | Log level (DEBUG, INFO, WARNING, ERROR) |

## Design Decisions

- **No Redis/RabbitMQ/Postgres**: SQLite handles the load of a single-user diary bot easily. No external dependencies needed.
- **whisper.cpp as subprocess**: No Python bindings to maintain. Just calls the binary. Robust and simple.
- **llama.cpp on-demand**: The LLM server starts only when needed (nightly job or manual trigger) and shuts down after. This keeps RAM free during the day when you're hiking.
- **Deduplication**: Updates are deduplicated by `update_id` to handle Telegram's at-least-once delivery.
- **Transcription retry**: Voice messages get two transcription attempts. If both fail, the event is stored with `transcription_status=failed` so no data is lost.
- **APScheduler inside the process**: No separate cron container. The scheduler runs in the same FastAPI process — lightweight and simple.

## Logs

```bash
docker compose logs -f bot
```

## Backup

All persistent data is in `./data/` and `./models/`. Back up the `data/` directory regularly:

```bash
# Simple backup
tar czf francigena-backup-$(date +%Y%m%d).tar.gz data/
```

## Troubleshooting

**Webhook not receiving messages:**
- Ensure your public URL is accessible from the internet
- Check that HTTPS is properly configured (Telegram requires HTTPS)
- Verify the webhook is registered: `curl https://api.telegram.org/bot<TOKEN>/getWebhookInfo`

**Transcription quality is poor:**
- Try a larger Whisper model (`ggml-medium.bin`)
- Ensure voice messages are not too noisy

**Diary generation fails:**
- Check logs: `docker compose logs bot | grep -i diary`
- Ensure the LLM model file exists in `./models/llm.gguf`
- Try manual generation: `docker compose exec bot python scripts/generate_diary.py YYYY-MM-DD`

**Out of memory:**
- Use a smaller Whisper model (`ggml-base.bin`)
- Use a smaller LLM model (Q2_K or Q3_K quantization)
- Reduce `LLM_CONTEXT_SIZE`
