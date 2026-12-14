"""Batch orchestration: ingest, extract, then generate email and summary concurrently."""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from complain_track.config import Paths, Settings
from complain_track.docs_process import process_document
from complain_track.ingestion import discover_documents
from complain_track.llm_client import ComplainTasks
from complain_track.models import DocumentResult
from complain_track.outputs import write_report

logger = logging.getLogger(__name__)

def run_batch(paths: Paths, settings: Settings, tasks: ComplainTasks) -> list[DocumentResult]:
    """Discover the batch, process documents in stable order, and write the final CSV."""
    paths.output_dir.mkdir(parents=True, exist_ok=True)

    # FETCH DOCUMENTS PATH FROM INPUT FOLDER
    documents = discover_documents(paths.input_dir)
    logger.info("Found %d supported document(s) in %s", len(documents), paths.input_dir)

    # Process separate documents concurrently; executor.map preserves report/discovery order.
    with ThreadPoolExecutor(max_workers=settings.max_workers) as executor:
        results = list(
            executor.map(
                lambda path: process_document(path, paths, settings, tasks), documents
            )
        )
    write_report(paths, results)
    
    succeeded = sum(result.processing_status == "success" for result in results)
    failed = sum(result.processing_status == "failed" for result in results)
    partial = sum(result.processing_status == "partial" for result in results)

    logger.info("Batch complete: %d success, %d partial, %d failed", succeeded, partial, failed)
    return results

