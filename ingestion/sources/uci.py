"""Metadata-only access for UCI dataset 498.

UCI exposes a downloadable ZIP/CSV, not a documented row-stream endpoint. To
honour the no-full-download constraint this connector deliberately refuses to
read records until a safe, bounded range-reading method is verified.
"""

from __future__ import annotations

import logging
from urllib.request import Request, urlopen

from ingestion.sources.common import SourceUnavailable, UnsupportedProgressiveRead

LOGGER = logging.getLogger(__name__)

UCI_URL = "https://archive.ics.uci.edu/dataset/498/incident%2Bmanagement%2Bprocess%2Benriched%2Bevent%2Blog"


class UCIIncidentSource:
    def __init__(self, *, url: str = UCI_URL, timeout: float = 15.0, opener=urlopen) -> None:
        self.url = url
        self.timeout = timeout
        self._opener = opener

    def metadata(self) -> dict[str, object]:
        return {
            "source_name": "UCI Incident Management Process Enriched Event Log",
            "source_type": "uci_event_log",
            "source_url": self.url,
            "license": "CC BY 4.0",
            "file_name": "incident_event_log.csv",
            "file_size_uncompressed_mb": 44.1,
            "download_archive_mb": 2.3,
            "event_count_reported": 141712,
            "incident_count_reported": 24918,
            "attribute_count_reported": 36,
            "record_grain": "event per incident",
            "text_description_available": False,
            "progressive_read_supported": False,
        }

    def check_accessibility(self) -> dict[str, object]:
        request = Request(self.url, headers={"User-Agent": "OpsMind-DataAccess/1.0"})
        try:
            with self._opener(request, timeout=self.timeout) as response:
                status = getattr(response, "status", 200)
                # Read only a small prefix of the HTML page, never the dataset archive.
                prefix = response.read(8192)
        except Exception as exc:
            raise SourceUnavailable(f"Could not access UCI metadata page {self.url}: {exc}") from exc
        if status < 200 or status >= 400:
            raise SourceUnavailable(f"UCI metadata page returned HTTP {status}: {self.url}")
        LOGGER.info("Verified UCI metadata endpoint (HTTP %s; read <= 8 KiB)", status)
        return {"accessible": True, "http_status": status, "metadata_bytes_read": len(prefix)}

    def iter_records(self, *, limit: int = 100) -> None:
        if limit < 0:
            raise ValueError("limit must be non-negative")
        raise UnsupportedProgressiveRead(
            "UCI provides a downloadable archive (2.3 MB compressed / 44.1 MB CSV) and a full-fetch helper, "
            "but no documented row-stream endpoint. No archive was downloaded. Use metadata-only access until "
            "HTTP range support or an approved bounded mirror is verified."
        )

    def read_sample(self, size: int = 10) -> list[dict[str, object]]:
        if size < 0:
            raise ValueError("size must be non-negative")
        self.iter_records(limit=size)
        return []
