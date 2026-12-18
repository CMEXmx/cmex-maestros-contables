#!/usr/bin/env bash
set -euo pipefail

SQLCMD="sqlcmd -S ${DB_HOST},${DB_PORT} -U ${DB_ADMIN_USER} -P ${DB_ADMIN_PASSWORD} -C -b -I -f 65001"

echo "[db-init] Esperando disponibilidad de SQL Server en ${DB_HOST}:${DB_PORT}..."
for i in $(seq 1 30); do
  if $SQLCMD -Q "SELECT 1" > /dev/null 2>&1; then
    echo "[db-init] Conexión exitosa."
    break
  fi
  if [ "$i" -eq 30 ]; then
    echo "[db-init] ERROR: Tiempo de espera agotado para conectar a SQL Server."
    exit 1
  fi
  sleep 2
done

echo "[db-init] Verificando existencia de base de datos ${DB_NAME}..."
$SQLCMD -Q "IF DB_ID(N'${DB_NAME}') IS NULL CREATE DATABASE [${DB_NAME}];"

echo "[db-init] Aplicando migraciones en ${DB_NAME}..."
for script in $(ls -v /db-init/db/migraciones/*.sql); do
  echo "[db-init] Ejecutando ${script}..."
  $SQLCMD -d "${DB_NAME}" \
    -v APP_DB_USER="${APP_DB_USER}" \
    -v APP_DB_PASSWORD="${APP_DB_PASSWORD}" \
    -i "${script}"
done

echo "[db-init] Proceso finalizado correctamente."
