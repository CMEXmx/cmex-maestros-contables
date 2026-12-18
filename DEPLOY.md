# Guía de Despliegue — Maestros Contables

1. Copiar .env.example a .env con permisos 600 y completar secretos de QA/Producción.
2. Configurar COMPOSE_FILE=docker-compose.yml:docker-compose.prod.yml en .env.
3. Colocar certificado TLS y llave privada en infra/nginx/certs/server.crt y server.key.
4. Ejecutar docker compose up -d. db-init aplicará migraciones pendientes antes de arrancar api y worker.
5. Registrar en CONSUMIDORES la llave pública de cada sistema que usará la API (Business Trip incluido): ver docs/consumidores-y-llaves.md.
