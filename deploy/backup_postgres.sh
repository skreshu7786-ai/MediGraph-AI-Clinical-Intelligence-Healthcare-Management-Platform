#!/usr/bin/env bash
set -euo pipefail

BACKUP_DIR="${1:-./backups}"
TIMESTAMP="$(date +%Y%m%d_%H%M%S)"
mkdir -p "$BACKUP_DIR"

docker exec medigraph-postgres pg_dump \
  -U "${POSTGRES_USER:-medigraph_user}" \
  -d "${POSTGRES_DB:-medigraph}" \
  --format=custom \
  > "${BACKUP_DIR}/medigraph_${TIMESTAMP}.dump"

echo "Backup created: ${BACKUP_DIR}/medigraph_${TIMESTAMP}.dump"
