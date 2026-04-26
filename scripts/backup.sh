#!/bin/bash
# Full database backup script for TropCare
# Runs every 24h via cron, retains backups for 30 days
# Requirement: 12.7

set -euo pipefail

BACKUP_DIR="/backups/full"
RETENTION_DAYS=30
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
BACKUP_FILE="${BACKUP_DIR}/tropcare_${TIMESTAMP}.sql.gz"
LOG_PREFIX="[backup]"

log() { echo "${LOG_PREFIX} $(date '+%Y-%m-%d %H:%M:%S') $1"; }

mkdir -p "${BACKUP_DIR}"

log "Starting full database backup..."

if pg_dump -h "${PGHOST:-db}" -U "${PGUSER:-tropcare}" -d "${PGDATABASE:-tropcare}" | gzip > "${BACKUP_FILE}"; then
  SIZE=$(du -h "${BACKUP_FILE}" | cut -f1)
  log "Backup completed: ${BACKUP_FILE} (${SIZE})"
else
  log "ERROR: Backup failed"
  exit 1
fi

# Remove backups older than retention period
DELETED=$(find "${BACKUP_DIR}" -name "tropcare_*.sql.gz" -mtime +${RETENTION_DAYS} -delete -print | wc -l)
if [ "${DELETED}" -gt 0 ]; then
  log "Cleaned up ${DELETED} backup(s) older than ${RETENTION_DAYS} days"
fi

log "Backup process finished"
