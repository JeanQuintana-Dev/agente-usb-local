from __future__ import annotations

import json
import re
import sqlite3
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


class KnowledgeDatabase:
    def __init__(self, path: Path):
        self.path = path

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=30)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA journal_mode = DELETE")
        connection.execute("PRAGMA synchronous = FULL")
        return connection

    def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript(
                """
                CREATE TABLE IF NOT EXISTS documents (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    path TEXT NOT NULL,
                    title TEXT NOT NULL,
                    sha256 TEXT NOT NULL UNIQUE,
                    mime_type TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS chunks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
                    ordinal INTEGER NOT NULL,
                    content TEXT NOT NULL,
                    UNIQUE(document_id, ordinal)
                );

                CREATE VIRTUAL TABLE IF NOT EXISTS chunk_fts USING fts5(
                    content,
                    document_id UNINDEXED,
                    chunk_id UNINDEXED,
                    tokenize='unicode61 remove_diacritics 2'
                );

                CREATE TABLE IF NOT EXISTS conversations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    conversation_id INTEGER NOT NULL
                        REFERENCES conversations(id) ON DELETE CASCADE,
                    role TEXT NOT NULL CHECK(role IN ('user', 'assistant', 'system')),
                    content TEXT NOT NULL,
                    sources_json TEXT NOT NULL DEFAULT '[]',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS notes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    body TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS entities (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    kind TEXT NOT NULL,
                    label TEXT NOT NULL,
                    normalized_label TEXT NOT NULL,
                    metadata_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL,
                    UNIQUE(kind, normalized_label)
                );

                CREATE TABLE IF NOT EXISTS relations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source_id INTEGER NOT NULL REFERENCES entities(id) ON DELETE CASCADE,
                    target_id INTEGER NOT NULL REFERENCES entities(id) ON DELETE CASCADE,
                    relation TEXT NOT NULL,
                    metadata_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL,
                    UNIQUE(source_id, target_id, relation)
                );

                CREATE INDEX IF NOT EXISTS idx_chunks_document ON chunks(document_id);
                CREATE INDEX IF NOT EXISTS idx_messages_conversation ON messages(conversation_id);
                CREATE INDEX IF NOT EXISTS idx_relations_source ON relations(source_id);
                CREATE INDEX IF NOT EXISTS idx_relations_target ON relations(target_id);
                """
            )

    def add_document(
        self,
        *,
        path: str,
        title: str,
        sha256: str,
        mime_type: str,
        chunks: Iterable[str],
    ) -> tuple[int, bool]:
        with self.connect() as db:
            existing = db.execute("SELECT id FROM documents WHERE sha256 = ?", (sha256,)).fetchone()
            if existing:
                return int(existing["id"]), False

            cursor = db.execute(
                """
                INSERT INTO documents(path, title, sha256, mime_type, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (path, title, sha256, mime_type, utc_now()),
            )
            document_id = int(cursor.lastrowid)
            for ordinal, content in enumerate(chunks):
                chunk_cursor = db.execute(
                    "INSERT INTO chunks(document_id, ordinal, content) VALUES (?, ?, ?)",
                    (document_id, ordinal, content),
                )
                db.execute(
                    "INSERT INTO chunk_fts(content, document_id, chunk_id) VALUES (?, ?, ?)",
                    (content, document_id, int(chunk_cursor.lastrowid)),
                )
            self.upsert_entity(
                kind="documento",
                label=title,
                metadata={"document_id": document_id, "path": path},
                connection=db,
            )
            return document_id, True

    def list_documents(self) -> list[dict[str, Any]]:
        with self.connect() as db:
            rows = db.execute(
                """
                SELECT d.*, COUNT(c.id) AS chunk_count
                FROM documents d
                LEFT JOIN chunks c ON c.document_id = d.id
                GROUP BY d.id
                ORDER BY d.created_at DESC
                """
            ).fetchall()
        return [dict(row) for row in rows]

    def get_document(self, document_id: int) -> dict[str, Any] | None:
        with self.connect() as db:
            document = db.execute("SELECT * FROM documents WHERE id = ?", (document_id,)).fetchone()
            if not document:
                return None
            chunks = db.execute(
                "SELECT ordinal, content FROM chunks WHERE document_id = ? ORDER BY ordinal",
                (document_id,),
            ).fetchall()
        result = dict(document)
        result["content"] = "\n\n".join(row["content"] for row in chunks)
        return result

    def search(self, query: str, limit: int = 6) -> list[dict[str, Any]]:
        tokens = re.findall(r"[\wáéíóúüñÁÉÍÓÚÜÑ]{2,}", query, flags=re.UNICODE)[:16]
        if not tokens:
            return []
        fts_query = " OR ".join(f'"{token.replace(chr(34), "")}"' for token in tokens)
        with self.connect() as db:
            rows = db.execute(
                """
                SELECT
                    c.id AS chunk_id,
                    c.content,
                    d.id AS document_id,
                    d.title,
                    d.path,
                    bm25(chunk_fts) AS score
                FROM chunk_fts
                JOIN chunks c ON c.id = CAST(chunk_fts.chunk_id AS INTEGER)
                JOIN documents d ON d.id = c.document_id
                WHERE chunk_fts MATCH ?
                ORDER BY score
                LIMIT ?
                """,
                (fts_query, max(1, min(limit, 20))),
            ).fetchall()
        return [dict(row) for row in rows]

    def create_conversation(self, title: str) -> int:
        now = utc_now()
        with self.connect() as db:
            cursor = db.execute(
                "INSERT INTO conversations(title, created_at, updated_at) VALUES (?, ?, ?)",
                (title.strip() or "Nueva conversación", now, now),
            )
            return int(cursor.lastrowid)

    def add_message(
        self,
        conversation_id: int,
        role: str,
        content: str,
        sources: list[dict[str, Any]] | None = None,
    ) -> int:
        if role not in {"user", "assistant", "system"}:
            raise ValueError("Rol de mensaje no permitido.")
        now = utc_now()
        with self.connect() as db:
            cursor = db.execute(
                """
                INSERT INTO messages(conversation_id, role, content, sources_json, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (conversation_id, role, content, json.dumps(sources or []), now),
            )
            db.execute(
                "UPDATE conversations SET updated_at = ? WHERE id = ?",
                (now, conversation_id),
            )
            return int(cursor.lastrowid)

    def get_messages(self, conversation_id: int, limit: int = 50) -> list[dict[str, Any]]:
        with self.connect() as db:
            rows = db.execute(
                """
                SELECT * FROM (
                    SELECT * FROM messages
                    WHERE conversation_id = ?
                    ORDER BY id DESC LIMIT ?
                ) ORDER BY id
                """,
                (conversation_id, max(1, limit)),
            ).fetchall()
        messages = []
        for row in rows:
            item = dict(row)
            item["sources"] = json.loads(item.pop("sources_json"))
            messages.append(item)
        return messages

    def list_conversations(self, limit: int = 100) -> list[dict[str, Any]]:
        with self.connect() as db:
            rows = db.execute(
                "SELECT * FROM conversations ORDER BY updated_at DESC LIMIT ?",
                (max(1, limit),),
            ).fetchall()
        return [dict(row) for row in rows]

    def add_note(self, title: str, body: str) -> int:
        with self.connect() as db:
            cursor = db.execute(
                "INSERT INTO notes(title, body, created_at) VALUES (?, ?, ?)",
                (title.strip() or "Nota", body.strip(), utc_now()),
            )
            return int(cursor.lastrowid)

    def list_notes(self, limit: int = 100) -> list[dict[str, Any]]:
        with self.connect() as db:
            rows = db.execute(
                "SELECT * FROM notes ORDER BY created_at DESC LIMIT ?", (max(1, limit),)
            ).fetchall()
        return [dict(row) for row in rows]

    def upsert_entity(
        self,
        *,
        kind: str,
        label: str,
        metadata: dict[str, Any] | None = None,
        connection: sqlite3.Connection | None = None,
    ) -> int:
        normalized = " ".join(label.casefold().split())
        if not normalized:
            raise ValueError("La entidad necesita una etiqueta.")

        def execute(db: sqlite3.Connection) -> int:
            db.execute(
                """
                INSERT INTO entities(kind, label, normalized_label, metadata_json, created_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(kind, normalized_label) DO UPDATE SET
                    label = excluded.label,
                    metadata_json = excluded.metadata_json
                """,
                (
                    kind.strip() or "concepto",
                    label.strip(),
                    normalized,
                    json.dumps(metadata or {}),
                    utc_now(),
                ),
            )
            row = db.execute(
                "SELECT id FROM entities WHERE kind = ? AND normalized_label = ?",
                (kind.strip() or "concepto", normalized),
            ).fetchone()
            return int(row["id"])

        if connection is not None:
            return execute(connection)
        with self.connect() as db:
            return execute(db)

    def add_relation(
        self,
        source_id: int,
        target_id: int,
        relation: str,
        metadata: dict[str, Any] | None = None,
    ) -> int:
        relation = relation.strip()
        if not relation:
            raise ValueError("La relación no puede estar vacía.")
        with self.connect() as db:
            db.execute(
                """
                INSERT INTO relations(source_id, target_id, relation, metadata_json, created_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(source_id, target_id, relation) DO UPDATE SET
                    metadata_json = excluded.metadata_json
                """,
                (source_id, target_id, relation, json.dumps(metadata or {}), utc_now()),
            )
            row = db.execute(
                """
                SELECT id FROM relations
                WHERE source_id = ? AND target_id = ? AND relation = ?
                """,
                (source_id, target_id, relation),
            ).fetchone()
            return int(row["id"])

    def relations_for(self, entity_id: int) -> list[dict[str, Any]]:
        with self.connect() as db:
            rows = db.execute(
                """
                SELECT
                    r.id,
                    r.relation,
                    r.metadata_json,
                    s.id AS source_id,
                    s.label AS source_label,
                    s.kind AS source_kind,
                    t.id AS target_id,
                    t.label AS target_label,
                    t.kind AS target_kind
                FROM relations r
                JOIN entities s ON s.id = r.source_id
                JOIN entities t ON t.id = r.target_id
                WHERE r.source_id = ? OR r.target_id = ?
                ORDER BY r.id DESC
                """,
                (entity_id, entity_id),
            ).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            item["metadata"] = json.loads(item.pop("metadata_json"))
            result.append(item)
        return result
