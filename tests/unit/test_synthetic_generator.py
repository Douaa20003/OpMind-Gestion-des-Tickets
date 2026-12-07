from __future__ import annotations

from itertools import islice

import pytest

from ingestion.generators.synthetic import SyntheticDataGenerator


def test_generated_records_validate_against_contracts_and_mark_origin():
    generator = SyntheticDataGenerator(seed=17)
    tickets = list(generator.iter_tickets(5))
    technicians = list(generator.iter_technicians(5))
    assignments = list(generator.iter_assignments(5))
    events = list(generator.iter_events(5))
    metrics = list(generator.iter_metrics(5))

    assert len(tickets) == len(assignments) == 5
    assert len(technicians) == 8
    assert all(
        record["data_origin"] == "synthetic"
        for group in (tickets, technicians, assignments, events, metrics)
        for record in group
    )
    assert all("[SYNTHETIC DEMO]" in record["title"] for record in tickets)
    assert metrics[0]["metrics"]["tickets_incoming"] == 5


def test_generator_is_reproducible_for_same_seed_and_as_of():
    first = SyntheticDataGenerator(seed=99)
    second = SyntheticDataGenerator(seed=99)
    assert list(first.iter_tickets(4)) == list(second.iter_tickets(4))
    assert list(first.iter_events(4)) == list(second.iter_events(4))
    assert list(first.iter_metrics(4)) == list(second.iter_metrics(4))


def test_different_seed_changes_records():
    first = list(SyntheticDataGenerator(seed=1).iter_tickets(5))
    second = list(SyntheticDataGenerator(seed=2).iter_tickets(5))
    assert first[0]["ticket_id"] != second[0]["ticket_id"]


def test_limits_and_event_iteration_are_bounded():
    generator = SyntheticDataGenerator(seed=2)
    assert len(list(generator.iter_tickets(3))) == 3
    assert len(list(islice(generator.iter_events(100), 4))) == 4
    with pytest.raises(ValueError, match="non-negative"):
        list(generator.iter_tickets(-1))
    with pytest.raises(ValueError, match="timezone"):
        SyntheticDataGenerator(seed=2, as_of="2026-12-07T00:00:00")


def test_metrics_are_consistent_with_generated_ticket_statuses():
    generator = SyntheticDataGenerator(seed=8)
    tickets = list(generator.iter_tickets(20))
    metric = next(generator.iter_metrics(20))["metrics"]
    statuses = [ticket["status_standard"] for ticket in tickets]
    assert metric["tickets_incoming"] == len(tickets)
    assert metric["tickets_open"] == statuses.count("open") + statuses.count("in_progress")
    assert metric["tickets_resolved"] == statuses.count("resolved")
    assert sum(metric["incidents_by_category"].values()) == len(tickets)


def test_event_timestamps_are_ordered_and_refer_to_generated_ticket():
    events = list(SyntheticDataGenerator(seed=4).iter_events(1))
    times = [event["event_timestamp"] for event in events]
    assert times == sorted(times)
    assert len({event["ticket_id"] for event in events}) == 1
