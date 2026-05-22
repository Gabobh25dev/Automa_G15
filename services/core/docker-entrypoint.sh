#!/bin/sh
set -e

echo "[core] esperando a Redis ${REDIS_HOST}:${REDIS_PORT}..."
until python -c "import socket; s=socket.socket(); s.settimeout(2); s.connect(('${REDIS_HOST}', ${REDIS_PORT})); s.close()" 2>/dev/null; do
  sleep 2
done
echo "[core] Redis OK"

echo "[core] esperando a DB centro ${DB_CENTRO_HOST}:${DB_CENTRO_PORT}..."
until python -c "import socket; s=socket.socket(); s.settimeout(2); s.connect(('${DB_CENTRO_HOST}', ${DB_CENTRO_PORT})); s.close()" 2>/dev/null; do
  sleep 2
done
echo "[core] DB centro OK"

echo "[core] esperando a DB pagos ${DB_PAYMENTS_HOST}:${DB_PAYMENTS_PORT}..."
until python -c "import socket; s=socket.socket(); s.settimeout(2); s.connect(('${DB_PAYMENTS_HOST}', ${DB_PAYMENTS_PORT})); s.close()" 2>/dev/null; do
  sleep 2
done
echo "[core] DB pagos OK"

echo "[core] arrancando uvicorn en :${SYSTEM_CORE_PORT:-8080}"
exec uvicorn main:app --host 0.0.0.0 --port "${SYSTEM_CORE_PORT:-8080}" --workers 1
