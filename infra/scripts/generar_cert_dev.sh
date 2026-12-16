#!/usr/bin/env bash
set -euo pipefail
mkdir -p infra/nginx/certs
openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
  -keyout infra/nginx/certs/server.key \
  -out infra/nginx/certs/server.crt \
  -subj "/C=MX/ST=CDMX/L=CDMX/O=Canon/OU=TI/CN=maestros.local"
echo "Certificados de desarrollo generados en infra/nginx/certs/"
