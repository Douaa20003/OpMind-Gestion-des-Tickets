"""Opt-in end-to-end test for the local PostgreSQL -> Debezium -> Kafka path."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import pytest

pytestmark = pytest.mark.cdc
ROOT = Path(__file__).resolve().parents[2]


def _rest(base_url: str, path: str) -> object | None:
    request = Request(f"{base_url}{path}", headers={"Accept": "application/json"})
    try:
        with urlopen(request, timeout=5) as response:
            payload = response.read()
            return json.loads(payload) if payload else {}
    except HTTPError as exc:
        if exc.code == 404:
            return None
        raise AssertionError(f"Kafka Connect REST returned HTTP {exc.code}") from None
    except (URLError, TimeoutError, OSError) as exc:
        raise AssertionError(f"Kafka Connect REST unavailable: {exc}") from exc


def _wait_for_running(base_url: str, connector_name: str) -> dict:
    last_status: object = None
    for _ in range(60):
        last_status = _rest(base_url, f"/connectors/{connector_name}/status")
        if isinstance(last_status, dict):
            connector_running = last_status.get("connector", {}).get("state") == "RUNNING"
            tasks = last_status.get("tasks", [])
            if connector_running and tasks and all(task.get("state") == "RUNNING" for task in tasks):
                return last_status
        time.sleep(2)
    raise AssertionError(f"Debezium connector did not become RUNNING: {last_status}")


def _consumer_records(topic: str) -> list[tuple[dict, dict]]:
    result = subprocess.run(
        [
            "docker", "compose", "exec", "-T", "kafka",
            "/opt/kafka/bin/kafka-console-consumer.sh",
            "--bootstrap-server", "kafka:19092",
            "--topic", topic,
            "--from-beginning",
            "--timeout-ms", "10000",
            "--property", "print.key=true",
            "--property", "key.separator=|",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    assert result.returncode == 0, f"Kafka console consumer failed: {result.stderr[-1000:]}"
    records = []
    for line in result.stdout.splitlines():
        if "|" not in line:
            continue
        key_text, value_text = line.split("|", 1)
        if not value_text or value_text == "null":
            continue
        try:
            key, value = json.loads(key_text), json.loads(value_text)
        except json.JSONDecodeError:
            continue
        if isinstance(key, dict) and isinstance(value, dict):
            records.append((key, value))
    return records


def test_postgres_debezium_snapshot_insert_update_delete_and_key_provenance():
    if os.getenv("RUN_CDC_E2E") != "1":
        pytest.skip("Set RUN_CDC_E2E=1 to run against the local Docker CDC stack")

    import psycopg
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env")
    base_url = os.getenv("CONNECT_URL", f"http://localhost:{os.getenv('CONNECT_PORT', '8083')}").rstrip("/")
    connector_name = os.getenv("CDC_CONNECTOR_NAME", "opsmind-postgres-cdc")
    topic_prefix = os.getenv("CDC_TOPIC_PREFIX", "opsmind")
    database_name = os.getenv("POSTGRES_DB", "it_tickets")
    database_connection = {
        "host": os.getenv("POSTGRES_HOST", "localhost"),
        "port": int(os.getenv("POSTGRES_PORT", "5432")),
        "dbname": database_name,
        "user": os.getenv("POSTGRES_USER", "it_tickets_app"),
        "password": os.getenv("POSTGRES_PASSWORD", "change-me-local-only"),
    }

    with psycopg.connect(**database_connection) as connection:
        role = connection.execute(
            "SELECT rolreplication, rolsuper FROM pg_roles WHERE rolname = %s",
            (os.getenv("CDC_DB_USER", "cdc_reader"),),
        ).fetchone()
        assert role == (True, False), f"CDC role must be REPLICATION and non-superuser: {role}"
        publication_tables = {
            row[0] for row in connection.execute(
                "SELECT tablename FROM pg_publication_tables WHERE pubname = %s",
                (os.getenv("CDC_PUBLICATION_NAME", "opsmind_ticket_publication"),),
            ).fetchall()
        }
        assert publication_tables == {
            "tickets", "technicians", "technician_skills", "skills", "assignments",
            "ticket_events", "support_teams", "data_sources",
        }

    plugins = _rest(base_url, "/connector-plugins")
    assert isinstance(plugins, list)
    assert any(plugin.get("class") == "io.debezium.connector.postgresql.PostgresConnector" for plugin in plugins)
    broker_check = subprocess.run(
        ["docker", "compose", "exec", "-T", "kafka", "/opt/kafka/bin/kafka-topics.sh",
         "--bootstrap-server", "kafka:19092", "--list"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    assert broker_check.returncode == 0, f"Kafka broker unavailable: {broker_check.stderr[-1000:]}"

    source_snapshot_id = uuid.uuid4()
    snapshot_ticket_id = uuid.uuid4()
    source_test_id = uuid.uuid4()
    test_ticket_id = uuid.uuid4()
    source_snapshot_name = f"m06-snapshot-{source_snapshot_id}"
    source_test_name = f"m06-e2e-{source_test_id}"
    topic = f"{topic_prefix}.public.tickets"

    with psycopg.connect(**database_connection) as connection:
        connector_exists = _rest(base_url, f"/connectors/{connector_name}") is not None
        if not connector_exists:
            connection.execute(
                """INSERT INTO data_sources
                   (source_id, source_name, source_type, source_version, data_origin)
                   VALUES (%s, %s, 'm06_e2e', 'test-v1', 'synthetic')""",
                (source_snapshot_id, source_snapshot_name),
            )
            connection.execute(
                """INSERT INTO tickets (ticket_id, source_id, title, description, data_origin)
                   VALUES (%s, %s, 'M06 initial snapshot sentinel', 'M06 private sentinel', 'synthetic')""",
                (snapshot_ticket_id, source_snapshot_id),
            )

    try:
        if not connector_exists:
            topic_setup = subprocess.run(
                [str(ROOT / "scripts/kafka/create-cdc-topics.sh")], cwd=ROOT, check=False
            )
            assert topic_setup.returncode == 0
            registration = subprocess.run(
                [sys.executable, str(ROOT / "scripts/kafka/register_connector.py")],
                cwd=ROOT,
                check=False,
            )
            assert registration.returncode == 0
        _wait_for_running(base_url, connector_name)
        with psycopg.connect(**database_connection) as connection:
            slot = connection.execute(
                "SELECT plugin, active FROM pg_replication_slots WHERE slot_name = %s",
                (os.getenv("CDC_SLOT_NAME", "opsmind_ticket_cdc_slot"),),
            ).fetchone()
        assert slot == ("pgoutput", True), f"Debezium slot is not active on pgoutput: {slot}"

        with psycopg.connect(**database_connection) as connection:
            connection.execute(
                """INSERT INTO data_sources
                   (source_id, source_name, source_type, source_version, data_origin)
                   VALUES (%s, %s, 'm06_e2e', 'test-v1', 'synthetic')""",
                (source_test_id, source_test_name),
            )
            connection.execute(
                """INSERT INTO tickets (ticket_id, source_id, title, description, data_origin)
                   VALUES (%s, %s, 'M06 insert sentinel', 'M06 private sentinel', 'synthetic')""",
                (test_ticket_id, source_test_id),
            )
        with psycopg.connect(**database_connection) as connection:
            connection.execute(
                "UPDATE tickets SET title = 'M06 update sentinel', status = 'in_progress' WHERE ticket_id = %s",
                (test_ticket_id,),
            )
        with psycopg.connect(**database_connection) as connection:
            connection.execute("DELETE FROM tickets WHERE ticket_id = %s", (test_ticket_id,))

        records = _consumer_records(topic)
        test_events = [
            value for key, value in records
            if str(key.get("ticket_id")) == str(test_ticket_id)
        ]
        operations = {event.get("op") for event in test_events}
        assert {"c", "u", "d"} <= operations, f"Missing insert/update/delete in {operations}"
        insert_event = next(event for event in test_events if event.get("op") == "c")
        update_event = next(event for event in test_events if event.get("op") == "u")
        delete_event = next(event for event in test_events if event.get("op") == "d")
        assert insert_event["source"]["table"] == "tickets"
        assert insert_event["source"]["db"] == database_name
        assert insert_event["after"]["ticket_id"] == str(test_ticket_id)
        assert "description" not in insert_event["after"]
        assert update_event["after"]["title"] == "M06 update sentinel"
        assert delete_event["after"] is None
        assert delete_event["before"]["ticket_id"] == str(test_ticket_id)

        if not connector_exists:
            snapshot_events = [
                value for key, value in records
                if str(key.get("ticket_id")) == str(snapshot_ticket_id)
            ]
            assert any(event.get("op") == "r" for event in snapshot_events), "Initial snapshot READ event missing"
            assert all("description" not in event.get("after", {}) for event in snapshot_events)
    finally:
        with psycopg.connect(**database_connection) as connection:
            connection.execute("DELETE FROM tickets WHERE ticket_id IN (%s, %s)", (test_ticket_id, snapshot_ticket_id))
            connection.execute("DELETE FROM data_sources WHERE source_id IN (%s, %s)", (source_test_id, source_snapshot_id))
