"""Construct configured readers from the single ingestion settings object."""

from ingestion.settings import IngestionSettings, settings
from ingestion.sources.github_itsm import GitHubITSMSource
from ingestion.sources.mendeley_hf import MendeleyHFSource
from ingestion.sources.uci import UCIIncidentSource


def build_uci_source(config: IngestionSettings = settings) -> UCIIncidentSource:
    return UCIIncidentSource(
        url=config.uci_metadata_url,
        timeout=config.connect_timeout_seconds,
    )


def build_github_source(config: IngestionSettings = settings) -> GitHubITSMSource:
    return GitHubITSMSource(
        repo=config.github_repo,
        ref=config.github_ref,
        api_base=config.github_api_base,
        raw_base=config.github_raw_base,
        default_limit=config.default_read_limit,
        max_records=config.max_read_limit,
        timeout=config.connect_timeout_seconds,
        retries=config.retry_count,
    )


def build_mendeley_source(config: IngestionSettings = settings) -> MendeleyHFSource:
    return MendeleyHFSource(
        dataset_id=config.hf_dataset_id,
        filename=config.hf_file,
        revision=config.hf_revision,
        default_limit=config.default_read_limit,
        max_records=config.max_read_limit,
    )
