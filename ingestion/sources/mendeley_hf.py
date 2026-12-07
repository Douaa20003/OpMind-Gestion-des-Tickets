"""Bounded CSV streaming for the pinned, file-level Mendeley v3 HF mirror."""

from __future__ import annotations

import logging
import re
from collections.abc import Callable, Iterator
from typing import Any
from urllib.parse import quote

from ingestion.sources.common import (
    OptionalDependencyError,
    SourceSchemaError,
    SourceUnavailable,
    read_csv_header,
    validate_limit,
)

LOGGER = logging.getLogger(__name__)

REPO_ID = "tasksource/help-desk-tickets"
UPSTREAM_URL = "https://data.mendeley.com/datasets/btm76zndnt/3"
# This verified mirror revision contains the original CSV files and FEATURES.md.
# The current `main` branch now contains only selected derived views.
MIRROR_REVISION = "12a11c817ceb3de219d33a01e48cd2cc32a721c2"
CSV_FILES = (
    "issues.csv",
    "issues_snapshot.csv",
    "issues_change_history.csv",
    "sample_utterances.csv",
    "holidays_by_country.csv",
)
REQUIRED_FIELDS = {
    "issues.csv": {
        "id", "issue_num", "issue_proj", "issue_reporter", "issue_assignee", "issue_contr_count",
        "issue_priority", "issue_type", "issue_created", "issue_resolution_date", "issue_resolution",
        "issue_status", "issue_comments_count", "last_change_date", "wf_total_time", "processing_steps",
    },
    "issues_snapshot.csv": {
        "id", "issue_num", "issue_proj", "issue_reporter", "issue_assignee", "issue_contr_count",
        "issue_priority", "issue_type", "issue_created", "issue_resolution_date", "issue_resolution",
        "issue_status", "issue_comments_count", "last_change_date", "wf_total_time", "processing_steps",
        "started", "ended", "turn",
    },
    "issues_change_history.csv": {"id", "issueid", "field", "value", "created", "change_group_id"},
    "sample_utterances.csv": {
        "issuedid", "id", "comment_seq", "utr_seq", "author", "created", "is_private", "actionbody",
        "author_role",
    },
    "holidays_by_country.csv": {"country", "date"},
}


class MendeleyHFSource:
    """Read a source-authored file mirror, keeping its third-party provenance explicit.

    The mirror commit is pinned by default and its dataset contains the original
    CSV files plus the source `FEATURES.md`/`EXAMPLE.md`. The mirror author states
    the files are unchanged; this project has not independently compared file
    hashes against Mendeley. Only `datasets` CSV streaming is optional; header
    checks use a bounded standard-library HTTP read.
    """

    def __init__(
        self,
        *,
        dataset_id: str = REPO_ID,
        filename: str = "issues.csv",
        revision: str = MIRROR_REVISION,
        default_limit: int = 1000,
        max_records: int = 10000,
        timeout: float = 20.0,
        dataset_loader: Callable[..., Any] | None = None,
        revision_resolver: Callable[[str, str], str] | None = None,
    ) -> None:
        if filename not in CSV_FILES:
            raise ValueError(f"Unsupported Mendeley mirror file {filename!r}; expected {CSV_FILES}")
        self.dataset_id = dataset_id
        self.filename = filename
        self.revision = revision
        self.default_limit = default_limit
        self.max_records = max_records
        self.timeout = timeout
        self._dataset_loader = dataset_loader
        self._revision_resolver = revision_resolver
        self.resolved_revision: str | None = None
        self._headers: dict[str, list[str]] = {}

    def _resolve_revision(self) -> str:
        if self.resolved_revision:
            return self.resolved_revision
        if re.fullmatch(r"[0-9a-f]{40}", self.revision):
            sha = self.revision
        elif self._revision_resolver is not None:
            sha = self._revision_resolver(self.dataset_id, self.revision)
        else:
            try:
                from huggingface_hub import HfApi
            except ImportError as exc:
                raise OptionalDependencyError(
                    "Resolve a non-pinned HF revision by installing requirements-sources.txt"
                ) from exc
            try:
                sha = HfApi().dataset_info(self.dataset_id, revision=self.revision).sha
            except Exception as exc:
                raise SourceUnavailable(
                    f"Could not resolve HF dataset {self.dataset_id}@{self.revision}: {exc}"
                ) from exc
        if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{40}", sha):
            raise SourceUnavailable(f"HF Hub did not resolve {self.dataset_id} to a full commit SHA")
        self.resolved_revision = sha
        return sha

    def _file_url(self, filename: str) -> str:
        if filename not in CSV_FILES:
            raise ValueError(f"Unsupported Mendeley mirror file {filename!r}; expected {CSV_FILES}")
        revision = self._resolve_revision()
        return (
            f"https://huggingface.co/datasets/{self.dataset_id}/resolve/"
            f"{revision}/{quote(filename, safe='')}"
        )

    def metadata(self) -> dict[str, object]:
        revision = self._resolve_revision()
        columns = {}
        for filename in CSV_FILES:
            headers = self._headers.get(filename)
            if headers is None:
                headers = read_csv_header(
                    self._file_url(filename), timeout=self.timeout
                )
                missing = REQUIRED_FIELDS[filename] - set(headers)
                if missing:
                    raise SourceSchemaError(
                        f"Mendeley mirror {filename} omitted documented fields: {sorted(missing)}"
                    )
                if filename in ("issues.csv", "issues_snapshot.csv") and not any(
                    name.startswith("wf_") for name in headers
                ):
                    raise SourceSchemaError(f"{filename} is missing documented workflow duration columns (wf_*)")
                self._headers[filename] = headers
            columns[filename] = headers
        return {
            "source_name": "Help Desk Tickets (Mendeley v3 file-level mirror)",
            "source_type": "huggingface_mendeley_file_mirror",
            "source_url": f"https://huggingface.co/datasets/{self.dataset_id}/tree/{revision}",
            "upstream_url": UPSTREAM_URL,
            "upstream_doi": "10.17632/btm76zndnt.3",
            "upstream_license": "CC BY 4.0",
            "mirror_license": "CC BY 4.0",
            "mirror_revision": revision,
            "mirror_claim": "file-level copy of Mendeley v3; hashes not independently compared by this project",
            "files": columns,
            "progressive_read_supported": True,
        }

    def check_accessibility(self) -> dict[str, object]:
        metadata = self.metadata()
        return {
            "accessible": True,
            "resolved_revision": self.resolved_revision,
            "files": list(metadata["files"]),
            "selected_file": self.filename,
            "selected_columns": metadata["files"][self.filename],
        }

    def _loader(self) -> Callable[..., Any]:
        if self._dataset_loader is not None:
            return self._dataset_loader
        try:
            from datasets import load_dataset
        except ImportError as exc:
            raise OptionalDependencyError(
                "Mendeley file streaming needs the optional source dependency: "
                "python -m pip install -r requirements-sources.txt"
            ) from exc
        return load_dataset

    def iter_records(
        self,
        filename: str | None = None,
        *,
        limit: int | None = None,
    ) -> Iterator[dict[str, Any]]:
        selected = filename or self.filename
        if selected not in CSV_FILES:
            raise ValueError(f"Unsupported Mendeley mirror file {selected!r}; expected {CSV_FILES}")
        bounded = self.default_limit if limit is None else limit
        validate_limit(bounded, maximum=self.max_records)
        if bounded == 0:
            return
        url = self._file_url(selected)
        try:
            stream = self._loader()(
                "csv",
                data_files={"train": url},
                split="train",
                streaming=True,
            )
            count = 0
            for record in stream:
                if count >= bounded:
                    break
                if not isinstance(record, dict):
                    raise SourceSchemaError(f"HF CSV stream returned {type(record).__name__}, expected object")
                missing = REQUIRED_FIELDS[selected] - set(record)
                if missing:
                    raise SourceSchemaError(
                        f"Mendeley mirror {selected} omitted documented fields: {sorted(missing)}"
                    )
                if selected in ("issues.csv", "issues_snapshot.csv") and not any(
                    field.startswith("wf_") for field in record
                ):
                    raise SourceSchemaError(f"{selected} record has no workflow duration fields (wf_*)")
                count += 1
                yield dict(record)
            if count == 0:
                raise SourceUnavailable(f"Mendeley mirror file {selected} returned no records")
            LOGGER.info("Streamed %s rows from %s at %s", count, selected, self.resolved_revision)
        except (OptionalDependencyError, SourceSchemaError, SourceUnavailable):
            raise
        except Exception as exc:
            raise SourceUnavailable(
                f"HF streaming failed for {self.dataset_id}/{selected}@{self.resolved_revision}: {exc}"
            ) from exc

    def read_sample(self, *, size: int = 10, filename: str | None = None) -> list[dict[str, Any]]:
        validate_limit(size, maximum=min(self.max_records, 100))
        if size == 0:
            return []
        return list(self.iter_records(filename, limit=size))
