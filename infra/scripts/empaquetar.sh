#!/usr/bin/env bash
set -euo pipefail
VERSION="${1:-dev}"
echo "Empaquetando imágenes versión ${VERSION}..."
MC_VERSION="${VERSION}" docker compose build
