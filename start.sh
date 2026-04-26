#!/usr/bin/env bash
# TropCare — Start local development environment
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "=== TropCare — Démarrage de l'environnement local ==="

# 1. Generate JWT keys if missing
if [ ! -f secrets/jwt_private.pem ] || [ ! -f secrets/jwt_public.pem ]; then
  echo "[1/4] Génération des clés JWT RSA..."
  bash secrets/generate_keys.sh
else
  echo "[1/4] Clés JWT déjà présentes — OK"
fi

# 2. Build images
echo "[2/4] Construction des images Docker..."
docker compose build

# 3. Start infrastructure first (db + localstack), wait for healthy
echo "[3/4] Démarrage de l'infrastructure (PostgreSQL, LocalStack)..."
docker compose up -d db localstack
echo "       Attente de la disponibilité des services..."
docker compose up -d backup

# 4. Start application services
echo "[4/4] Démarrage du backend et du frontend..."
docker compose up -d backend frontend

echo ""
echo "=== TropCare est prêt ==="
echo "  Frontend : http://localhost:3000"
echo "  Backend  : http://localhost:8000"
echo "  GraphQL  : http://localhost:8000/graphql"
echo "  Swagger  : http://localhost:8000/api/docs"
echo "  PostgreSQL : localhost:5432"
echo "  LocalStack : localhost:4566"
echo ""
echo "Logs : docker compose logs -f"
echo "Arrêt : ./stop.sh"
