#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/../.."
compose=(docker compose --profile lakehouse-admin)

for bucket in \
  "${S3_BUCKET_BRONZE:-opsmind-bronze}" \
  "${S3_BUCKET_SILVER:-opsmind-silver}" \
  "${S3_BUCKET_GOLD:-opsmind-gold}" \
  "${S3_BUCKET_CHECKPOINTS:-opsmind-checkpoints}"; do
  "${compose[@]}" run --rm minio-client mb --ignore-existing "lake/${bucket}"
done
