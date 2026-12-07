"""Environment-backed, bounded configuration for source access and demo generation."""

from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True, slots=True)
class IngestionSettings:
    uci_metadata_url: str = os.getenv(
        "UCI_METADATA_URL",
        "https://archive.ics.uci.edu/dataset/498/incident%2Bmanagement%2Bprocess%2Benriched%2Bevent%2Blog",
    )
    github_repo: str = os.getenv("GITHUB_ITSM_REPO", "drapertoby/itsm-ticket-dataset")
    github_ref: str = os.getenv("GITHUB_ITSM_REF", "main")
    github_api_base: str = os.getenv("GITHUB_API_BASE", "https://api.github.com")
    github_raw_base: str = os.getenv("GITHUB_RAW_BASE", "https://raw.githubusercontent.com")
    hf_dataset_id: str = os.getenv("MENDELEY_HF_DATASET_ID", "tasksource/help-desk-tickets")
    hf_file: str = os.getenv("MENDELEY_HF_FILE", "issues.csv")
    hf_revision: str = os.getenv(
        "MENDELEY_HF_REVISION", "12a11c817ceb3de219d33a01e48cd2cc32a721c2"
    )
    default_read_limit: int = int(os.getenv("SOURCE_DEFAULT_READ_LIMIT", "1000"))
    max_read_limit: int = int(os.getenv("SOURCE_MAX_READ_LIMIT", "10000"))
    connect_timeout_seconds: float = float(os.getenv("SOURCE_TIMEOUT_SECONDS", "15"))
    retry_count: int = int(os.getenv("SOURCE_RETRY_COUNT", "2"))
    temp_data_dir: str = os.getenv("SOURCE_TEMP_DATA_DIR", "./data/samples/tmp")
    log_level: str = os.getenv("INGESTION_LOG_LEVEL", "INFO")
    synthetic_default_count: int = int(os.getenv("SYNTHETIC_DEFAULT_COUNT", "100"))
    synthetic_seed: int = int(os.getenv("SYNTHETIC_RANDOM_SEED", "42"))
    synthetic_as_of: str = os.getenv("SYNTHETIC_AS_OF", "2026-12-06T00:00:00+00:00")
    synthetic_event_delay_seconds: float = float(os.getenv("SYNTHETIC_EVENT_DELAY_SECONDS", "0"))


settings = IngestionSettings()
