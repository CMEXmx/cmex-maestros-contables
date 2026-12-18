# Maestros Contables (API & Base de Datos)

Servicio corporativo de Contabilidad para la administración de catálogos, centros de costo,
vigencias organizacionales y resolución dinámica de cadenas contables.

Consumidores de la API (alta, rotación y baja de llaves): [docs/consumidores-y-llaves.md](docs/consumidores-y-llaves.md).

## Arranque rápido en desarrollo

1. Generar certificados TLS locales:
   ./infra/scripts/generar_cert_dev.sh
2. Levantar contenedores:
   docker compose --profile solo-desarrollo up -d --build
3. Cargar semilla inicial y probar:
   docker compose exec -T db /opt/mssql-tools18/bin/sqlcmd -S localhost -U sa -P "CambiaEstaPasswordSegura123!" -C -I -d cmex_maestros_contables < db/datos/semilla_inicial.sql
   curl -k https://localhost/salud/lista
# cmex-maestros-contables
