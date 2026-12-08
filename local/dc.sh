#!/usr/bin/env bash
set -euo pipefail

export MSYS_NO_PATHCONV=1

DIR="$(cd "$(dirname "$0")" && pwd)"
ENV_FILE="$DIR/.env"

if [ ! -f "$ENV_FILE" ]; then
  cp "$DIR/.env.example" "$ENV_FILE"
  echo "Created $ENV_FILE from .env.example"
fi

exec docker compose \
  --project-name knitwear-erp-local \
  --env-file "$ENV_FILE" \
  -f "$DIR/compose.yaml" \
  "$@"
