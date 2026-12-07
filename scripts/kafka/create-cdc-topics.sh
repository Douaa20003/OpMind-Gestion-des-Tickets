#!/usr/bin/env bash
set -euo pipefail

project_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$project_root"
topic_prefix="${CDC_TOPIC_PREFIX:-opsmind}"
retention_ms="${CDC_TOPIC_RETENTION_MS:-604800000}"
tables=(tickets technicians technician_skills skills assignments ticket_events support_teams data_sources)

for table in "${tables[@]}"; do
  topic="${topic_prefix}.public.${table}"
  docker compose exec -T kafka /opt/kafka/bin/kafka-topics.sh \
    --bootstrap-server kafka:19092 --create --if-not-exists \
    --topic "$topic" --partitions 1 --replication-factor 1 \
    --config cleanup.policy=delete --config retention.ms="$retention_ms"
  docker compose exec -T kafka /opt/kafka/bin/kafka-configs.sh \
    --bootstrap-server kafka:19092 --alter --entity-type topics \
    --entity-name "$topic" \
    --add-config "cleanup.policy=delete,retention.ms=$retention_ms"
done
