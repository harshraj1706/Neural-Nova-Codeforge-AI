"""Image-and-instruction-only model boundary. Discovery probes are quota bearing."""

import base64
import io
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


def _probe_image():
    image = Image.new("RGB", (96, 96), "white")
    ImageDraw.Draw(image).rectangle((12, 12, 84, 84), fill="#1262d8")
    data = io.BytesIO()
    image.save(data, "PNG")
    return data.getvalue()


def _discover_provider(provider):
    rows = []
    try:
        candidates = _ADAPTERS[provider][0]()
    except ProviderUnavailable as exc:
        candidates, reason = [], str(exc)
    except (TypeError, KeyError, AttributeError):
        candidates, reason = [], "Model catalog has an unsupported format."
    else:
        reason = "No eligible vision candidates in the current catalog."
    for model in candidates[:2]:
        limits = {}
        try:
            answer, _ = _call(provider, model, _probe_image(),
                              "What color is the square in the center? Answer with one color word.", limits)
            if answer.lower().strip(' ."`\n') != "blue":
                raise ProviderUnavailable("Image probe did not identify the blue square.")
        except ProviderUnavailable as exc:
            rows.append(dict(model=f"{provider}/{model}", provider=provider, available=False,
                             detail=str(exc), rate_limits=limits))
            continue
        rows.append(dict(model=f"{provider}/{model}", provider=provider, available=True,
                         detail="Verified by a live image-and-text color probe.", rate_limits=limits))
        break
    return rows or [dict(model=f"{provider}/unavailable", provider=provider, available=False, detail=reason)]


def discover():
    """Return actionable current availability. Bound live discovery to one cache fill per 15 minutes."""
    global _cached, _deadline
    with _cache_lock:
        if time.monotonic() >= _deadline:
            rows = [OFFLINE_ENTRY.copy()]
            for provider in _ADAPTERS:
                rows.extend(_discover_provider(provider))
            _cached, _deadline = rows, time.monotonic() + 900
        return deepcopy(_cached)


def infer(model: str, png: bytes, instruction: str):
    """Return the model's ungraded text and reported total token usage."""
    if model == OFFLINE:
        return "0", None
    if not any(row["model"] == model and row["available"] for row in discover()):
        raise ProviderUnavailable("The selected model has no current successful image probe.")
    provider, model_id = model.split("/", 1)
    return _call(provider, model_id, png, instruction)
