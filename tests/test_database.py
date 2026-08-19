from __future__ import annotations

from agent_usb.database import KnowledgeDatabase


def test_document_search_and_graph(app_paths):
    database = KnowledgeDatabase(app_paths.database)
    database.initialize()
    document_id, created = database.add_document(
        path="data/documents/bolivar.txt",
        title="Red de Bolívar.txt",
        sha256="a" * 64,
        mime_type="text/plain",
        chunks=["La red de servicios de salud funciona en Bolívar y Cartagena."],
    )

    assert created is True
    assert database.search("servicios Bolívar")[0]["document_id"] == document_id
    assert database.get_document(document_id)["title"] == "Red de Bolívar.txt"

    source = database.upsert_entity(kind="departamento", label="Bolívar")
    target = database.upsert_entity(kind="municipio", label="Cartagena")
    relation = database.add_relation(source, target, "contiene")
    assert relation > 0
    assert database.relations_for(source)[0]["target_label"] == "Cartagena"


def test_conversation_is_persisted(app_paths):
    database = KnowledgeDatabase(app_paths.database)
    database.initialize()
    conversation_id = database.create_conversation("Prueba")
    database.add_message(conversation_id, "user", "Hola")
    database.add_message(conversation_id, "assistant", "Hola, ¿cómo estás?")

    messages = database.get_messages(conversation_id)
    assert [message["role"] for message in messages] == ["user", "assistant"]
