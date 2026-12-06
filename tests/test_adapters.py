"""Credential-free tests for the two wired multimodal API shapes and error boundaries."""

import base64
import subprocess

import pytest

from backend import adapters, providers


def test_offline_independent_of_live_providers(monkeypatch):
    monkeypatch.setattr(adapters, "discover", lambda: pytest.fail("offline path made a network lookup"))
    assert adapters.infer(adapters.OFFLINE, b"", "count") == ("0", None)


def test_only_probed_models_run(monkeypatch):
    monkeypatch.setattr(adapters, "discover", lambda: [dict(model="groq/limited", available=False)])
    monkeypatch.setattr(providers, "groq_chat_completion", lambda *a, **kw: pytest.fail("unprobed call"))
    with pytest.raises(providers.ProviderUnavailable, match="successful image probe"):
        adapters.infer("groq/limited", b"", "count")


def test_groq_catalog_checks_input_and_output_modality(monkeypatch):
    monkeypatch.setattr(providers, "groq_models", lambda: [
        dict(id="audio", input_modalities=["audio"], output_modalities=["text"]),
        dict(id="text", input_modalities=["text"], output_modalities=["text"]),
        dict(id="inactive", active=False, input_modalities=["image"], output_modalities=["text"]),
        dict(id="vision", active=True, input_modalities=["image"], output_modalities=["text"]),
    ])
    assert adapters._groq_candidates() == ["vision"]


@pytest.mark.parametrize("provider", ["gemini", "groq"])
def test_image_and_instruction_boundary(monkeypatch, provider):
    png = adapters._probe_image()
    question = "How many visible buses? Reply with an integer."
    model = provider + "/vision"
    monkeypatch.setattr(adapters, "discover", lambda: [dict(model=model, available=True)])

    def respond(model_id, messages, *, rate_limits, max_tokens):
        encoded = base64.b64encode(png).decode("ascii")
        assert model_id == "vision"
        assert max_tokens == 1024
        if provider == "gemini":
            assert messages == [{"role": "user", "parts": [
                {"inlineData": {"mimeType": "image/png", "data": encoded}}, {"text": question}]}]
            return {"candidates": [{"content": {"parts": [{"thought": True, "text": "irrelevant"}, {"text": "2"}]}}],
                    "usageMetadata": {"totalTokenCount": 37}}
        assert messages == [{"role": "user", "content": [
            {"type": "image_url", "image_url": {"url": "data:image/png;base64," + encoded}},
            {"type": "text", "text": question}]}]
        return {"choices": [{"message": {"content": "2"}}], "usage": {"total_tokens": 37}}

    method = "gemini_generate_content" if provider == "gemini" else "groq_chat_completion"
    monkeypatch.setattr(providers, method, respond)
    assert adapters.infer(model, png, question) == ("2", 37)


def test_local_credential_cannot_go_to_another_host(monkeypatch):
    monkeypatch.setattr(subprocess, "run", lambda *args, **kw: pytest.fail("request sent"))
    with pytest.raises(providers.ProviderUnavailable, match="destination"):
        providers._request("Groq", "GROQ_API_KEY", "https://other.invalid", ("Authorization", "Bearer {}"))


def test_proxy_binding_over_stdin_and_scrubbed_error(monkeypatch):
    sentinel = "test-placeholder"
    monkeypatch.setenv("GROQ_API_KEY", sentinel)

    def deny(args, **kwargs):
        assert sentinel not in " ".join(args)
        assert sentinel in kwargs["input"]
        assert args[-1] == "https://api.groq.com/openai/v1/models"
        return subprocess.CompletedProcess(args, 0, f"{sentinel}\n403 1000 8000", "")

    monkeypatch.setattr(subprocess, "run", deny)
    with pytest.raises(providers.ProviderUnavailable, match="access denied") as caught:
        providers.groq_models()
    assert sentinel not in str(caught.value)


@pytest.mark.parametrize("body", [None, {}, {"choices": []}, {"choices": [{"message": {"content": None}}]}])
def test_malformed_groq_output_is_a_provider_error(monkeypatch, body):
    monkeypatch.setattr(providers, "groq_chat_completion", lambda *a, **kw: body)
    with pytest.raises(providers.ProviderUnavailable, match="no usable text"):
        adapters._call("groq", "vision", b"x", "question")


def test_offline_discovery_missing_credentials_and_cached_results(monkeypatch):
    for key in ("GEMINI_API_KEY", "GROQ_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setattr(adapters, "_deadline", 0)
    monkeypatch.setattr(adapters, "_cached", [])
    catalog = adapters.discover()
    assert [row["available"] for row in catalog] == [True, False, False]
    catalog.clear()
    monkeypatch.setattr(adapters, "_discover_provider", lambda *a: pytest.fail("cache miss"))
    assert len(adapters.discover()) == 3


def test_actual_color_answer_required_for_discovery(monkeypatch):
    monkeypatch.setitem(adapters._ADAPTERS, "groq", (lambda: ["text-pretender"], lambda *a: ("red", 12)))
    assert adapters._discover_provider("groq")[0]["available"] is False
