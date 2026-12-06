"""Image-and-instruction-only model boundary. Discovery probes are quota bearing."""

import base64
from collections import deque
import io
import os
import random
import re
import threading
import time
from copy import deepcopy

from PIL import Image, ImageDraw

from . import providers
from .providers import ProviderUnavailable

OFFLINE = "offline/baseline"
OFFLINE_ENTRY = {
    "model": OFFLINE,
    "provider": "offline",
    "available": True,
    "detail": "Simulated blind baseline. Always answers 0.",
}
_cache_lock = threading.Lock()
_cached = []
_deadline = 0.0

_RETRYABLE_PATTERNS = ("HTTP 429", "HTTP 502", "HTTP 503", "HTTP 504", "connection failed", "transport unavailable")


def _env_int(name: str, default: int) -> int:
    raw = os.environ.get(name, "").strip()
    return int(raw) if raw.isdigit() and int(raw) > 0 else default


def _env_float(name: str, default: float) -> float:
    raw = os.environ.get(name, "").strip()
    try:
        val = float(raw)
        return val if val >= 0 else default
    except ValueError:
        return default


def estimate_tokens(png: bytes, instruction: str) -> int:
    """Conservative token estimate for one PNG + prompt request."""
    return max(1200, len(png) // 24 + len(instruction) // 3 + 128)


class TokenPacer:
    """Thread-safe per-provider request spacing and 60-second TPM budget tracker."""

    def __init__(self):
        self._lock = threading.Lock()
        self._history: dict[str, deque[tuple[float, int]]] = {}
        self._next_allowed: dict[str, float] = {}
        self._tpm_overrides: dict[str, int] = {}

    def _limits(self, provider: str) -> tuple[int, float]:
        if provider == "groq":
            default_tpm = _env_int("JUNCTION_GROQ_TPM", 7200)
            tpm = self._tpm_overrides.get("groq", default_tpm)
            interval = _env_float("JUNCTION_GROQ_INTERVAL_S", 12.0)
            return tpm, interval
        if provider == "gemini":
            default_tpm = _env_int("JUNCTION_GEMINI_TPM", 60000)
            tpm = self._tpm_overrides.get("gemini", default_tpm)
            interval = _env_float("JUNCTION_GEMINI_INTERVAL_S", 4.0)
            return tpm, interval
        return 100000, 0.0

    def configure_tpm(self, provider: str, reported_limit: int) -> None:
        if reported_limit <= 0:
            return
        with self._lock:
            # Keep a 15% safety margin below the provider's advertised TPM ceiling.
            safe = max(1500, int(reported_limit * 0.85))
            if provider == "groq":
                safe = min(safe, _env_int("JUNCTION_GROQ_TPM", safe))
            self._tpm_overrides[provider] = safe

    def wait_for_slot(self, provider: str, est_tokens: int) -> None:
        tpm, min_interval = self._limits(provider)
        while True:
            sleep_for = 0.0
            with self._lock:
                now = time.monotonic()
                history = self._history.setdefault(provider, deque())
                while history and now - history[0][0] >= 60.0:
                    history.popleft()
                used = sum(tok for _, tok in history)
                earliest = self._next_allowed.get(provider, 0.0)
                if now < earliest:
                    sleep_for = earliest - now
                elif history and used + est_tokens > tpm:
                    # Wait until the oldest entry exits the 60-second window.
                    sleep_for = max(0.2, 60.0 - (now - history[0][0]) + 0.1)
                else:
                    history.append((now, est_tokens))
                    self._next_allowed[provider] = now + min_interval
                    return
            time.sleep(min(sleep_for, 65.0))

    def record_outcome(self, provider: str, est_tokens: int, actual_tokens: int | None, *, rate_limited: bool = False) -> None:
        with self._lock:
            now = time.monotonic()
            history = self._history.setdefault(provider, deque())
            if actual_tokens is not None and actual_tokens > 0 and history:
                # Adjust the most recent reservation with the provider's reported total.
                ts, prev = history[-1]
                if prev == est_tokens:
                    history[-1] = (ts, actual_tokens)
            if rate_limited:
                _, min_interval = self._limits(provider)
                self._next_allowed[provider] = max(self._next_allowed.get(provider, 0.0), now + max(min_interval, 10.0))


PACER = TokenPacer()


def _is_retryable(exc: ProviderUnavailable) -> tuple[bool, bool]:
    msg = str(exc)
    is_429 = "HTTP 429" in msg
    retryable = any(pattern in msg for pattern in _RETRYABLE_PATTERNS)
    return retryable, is_429


def _retry_delay(provider: str, attempt: int, is_429: bool) -> float:
    if is_429:
        base = 12.0 if provider == "groq" else 6.0
        return min(65.0, base * (2 ** attempt)) + random.uniform(0.5, 2.5)
    return min(20.0, 2.0 * (2 ** attempt)) + random.uniform(0.2, 1.0)


def _gemini_candidates():
    rows = []
    for item in providers.gemini_models():
        name = item["name"].removeprefix("models/")
        if "generateContent" not in item.get("supportedGenerationMethods", []):
            continue
        if not re.fullmatch(r"gemini-[\d.]+-flash(?:-lite)?", name):
            continue
        rows.append(name)
    return sorted(rows, key=lambda name: ("lite" not in name, name))


def _groq_candidates():
    return sorted(row["id"] for row in providers.groq_models()
                  if row.get("active", True) and "image" in row.get("input_modalities", [])
                  and "text" in row.get("output_modalities", []))


def _gemini_infer(model, image64, instruction, limits):
    parts = [{"inlineData": {"mimeType": "image/png", "data": image64}}, {"text": instruction}]
    body = providers.gemini_generate_content(model, [{"role": "user", "parts": parts}], rate_limits=limits, max_tokens=1024)
    parts = body["candidates"][0]["content"]["parts"]
    text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
    return text, body.get("usageMetadata", {}).get("totalTokenCount")


def _groq_infer(model, image64, instruction, limits):
    content = [{"type": "image_url", "image_url": {"url": "data:image/png;base64," + image64}},
               {"type": "text", "text": instruction}]
    body = providers.groq_chat_completion(model, [{"role": "user", "content": content}], rate_limits=limits, max_tokens=1024)
    return body["choices"][0]["message"]["content"], body.get("usage", {}).get("total_tokens")


_ADAPTERS = {"gemini": (_gemini_candidates, _gemini_infer), "groq": (_groq_candidates, _groq_infer)}


def _call(provider, model, png, instruction, limits=None):
    image64 = base64.b64encode(png).decode("ascii")
    try:
        answer, tokens = _ADAPTERS[provider][1](model, image64, instruction, limits)
        if isinstance(answer, str) and answer.strip():
            return answer.strip(), tokens if isinstance(tokens, int) else None
    except (KeyError, IndexError, TypeError, AttributeError):
        pass
    raise ProviderUnavailable(f"{provider} returned no usable text prediction.")


def _call_paced_with_retry(provider: str, model: str, png: bytes, instruction: str):
    """Execute a live provider call with token-aware pacing and bounded exponential backoff."""
    max_retries = min(5, _env_int("JUNCTION_MAX_RETRIES", 3))
    est = estimate_tokens(png, instruction)
    last_exc: ProviderUnavailable | None = None
    for attempt in range(max_retries + 1):
        PACER.wait_for_slot(provider, est)
        limits: dict[str, int] = {}
        try:
            answer, tokens = _call(provider, model, png, instruction, limits)
            if "token_limit" in limits:
                PACER.configure_tpm(provider, limits["token_limit"])
            PACER.record_outcome(provider, est, tokens, rate_limited=False)
            return answer, tokens
        except ProviderUnavailable as exc:
            last_exc = exc
            if "token_limit" in limits:
                PACER.configure_tpm(provider, limits["token_limit"])
            retryable, is_429 = _is_retryable(exc)
            PACER.record_outcome(provider, est, None, rate_limited=is_429)
            if not retryable or attempt >= max_retries:
                if retryable and attempt > 0:
                    raise ProviderUnavailable(f"{exc} (after {attempt} retries)") from exc
                raise
            time.sleep(_retry_delay(provider, attempt, is_429))
    raise last_exc or ProviderUnavailable(f"{provider} request failed.")


def _probe_image():
    image = Image.new("RGB", (96, 96), "white")
    ImageDraw.Draw(image).rectangle((12, 12, 84, 84), fill="#1262d8")
    data = io.BytesIO()
    image.save(data, "PNG")
    return data.getvalue()


def _discover_provider(provider):
    rows = []
    candidates, reason = [], "No eligible vision candidates in the current catalog."
    for attempt in range(2):
        try:
            candidates = _ADAPTERS[provider][0]()
            break
        except ProviderUnavailable as exc:
            reason = str(exc)
            retryable, _ = _is_retryable(exc)
            if not retryable or attempt == 1:
                candidates = []
                break
            time.sleep(1.5)
        except (TypeError, KeyError, AttributeError):
            candidates, reason = [], "Model catalog has an unsupported format."
            break
    for model in candidates[:4]:
        limits = {}
        try:
            answer, _ = _call(provider, model, _probe_image(),
                              "What color is the square in the center? Answer with one color word.", limits)
            if "token_limit" in limits:
                PACER.configure_tpm(provider, limits["token_limit"])
            if answer.lower().strip(' ."`\n') != "blue":
                raise ProviderUnavailable("Image probe did not identify the blue square.")
        except ProviderUnavailable as exc:
            if "token_limit" in limits:
                PACER.configure_tpm(provider, limits["token_limit"])
            rows.append(dict(model=f"{provider}/{model}", provider=provider, available=False,
                             detail=str(exc), rate_limits=limits))
            continue
        rows.append(dict(model=f"{provider}/{model}", provider=provider, available=True,
                         detail="Verified by a live image-and-text color probe.", rate_limits=limits))
        break
    return rows or [dict(model=f"{provider}/unavailable", provider=provider, available=False, detail=reason)]


def discover(force: bool = False):
    """Return actionable current availability. Bound live discovery to one cache fill per 15 minutes."""
    global _cached, _deadline
    with _cache_lock:
        if force or time.monotonic() >= _deadline:
            rows = [OFFLINE_ENTRY.copy()]
            for provider in _ADAPTERS:
                rows.extend(_discover_provider(provider))
            has_live = any(r["available"] and r["provider"] != "offline" for r in rows)
            # Shorten cache TTL to 60s when no live provider verified, so transient failures recover.
            ttl = 900 if has_live else 60
            _cached, _deadline = rows, time.monotonic() + ttl
        return deepcopy(_cached)


def infer(model: str, png: bytes, instruction: str):
    """Return the model's ungraded text and reported total token usage."""
    if model == OFFLINE:
        return "0", None
    if not any(row["model"] == model and row["available"] for row in discover()):
        raise ProviderUnavailable("The selected model has no current successful image probe.")
    provider, model_id = model.split("/", 1)
    return _call_paced_with_retry(provider, model_id, png, instruction)
