"""Progressive CSV access for drapertoby/itsm-ticket-dataset."""

from __future__ import annotations

import logging
from collections.abc import Iterator
from urllib.parse import quote
from urllib.request import urlopen

from ingestion.sources.common import fetch_json, iter_csv_url, read_csv_header, validate_limit

LOGGER = logging.getLogger(__name__)

REPO = "drapertoby/itsm-ticket-dataset"
FILES = ("tickets.csv", "agents.csv", "merchants.csv")
EXPECTED_HEADERS = {
    "tickets.csv": {
        "ticket_id", "merchant_id", "category", "sub_category", "priority", "created_at",
        "is_legacy", "assigned_agent_id", "category_mismatch", "first_response_at", "closed_at",
        "ttfr_hours", "resolution_hours", "response_breached", "resolution_breached",
        "is_reopened", "is_reopen_child", "is_incident_ticket", "csat_score",
    },
    "agents.csv": {
        "agent_id", "agent_name", "tier", "primary_category", "shift_region", "efficiency_multiplier",
    },
    "merchants.csv": {"merchant_id", "merchant_name", "sector", "tier", "region"},
}


class GitHubITSMSource:
    def __init__(
        self,
        *,
        repo: str = REPO,
        ref: str = "main",
        api_base: str = "https://api.github.com",
        raw_base: str = "https://raw.githubusercontent.com",
        default_limit: int = 1000,
        max_records: int = 10000,
        timeout: float = 20.0,
        retries: int = 2,
        json_get=fetch_json,
        csv_opener=urlopen,
    ) -> None:
        self.repo = repo
        self.ref = ref
        self.api_base = api_base.rstrip("/")
        self.raw_base = raw_base.rstrip("/")
        self.default_limit = default_limit
        self.max_records = max_records
        self.timeout = timeout
        self.retries = retries
        self._json_get = json_get
        self._csv_opener = csv_opener
        self._resolved_commit: str | None = None

    def resolve_commit(self) -> str:
        if self._resolved_commit:
            return self._resolved_commit
        url = f"{self.api_base}/repos/{self.repo}/commits/{quote(self.ref, safe='')}"
        payload = self._json_get(url, timeout=self.timeout, retries=self.retries)
        sha = payload.get("sha")
        if not isinstance(sha, str) or len(sha) < 40:
            raise ValueError(f"GitHub did not return a full commit SHA for {self.repo}@{self.ref}")
        self._resolved_commit = sha
        return sha

    def _raw_url(self, filename: str) -> str:
        if filename not in FILES:
            raise ValueError(f"Unsupported dataset file {filename!r}; expected one of {FILES}")
        commit = self.resolve_commit()
        return f"{self.raw_base}/{self.repo}/{commit}/{filename}"

    def metadata(self) -> dict[str, object]:
        commit = self.resolve_commit()
        schemas = {}
        for filename in FILES:
            headers = read_csv_header(self._raw_url(filename), timeout=self.timeout, opener=self._csv_opener)
            expected = EXPECTED_HEADERS[filename]
            if set(headers) != expected:
                raise ValueError(
                    f"Unexpected columns for {filename} at commit {commit}: "
                    f"missing={sorted(expected - set(headers))}, extra={sorted(set(headers) - expected)}"
                )
            schemas[filename] = headers
        return {
            "source_name": "Synthetic ITSM Helpdesk Ticket Dataset",
            "source_type": "github_csv",
            "source_url": f"https://github.com/{self.repo}",
            "license": "MIT",
            "requested_ref": self.ref,
            "resolved_commit": commit,
            "files": schemas,
            "progressive_read_supported": True,
            "record_limit": self.max_records,
        }

    def check_accessibility(self) -> dict[str, object]:
        metadata = self.metadata()
        LOGGER.info("Verified GitHub repo %s at commit %s", self.repo, metadata["resolved_commit"])
        return {"accessible": True, "resolved_commit": metadata["resolved_commit"], "files": list(FILES)}

    def iter_records(self, filename: str = "tickets.csv", *, limit: int | None = None) -> Iterator[dict[str, str]]:
        bounded = self.default_limit if limit is None else limit
        validate_limit(bounded, maximum=self.max_records)
        url = self._raw_url(filename)
        expected = EXPECTED_HEADERS[filename]
        seen = 0
        for row in iter_csv_url(
            url, limit=bounded, timeout=self.timeout, opener=self._csv_opener
        ):
            if set(row) != expected:
                raise ValueError(
                    f"Unexpected row shape in {filename}: missing={sorted(expected - set(row))}, "
                    f"extra={sorted(set(row) - expected)}"
                )
            seen += 1
            yield row
        LOGGER.info("Read %s records from %s at %s", seen, filename, self._resolved_commit)

    def read_sample(self, filename: str = "tickets.csv", *, size: int = 10) -> list[dict[str, str]]:
        validate_limit(size, maximum=min(self.max_records, 100))
        return list(self.iter_records(filename, limit=size))
