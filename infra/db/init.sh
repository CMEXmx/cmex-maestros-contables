#!/usr/bin/env bash
# Migraciones de maestros contables con registro en dbo.schema_migrations.
#
# - Cada script de db/migraciones corre UNA vez; queda su nombre, su SHA-256, cuándo y quién.
# - Repetibles: los que tienen «-- repetible» en sus primeras 5 líneas (solo CREATE OR ALTER, p. ej.
#   los procedimientos) vuelven a correr cuando su contenido cambia.
# - Si un script ya aplicado y NO repetible cambió, se detiene: una migración aplicada no se edita;
#   el cambio va en una nueva.
# - Base existente sin registro (p. ej. producción, creada antes de este control): no corre nada hasta
#   que se indique hasta qué número ya está aplicada con DB_INIT_BASE=006. Esos se registran sin correr.
# - DB_INIT_MODO=revisar solo lista lo pendiente, sin aplicar (para revisarlo antes, con respaldo).
# - Las contraseñas van por variables de entorno (SQLCMDPASSWORD y las de los scripts), nunca en los
#   argumentos del proceso.
set -euo pipefail

MODO="${DB_INIT_MODO:-aplicar}"
BASE="${DB_INIT_BASE:-}"
DIR=/db-init/db/migraciones

export SQLCMDPASSWORD="${DB_ADMIN_PASSWORD}"
# sqlcmd toma $(APP_DB_USER) y $(APP_DB_PASSWORD) de estas variables de entorno.
export APP_DB_USER APP_DB_PASSWORD
SQLCMD=(sqlcmd -S "${DB_HOST},${DB_PORT}" -U "${DB_ADMIN_USER}" -C -b -I -f 65001)

case "$MODO" in aplicar|revisar) ;; *) echo "[db-init] DB_INIT_MODO debe ser aplicar o revisar." >&2; exit 1 ;; esac
if [ -n "$BASE" ] && ! [[ "$BASE" =~ ^[0-9]{3}$ ]]; then
  echo "[db-init] DB_INIT_BASE debe ser el número de 3 dígitos de la última migración ya aplicada (p. ej. 006)." >&2
  exit 1
fi

consulta() {  # imprime el resultado sin encabezados
  "${SQLCMD[@]}" -d "${DB_NAME}" -h -1 -W -Q "SET NOCOUNT ON; $1"
}

echo "[db-init] Esperando disponibilidad de SQL Server en ${DB_HOST}:${DB_PORT}..."
for i in $(seq 1 30); do
  if "${SQLCMD[@]}" -Q "SELECT 1" > /dev/null 2>&1; then
    echo "[db-init] Conexión exitosa."
    break
  fi
  if [ "$i" -eq 30 ]; then
    echo "[db-init] ERROR: Tiempo de espera agotado para conectar a SQL Server." >&2
    exit 1
  fi
  sleep 2
done

echo "[db-init] Verificando existencia de base de datos ${DB_NAME}..."
if [ "$MODO" = "aplicar" ]; then
  "${SQLCMD[@]}" -Q "IF DB_ID(N'${DB_NAME}') IS NULL CREATE DATABASE [${DB_NAME}];"
elif [ "$("${SQLCMD[@]}" -h -1 -W -Q "SET NOCOUNT ON; SELECT CASE WHEN DB_ID(N'${DB_NAME}') IS NULL THEN 0 ELSE 1 END;")" = "0" ]; then
  echo "[db-init] ${DB_NAME} no existe: al aplicar se crearía y correrían todas las migraciones."
  exit 0
fi

if [ "$MODO" = "aplicar" ]; then
  consulta "IF OBJECT_ID(N'dbo.schema_migrations') IS NULL
    CREATE TABLE dbo.schema_migrations (
      version      NVARCHAR(200) NOT NULL CONSTRAINT PK_schema_migrations PRIMARY KEY,
      checksum     CHAR(64)      NOT NULL,
      aplicado_en  DATETIME2(0)  NOT NULL CONSTRAINT DF_schema_migrations_en DEFAULT (SYSUTCDATETIME()),
      aplicado_por NVARCHAR(128) NOT NULL CONSTRAINT DF_schema_migrations_por DEFAULT (SUSER_SNAME()),
      sin_correr   BIT           NOT NULL CONSTRAINT DF_schema_migrations_sin DEFAULT (0)
    );" > /dev/null
fi

registradas=$(consulta "IF OBJECT_ID(N'dbo.schema_migrations') IS NULL SELECT 0 ELSE SELECT COUNT(*) FROM dbo.schema_migrations;")
existente=$(consulta "SELECT CASE WHEN OBJECT_ID(N'mc.centros') IS NULL THEN 0 ELSE 1 END;")

if [ "$registradas" = "0" ] && [ "$existente" = "1" ]; then
  if [ -z "$BASE" ]; then
    echo "[db-init] ${DB_NAME} ya tiene el esquema mc pero no registro de migraciones." >&2
    echo "[db-init] No se corre nada: indica en DB_INIT_BASE hasta qué migración ya está aplicada (p. ej. 006)." >&2
    exit 1
  fi
  echo "[db-init] Base existente: se registran sin correr las migraciones hasta la ${BASE}."
fi

pendientes=0
for script in $(ls -v "$DIR"/*.sql); do
  nombre=$(basename "$script")
  if ! [[ "$nombre" =~ ^[0-9]{3}_[a-z0-9_]+\.sql$ ]]; then
    echo "[db-init] Nombre de migración inválido: ${nombre}" >&2
    exit 1
  fi
  suma=$(sha256sum "$script" | cut -d' ' -f1)
  repetible=0
  head -n 5 "$script" | grep -qi -- '-- repetible' && repetible=1
  previa=$(consulta "IF OBJECT_ID(N'dbo.schema_migrations') IS NOT NULL SELECT checksum FROM dbo.schema_migrations WHERE version = N'${nombre}';" | tr -d '[:space:]')

  if [ -n "$previa" ] && [ "$previa" = "$suma" ]; then
    continue
  fi
  if [ -n "$previa" ] && [ "$repetible" = "0" ]; then
    echo "[db-init] ${nombre} ya se aplicó y su contenido cambió. Una migración aplicada no se edita: crea una nueva." >&2
    exit 1
  fi
  if [ -z "$previa" ] && [ "$registradas" = "0" ] && [ "$existente" = "1" ] && [ "${nombre:0:3}" -le "$((10#$BASE))" ] 2>/dev/null; then
    if [ "$MODO" = "aplicar" ]; then
      consulta "INSERT INTO dbo.schema_migrations (version, checksum, sin_correr) VALUES (N'${nombre}', '${suma}', 1);" > /dev/null
    fi
    echo "[db-init] ${nombre}: ya estaba aplicada (DB_INIT_BASE), se registra sin correr$( [ "$MODO" = "revisar" ] && echo " (al aplicar)")."
    continue
  fi

  pendientes=$((pendientes + 1))
  if [ "$MODO" = "revisar" ]; then
    echo "[db-init] PENDIENTE: ${nombre}$( [ -n "$previa" ] && echo ' (repetible, cambió)')"
    continue
  fi
  echo "[db-init] Ejecutando ${nombre}..."
  "${SQLCMD[@]}" -d "${DB_NAME}" -i "$script"
  consulta "MERGE dbo.schema_migrations AS t USING (SELECT N'${nombre}' AS version) AS s ON t.version = s.version
    WHEN MATCHED THEN UPDATE SET checksum = '${suma}', aplicado_en = SYSUTCDATETIME(), aplicado_por = SUSER_SNAME(), sin_correr = 0
    WHEN NOT MATCHED THEN INSERT (version, checksum) VALUES (N'${nombre}', '${suma}');" > /dev/null
done

if [ "$MODO" = "revisar" ]; then
  echo "[db-init] Revisión terminada: ${pendientes} pendiente(s). No se aplicó nada."
else
  echo "[db-init] Proceso finalizado correctamente (${pendientes} aplicada(s))."
fi
