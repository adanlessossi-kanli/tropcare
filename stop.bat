@echo off
REM TropCare — Stop local development environment
setlocal

cd /d "%~dp0"

echo === TropCare — Arret de l'environnement local ===

docker compose down

echo.
echo Tous les services sont arretes.
echo Les volumes (donnees PostgreSQL, LocalStack) sont conserves.
echo.
echo Pour tout supprimer (donnees incluses) : docker compose down -v

endlocal
