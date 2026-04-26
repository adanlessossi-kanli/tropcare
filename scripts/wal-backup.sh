#!/bin/bash
# WAL archive script for TropCare
# Called by PostgreSQL archive_command to copy WAL files
# Ensures RPO ≤ 1 hour
# Requirement: 12.7
#
# Usage (as archive_command): wal-backup.sh %p %f

set -euo pipefail

WAL_BACKUP_DIR="/backups/wal"
RETENTION_HOURS=72
LOG_PREFIX="[wal-backup]"

log() { echo "${LOG_PREFIX} $(date '+%Y-%m-%d %H:%M:%S') $1"; }

mkdir -p "${WAL_BACKUP_DIR}"

WAL_SOURCE="$1"
WAL_FILENAME="$2"
WAL_DEST="${WAL_BACKUP_DIR}/${WAL_FILENAME}"

# Do not overwrite existing archived WAL
if [ -f "${WAL_DEST}" ]; then
  log "WAL file already archived: ${WAL_FILENAME}"
  exit 0
fi

if cp "${WAL_SOURCE}" "${WAL_DEST}"; then
  log "Archived WAL: ${WAL_FILENAME}"
else
  log "ERROR: Failed to archive WAL: ${WAL_FILENAME}"
  exit 1
fi

# Clean up old WAL archives (keep 72h for safety beyond RPO requirement)
find "${WAL_BACKUP_DIR}" -name "0*" -mmin +$((RETENTION_HOURS * 60)) -delete 2>/dev/null || true
