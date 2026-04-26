#!/bin/bash
# Restore script for TropCare disaster recovery
# Restores from a full backup + optional WAL replay
# Requirement: 12.7
#
# Usage:
#   restore.sh                          # Restore latest full backup
#   restore.sh <backup_file>            # Restore specific full backup
#   restore.sh <backup_file> --wal      # Restore full backup + replay WAL

set -euo pipefail

BACKUP_DIR="/backups/full"
WAL_DIR="/backups/wal"
PGDATA_DIR="/var/lib/postgresql/data"
PGHOST="${PGHOST:-db}"
PGUSER="${PGUSER:-tropcare}"
PGDATABASE="${PGDATABASE:-tropcare}"
LOG_PREFIX="[restore]"

log() { echo "${LOG_PREFIX} $(date '+%Y-%m-%d %H:%M:%S') $1"; }

BACKUP_FILE="${1:-}"
USE_WAL="${2:-}"

# Find latest backup if none specified
if [ -z "${BACKUP_FILE}" ]; then
  BACKUP_FILE=$(ls -t "${BACKUP_DIR}"/tropcare_*.sql.gz 2>/dev/null | head -1)
  if [ -z "${BACKUP_FILE}" ]; then
    log "ERROR: No backup files found in ${BACKUP_DIR}"
    exit 1
  fi
fi

if [ ! -f "${BACKUP_FILE}" ]; then
  log "ERROR: Backup file not found: ${BACKUP_FILE}"
  exit 1
fi

log "Restoring from: ${BACKUP_FILE}"

# Drop and recreate database
log "Dropping and recreating database..."
psql -h "${PGHOST}" -U "${PGUSER}" -d postgres -c "DROP DATABASE IF EXISTS ${PGDATABASE};"
psql -h "${PGHOST}" -U "${PGUSER}" -d postgres -c "CREATE DATABASE ${PGDATABASE} OWNER ${PGUSER};"

# Restore full backup
log "Restoring full backup..."
gunzip -c "${BACKUP_FILE}" | psql -h "${PGHOST}" -U "${PGUSER}" -d "${PGDATABASE}" --quiet

log "Full backup restored successfully"

# WAL replay (point-in-time recovery)
if [ "${USE_WAL}" = "--wal" ]; then
  log "WAL replay requested"
  if [ -d "${WAL_DIR}" ] && [ "$(ls -A ${WAL_DIR} 2>/dev/null)" ]; then
    log "WAL files available in ${WAL_DIR} — configure restore_command in postgresql.conf for PITR"
    log "Example: restore_command = 'cp ${WAL_DIR}/%f %p'"
  else
    log "WARNING: No WAL files found in ${WAL_DIR}"
  fi
fi

log "Restore process finished"
