"""PostgreSQL contract checks; run with DATABASE_URL set and `pytest -m postgres`."""

from __future__ import annotations

import os
import uuid

import pytest

pytestmark = pytest.mark.postgres


@pytest.fixture
def db():
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        pytest.skip("Set DATABASE_URL to a running project PostgreSQL database")
    import psycopg
    connection = psycopg.connect(database_url, autocommit=True)
    connection.execute("BEGIN")
    try:
        yield connection
    finally:
        connection.execute("ROLLBACK")
        connection.close()


@pytest.fixture
def source(db):
    source_id = uuid.uuid4()
    db.execute(
        """INSERT INTO data_sources
           (source_id, source_name, source_type, source_version, data_origin)
           VALUES (%s, %s, 'test_fixture', 'test-v1', 'observed')""",
        (source_id, f"pytest-{source_id}"),
    )
    return source_id


def insert_ticket(db, source_id, *, origin="observed", external_id=None):
    ticket_id = uuid.uuid4()
    db.execute(
        """INSERT INTO tickets
           (ticket_id, source_id, external_id, title, priority, data_origin)
           VALUES (%s, %s, %s, 'temporary integration test', 'P2', %s)""",
        (ticket_id, source_id, external_id, origin),
    )
    return ticket_id


def test_connection_and_schema_creation(db):
    assert db.execute("SELECT current_database()").fetchone()[0]
    tables = {
        "data_sources", "tickets", "technicians", "support_teams", "skills", "technician_skills",
        "assignments", "ticket_events", "schema_migrations",
    }
    found = db.execute(
        "SELECT tablename FROM pg_tables WHERE schemaname = current_schema()"
    ).fetchall()
    assert tables <= {row[0] for row in found}


def test_ticket_insert_and_source_provenance(db, source):
    ticket_id = insert_ticket(db, source, external_id="origin-A:123")
    row = db.execute(
        "SELECT source_id, external_id, data_origin, is_synthetic FROM tickets WHERE ticket_id = %s",
        (ticket_id,),
    ).fetchone()
    assert row == (source, "origin-A:123", "observed", False)


def test_source_scoped_external_id_uniqueness(db, source):
    first_ticket = insert_ticket(db, source, external_id="duplicate-candidate")
    with pytest.raises(Exception) as external_id_error:
        with db.transaction():
            insert_ticket(db, source, external_id="duplicate-candidate")
    assert external_id_error.value.sqlstate == "23505"
    assert db.execute("SELECT ticket_id FROM tickets WHERE ticket_id = %s", (first_ticket,)).fetchone()
    with pytest.raises(Exception) as primary_key_error:
        with db.transaction():
            db.execute(
                "INSERT INTO tickets (ticket_id, source_id, external_id, data_origin) "
                "VALUES (%s, %s, 'different-external', 'observed')",
                (first_ticket, source),
            )
    assert primary_key_error.value.sqlstate == "23505"


def test_ticket_foreign_key(db):
    with pytest.raises(Exception) as foreign_key_error:
        with db.transaction():
            db.execute(
                "INSERT INTO tickets (source_id, data_origin) VALUES (%s, 'observed')",
                (uuid.uuid4(),),
            )
    assert foreign_key_error.value.sqlstate == "23503"


def test_technician_insert_and_synthetic_separation(db, source):
    technician_id = uuid.uuid4()
    db.execute(
        """INSERT INTO technicians (technician_id, source_id, name, data_origin)
           VALUES (%s, %s, 'temporary technician', 'synthetic')""",
        (technician_id, source),
    )
    assert db.execute(
        "SELECT data_origin, is_synthetic FROM technicians WHERE technician_id = %s",
        (technician_id,),
    ).fetchone() == ("synthetic", True)


def test_skill_association_and_foreign_keys(db, source):
    technician_id = uuid.uuid4()
    skill_id = uuid.uuid4()
    db.execute(
        "INSERT INTO technicians (technician_id, source_id, data_origin) VALUES (%s, %s, 'observed')",
        (technician_id, source),
    )
    db.execute("INSERT INTO skills (skill_id, name) VALUES (%s, %s)", (skill_id, f"skill-{skill_id}"))
    db.execute(
        """INSERT INTO technician_skills (technician_id, skill_id, proficiency_level, source_id)
           VALUES (%s, %s, 'intermediate', %s)""",
        (technician_id, skill_id, source),
    )
    assert db.execute(
        "SELECT count(*) FROM technician_skills WHERE technician_id = %s AND skill_id = %s",
        (technician_id, skill_id),
    ).fetchone()[0] == 1


def test_assignment_insert(db, source):
    ticket_id = insert_ticket(db, source)
    technician_id = uuid.uuid4()
    db.execute(
        "INSERT INTO technicians (technician_id, source_id, data_origin) VALUES (%s, %s, 'observed')",
        (technician_id, source),
    )
    assignment_id = uuid.uuid4()
    db.execute(
        """INSERT INTO assignments (assignment_id, ticket_id, technician_id, source_id,
             assignment_status, compatibility_score, data_origin)
           VALUES (%s, %s, %s, %s, 'assigned', 0.75, 'observed')""",
        (assignment_id, ticket_id, technician_id, source),
    )
    assert db.execute(
        "SELECT assignment_status FROM assignments WHERE assignment_id = %s", (assignment_id,)
    ).fetchone()[0] == "assigned"


def test_ticket_event_is_recorded_and_append_only(db, source):
    ticket_id = insert_ticket(db, source)
    event_id = uuid.uuid4()
    db.execute(
        """INSERT INTO ticket_events
           (event_id, ticket_id, source_id, source_entity, source_version, event_type,
            operation, new_value, data_origin)
           VALUES (%s, %s, %s, 'tickets', 'test-v1', 'status_changed', 'update',
                   '{\"status\": \"open\"}'::jsonb, 'observed')""",
        (event_id, ticket_id, source),
    )
    with pytest.raises(Exception) as append_only_error:
        with db.transaction():
            db.execute("DELETE FROM ticket_events WHERE event_id = %s", (event_id,))
    assert append_only_error.value.sqlstate == "P0001"
    assert db.execute("SELECT is_synthetic FROM ticket_events WHERE event_id = %s", (event_id,)).fetchone()[0] is False


def test_null_optional_ticket_fields_are_preserved(db, source):
    ticket_id = insert_ticket(db, source)
    assert db.execute(
        "SELECT title, description, resolved_at FROM tickets WHERE ticket_id = %s", (ticket_id,)
    ).fetchone() == ("temporary integration test", None, None)
