from __future__ import annotations

from agent_usb.model import LlamaClient, ModelManager
from agent_usb.settings import AgentRules, ModelSpec, Settings


def make_settings() -> Settings:
    rules = AgentRules(
        name="Test",
        language="es",
        system_prompt="Prueba",
        max_context_chunks=6,
        max_chunk_characters=2400,
        conversation_history_messages=12,
        cite_sources=True,
        offline_only=True,
    )
    models = tuple(
        ModelSpec(tier=tier, id=tier, label=tier, filename=f"{tier}.gguf", url="")
        for tier in ("light", "standard", "full")
    )
    return Settings(
        rules=rules,
        models=models,
        light_below_gb=8,
        full_from_gb=16,
        context_size=4096,
        port=8088,
    )


def test_model_selection_uses_available_tier(app_paths):
    for name in ("light.gguf", "standard.gguf", "full.gguf"):
        (app_paths.models / name).write_bytes(b"model")
    manager = ModelManager(app_paths, make_settings())

    assert manager.select_model(memory_gb=4).spec.tier == "light"
    assert manager.select_model(memory_gb=12).spec.tier == "standard"
    assert manager.select_model(memory_gb=32).spec.tier == "full"


def test_client_rejects_external_host():
    try:
        LlamaClient("https://example.com")
    except ValueError as exc:
        assert "localhost" in str(exc)
    else:
        raise AssertionError("Un host externo no debe ser aceptado")
