from __future__ import annotations

import io

import pytest

from ingestion.sources.common import OptionalDependencyError, SourceUnavailable, UnsupportedProgressiveRead
from ingestion.sources.github_itsm import EXPECTED_HEADERS, GitHubITSMSource
from ingestion.sources.mendeley_hf import (
    MIRROR_REVISION,
    REQUIRED_FIELDS,
    MendeleyHFSource,
)
from ingestion.sources.uci import UCIIncidentSource

COMMIT = "0123456789abcdef0123456789abcdef01234567"


class FakeResponse(io.BytesIO):
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


def csv_response(headers: set[str], rows: int = 4) -> bytes:
    ordered = sorted(headers)
    lines = [",".join(ordered)]
    lines.extend(",".join(f"v{row}" for _ in ordered) for row in range(rows))
    return ("\n".join(lines) + "\n").encode()


def test_github_reads_only_requested_rows_and_pins_commit():
    calls: list[str] = []

    def json_get(url: str, **_kwargs):
        assert url.endswith("/commits/main")
        return {"sha": COMMIT}

    def opener(request, timeout=0):
        calls.append(request.full_url)
        filename = request.full_url.rsplit("/", 1)[1]
        return FakeResponse(csv_response(EXPECTED_HEADERS[filename]))

    source = GitHubITSMSource(json_get=json_get, csv_opener=opener)
    rows = list(source.iter_records("tickets.csv", limit=2))

    assert len(rows) == 2
    assert set(rows[0]) == EXPECTED_HEADERS["tickets.csv"]
    assert all(COMMIT in url for url in calls)
    assert len(calls) == 1


def test_github_metadata_checks_all_three_csv_headers():
    def json_get(_url: str, **_kwargs):
        return {"sha": COMMIT}

    def opener(request, timeout=0):
        filename = request.full_url.rsplit("/", 1)[1]
        return FakeResponse((",".join(sorted(EXPECTED_HEADERS[filename])) + "\n").encode())

    metadata = GitHubITSMSource(json_get=json_get, csv_opener=opener).metadata()
    assert metadata["resolved_commit"] == COMMIT
    assert set(metadata["files"]) == {"tickets.csv", "agents.csv", "merchants.csv"}


def test_github_rejects_limits_above_safety_ceiling():
    source = GitHubITSMSource(max_records=10)
    with pytest.raises(ValueError, match="safety ceiling"):
        list(source.iter_records(limit=11))


def test_uci_refuses_unsupported_full_file_streaming():
    source = UCIIncidentSource()
    metadata = source.metadata()
    assert metadata["event_count_reported"] == 141712
    assert metadata["progressive_read_supported"] is False
    with pytest.raises(UnsupportedProgressiveRead, match="no documented row-stream endpoint"):
        list(source.iter_records(limit=3))


@pytest.mark.parametrize("filename", ["issues.csv", "issues_change_history.csv", "sample_utterances.csv"])
def test_huggingface_stream_is_pinned_and_bounded(filename: str):
    rows = [{field: None for field in REQUIRED_FIELDS[filename]} for _ in range(4)]
    if filename == "issues.csv":
        rows = [{**row, "wf_Open": 0} for row in rows]
    for index, row in enumerate(rows):
        row["id"] = str(index)
    loader_calls = []

    def loader(*args, **kwargs):
        loader_calls.append((args, kwargs))
        return iter(rows)

    source = MendeleyHFSource(filename=filename, dataset_loader=loader)
    received = list(source.iter_records(limit=2))
    assert len(received) == 2
    assert loader_calls[0][0][0] == "csv"
    assert filename in loader_calls[0][1]["data_files"]["train"]
    assert MIRROR_REVISION in loader_calls[0][1]["data_files"]["train"]
    assert loader_calls[0][1]["streaming"] is True


def test_huggingface_reports_missing_optional_dependency(monkeypatch):
    source = MendeleyHFSource(dataset_loader=None)
    import builtins

    original_import = builtins.__import__

    def no_datasets(name, *args, **kwargs):
        if name == "datasets":
            raise ImportError("not installed")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", no_datasets)
    with pytest.raises(OptionalDependencyError, match="requirements-sources.txt"):
        list(source.iter_records(limit=1))


def test_source_errors_are_not_swallowed():
    def json_get(_url: str, **_kwargs):
        raise SourceUnavailable("offline")

    source = GitHubITSMSource(json_get=json_get)
    with pytest.raises(SourceUnavailable, match="offline"):
        source.check_accessibility()
