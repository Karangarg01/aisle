#!/bin/sh
# Seed the demo on first start, then serve on the port the host provides.
set -e
mkdir -p "$(dirname "${AISLE_DB:-aisle.db}")"
[ -f "${AISLE_DB:-aisle.db}" ] || python -m backend.seed
exec python -m uvicorn backend.main:create_app --factory --host 0.0.0.0 --port "${PORT:-8000}"
