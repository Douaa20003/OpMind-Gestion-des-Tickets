"""Seeded demo-data generator; imports never generate or write records."""

from __future__ import annotations

import json
import logging
import random
import time
from collections import Counter
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterator
from uuid import NAMESPACE_URL, uuid5

import jsonschema

LOGGER = logging.getLogger(__name__)
GENERATOR_VERSION = "1.0.0"
SOURCE_ID = str(uuid5(NAMESPACE_URL, "opsmind-ai:synthetic-demo-source:v1"))
SCHEMA_DIR = Path(__file__).resolve().parents[2] / "config" / "schemas"
AS_OF_DEFAULT = datetime(2026, 12, 6, tzinfo=UTC)

CATEGORIES = {
    "network": ("Connectivity", "VPN or network access"),
    "identity": ("Identity and Access", "Account login or permissions"),
    "database": ("Data Services", "Database service interruption"),
    "endpoint": ("Endpoint Support", "Workstation or device issue"),
    "application": ("Business Applications", "Application error or outage"),
}
PRIORITY_BY_SEVERITY = {
    ("high", "high"): "P1",
    ("high", "medium"): "P2",
    ("medium", "high"): "P2",
    ("high", "low"): "P2",
    ("low", "high"): "P2",
    ("medium", "medium"): "P3",
    ("medium", "low"): "P3",
    ("low", "medium"): "P3",
    ("low", "low"): "P4",
}
TEAM_IDS = {
    "network": str(uuid5(NAMESPACE_URL, "opsmind:team:network")),
    "identity": str(uuid5(NAMESPACE_URL, "opsmind:team:service-desk")),
    "database": str(uuid5(NAMESPACE_URL, "opsmind:team:data-services")),
    "endpoint": str(uuid5(NAMESPACE_URL, "opsmind:team:workplace")),
    "application": str(uuid5(NAMESPACE_URL, "opsmind:team:applications")),
}
TECHNICIAN_PROFILES = (
    ("Aster", "network", ("network", "identity"), "L2"),
    ("Birch", "network", ("network", "endpoint"), "L1"),
    ("Cedar", "identity", ("identity", "application"), "L2"),
    ("Delta", "database", ("database", "application"), "L3"),
    ("Elm", "endpoint", ("endpoint", "identity"), "L1"),
    ("Flint", "application", ("application", "database"), "L2"),
    ("Grove", "database", ("database", "network"), "L2"),
    ("Harbor", "application", ("application", "network"), "L1"),
)


@lru_cache(maxsize=8)
def _validator(schema_name: str) -> jsonschema.Draft202012Validator:
    schema = json.loads((SCHEMA_DIR / schema_name).read_text(encoding="utf-8"))
    jsonschema.Draft202012Validator.check_schema(schema)
    return jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker())


def validate_synthetic_record(schema_name: str, record: dict[str, Any]) -> None:
    if record.get("data_origin") != "synthetic":
        raise ValueError("Synthetic generator records must carry data_origin='synthetic'")
    _validator(schema_name).validate(record)


def _stable_id(kind: str, seed: int, index: int | str) -> str:
    return str(uuid5(NAMESPACE_URL, f"opsmind:{kind}:seed={seed}:index={index}"))


def _parse_as_of(value: datetime | str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00")) if isinstance(value, str) else value
    if parsed.tzinfo is None:
        raise ValueError("as_of must include a timezone")
    return parsed.astimezone(UTC)


class SyntheticDataGenerator:
    """Generate reproducible, low-memory ticket/technician/event/metric streams."""

    def __init__(self, seed: int = 42, *, as_of: datetime | str = AS_OF_DEFAULT) -> None:
        self.seed = int(seed)
        self.as_of = _parse_as_of(as_of)

    def _ticket_state(self, index: int) -> dict[str, Any]:
        rng = random.Random(f"{self.seed}:ticket:{index}")
        domain = rng.choice(tuple(CATEGORIES))
        category, _ = CATEGORIES[domain]
        urgency = rng.choice(("high", "medium", "low"))
        impact = rng.choice(("high", "medium", "low"))
        priority = PRIORITY_BY_SEVERITY[(impact, urgency)]
        # Spread created dates across the prior year and leave time for resolution.
        created = self.as_of - timedelta(days=rng.randint(30, 365), minutes=rng.randint(0, 1439))
        status = ("open", "in_progress", "resolved", "resolved")[index % 4]
        resolution_hours = round(rng.uniform(0.5, 96.0), 2) if status == "resolved" else None
        if resolution_hours is not None and created + timedelta(hours=resolution_hours) > self.as_of:
            created = self.as_of - timedelta(days=7, hours=resolution_hours)
        skill_candidates = [p for p in TECHNICIAN_PROFILES if domain in p[2]]
        profile = rng.choice(skill_candidates)
        technician_id = _stable_id("technician", 0, profile[0])
        ticket_id = _stable_id("ticket", self.seed, index)
        assignment_id = _stable_id("assignment", self.seed, index)
        return {
            "rng": rng,
            "domain": domain,
            "category": category,
            "urgency": urgency,
            "impact": impact,
            "priority": priority,
            "created": created,
            "status": status,
            "resolution_hours": resolution_hours,
            "technician_profile": profile,
            "technician_id": technician_id,
            "ticket_id": ticket_id,
            "assignment_id": assignment_id,
        }

    def _ticket_record(self, index: int) -> dict[str, Any]:
        state = self._ticket_state(index)
        rng = state["rng"]
        title, description = CATEGORIES[state["domain"]][1], (
            f"[SYNTHETIC DEMO] Simulated {state['domain']} service issue; no real incident is represented."
        )
        return {
            "schema_version": "1.0",
            "ticket_id": state["ticket_id"],
            "source_id": SOURCE_ID,
            "source_entity": "synthetic_demo_ticket",
            "source_ticket_id": f"demo-{self.seed}-{index:06d}",
            "title": f"[SYNTHETIC DEMO] {title}",
            "description": description,
            "category_source": state["category"],
            "category_standard": state["category"],
            "subcategory_source": None,
            "subcategory_standard": None,
            "priority_source": state["priority"],
            "priority_standard": state["priority"],
            "urgency_source": state["urgency"],
            "urgency_standard": state["urgency"],
            "impact_source": state["impact"],
            "impact_standard": state["impact"],
            "status_source": state["status"],
            "status_standard": state["status"],
            "created_at": state["created"].isoformat(),
            "updated_at": self.as_of.isoformat(),
            "resolved_at": (
                (state["created"] + timedelta(hours=state["resolution_hours"])).isoformat()
                if state["resolution_hours"] is not None else None
            ),
            "closed_at": None,
            "record_status": "observed",
            "data_origin": "synthetic",
            "mapping_version": "synthetic-generator-1.0.0",
            "attributes_source": {
                "data_origin": "synthetic",
                "generator": "opsmind-demo-generator",
                "generator_version": GENERATOR_VERSION,
                "random_seed": self.seed,
                "ticket_index": index,
                "assigned_technician_id": state["technician_id"],
                "resolution_hours": state["resolution_hours"],
            },
        }

    def iter_tickets(self, count: int = 100) -> Iterator[dict[str, Any]]:
        _validate_count(count)
        for index in range(count):
            record = self._ticket_record(index)
            validate_synthetic_record("ticket.schema.json", record)
            yield record

    def iter_technicians(self, ticket_count: int = 100) -> Iterator[dict[str, Any]]:
        _validate_count(ticket_count)
        workload = Counter()
        for index in range(ticket_count):
            state = self._ticket_state(index)
            if state["status"] != "resolved":
                workload[state["technician_profile"][0]] += 1
        for profile_name, domain, skills, level in TECHNICIAN_PROFILES:
            technician_id = _stable_id("technician", 0, profile_name)
            skill_rows = [
                {
                    "skill_id": str(uuid5(NAMESPACE_URL, f"opsmind:skill:{skill}")),
                    "proficiency_level": level if skill == domain else "L1",
                    "source_value": skill,
                }
                for skill in skills
            ]
            active_load = workload[profile_name]
            record = {
                "schema_version": "1.0",
                "technician_id": technician_id,
                "source_id": SOURCE_ID,
                "source_technician_id": f"demo-tech-{profile_name.lower()}",
                "display_name": f"[SYNTHETIC DEMO] Technician {profile_name}",
                "team_id": TEAM_IDS[domain],
                "availability_status": "busy" if active_load >= 3 else "available",
                "current_workload": float(active_load),
                "observed_at": self.as_of.isoformat(),
                "data_origin": "synthetic",
                "skills": skill_rows,
            }
            validate_synthetic_record("technician.schema.json", record)
            yield record

    def iter_assignments(self, count: int = 100) -> Iterator[dict[str, Any]]:
        _validate_count(count)
        for index in range(count):
            state = self._ticket_state(index)
            assigned_at = state["created"] + timedelta(minutes=10)
            record = {
                "schema_version": "1.0",
                "assignment_id": state["assignment_id"],
                "ticket_id": state["ticket_id"],
                "source_id": SOURCE_ID,
                "source_assignment_id": f"demo-assignment-{self.seed}-{index:06d}",
                "technician_id": state["technician_id"],
                "team_id": TEAM_IDS[state["domain"]],
                "assigned_at": assigned_at.isoformat(),
                "valid_from": assigned_at.isoformat(),
                "valid_to": (
                    (state["created"] + timedelta(hours=state["resolution_hours"])).isoformat()
                    if state["resolution_hours"] is not None else None
                ),
                "assignment_status": "completed" if state["status"] == "resolved" else "active",
                "compatibility_score": round(state["rng"].uniform(0.65, 0.99), 3),
                "score_factors": {"skill_match": "synthetic", "availability": "synthetic"},
                "decision_actor": "synthetic-demo-supervisor",
                "decision_at": assigned_at.isoformat(),
                "mapping_version": "synthetic-generator-1.0.0",
                "data_origin": "synthetic",
            }
            validate_synthetic_record("assignment.schema.json", record)
            yield record

    def iter_events(self, count: int = 100, *, delay_seconds: float = 0.0) -> Iterator[dict[str, Any]]:
        _validate_count(count)
        if delay_seconds < 0:
            raise ValueError("delay_seconds must be non-negative")
        for index in range(count):
            state = self._ticket_state(index)
            ticket = self._ticket_record(index)
            events: list[dict[str, Any]] = []
            previous_priority = {"P1": "P2", "P2": "P3", "P3": "P4", "P4": "P3"}[state["priority"]]
            if index % 5 == 0:
                events.append(self._event(index, "ticket.priority_changed", "update", state["created"] + timedelta(minutes=2),
                                          {"priority": previous_priority}, {"priority": state["priority"]}, ticket))
            events.append(self._event(index, "ticket.created", "create", state["created"], None, ticket, ticket))
            assigned_at = state["created"] + timedelta(minutes=10)
            events.append(self._event(index, "ticket.assigned", "update", assigned_at, None,
                                      {"technician_id": state["technician_id"]}, ticket))
            if state["status"] == "in_progress":
                events.append(self._event(index, "ticket.status_changed", "update", assigned_at + timedelta(minutes=5),
                                          {"status": "open"}, {"status": "in_progress"}, ticket))
            elif state["status"] == "resolved":
                resolved_at = state["created"] + timedelta(hours=state["resolution_hours"])
                events.append(self._event(index, "ticket.status_changed", "update", resolved_at,
                                          {"status": "in_progress"}, {"status": "resolved"}, ticket))
                events.append(self._event(index, "ticket.resolved", "update", resolved_at, None,
                                          {"resolution_description": "[SYNTHETIC DEMO] Simulated resolution."}, ticket))
            events.sort(key=lambda event: event["event_timestamp"])
            for event in events:
                validate_synthetic_record("ticket-event.schema.json", event)
                yield event
                if delay_seconds:
                    time.sleep(delay_seconds)

    def _event(
        self,
        index: int,
        event_type: str,
        operation: str,
        timestamp: datetime,
        old_value: dict[str, Any] | None,
        new_value: dict[str, Any] | None,
        ticket: dict[str, Any],
    ) -> dict[str, Any]:
        event_id = str(uuid5(NAMESPACE_URL, f"opsmind:event:{self.seed}:{index}:{event_type}"))
        return {
            "schema_version": "1.0",
            "event_id": event_id,
            "ticket_id": ticket["ticket_id"],
            "source_id": SOURCE_ID,
            "source_entity": "synthetic_demo_event",
            "source_record_key": f"demo-event-{self.seed}-{index}-{event_type}",
            "source_version": GENERATOR_VERSION,
            "event_type": event_type,
            "operation": operation,
            "event_timestamp": timestamp.isoformat(),
            "ingestion_timestamp": timestamp.isoformat(),
            "actor_source_id": "synthetic-demo-system",
            "old_value": old_value,
            "new_value": new_value,
            "payload": {"ticket_id": ticket["ticket_id"], "data_origin": "synthetic"},
            "data_origin": "synthetic",
        }

    def iter_metrics(self, count: int = 100) -> Iterator[dict[str, Any]]:
        _validate_count(count)
        status_counts: Counter[str] = Counter()
        category_counts: Counter[str] = Counter()
        resolution_total = 0.0
        resolved_count = 0
        for index in range(count):
            state = self._ticket_state(index)
            status_counts[state["status"]] += 1
            category_counts[state["category"]] += 1
            if state["resolution_hours"] is not None:
                resolution_total += state["resolution_hours"]
                resolved_count += 1
        metrics = {
            "tickets_incoming": count,
            "tickets_open": status_counts["open"] + status_counts["in_progress"],
            "tickets_resolved": status_counts["resolved"],
            "avg_resolution_hours": round(resolution_total / resolved_count, 2) if resolved_count else None,
            "incidents_by_category": dict(sorted(category_counts.items())),
        }
        record = {
            "schema_version": "1.0",
            "metric_id": str(uuid5(NAMESPACE_URL, f"opsmind:metrics:{self.seed}:{count}:{self.as_of.isoformat()}")),
            "source_id": SOURCE_ID,
            "data_origin": "synthetic",
            "metric_timestamp": self.as_of.isoformat(),
            "population_size": count,
            "metrics": metrics,
            "generator_version": GENERATOR_VERSION,
            "random_seed": self.seed,
        }
        validate_synthetic_record("synthetic-metric.schema.json", record)
        yield record


def _validate_count(count: int) -> None:
    if isinstance(count, bool) or not isinstance(count, int) or count < 0:
        raise ValueError("count must be a non-negative integer")
