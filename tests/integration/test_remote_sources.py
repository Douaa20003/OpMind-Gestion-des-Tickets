"""Explicit network tests. Run with `pytest -m integration`; network failures fail visibly."""

import pytest

from ingestion.sources.github_itsm import GitHubITSMSource
from ingestion.sources.mendeley_hf import MendeleyHFSource
from ingestion.sources.uci import UCIIncidentSource

pytestmark = pytest.mark.integration


def test_uci_metadata_endpoint_accessible_without_dataset_download():
    result = UCIIncidentSource().check_accessibility()
    assert result["accessible"] is True
    assert result["metadata_bytes_read"] <= 8192


def test_github_raw_dataset_headers_and_bounded_sample():
    source = GitHubITSMSource()
    status = source.check_accessibility()
    sample = source.read_sample("tickets.csv", size=3)
    assert status["accessible"] is True
    assert status["resolved_commit"]
    assert len(sample) == 3


@pytest.mark.parametrize("filename", ["issues.csv", "issues_change_history.csv", "sample_utterances.csv"])
def test_mendeley_pinned_file_mirror_stream_sample(filename):
    source = MendeleyHFSource(filename=filename)
    result = source.check_accessibility()
    sample = source.read_sample(size=3)
    assert result["accessible"] is True
    assert result["resolved_revision"]
    assert len(sample) == 3
    assert result["selected_columns"]
