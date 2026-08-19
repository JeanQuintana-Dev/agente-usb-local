from __future__ import annotations

from agent_usb.database import KnowledgeDatabase
from agent_usb.ingest import DocumentImporter, chunk_text


def test_import_text_copies_and_indexes(app_paths, tmp_path):
    database = KnowledgeDatabase(app_paths.database)
    database.initialize()
    importer = DocumentImporter(app_paths, database, max_chunk_characters=500)
    source = tmp_path / "informe.txt"
    source.write_text("Este es un informe sobre atención primaria en salud.", encoding="utf-8")

    first = importer.import_file(source)
    second = importer.import_file(source)

    assert first.created is True
    assert second.created is False
    assert first.stored_path.is_file()
    assert database.search("atención primaria")[0]["title"] == "informe.txt"


def test_chunk_text_respects_size():
    text = " ".join(f"palabra{i}" for i in range(500))
    chunks = chunk_text(text, max_characters=500, overlap=50)
    assert len(chunks) > 1
    assert all(len(chunk) <= 500 for chunk in chunks)
