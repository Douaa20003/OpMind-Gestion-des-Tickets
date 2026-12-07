"""Shared bounded HTTP and CSV helpers. No helper downloads a whole dataset."""

from __future__ import annotations

import csv
import io
import json
import logging
import time
from collections.abc import Iterator
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

LOGGER = logging.getLogger(__name__)


class SourceError(RuntimeError):
    """Base error for explicit source-access failures."""


class SourceUnavailable(SourceError):
    """The configured remote source could not be reached or parsed."""


class UnsupportedProgressiveRead(SourceError):
    """The source does not expose a safe bounded record reader."""


class OptionalDependencyError(SourceError):
    """An optional source library is required for the requested reader."""


class SourceSchemaError(SourceError):
    """An observed source row does not meet its documented source shape."""


def fetch_bytes(
    url: str,
    *,
    timeout: float = 15.0,
    retries: int = 2,
    max_bytes: int = 256_000,
    accept: str = "*/*",
) -> bytes:
    """Fetch a small metadata response only, with bounded bytes and retries."""
    request = Request(url, headers={"User-Agent": "OpsMind-DataAccess/1.0", "Accept": accept})
    for attempt in range(retries + 1):
        try:
            with urlopen(request, timeout=timeout) as response:
                payload = response.read(max_bytes + 1)
                if len(payload) > max_bytes:
                    raise SourceError(f"Metadata response exceeded the {max_bytes}-byte limit: {url}")
                return payload
        except (HTTPError, URLError, TimeoutError, OSError) as exc:
            if attempt >= retries:
                raise SourceUnavailable(f"Could not access {url}: {exc}") from exc
            wait_seconds = min(0.25 * (2**attempt), 2.0)
            LOGGER.warning("Metadata request failed; retrying in %.2fs: %s", wait_seconds, url)
            time.sleep(wait_seconds)
    raise AssertionError("unreachable")


def fetch_json(url: str, **kwargs: Any) -> dict[str, Any]:
    try:
        result = json.loads(fetch_bytes(url, accept="application/vnd.github+json", **kwargs))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise SourceUnavailable(f"Invalid JSON metadata received from {url}: {exc}") from exc
    if not isinstance(result, dict):
        raise SourceUnavailable(f"Expected a JSON object from {url}")
    return result


def validate_limit(limit: int, *, maximum: int) -> int:
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 0:
        raise ValueError("limit must be a non-negative integer")
    if limit > maximum:
        raise ValueError(f"limit={limit} exceeds the configured safety ceiling ({maximum})")
    return limit


def iter_csv_url(
    url: str,
    *,
    limit: int,
    timeout: float = 20.0,
    opener=urlopen,
) -> Iterator[dict[str, str]]:
    """Read at most `limit` CSV records directly from an HTTP response."""
    if limit == 0:
        return
    request = Request(url, headers={"User-Agent": "OpsMind-DataAccess/1.0", "Accept": "text/csv"})
    count = 0
    try:
        with opener(request, timeout=timeout) as response:
            text = io.TextIOWrapper(response, encoding="utf-8-sig", newline="")
            reader = csv.DictReader(text)
            if not reader.fieldnames:
                raise SourceSchemaError(f"CSV has no header row: {url}")
            headers = [header.strip() for header in reader.fieldnames]
            if len(set(headers)) != len(headers) or any(not header for header in headers):
                raise SourceSchemaError(f"CSV contains empty or duplicate column names: {url}")
            for row in reader:
                if count >= limit:
                    break
                if None in row:
                    raise SourceSchemaError(f"CSV row has more cells than its header near record {count + 1}")
                normalized = {key.strip(): value for key, value in row.items() if key is not None}
                yield normalized
                count += 1
    except SourceError:
        raise
    except (HTTPError, URLError, TimeoutError, OSError, UnicodeDecodeError, csv.Error) as exc:
        raise SourceUnavailable(
            f"CSV stream failed after {count} records from {url}: {exc}"
        ) from exc


def read_csv_header(url: str, *, timeout: float = 20.0, opener=urlopen) -> list[str]:
    request = Request(url, headers={"User-Agent": "OpsMind-DataAccess/1.0", "Accept": "text/csv"})
    try:
        with opener(request, timeout=timeout) as response:
            text = io.TextIOWrapper(response, encoding="utf-8-sig", newline="")
            header = next(csv.reader(text), None)
    except (HTTPError, URLError, TimeoutError, OSError, UnicodeDecodeError, csv.Error) as exc:
        raise SourceUnavailable(f"Could not read CSV header from {url}: {exc}") from exc
    if not header or any(not value.strip() for value in header) or len(header) != len(set(header)):
        raise SourceSchemaError(f"Missing, empty, or duplicate CSV headers at {url}")
    return [value.strip() for value in header]
