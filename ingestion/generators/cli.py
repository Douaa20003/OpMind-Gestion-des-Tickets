"""Explicit CLI for writing synthetic JSONL samples to an ignored local path."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Iterable

from ingestion.generators.synthetic import SyntheticDataGenerator
from ingestion.settings import settings


def _write_jsonl(path: Path, records: Iterable[dict[str, Any]]) -> int:
    count = 0
    with path.open("w", encoding="utf-8") as stream:
        for record in records:
            stream.write(json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n")
            count += 1
    return count


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, default=settings.synthetic_default_count, help="number of ticket records")
    parser.add_argument("--seed", type=int, default=settings.synthetic_seed)
    parser.add_argument("--as-of", default=settings.synthetic_as_of)
    parser.add_argument("--output-dir", type=Path, required=True, help="write location; ignored data/samples is recommended")
    parser.add_argument("--event-delay-seconds", type=float, default=settings.synthetic_event_delay_seconds)
    args = parser.parse_args()
    if args.count < 0:
        parser.error("--count must be non-negative")
    if args.event_delay_seconds < 0:
        parser.error("--event-delay-seconds must be non-negative")

    args.output_dir.mkdir(parents=True, exist_ok=True)
    generator = SyntheticDataGenerator(seed=args.seed, as_of=args.as_of)
    counts = {
        "tickets.jsonl": _write_jsonl(args.output_dir / "tickets.jsonl", generator.iter_tickets(args.count)),
        "technicians.jsonl": _write_jsonl(
            args.output_dir / "technicians.jsonl", generator.iter_technicians(args.count)
        ),
        "assignments.jsonl": _write_jsonl(
            args.output_dir / "assignments.jsonl", generator.iter_assignments(args.count)
        ),
        "events.jsonl": _write_jsonl(
            args.output_dir / "events.jsonl",
            generator.iter_events(args.count, delay_seconds=args.event_delay_seconds),
        ),
        "metrics.jsonl": _write_jsonl(args.output_dir / "metrics.jsonl", generator.iter_metrics(args.count)),
    }
    for filename, record_count in counts.items():
        print(f"{filename}: {record_count} records")


if __name__ == "__main__":
    main()
