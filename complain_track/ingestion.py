"""DISCOVER AND EXTRACT TEXT FROM LOCAL BUSINESS DOCUMENTS."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

from docx import Document as DocxDocument
from pypdf import PdfReader

logger = logging.getLogger(__name__)
SUPPORTED_EXTENSIONS = {".txt", ".pdf", ".docx"}


@dataclass(frozen=True)
class DocumentText:
    """EXTRACTED DOCUMENT TEXT AND METADATA NEEDED BY DOWNSTREAM WORKFLOW STEPS."""

    path: Path
    text: str
    truncated: bool = False


def extract_text(path: Path, max_chars: int) -> DocumentText:
    """EXTRACT TEXT FROM ONE SUPPORTED FILE, NORMALIZE IT, AND APPLY THE CONFIGURED CAP."""
    suffix = path.suffix.lower()

    # TXT USES UTF-8 FIRST, THEN WINDOWS-1252 FOR OLDER TEXT DOCUMENTS.
    if suffix == ".txt":
        try:
            text = path.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError:
            text = path.read_text(encoding="cp1252")
    # pypdf EXTRACTS EMBEDDED TEXT; IT DOES NOT PERFORM OCR ON SCANNED PAGE IMAGES.

    elif suffix == ".pdf":
        reader = PdfReader(str(path))
        text = "\n\n".join(page.extract_text() or "" for page in reader.pages)
    # INCLUDE TABLE CELLS BECAUSE MANY CUSTOMER FORMS STORE FIELDS IN TABLES.

    elif suffix == ".docx":
        document = DocxDocument(str(path))
        blocks = [paragraph.text for paragraph in document.paragraphs if paragraph.text.strip()]
        for table in document.tables:
            blocks.extend(" | ".join(cell.text for cell in row.cells) for row in table.rows)
        text = "\n".join(blocks)
    else:
        raise ValueError(f"Unsupported file extension: {suffix}")

    # REMOVE NULL BYTES AND LINE-EDGE WHITESPACE WHILE PRESERVING PARAGRAPH BOUNDARIES.
    normalized = "\n".join(line.strip() for line in text.replace("\x00", "").splitlines()).strip()
    if not normalized:
        raise ValueError("No readable text found. Scanned or image-only PDFs are not supported.")

    # LIMIT PROMPT SIZE FOR PREDICTABLE COST/CONTEXT USAGE AND MAKE TRUNCATION OBSERVABLE.
    truncated = len(normalized) > max_chars
    if truncated:
        normalized = normalized[:max_chars]
        logger.warning("Document text truncated at %s characters: %s", max_chars, path.name)
    return DocumentText(path=path, text=normalized, truncated=truncated)


def discover_documents(input_dir: Path) -> list[Path]:
    """RETURN SUPPORTED FILES DIRECTLY INSIDE THE INPUT FOLDER IN STABLE NAME ORDER."""

    # VALIDATE THE FOLDER BEFORE ENUMERATION SO PATH MISTAKES BECOME CLEAR STARTUP ERRORS.
    if not input_dir.exists():
        raise FileNotFoundError(f"Input directory does not exist: {input_dir}")

    if not input_dir.is_dir():
        raise NotADirectoryError(f"Input path is not a directory: {input_dir}")

    # KEEP DISCOVERY LIMITED TO SUPPORTED FORMATS AND SORT FOR REPEATABLE BATCH RUNS.
    paths = sorted(
        (
            path
            for path in input_dir.iterdir()
            if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS
        ),
        key=lambda path: path.name.casefold(),
    )
    # LOG IGNORED FILES SO USERS CAN TELL WHY A FILE WAS NOT INCLUDED IN THE BATCH.
    for path in input_dir.iterdir():
        if path.is_file() and path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            logger.info("Skipping unsupported file: %s", path.name)
    return paths
