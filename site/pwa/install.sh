#!/bin/sh
# Install the Knitwear ERP PWA assets into the ERPNext site's public dir.
#
# Files land in the `erpnext_sites` docker volume, which nginx serves directly
# from the site root (/home/frappe/frappe-bench/sites/<site>/public/<uri> ->
# https://<site>/<uri>). Nothing in the containers or the image is touched, so
# this survives `docker compose up`, image upgrades and bench migrations.
#
# pwa.js registers no service worker. sw.js is published only as a KILL SWITCH
# for devices that registered the experimental worker on 2026-11-22/23 — it has
# no fetch listener and unregisters itself. Do not delete it while devices may
# still hold the old registration: a 404 leaves the old worker in place.
#
#   cd /opt/erpnext/pwa && ./install.sh
set -eu

SITE=erp.example.com
VOL=/var/lib/docker/volumes/erpnext_sites/_data
DEST="$VOL/$SITE/public"
HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)

[ -d "$DEST" ] || { echo "site public dir not found: $DEST" >&2; exit 1; }
[ -f "$HERE/icons/pwa-icon-192.png" ] || { echo "run gen_icons.py first" >&2; exit 1; }

install -m 644 "$HERE/manifest.json" "$HERE/pwa.js" "$HERE/sw.js" "$DEST/"
install -m 644 "$HERE"/icons/pwa-icon-180.png "$HERE"/icons/pwa-icon-192.png \
	"$HERE"/icons/pwa-icon-512.png "$DEST/"
chown 1000:1000 "$DEST"/manifest.json "$DEST"/pwa.js "$DEST"/sw.js "$DEST"/pwa-icon-*.png

rm -f "$DEST"/pwa-icon-maskable-512.png

echo "installed into $DEST"
ls -l "$DEST"/manifest.json "$DEST"/pwa.js "$DEST"/sw.js "$DEST"/pwa-icon-*.png
