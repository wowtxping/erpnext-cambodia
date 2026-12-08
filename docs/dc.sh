#!/bin/sh
# Convenience wrapper for the ERPNext stack in /opt/erpnext.
#
# The stack is assembled from a pinned frappe_docker checkout plus the env and
# overrides in this directory, so every docker compose invocation has to pass
# the same -f flags. Use this wrapper instead of remembering them.
#
#   /opt/erpnext/dc.sh ps
#   /opt/erpnext/dc.sh logs -f backend
#   /opt/erpnext/dc.sh exec backend bench --site erp.example.com list-apps
#
# frappe_docker is pinned to the commit recorded in FRAPPE_DOCKER_COMMIT.
set -e
BASE=/opt/erpnext
exec docker compose \
  --project-name erpnext \
  --env-file "$BASE/.env" \
  -f "$BASE/frappe_docker/compose.yaml" \
  -f "$BASE/frappe_docker/overrides/compose.mariadb.yaml" \
  -f "$BASE/frappe_docker/overrides/compose.redis.yaml" \
  -f "$BASE/docker-compose.override.yaml" \
  "$@"
