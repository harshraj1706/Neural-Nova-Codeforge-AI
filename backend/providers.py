"""Server-side clients for the Gemini and Groq generation APIs."""

import json
import os
import subprocess
from urllib.parse import quote, urlsplit


class ProviderUnavailable(RuntimeError):
    """A provider could not be used for the current request."""


def _request(provider, key_name, url, credential_header, payload=None, rate_limits=None):
    hosts = {"GEMINI_API_KEY": "generativelanguage.googleapis.com", "GROQ_API_KEY": "api.groq.com"}
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.netloc != hosts.get(key_name):
        raise ProviderUnavailable("Unsupported credential destination.")

    credential = os.environ.get(key_name)
    if not credential or not credential.strip():
        raise ProviderUnavailable(f"{provider} is unavailable: {key_name} is missing.")
    if any(character in credential for character in "\r\n\x00"):
        raise ProviderUnavailable(f"{provider} is unavailable: invalid credential format.")

    header_name, header_value = credential_header
    # Give curl the header and request body over stdin, outside the command line.
    config = [f"header = {json.dumps(f'{header_name}: {header_value.format(credential)}')}"]
    if payload is not None:
        config.append('header = "Content-Type: application/json"')
        config.append(f"data-binary = {json.dumps(json.dumps(payload))}")

    # Only collect documented numeric rate-limit fields, never complete HTTP headers.
    trailer = "\n%{http_code} %header{x-ratelimit-limit-requests} %header{x-ratelimit-limit-tokens}"
    error = None
    try:
        result = subprocess.run(
            [
                "curl", "--disable", "--silent", "--max-time", "30",
                "--proto", "=https", "--write-out", trailer,
                "--config", "-", url,
            ],
            input="\n".join(config) + "\n",
            capture_output=True,
            text=True,
            timeout=35,
        )
    except (OSError, subprocess.TimeoutExpired):
        error = "HTTPS transport unavailable"
    else:
        body, _, trailer_line = result.stdout.rpartition("\n")
        status, *limits = trailer_line.split(" ")
        if rate_limits is not None:
            for field, raw in zip(("request_limit", "token_limit"), limits):
                if raw.isascii() and raw.isdecimal() and len(raw) < 15:
                    rate_limits[field] = int(raw)
        if result.returncode:
            error = "connection failed"
        elif status in ("401", "403"):
            error = "access denied; check the credential and network configuration"
        elif status != "200":
            error = f"upstream returned HTTP {status}" if status.isdecimal() else "invalid HTTP response"
        else:
            try:
                return json.loads(body)
            except ValueError:
                error = "invalid provider response"

    raise ProviderUnavailable(f"{provider} is unavailable: {error}.")


def gemini_generate_content(model, contents, *, rate_limits=None, max_tokens=None):
    """Generate content using a Gemini model ID and Gemini contents."""
    model_id = quote(model, safe="")
    payload = {"contents": contents}
    if max_tokens is not None:
        payload["generationConfig"] = {"maxOutputTokens": max_tokens, "temperature": 0}
    return _request(
        "Gemini",
        "GEMINI_API_KEY",
        f"https://generativelanguage.googleapis.com/v1beta/models/{model_id}:generateContent",
        ("x-goog-api-key", "{}"),
        payload,
        rate_limits=rate_limits,
    )


def groq_chat_completion(model, messages, *, rate_limits=None, max_tokens=None):
    """Generate a Groq chat completion using OpenAI-compatible messages."""
    payload = {"model": model, "messages": messages}
    if max_tokens is not None:
        payload.update(max_completion_tokens=max_tokens, temperature=0)
    return _request(
        "Groq",
        "GROQ_API_KEY",
        "https://api.groq.com/openai/v1/chat/completions",
        ("Authorization", "Bearer {}"),
        payload,
        rate_limits=rate_limits,
    )

def gemini_models():
    return _request("Gemini", "GEMINI_API_KEY",
                    "https://generativelanguage.googleapis.com/v1beta/models?pageSize=1000",
                    ("x-goog-api-key", "{}"))["models"]


def groq_models():
    return _request("Groq", "GROQ_API_KEY", "https://api.groq.com/openai/v1/models",
                    ("Authorization", "Bearer {}"))["data"]
