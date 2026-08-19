from __future__ import annotations

from agent_usb.agent import LocalKnowledgeAgent
from agent_usb.database import KnowledgeDatabase
from agent_usb.settings import AgentRules, Settings


class FakeClient:
    def chat(self, messages, **_kwargs):
        assert any("CONTEXTO DOCUMENTAL" in item["content"] for item in messages)
        return "La atención está documentada."


def test_agent_answers_with_source(app_paths):
    database = KnowledgeDatabase(app_paths.database)
    database.initialize()
    database.add_document(
        path="data/documents/aps.txt",
        title="APS.txt",
        sha256="b" * 64,
        mime_type="text/plain",
        chunks=["La atención primaria fortalece la gestión del riesgo."],
    )
    rules = AgentRules(
        name="Test",
        language="es",
        system_prompt="Responde en español.",
        max_context_chunks=6,
        max_chunk_characters=2400,
        conversation_history_messages=12,
        cite_sources=True,
        offline_only=True,
    )
    settings = Settings(
        rules=rules,
        models=(),
        light_below_gb=8,
        full_from_gb=16,
        context_size=4096,
        port=8088,
    )
    agent = LocalKnowledgeAgent(database, settings, FakeClient())
    conversation_id = agent.new_conversation("¿Qué fortalece la atención primaria?")
    answer = agent.answer(conversation_id, "¿Qué fortalece la atención primaria?")

    assert "[Fuente: APS.txt]" in answer.text
    assert answer.sources[0]["title"] == "APS.txt"
