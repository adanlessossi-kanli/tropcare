#!/usr/bin/env bash
# TropCare — Stop local development environment
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "=== TropCare — Arrêt de l'environnement local ==="

docker compose down

echo ""
echo "Tous les services sont arrêtés."
echo "Les volumes (données PostgreSQL, LocalStack) sont conservés."
echo ""
echo "Pour tout supprimer (données incluses) : docker compose down -v"
