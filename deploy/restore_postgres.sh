#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -lt 1 ]; then
  echo "Usage: $0 <path-to-backup.dump>"
  exit 1
fi

DUMP_FILE="$1"
docker exec -i medigraph-postgres pg_restore \
  -U "${POSTGRES_USER:-medigraph_user}" \
  -d "${POSTGRES_DB:-medigraph}" \
  --clean --if-exists \
  < "$DUMP_FILE"

echo "Database restored from: $DUMP_FILE"
