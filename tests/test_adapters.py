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


def test_retry_429_with_bounded_backoff_recovers(monkeypatch):
    sleeps = []
    monkeypatch.setattr(adapters.time, "sleep", lambda s: sleeps.append(s))
    monkeypatch.setattr(adapters, "discover", lambda force=False: [dict(model="groq/vision", available=True)])
    monkeypatch.setattr(adapters.PACER, "wait_for_slot", lambda *a: None)
    calls = {"n": 0}

    def flaky(*args, **kwargs):
        calls["n"] += 1
        if calls["n"] < 3:
            raise providers.ProviderUnavailable("Groq is unavailable: upstream returned HTTP 429.")
        return "3", 1200

    monkeypatch.setattr(adapters, "_call", flaky)
    assert adapters.infer("groq/vision", b"png", "count") == ("3", 1200)
    assert calls["n"] == 3
    assert len(sleeps) == 2
    assert sleeps[1] > sleeps[0]


def test_retry_429_stops_at_max_retries(monkeypatch):
    monkeypatch.setattr(adapters.time, "sleep", lambda s: None)
    monkeypatch.setattr(adapters, "discover", lambda force=False: [dict(model="groq/vision", available=True)])
    monkeypatch.setattr(adapters.PACER, "wait_for_slot", lambda *a: None)
    monkeypatch.setenv("JUNCTION_MAX_RETRIES", "2")
    calls = {"n": 0}

    def always_429(*args, **kwargs):
        calls["n"] += 1
        raise providers.ProviderUnavailable("Groq is unavailable: upstream returned HTTP 429.")

    monkeypatch.setattr(adapters, "_call", always_429)
    with pytest.raises(providers.ProviderUnavailable, match="after 2 retries"):
        adapters.infer("groq/vision", b"png", "count")
    assert calls["n"] == 3


def test_non_retryable_404_not_retried(monkeypatch):
    sleeps = []
    monkeypatch.setattr(adapters.time, "sleep", lambda s: sleeps.append(s))
    monkeypatch.setattr(adapters, "discover", lambda force=False: [dict(model="gemini/m", available=True)])
    monkeypatch.setattr(adapters.PACER, "wait_for_slot", lambda *a: None)
    calls = {"n": 0}

    def not_found(*args, **kwargs):
        calls["n"] += 1
        raise providers.ProviderUnavailable("Gemini is unavailable: upstream returned HTTP 404.")

    monkeypatch.setattr(adapters, "_call", not_found)
    with pytest.raises(providers.ProviderUnavailable, match="HTTP 404"):
        adapters.infer("gemini/m", b"png", "count")
    assert calls["n"] == 1
    assert sleeps == []


def test_token_pacer_enforces_tpm_and_interval(monkeypatch):
    clock = {"now": 100.0}
    sleeps = []
    monkeypatch.setattr(adapters.time, "monotonic", lambda: clock["now"])

    def fake_sleep(sec):
        sleeps.append(sec)
        clock["now"] += sec

    monkeypatch.setattr(adapters.time, "sleep", fake_sleep)
    monkeypatch.setenv("JUNCTION_GROQ_TPM", "3000")
    monkeypatch.setenv("JUNCTION_GROQ_INTERVAL_S", "5")
    pacer = adapters.TokenPacer()
    pacer.wait_for_slot("groq", 2000)
    assert sleeps == []
    pacer.wait_for_slot("groq", 2000)
    # Must wait at least min_interval (5s), and because 2000+2000 > 3000 TPM it waits for the 60s window.
    assert any(s >= 50.0 for s in sleeps)


def test_discover_force_refresh(monkeypatch):
    monkeypatch.setattr(adapters, "_deadline", 0)
    monkeypatch.setattr(adapters, "_cached", [])
    calls = {"n": 0}

    def fake_probe(provider):
        calls["n"] += 1
        return [dict(model=f"{provider}/m", provider=provider, available=True, detail="ok")]

    monkeypatch.setattr(adapters, "_discover_provider", fake_probe)
    adapters.discover()
    adapters.discover()
    assert calls["n"] == 2
    adapters.discover(force=True)
    assert calls["n"] == 4


def test_discover_retries_transient_catalog_connection_failure(monkeypatch):
    monkeypatch.setattr(adapters.time, "sleep", lambda s: None)
    calls = {"n": 0}

    def flaky_catalog():
        calls["n"] += 1
        if calls["n"] == 1:
            raise providers.ProviderUnavailable("Gemini is unavailable: connection failed.")
        return ["vision-m"]

    monkeypatch.setitem(adapters._ADAPTERS, "gemini", (flaky_catalog, lambda *a: ("blue", 10)))
    res = adapters._discover_provider("gemini")
    assert calls["n"] == 2
    assert res[0]["available"] is True
    assert res[0]["model"] == "gemini/vision-m"
