#!/usr/bin/env bash
set -euo pipefail

# Apply numbered SQL migrations to the Compose PostgreSQL service.
docker compose exec -T postgres sh -ec \
  'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
   -c "CREATE TABLE IF NOT EXISTS schema_migrations (version text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())"'

shopt -s nullglob
for migration in db/migrations/*.sql; do
  version="$(basename "$migration" .sql)"
  applied="$(docker compose exec -T postgres sh -ec \
    "psql -v ON_ERROR_STOP=1 -U \"\$POSTGRES_USER\" -d \"\$POSTGRES_DB\" -Atc \"SELECT 1 FROM schema_migrations WHERE version = '$version'\"")"
  if [[ "$applied" == "1" ]]; then
    printf 'Already applied: %s\n' "$version"
    continue
  fi
  printf 'Applying: %s\n' "$version"
  docker compose exec -T postgres sh -ec \
    'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < "$migration"
done
