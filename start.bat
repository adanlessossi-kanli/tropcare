@echo off
REM TropCare — Start local development environment
setlocal

cd /d "%~dp0"

echo === TropCare — Demarrage de l'environnement local ===

REM 1. Generate JWT keys if missing
if not exist "secrets\jwt_private.pem" (
    goto :genkeys
)
if not exist "secrets\jwt_public.pem" (
    goto :genkeys
)
echo [1/4] Cles JWT deja presentes — OK
goto :build

:genkeys
echo [1/4] Generation des cles JWT RSA...
where openssl >nul 2>&1
if %errorlevel% neq 0 (
    echo ERREUR: openssl introuvable. Installez OpenSSL ou generez les cles manuellement.
    echo   openssl genrsa -out secrets\jwt_private.pem 2048
    echo   openssl rsa -in secrets\jwt_private.pem -pubout -out secrets\jwt_public.pem
    exit /b 1
)
if not exist "secrets" mkdir secrets
openssl genrsa -out secrets\jwt_private.pem 2048
openssl rsa -in secrets\jwt_private.pem -pubout -out secrets\jwt_public.pem

:build
REM 2. Build images
echo [2/4] Construction des images Docker...
docker compose build
if %errorlevel% neq 0 (
    echo ERREUR: Echec de la construction des images.
    exit /b 1
)

REM 3. Start infrastructure
echo [3/4] Demarrage de l'infrastructure (PostgreSQL, LocalStack)...
docker compose up -d db localstack
docker compose up -d backup

REM 4. Start application services
echo [4/4] Demarrage du backend et du frontend...
docker compose up -d backend frontend

echo.
echo === TropCare est pret ===
echo   Frontend : http://localhost:3000
echo   Backend  : http://localhost:8000
echo   GraphQL  : http://localhost:8000/graphql
echo   Swagger  : http://localhost:8000/api/docs
echo   PostgreSQL : localhost:5432
echo   LocalStack : localhost:4566
echo.
echo Logs : docker compose logs -f
echo Arret : stop.bat

endlocal
