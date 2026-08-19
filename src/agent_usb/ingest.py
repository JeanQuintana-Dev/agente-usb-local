from __future__ import annotations

import csv
import hashlib
import mimetypes
import re
import shutil
from dataclasses import dataclass
from pathlib import Path

from .database import KnowledgeDatabase
from .paths import AppPaths

SUPPORTED_EXTENSIONS = {
    ".txt",
    ".md",
    ".csv",
    ".pdf",
    ".docx",
    ".xlsx",
    ".xlsm",
    ".png",
    ".jpg",
    ".jpeg",
    ".tif",
    ".tiff",
    ".bmp",
}


@dataclass(frozen=True)
class ImportResult:
    document_id: int
    title: str
    stored_path: Path
    chunk_count: int
    created: bool


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _read_text(path: Path) -> str:
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
    raise ValueError("No se pudo determinar la codificación del archivo de texto.")


def _extract_csv(path: Path) -> str:
    raw = _read_text(path)
    sample = raw[:4096]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    rows = csv.reader(raw.splitlines(), dialect)
    return "\n".join(" | ".join(cell.strip() for cell in row) for row in rows)


def _extract_pdf(path: Path) -> str:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    pages = []
    for number, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        if text:
            pages.append(f"[Página {number}]\n{text}")
    return "\n\n".join(pages)


def _extract_docx(path: Path) -> str:
    from docx import Document

    document = Document(str(path))
    parts = [paragraph.text.strip() for paragraph in document.paragraphs if paragraph.text.strip()]
    for table in document.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells]
            if any(cells):
                parts.append(" | ".join(cells))
    return "\n".join(parts)


def _extract_xlsx(path: Path) -> str:
    from openpyxl import load_workbook

    workbook = load_workbook(path, read_only=True, data_only=True)
    parts: list[str] = []
    try:
        for sheet in workbook.worksheets:
            parts.append(f"[Hoja: {sheet.title}]")
            for row in sheet.iter_rows(values_only=True):
                values = ["" if value is None else str(value).strip() for value in row]
                while values and not values[-1]:
                    values.pop()
                if any(values):
                    parts.append(" | ".join(values))
    finally:
        workbook.close()
    return "\n".join(parts)


def _extract_image(path: Path, paths: AppPaths) -> str:
    import pytesseract
    from PIL import Image

    executable = paths.runtime / "tesseract" / "tesseract.exe"
    if not executable.exists():
        raise RuntimeError("El OCR requiere runtime/tesseract/tesseract.exe y el idioma español.")
    pytesseract.pytesseract.tesseract_cmd = str(executable)
    with Image.open(path) as image:
        return pytesseract.image_to_string(image, lang="spa+eng").strip()


def extract_text(path: Path, paths: AppPaths) -> str:
    extension = path.suffix.casefold()
    if extension in {".txt", ".md"}:
        text = _read_text(path)
    elif extension == ".csv":
        text = _extract_csv(path)
    elif extension == ".pdf":
        text = _extract_pdf(path)
    elif extension == ".docx":
        text = _extract_docx(path)
    elif extension in {".xlsx", ".xlsm"}:
        text = _extract_xlsx(path)
    elif extension in {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp"}:
        text = _extract_image(path, paths)
    else:
        raise ValueError(f"Formato no compatible: {extension or 'sin extensión'}")
    text = text.replace("\x00", " ").strip()
    if not text:
        raise ValueError("El archivo no contiene texto extraíble.")
    return text


def chunk_text(text: str, max_characters: int = 2400, overlap: int = 250) -> list[str]:
    max_characters = max(400, max_characters)
    overlap = max(0, min(overlap, max_characters // 3))
    paragraphs = [part.strip() for part in re.split(r"\n\s*\n", text) if part.strip()]
    if not paragraphs:
        paragraphs = [text.strip()]

    chunks: list[str] = []
    current = ""
    for paragraph in paragraphs:
        remaining = paragraph
        while remaining:
            available = max_characters - len(current) - (2 if current else 0)
            if len(remaining) <= available:
                current = f"{current}\n\n{remaining}".strip()
                remaining = ""
                continue

            if current:
                chunks.append(current)
                current = current[-overlap:] if overlap else ""
                continue

            split_at = remaining.rfind(" ", 0, max_characters)
            if split_at < max_characters // 2:
                split_at = max_characters
            chunks.append(remaining[:split_at].strip())
            remaining = remaining[max(1, split_at - overlap) :].strip()

    if current:
        chunks.append(current)
    return [chunk for chunk in chunks if chunk]


def _safe_filename(name: str) -> str:
    cleaned = re.sub(r"[^\w.() -]+", "_", name, flags=re.UNICODE).strip(" .")
    return cleaned[:160] or "documento"


class DocumentImporter:
    def __init__(
        self,
        paths: AppPaths,
        database: KnowledgeDatabase,
        max_chunk_characters: int = 2400,
    ):
        self.paths = paths
        self.database = database
        self.max_chunk_characters = max_chunk_characters

    def import_file(self, source: Path) -> ImportResult:
        source = source.expanduser().resolve()
        if not source.is_file():
            raise FileNotFoundError("No se encontró el archivo seleccionado.")
        if source.suffix.casefold() not in SUPPORTED_EXTENSIONS:
            raise ValueError(f"Formato no compatible: {source.suffix}")

        digest = sha256_file(source)
        stored_name = f"{digest[:12]}_{_safe_filename(source.name)}"
        destination = self.paths.documents / stored_name
        if not destination.exists():
            shutil.copy2(source, destination)

        text = extract_text(destination, self.paths)
        chunks = chunk_text(text, max_characters=self.max_chunk_characters)
        relative_path = destination.relative_to(self.paths.root).as_posix()
        mime_type = mimetypes.guess_type(destination.name)[0] or "application/octet-stream"
        document_id, created = self.database.add_document(
            path=relative_path,
            title=source.name,
            sha256=digest,
            mime_type=mime_type,
            chunks=chunks,
        )
        return ImportResult(
            document_id=document_id,
            title=source.name,
            stored_path=destination,
            chunk_count=len(chunks),
            created=created,
        )
