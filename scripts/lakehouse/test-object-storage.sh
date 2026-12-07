#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/../.."
compose=(docker compose --profile lakehouse-admin)
bucket="${S3_BUCKET_BRONZE:-opsmind-bronze}"
object="${bucket}/_m07_smoke/object.txt"
payload='opsmind-m07-synthetic-object'

cleanup() {
  "${compose[@]}" run --rm minio-client rm --force "lake/${object}" >/dev/null 2>&1 || true
}
trap cleanup EXIT

printf '%s' "$payload" | "${compose[@]}" run -T --rm minio-client pipe "lake/${object}"
actual="$("${compose[@]}" run -T --rm minio-client cat "lake/${object}")"
[[ "$actual" == "$payload" ]] || { echo "Object read did not match uploaded bytes." >&2; exit 1; }
"${compose[@]}" run --rm minio-client rm --force "lake/${object}"
trap - EXIT
if "${compose[@]}" run --rm minio-client stat "lake/${object}" >/dev/null 2>&1; then
  echo "Smoke-test object still exists after deletion." >&2
  exit 1
fi
echo "S3 object put/read/delete passed; temporary object removed."
