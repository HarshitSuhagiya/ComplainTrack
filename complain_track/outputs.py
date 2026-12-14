"""Safe, deterministic persistence for per-document artifacts and the batch CSV."""

from __future__ import annotations

import csv
import hashlib
import json
import logging
import re
from collections.abc import Iterable
from pathlib import Path

from pydantic import BaseModel

from complain_track.config import Paths
from complain_track.models import DocumentResult

logger = logging.getLogger(__name__)
CSV_FIELDS = list(DocumentResult.model_fields)


def artifact_stem(source_name: str) -> str:
    """CREATE A SAFE OUTPUT NAME WITH A DIGEST TO AVOID FILENAME COLLISIONS."""
    # KEEP THE READABLE PART FILESYSTEM-SAFE, THEN ADD A DIGEST FOR UNIQUENESS.
    stem = Path(source_name).stem
    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", stem).strip("._") or "document"
    digest = hashlib.sha256(source_name.encode("utf-8")).hexdigest()[:8]
    return f"{safe[:80]}_{digest}"


def _atomic_write(path: Path, content: str) -> None:
    """Write to a temporary sibling and replace the destination only after the write completes."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(content, encoding="utf-8", newline="\n")
    temporary.replace(path)


def write_json(path: Path, value: BaseModel) -> None:
    """Serialize a Pydantic model as indented JSON."""
    _atomic_write(path, value.model_dump_json(indent=2))


def write_email(path: Path, subject: str, body: str) -> None:
    """Save an email draft as Markdown for a human to review."""
    _atomic_write(path, f"# {subject}\n\n{body.strip()}\n")


def write_summary(path: Path, summary: BaseModel) -> None:
    """Write each internal summary field under a consistent Markdown heading."""
    data = summary.model_dump()
    content = (
        "# Internal Case Summary\n\n"
        + "\n\n".join(
            f"## {label}\n{data[key]}"
            for key, label in [
                ("case_overview", "Case overview"),
                ("key_issue", "Key issue"),
                ("action_taken", "Action taken"),
                ("current_status", "Current status"),
                ("recommended_next_action", "Recommended next action"),
            ]
        )
        + "\n"
    )
    _atomic_write(path, content)


def write_error(path: Path, source_file: str, error: str) -> None:
    """Persist a concise error record without including source document contents."""
    _atomic_write(path, json.dumps({"source_file": source_file, "error": error}, indent=2))


def write_report(paths: Paths, results: Iterable[DocumentResult]) -> Path:
    """Write one consolidated CSV row per supported input and return the report path."""
    report_path = paths.output_dir / "final_report.csv"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = report_path.with_suffix(".csv.tmp")
    # UTF-8 with BOM improves compatibility when opening the report directly in Excel.
    with temporary.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=CSV_FIELDS, extrasaction="ignore")
        writer.writeheader()
        # CSV is flat, so convert any nested values into JSON text before writing a row.
        for result in results:
            row = result.model_dump()
            for key, value in row.items():
                if isinstance(value, (dict, list)):
                    row[key] = json.dumps(value, ensure_ascii=False)
            writer.writerow(row)
    temporary.replace(report_path)
    logger.info("Wrote batch report: %s", report_path)
    return report_path
