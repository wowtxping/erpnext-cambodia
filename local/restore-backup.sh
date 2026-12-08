#!/usr/bin/env bash
set -euo pipefail

DIR="$(cd "$(dirname "$0")" && pwd)"
DC="$DIR/dc.sh"
BACKUP_DIR="$DIR/backups"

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
DEVELOPER_MODE="${DEVELOPER_MODE:-1}"
INSTALL_SHIPPING="${INSTALL_SHIPPING:-0}"
INSTALL_PIECE_RATE="${INSTALL_PIECE_RATE:-0}"
IMPORT_FIXTURES=0

DB_FILE=""
PUBLIC_FILE=""
PRIVATE_FILE=""
SITE_CONFIG_FILE=""
ENCRYPTION_KEY=""
EXPLICIT_ENCRYPTION_KEY=0

usage() {
  cat <<USAGE
Usage: $0 [options]
  --db <filename-in-local/backups>            Database backup (.sql or .sql.gz)
  --public <filename-in-local/backups>        Public files tar (.tar/.tgz/.tar.gz)
  --private <filename-in-local/backups>       Private files tar (.tar/.tgz/.tar.gz)
  --site-config <filename-in-local/backups>   Backup site_config json (for encryption_key)
  --encryption-key <key>                      Explicit backup encryption key
  --install-shipping                          Also install knitwear_shipping on restored site
  --install-piece-rate                        Also install knitwear_piece_rate on restored site
  --import-fixtures                           Re-apply repo fixtures/customisations.json after restore

If no file arguments are given, the latest backup set in local/backups/ is auto-detected.
USAGE
}

while [ $# -gt 0 ]; do
  case "$1" in
    --db) DB_FILE="${2:?missing value}"; shift 2 ;;
    --public) PUBLIC_FILE="${2:?missing value}"; shift 2 ;;
    --private) PRIVATE_FILE="${2:?missing value}"; shift 2 ;;
    --site-config) SITE_CONFIG_FILE="${2:?missing value}"; shift 2 ;;
    --encryption-key) ENCRYPTION_KEY="${2:?missing value}"; EXPLICIT_ENCRYPTION_KEY=1; shift 2 ;;
    --install-shipping) INSTALL_SHIPPING=1; shift ;;
    --install-piece-rate) INSTALL_PIECE_RATE=1; shift ;;
    --import-fixtures) IMPORT_FIXTURES=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *)
      if [ -z "$DB_FILE" ] && [ -f "$1" -o -f "$BACKUP_DIR/$1" ]; then
        DB_FILE="$1"; shift
      else
        echo "Unknown argument: $1" >&2
        usage
        exit 1
      fi
      ;;
  esac
done

normalize_name() {
  local p="$1"
  [ -z "$p" ] && return 0
  basename "$p"
}

DB_BASE="$(normalize_name "$DB_FILE")"
PUBLIC_BASE="$(normalize_name "$PUBLIC_FILE")"
PRIVATE_BASE="$(normalize_name "$PRIVATE_FILE")"
CFG_BASE="$(normalize_name "$SITE_CONFIG_FILE")"

if [ -z "$DB_BASE" ]; then
  DB_PATH="$(ls -1t "$BACKUP_DIR"/*database*.sql* 2>/dev/null | head -n 1 || true)"
  if [ -z "$DB_PATH" ]; then
    DB_PATH="$(ls -1t "$BACKUP_DIR"/*.sql "$BACKUP_DIR"/*.sql.gz 2>/dev/null | head -n 1 || true)"
  fi
  if [ -z "$DB_PATH" ]; then
    echo "No database backup found in $BACKUP_DIR." >&2
    echo "Copy your VPS backup files (*-database.sql.gz, *-files.tar, *-private-files.tar, *-site_config_backup.json) into local/backups/ and retry." >&2
    exit 1
  fi
  DB_BASE="$(basename "$DB_PATH")"
fi

if [ ! -f "$BACKUP_DIR/$DB_BASE" ]; then
  echo "Database backup not found in $BACKUP_DIR/$DB_BASE" >&2
  exit 1
fi

PREFIX="${DB_BASE%-database*}"

if [ -z "$PUBLIC_BASE" ]; then
  for cand in \
    "$BACKUP_DIR/${PREFIX}-files.tar" \
    "$BACKUP_DIR/${PREFIX}-files.tgz" \
    "$BACKUP_DIR/${PREFIX}-files.tar.gz" \
    "$BACKUP_DIR/${PREFIX}-files-enc.tar"; do
    if [ -f "$cand" ]; then PUBLIC_BASE="$(basename "$cand")"; break; fi
  done
  if [ -z "$PUBLIC_BASE" ]; then
    cand="$(ls -1t "$BACKUP_DIR"/*-files.* 2>/dev/null | grep -v -- '-private-files' | head -n 1 || true)"
    [ -n "$cand" ] && PUBLIC_BASE="$(basename "$cand")"
  fi
fi

if [ -z "$PRIVATE_BASE" ]; then
  for cand in \
    "$BACKUP_DIR/${PREFIX}-private-files.tar" \
    "$BACKUP_DIR/${PREFIX}-private-files.tgz" \
    "$BACKUP_DIR/${PREFIX}-private-files.tar.gz" \
    "$BACKUP_DIR/${PREFIX}-private-files-enc.tar"; do
    if [ -f "$cand" ]; then PRIVATE_BASE="$(basename "$cand")"; break; fi
  done
  if [ -z "$PRIVATE_BASE" ]; then
    cand="$(ls -1t "$BACKUP_DIR"/*-private-files.* 2>/dev/null | head -n 1 || true)"
    [ -n "$cand" ] && PRIVATE_BASE="$(basename "$cand")"
  fi
fi

if [ -z "$CFG_BASE" ]; then
  for cand in \
    "$BACKUP_DIR/${PREFIX}-site_config_backup.json" \
    "$BACKUP_DIR/${PREFIX}-site_config_backup-enc.json"; do
    if [ -f "$cand" ]; then CFG_BASE="$(basename "$cand")"; break; fi
  done
  if [ -z "$CFG_BASE" ]; then
    cand="$(ls -1t "$BACKUP_DIR"/*site_config*.json 2>/dev/null | head -n 1 || true)"
    [ -n "$cand" ] && CFG_BASE="$(basename "$cand")"
  fi
fi

if [ -z "$ENCRYPTION_KEY" ] && [ -n "$CFG_BASE" ] && [ -f "$BACKUP_DIR/$CFG_BASE" ]; then
  ENCRYPTION_KEY="$(python3 - "$BACKUP_DIR/$CFG_BASE" <<'PY'
import json, sys
try:
    data = json.load(open(sys.argv[1], encoding="utf-8"))
    print(data.get("encryption_key") or "")
except Exception:
    print("")
PY
)"
fi

echo "==> Waiting for configurator to finish..."
for _ in $(seq 1 30); do
  if "$DC" exec -T backend test -f sites/common_site_config.json >/dev/null 2>&1; then
    break
  fi
  sleep 2
done

echo "==> Restoring backup into local site '$SITE_NAME'..."
echo "    DB:      /backups/$DB_BASE"
[ -n "$PUBLIC_BASE" ] && echo "    Public:  /backups/$PUBLIC_BASE"
[ -n "$PRIVATE_BASE" ] && echo "    Private: /backups/$PRIVATE_BASE"
[ -n "$CFG_BASE" ] && echo "    Config:  /backups/$CFG_BASE"

"$DC" exec -T \
  -e SITE_NAME="$SITE_NAME" \
  -e HTTP_PORT="$HTTP_PORT" \
  -e DB_PASSWORD="$DB_PASSWORD" \
  -e DEVELOPER_MODE="$DEVELOPER_MODE" \
  -e INSTALL_SHIPPING="$INSTALL_SHIPPING" \
  -e INSTALL_PIECE_RATE="$INSTALL_PIECE_RATE" \
  -e IMPORT_FIXTURES="$IMPORT_FIXTURES" \
  -e DB_BASE="$DB_BASE" \
  -e PUBLIC_BASE="$PUBLIC_BASE" \
  -e PRIVATE_BASE="$PRIVATE_BASE" \
  -e ENCRYPTION_KEY="$ENCRYPTION_KEY" \
  -e EXPLICIT_ENCRYPTION_KEY="$EXPLICIT_ENCRYPTION_KEY" \
  backend bash -lc '
    set -euo pipefail

    STAGE_DIR=""
    cleanup_stage() {
      if [ -n "${STAGE_DIR:-}" ] && [ -d "$STAGE_DIR" ]; then
        rm -rf "$STAGE_DIR"
      fi
    }
    trap cleanup_stage EXIT

    is_encrypted_file() {
      local p="$1"
      [ -n "$p" ] && [ -f "$p" ] && file -b "$p" | grep -qiE "AES|GPG|PGP|OpenPGP"
    }

    USE_BACKUP_DECRYPT=0
    if [ "${EXPLICIT_ENCRYPTION_KEY:-0}" = "1" ] && [ -n "${ENCRYPTION_KEY:-}" ]; then
      USE_BACKUP_DECRYPT=1
    elif is_encrypted_file "/backups/$DB_BASE" \
      || { [ -n "${PUBLIC_BASE:-}" ] && is_encrypted_file "/backups/$PUBLIC_BASE"; } \
      || { [ -n "${PRIVATE_BASE:-}" ] && is_encrypted_file "/backups/$PRIVATE_BASE"; }; then
      USE_BACKUP_DECRYPT=1
    fi

    DB_SRC="/backups/$DB_BASE"
    PUBLIC_SRC="${PUBLIC_BASE:+/backups/$PUBLIC_BASE}"
    PRIVATE_SRC="${PRIVATE_BASE:+/backups/$PRIVATE_BASE}"

    if [ "$USE_BACKUP_DECRYPT" = "1" ]; then
      if [ -z "${ENCRYPTION_KEY:-}" ]; then
        echo "Backup appears encrypted, but no encryption key was provided." >&2
        exit 1
      fi
      # Frappe decrypt_backup renames archive files in-place; stage into a writable temp dir because /backups is :ro.
      STAGE_DIR="$(mktemp -d /tmp/restore-stage.XXXXXX)"
      cp -f "/backups/$DB_BASE" "$STAGE_DIR/$DB_BASE"
      DB_SRC="$STAGE_DIR/$DB_BASE"
      if [ -n "${PUBLIC_BASE:-}" ]; then
        cp -f "/backups/$PUBLIC_BASE" "$STAGE_DIR/$PUBLIC_BASE"
        PUBLIC_SRC="$STAGE_DIR/$PUBLIC_BASE"
      fi
      if [ -n "${PRIVATE_BASE:-}" ]; then
        cp -f "/backups/$PRIVATE_BASE" "$STAGE_DIR/$PRIVATE_BASE"
        PRIVATE_SRC="$STAGE_DIR/$PRIVATE_BASE"
      fi
    fi

    ARGS=(--db-root-password "$DB_PASSWORD" --force)
    if [ -n "${PUBLIC_SRC:-}" ]; then
      ARGS+=(--with-public-files "$PUBLIC_SRC")
    fi
    if [ -n "${PRIVATE_SRC:-}" ]; then
      ARGS+=(--with-private-files "$PRIVATE_SRC")
    fi
    if [ "$USE_BACKUP_DECRYPT" = "1" ] && [ -n "${ENCRYPTION_KEY:-}" ]; then
      ARGS+=(--encryption-key "$ENCRYPTION_KEY")
    fi

    bench --site "$SITE_NAME" restore "$DB_SRC" "${ARGS[@]}"

    echo "==> Applying local isolation (DB grants, host_name, mute_emails, disable scheduler/webhooks)..."
    /home/frappe/frappe-bench/env/bin/python - << "PY"
import json, os, re
import pymysql

site = os.environ["SITE_NAME"]
port = os.environ["HTTP_PORT"]
dev_mode = int(os.environ.get("DEVELOPER_MODE", "1"))
db_root_pw = os.environ["DB_PASSWORD"]
enc_key = os.environ.get("ENCRYPTION_KEY", "")

cfg_path = f"sites/{site}/site_config.json"
cfg = json.load(open(cfg_path, encoding="utf-8"))
if enc_key:
    cfg["encryption_key"] = enc_key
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

# Ensure DB user can connect from any container IP on the Docker bridge network
common = json.load(open("sites/common_site_config.json", encoding="utf-8"))
db_host = common.get("db_host", "db")
db_port = int(common.get("db_port", 3306))
db_name = cfg["db_name"]
db_user = cfg["db_user"]
db_pw = cfg["db_password"]
assert re.fullmatch(r"[A-Za-z0-9_]+", db_name), f"unexpected db_name: {db_name}"

conn = pymysql.connect(host=db_host, port=db_port, user="root", password=db_root_pw, autocommit=True)
with conn.cursor() as cur:
    cur.execute("CREATE USER IF NOT EXISTS %s@%s IDENTIFIED BY %s", (db_user, "%", db_pw))
    cur.execute("ALTER USER %s@%s IDENTIFIED BY %s", (db_user, "%", db_pw))
    cur.execute(f"GRANT ALL PRIVILEGES ON `{db_name}`.* TO %s@%s", (db_user, "%"))
    cur.execute("FLUSH PRIVILEGES")
conn.close()
PY

    bench set-config -gp server_script_enabled 1
    bench --site "$SITE_NAME" disable-scheduler
    bench --site "$SITE_NAME" set-maintenance-mode off

    (
      cd sites
      /home/frappe/frappe-bench/env/bin/python - << "PY"
import os
import frappe

site = os.environ["SITE_NAME"]
frappe.init(site=site, sites_path=".")
frappe.connect()
try:
    if frappe.db.table_exists("Email Account"):
        frappe.db.sql("UPDATE `tabEmail Account` SET enable_outgoing=0, enable_incoming=0, default_outgoing=0")
    if frappe.db.table_exists("Webhook"):
        frappe.db.sql("UPDATE `tabWebhook` SET enabled=0")
    if frappe.db.table_exists("Email Queue"):
        frappe.db.sql("UPDATE `tabEmail Queue` SET status=%s WHERE status IN (%s, %s)", ("Cancelled", "Not Sent", "Sending"))
    frappe.db.commit()
finally:
    frappe.destroy()
PY
    )

    PUB_FILES="sites/$SITE_NAME/public/files"
    mkdir -p "$PUB_FILES"
    if [ -f /workspace/site/qc_start.js ]; then
      cp -f /workspace/site/qc_start.js "$PUB_FILES/qc_start.js"
    fi
    if [ -d /workspace/site/branding ]; then
      cp -n /workspace/site/branding/* "$PUB_FILES/" 2>/dev/null || true
    fi

    if [ "$INSTALL_SHIPPING" = "1" ]; then
      if ! bench --site "$SITE_NAME" list-apps | grep -qx "knitwear_shipping"; then
        bench --site "$SITE_NAME" install-app knitwear_shipping
      fi
    fi

    if [ "$INSTALL_PIECE_RATE" = "1" ]; then
      if ! bench --site "$SITE_NAME" list-apps | grep -qx "knitwear_piece_rate"; then
        bench --site "$SITE_NAME" install-app knitwear_piece_rate
      fi
    fi

    if [ "$IMPORT_FIXTURES" = "1" ] && [ -f /workspace/fixtures/customisations.json ] && [ -f /workspace/scripts/import_customisations.py ]; then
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
echo "Restore complete! Open: http://localhost:$HTTP_PORT"
echo "Note: scheduler is disabled and outgoing emails/webhooks are muted for safety."
