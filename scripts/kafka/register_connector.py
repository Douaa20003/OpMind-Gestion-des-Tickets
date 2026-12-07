#!/usr/bin/env python3
"""Idempotently create or update the local Debezium connector via Kafka Connect REST."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from string import Template
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = ROOT / "config" / "debezium" / "postgres-connector.json"


def request_json(url: str, *, method: str = "GET", body: object | None = None) -> object:
    data = None if body is None else json.dumps(body).encode("utf-8")
    request = Request(
        url,
        data=data,
        method=method,
        headers={"Accept": "application/json", "Content-Type": "application/json"},
    )
    try:
        with urlopen(request, timeout=10) as response:
            payload = response.read()
            return json.loads(payload) if payload else {}
    except HTTPError as exc:
        if method == "GET" and exc.code == 404:
            return None
        raise RuntimeError(f"Kafka Connect REST returned HTTP {exc.code}") from None
    except (URLError, TimeoutError, OSError) as exc:
        raise RuntimeError(f"Kafka Connect REST is unavailable: {exc}") from exc


def main() -> int:
    load_dotenv(ROOT / ".env")
    template = Template(CONFIG_PATH.read_text(encoding="utf-8"))
    rendered = template.substitute(os.environ)
    document = json.loads(rendered)
    connector_name = document["name"]
    config = document["config"]
    base_url = os.getenv("CONNECT_URL", f"http://localhost:{os.getenv('CONNECT_PORT', '8083')}").rstrip("/")
    connector_url = f"{base_url}/connectors/{connector_name}"

    existing = request_json(connector_url)
    if existing is None:
        result = request_json(
            f"{base_url}/connectors",
            method="POST",
            body={"name": connector_name, "config": config},
        )
        action = "registered"
    else:
        result = request_json(f"{connector_url}/config", method="PUT", body=config)
        action = "updated"

    print(f"Connector {connector_name} {action} through Kafka Connect REST ({base_url}).")
    if not isinstance(result, dict):
        print("Kafka Connect returned an unexpected response.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (KeyError, OSError, RuntimeError, ValueError) as exc:
        print(f"Connector registration failed: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
