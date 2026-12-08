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
DB_PASSWORD="${DB_PASSWORD:-admin}"
ADMIN_PASSWORD="${ADMIN_PASSWORD:-admin}"
DEVELOPER_MODE="${DEVELOPER_MODE:-1}"
INSTALL_SHIPPING="${INSTALL_SHIPPING:-0}"
RECREATE=0

for arg in "$@"; do
  case "$arg" in
    --with-shipping) INSTALL_SHIPPING=1 ;;
    --recreate) RECREATE=1 ;;
    *)
      echo "Unknown option: $arg" >&2
      echo "Usage: $0 [--with-shipping] [--recreate]" >&2
      exit 1
      ;;
  esac
done

echo "==> Checking local site '$SITE_NAME'..."
if "$DC" exec -T backend test -f "sites/$SITE_NAME/site_config.json"; then
  if [ "$RECREATE" -ne 1 ]; then
    echo "Site '$SITE_NAME' already exists. Pass --recreate to wipe and rebuild it."
    exit 0
  fi
  echo "==> Dropping existing site '$SITE_NAME' (--recreate)..."
  "$DC" exec -T -e SITE_NAME="$SITE_NAME" -e DB_PASSWORD="$DB_PASSWORD" backend \
    bash -lc 'bench drop-site "$SITE_NAME" --db-root-password "$DB_PASSWORD" --force --no-backup'
fi

echo "==> Creating fresh site '$SITE_NAME' with erpnext + hrms + knitwear_qc + knitwear_piece_rate + completion + accessories_management + yarn_management + worker_grievance + garment_measurement + transit_warehouse..."
INSTALL_FLAGS="--install-app erpnext --install-app hrms --install-app knitwear_qc --install-app knitwear_piece_rate --install-app completion --install-app accessories_management --install-app yarn_management --install-app worker_grievance --install-app garment_measurement --install-app transit_warehouse"
if [ "$INSTALL_SHIPPING" = "1" ]; then
  INSTALL_FLAGS="$INSTALL_FLAGS --install-app knitwear_shipping"
fi

"$DC" exec -T \
  -e SITE_NAME="$SITE_NAME" \
  -e DB_PASSWORD="$DB_PASSWORD" \
  -e ADMIN_PASSWORD="$ADMIN_PASSWORD" \
  -e INSTALL_FLAGS="$INSTALL_FLAGS" \
  backend bash -lc '
    set -euo pipefail
    # shellcheck disable=SC2086
    bench new-site "$SITE_NAME" \
      --mariadb-user-host-login-scope="%" \
      --db-root-password "$DB_PASSWORD" \
      --admin-password "$ADMIN_PASSWORD" \
      $INSTALL_FLAGS
  '

echo "==> Copying site/qc_start.js & branding assets, importing fixtures/customisations.json..."
"$DC" exec -T \
  -e SITE_NAME="$SITE_NAME" \
  -e HTTP_PORT="$HTTP_PORT" \
  -e DEVELOPER_MODE="$DEVELOPER_MODE" \
  backend bash -lc '
    set -euo pipefail
    PUB_FILES="sites/$SITE_NAME/public/files"
    mkdir -p "$PUB_FILES"
    if [ -f /workspace/site/qc_start.js ]; then
      cp -f /workspace/site/qc_start.js "$PUB_FILES/qc_start.js"
    fi
    if [ -d /workspace/site/branding ]; then
      cp -f /workspace/site/branding/* "$PUB_FILES/" 2>/dev/null || true
    fi

    python3 - << "PY"
import json, os
site = os.environ["SITE_NAME"]
port = os.environ["HTTP_PORT"]
dev_mode = int(os.environ.get("DEVELOPER_MODE", "1"))
cfg_path = f"sites/{site}/site_config.json"
cfg = json.load(open(cfg_path, encoding="utf-8"))
includes = cfg.get("app_include_js")
if isinstance(includes, str):
    includes = [includes]
elif not isinstance(includes, list):
    includes = []
includes = [x for x in includes if not str(x).split("?")[0].endswith("/files/qc_start.js")]
includes.append("/files/qc_start.js?v=20261201a")
cfg["app_include_js"] = includes
cfg["host_name"] = f"http://localhost:{port}"
cfg["mute_emails"] = 1
cfg["developer_mode"] = dev_mode
with open(cfg_path, "w", encoding="utf-8") as f:
    json.dump(cfg, f, indent=1)
PY

    bench set-config -gp server_script_enabled 1
    bench --site "$SITE_NAME" disable-scheduler
    bench --site "$SITE_NAME" execute frappe.db.set_single_value \
      --args '\''["System Settings", "time_zone", "Asia/Bangkok"]'\''

    if [ -f /workspace/fixtures/customisations.json ] && [ -f /workspace/scripts/import_customisations.py ]; then
      (
        cd sites
        FRAPPE_SITE="$SITE_NAME" /home/frappe/frappe-bench/env/bin/python \
          /workspace/scripts/import_customisations.py /workspace/fixtures/customisations.json
      )
    fi

    if [ -f /workspace/scripts/db/set_week_start_monday.py ]; then
      (
        cd sites
        FRAPPE_SITE="$SITE_NAME" /home/frappe/frappe-bench/env/bin/python \
          /workspace/scripts/db/set_week_start_monday.py
      )
    fi

    bench --site "$SITE_NAME" migrate
    bench --site "$SITE_NAME" clear-cache
  '

echo "==> Restarting application workers..."
"$DC" restart backend frontend websocket queue-short queue-long scheduler

echo ""
echo "Ready! Open: http://localhost:$HTTP_PORT"
echo "Login: Administrator / (password in local/.env)"
