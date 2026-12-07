"""Bounded, source-specific readers for public research datasets."""

from ingestion.sources.github_itsm import GitHubITSMSource
from ingestion.sources.mendeley_hf import MendeleyHFSource
from ingestion.sources.uci import UCIIncidentSource
from ingestion.sources.factory import build_github_source, build_mendeley_source, build_uci_source

__all__ = [
    "GitHubITSMSource",
    "MendeleyHFSource",
    "UCIIncidentSource",
    "build_github_source",
    "build_mendeley_source",
    "build_uci_source",
]
