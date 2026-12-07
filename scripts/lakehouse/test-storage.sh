#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/../.."
profile=(--profile lakehouse-test)
spark_service=spark-test
packages="${DELTA_PACKAGE:-io.delta:delta-spark_2.13:4.3.0},${HADOOP_AWS_PACKAGE:-org.apache.hadoop:hadoop-aws:3.4.1}"

spark_submit() {
  docker compose "${profile[@]}" exec -T "$spark_service" \
    /opt/spark/bin/spark-submit --master 'local[2]' --driver-memory 1g \
    --packages "$packages" /opt/opsmind/spark_delta_smoke.py "$1"
}

cleanup() {
  if docker compose "${profile[@]}" ps --status running --services | rg -q "^${spark_service}$"; then
    spark_submit cleanup >/dev/null 2>&1 || true
  fi
  docker compose "${profile[@]}" stop "$spark_service" >/dev/null 2>&1 || true
  docker compose "${profile[@]}" rm -f "$spark_service" >/dev/null 2>&1 || true
}
trap cleanup EXIT

docker compose up -d --wait minio
curl -fsS "http://localhost:${MINIO_CONSOLE_PORT:-9001}/" -o /dev/null
./scripts/lakehouse/init-buckets.sh
./scripts/lakehouse/test-object-storage.sh

docker compose "${profile[@]}" up -d --wait "$spark_service"
spark_submit write
docker compose "${profile[@]}" restart "$spark_service"
spark_submit read
echo "MinIO console, bucket setup, object S3 operations, and Delta/S3A smoke checks passed."
