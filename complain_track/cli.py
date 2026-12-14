"""Command-line entry point."""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from complain_track.config import Paths, Settings
from complain_track.llm_client import ComplaintTasks, create_chat_model
from complain_track.logging_config import configure_logging
from complain_track.workflow import run_batch


def main() -> int:
    """INITIALIZE CONFIGURATION AND SERVICES, RUN THE BATCH, AND RETURN A SHELL EXIT CODE."""
    args = build_parser().parse_args()
    try:
        # Validate configuration before creating clients or touching input files.
        settings = Settings.from_env(provider=args.provider, model=args.model)

        # SET PATH FROM ARGUMENTS
        paths = Paths(input_dir=args.input, output_dir=args.output)

        # SET LOGGERS
        configure_logging(paths.logs_dir, settings.log_level)

        # Keep client construction and batch orchestration separate from CLI argument handling.
        tasks = ComplaintTasks(create_chat_model(settings))
        results = run_batch(paths, settings, tasks)

    # Report setup/input errors concisely; preserve tracebacks for unexpected failures.
    except (ValueError, FileNotFoundError, NotADirectoryError) as exc:
        logging.getLogger(__name__).error("Cannot start batch: %s", exc)
        return 2
    except Exception:
        logging.getLogger(__name__).exception("Batch failed unexpectedly")
        return 2

    # A partially successful batch is useful; fail only when every discovered file failed.
    return 1 if results and all(result.processing_status == "failed" for result in results) else 0


""" SET NAME, DESCRIPTION AND INPUT TYPES"""


def build_parser() -> argparse.ArgumentParser:
    """Declare CLI options for selecting input/output folders and LLM settings."""
    parser = argparse.ArgumentParser(
        prog="complain-track",
        description="Extract and process complaint documents from a local directory.",
    )
    parser.add_argument(
        "--input", type=Path, default=Path("data"), help="Input folder (default: data/)"
    )
    parser.add_argument(
        "--output", type=Path, default=Path("output"), help="Output folder (default: output/)"
    )
    parser.add_argument("--provider", choices=("openai", "gemini"), help="Override LLM_PROVIDER")
    parser.add_argument("--model", help="Override the configured model name")
    return parser
