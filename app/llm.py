import logging
import subprocess
import time

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

_llm_process: subprocess.Popen | None = None


def start_llm_server(timeout: int = 120) -> bool:
    """
    Start the llama.cpp server process and wait until it's ready.
    Returns True if the server is ready, False on failure.
    """
    global _llm_process

    if _llm_process is not None and _llm_process.poll() is None:
        logger.info("LLM server already running (pid=%d)", _llm_process.pid)
        return True

    cmd = [
        settings.llm_binary,
        "-m", settings.llm_model,
        "--host", settings.llm_host,
        "--port", str(settings.llm_port),
        "-c", str(settings.llm_context_size),
        "-ngl", str(settings.llm_gpu_layers),
        "--log-disable",
    ]
    logger.info("Starting LLM server: %s", " ".join(cmd))

    _llm_process = subprocess.Popen(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )

    # Wait for health endpoint
    health_url = f"{settings.llm_url}/health"
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if _llm_process.poll() is not None:
            stderr = _llm_process.stderr.read().decode(errors="replace") if _llm_process.stderr else ""
            logger.error("LLM server exited prematurely (code=%d): %s", _llm_process.returncode, stderr)
            _llm_process = None
            return False
        try:
            resp = httpx.get(health_url, timeout=5)
            if resp.status_code == 200:
                logger.info("LLM server is ready (pid=%d)", _llm_process.pid)
                return True
        except httpx.ConnectError:
            pass
        time.sleep(2)

    logger.error("LLM server did not become ready within %ds", timeout)
    stop_llm_server()
    return False


def stop_llm_server():
    """Shut down the LLM server cleanly."""
    global _llm_process

    if _llm_process is None:
        return

    pid = _llm_process.pid
    logger.info("Stopping LLM server (pid=%d)", pid)

    _llm_process.terminate()
    try:
        _llm_process.wait(timeout=15)
    except subprocess.TimeoutExpired:
        logger.warning("LLM server did not stop gracefully, killing (pid=%d)", pid)
        _llm_process.kill()
        _llm_process.wait(timeout=5)

    _llm_process = None
    logger.info("LLM server stopped")


def generate_text(prompt: str, max_tokens: int = 2048, temperature: float = 0.7) -> str | None:
    """Send a completion request to the running llama.cpp server."""
    url = f"{settings.llm_url}/completion"
    payload = {
        "prompt": prompt,
        "n_predict": max_tokens,
        "temperature": temperature,
        "stop": ["</s>", "<|endoftext|>", "<|im_end|>"],
        "stream": False,
    }
    try:
        resp = httpx.post(url, json=payload, timeout=300)
        resp.raise_for_status()
        data = resp.json()
        return data.get("content", "").strip()
    except Exception:
        logger.exception("LLM generation request failed")
        return None
