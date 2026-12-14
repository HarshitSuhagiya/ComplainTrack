"""APPLICATION CONFIGURATION LOADED FROM ENVIRONMENT AND AN OPTIONAL LOCAL .ENV FILE."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    """IMMUTABLE RUNTIME OPTIONS SHARED BY THE PROVIDER CLIENT AND BATCH WORKFLOW."""

    provider: str
    model: str
    temperature: float
    max_output_tokens: int
    max_document_chars: int
    max_workers: int
    log_level: str

    @classmethod
    def from_env(cls, *, provider: str | None = None, model: str | None = None) -> Settings:
        """LOAD SETTINGS FROM CLI OVERRIDES, ENVIRONMENT VARIABLES, AND CONFIG.JSON."""

        # Load a project-local .env while preserving variables already set by the shell.
        project_root = Path(__file__).resolve().parent.parent
        load_dotenv(project_root / ".env")

        # Provider model defaults stay in one JSON file for changes without code edits.
        try:
            config_path = Path(os.getenv("COMPLAIN_TRACK_CONFIG", project_root / "config.json"))
            with config_path.open(encoding="utf-8") as f:
                config = json.load(f)
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError(f"Could not load valid model settings from {config_path}") from exc

        # CLI SELECTION WINS OVER ENVIRONMENT SELECTION, WHICH WINS OVER config.json'S DEFAULT.
        selected_provider = (
            (provider or os.getenv("LLM_PROVIDER") or config.get("provider", "gemini"))
            .strip()
            .lower()
        )

        # CHECK PROVIDE MATCH
        if selected_provider not in {"openai", "gemini"}:
            raise ValueError("Configured provider must be 'openai' or 'gemini'.")

        # VALIDATE THAT THE SELECTED PROVIDER HAS A CORRESPONDING MODEL CONFIGURATION BLOCK.
        provider_config = config.get(selected_provider)
        if not isinstance(provider_config, dict):
            raise ValueError(f"config.json must define a '{selected_provider}' object.")

        # A CLI MODEL OVERRIDE HAS HIGHEST PRIORITY; THEN USE ITS ENVIRONMENT/CONFIG DEFAULT.
        selected_model = model or os.getenv(
            "OPENAI_MODEL" if selected_provider == "openai" else "GEMINI_MODEL",
            provider_config.get("model", ""),
        )
        # CHECK PROVIDFR CAN NOT BE NULL
        if not selected_model:
            raise ValueError(f"A model must be configured for {selected_provider} in config.json.")

        # FAIL BEFORE CREATING A CLIENT IF ITS CREDENTIAL IS MISSING.
        key_name = "OPENAI_API_KEY" if selected_provider == "openai" else "GOOGLE_API_KEY"
        if not os.getenv(key_name):
            raise ValueError(f"{key_name} is required when provider is {selected_provider}.")

        # PARSE NUMERIC CONFIGURATION TOGETHER TO PROVIDE A SINGLE ACTIONABLE ERROR MESSAGE.
        try:
            temperature = float(
                os.getenv("LLM_TEMPERATURE", str(provider_config.get("temperature", 0)))
            )
            max_output_tokens = int(
                os.getenv(
                    "MAX_OUTPUT_TOKENS",
                    str(
                        provider_config.get(
                            "max_tokens", provider_config.get("max_output_tokens", 2048)
                        )
                    ),
                )
            )
            max_chars = int(os.getenv("MAX_DOCUMENT_CHARS", "40000"))
            workers = int(os.getenv("MAX_WORKERS", "2"))
        except ValueError as exc:
            raise ValueError(
                "LLM_TEMPERATURE, MAX_OUTPUT_TOKENS, MAX_DOCUMENT_CHARS, and "
                "MAX_WORKERS must be numeric."
            ) from exc

        # CATCH INVALID RANGES BEFORE PASSING SETTINGS TO A PROVIDER OR THREAD POOL.
        if not 0 <= temperature <= 2:
            raise ValueError("LLM_TEMPERATURE must be between 0 and 2.")
        if max_output_tokens < 1 or max_chars < 1000 or workers < 1:
            raise ValueError(
                "MAX_OUTPUT_TOKENS and MAX_WORKERS must be at least 1, "
                "and MAX_DOCUMENT_CHARS must be at least 1000."
            )

        return cls(
            provider=selected_provider,
            model=selected_model,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
            max_document_chars=max_chars,
            max_workers=workers,
            log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
        )


@dataclass(frozen=True)
class Paths:
    """INPUT/OUTPUT ROOTS WITH PROPERTIES FOR EACH STANDARD ARTIFACT DIRECTORY."""

    input_dir: Path
    output_dir: Path

    @property
    def structured_dir(self) -> Path:
        """FOLDER CONTAINING STRUCTURED EXTRACTION JSON FILES."""
        return self.output_dir / "structured_data"

    @property
    def emails_dir(self) -> Path:
        """FOLDER CONTAINING GENERATED CUSTOMER EMAIL DRAFTS."""
        return self.output_dir / "customer_emails"

    @property
    def summaries_dir(self) -> Path:
        """FOLDER CONTAINING INTERNAL CASE SUMMARIES."""
        return self.output_dir / "case_summaries"

    @property
    def errors_dir(self) -> Path:
        """FOLDER CONTAINING SAFE PER-FILE OR PER-TASK ERROR RECORDS."""
        return self.output_dir / "errors"

    @property
    def logs_dir(self) -> Path:
        """FOLDER CONTAINING THE ROTATING APPLICATION LOG."""
        return self.output_dir / "logs"
