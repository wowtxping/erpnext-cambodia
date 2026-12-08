#!/usr/bin/env bash
set -euo pipefail

DIR="$(cd "$(dirname "$0")" && pwd)"
DC="$DIR/dc.sh"

if [ ! -f "$DIR/.env" ]; then
  cp "$DIR/.env.example" "$DIR/.env"
fi

set -a
# shellcheck source=/dev/null
. "$DIR/.env"
set +a

SITE_NAME="${SITE_NAME:-localhost}"
HTTP_PORT="${HTTP_PORT:-8080}"

echo "==> Building local image and starting ERPNext stack..."
"$DC" up -d --build

echo "==> Waiting for backend container..."
for _ in $(seq 1 60); do
  if "$DC" exec -T backend test -f sites/common_site_config.json >/dev/null 2>&1; then
    break
  fi
  sleep 2
done

if ! "$DC" exec -T backend test -f "sites/$SITE_NAME/site_config.json"; then
  "$DIR/init-site.sh" "$@"
else
  echo "==> Site '$SITE_NAME' already initialized."
  echo "    Open: http://localhost:$HTTP_PORT"
  echo "    To restore a VPS backup instead, copy files to local/backups/ and run ./local/restore-backup.sh"
fi
