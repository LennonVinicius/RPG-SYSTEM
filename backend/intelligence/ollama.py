"""Bounded loopback-only adapter. No model download or remote provider."""
import http.client
import json
import time
from threading import Lock

MODELS = ("qwen3:1.7b", "qwen3:4b", "qwen3:8b")
MAX_BYTES = 256 * 1024
GATE = Lock()


class ModelError(Exception):
    def __init__(self, code):
        self.code = code


def request(method, path, payload=None, timeout=5):
    conn = http.client.HTTPConnection("127.0.0.1", 11434, timeout=timeout)
    try:
        conn.request(method, path, body=None if payload is None else json.dumps(payload),
                     headers={"Content-Type": "application/json"})
        response = conn.getresponse()
        if response.status != 200:
            raise ModelError("model_http_error")
        raw = response.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ModelError("model_response_too_large")
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ModelError("model_invalid_response")
        return data
    except (OSError, http.client.HTTPException) as exc:
        raise ModelError("model_unavailable") from exc
    except (ValueError, UnicodeError) as exc:
        raise ModelError("model_invalid_response") from exc
    finally:
        conn.close()


def installed():
    data = request("GET", "/api/tags")
    models = data.get("models")
    if not isinstance(models, list):
        raise ModelError("model_invalid_response")
    return [m for m in MODELS if any(isinstance(x, dict) and x.get("name") == m for x in models)]


def generate(model, messages, schema):
    if model not in MODELS:
        raise ModelError("model_not_allowed")
    if not GATE.acquire(blocking=False):
        raise ModelError("model_busy")
    try:
        if model not in installed():
            raise ModelError("model_not_installed")
        start = time.monotonic()
        data = request("POST", "/api/chat", {
            "model": model, "messages": messages, "format": schema,
            "stream": False, "think": False, "keep_alive": "0",
            "options": {"num_ctx": 4096, "num_predict": 240, "temperature": 0.5, "num_thread": 6, "num_gpu": 0},
        }, timeout=90)
        if data.get("done") is not True or data.get("done_reason") not in (None, "stop"):
            raise ModelError("model_incomplete")
        message = data.get("message")
        if not isinstance(message, dict) or not isinstance(message.get("content"), str):
            raise ModelError("model_invalid_response")
        count, duration = data.get("eval_count"), data.get("eval_duration")
        rate = round(count * 1e9 / duration, 2) if type(count) is int and type(duration) is int and 0 <= count <= 100000 and 0 < duration <= 10**13 else None
        return message["content"], {"elapsed_ms": round((time.monotonic() - start) * 1000), "tokens_per_second": rate}
    finally:
        GATE.release()
