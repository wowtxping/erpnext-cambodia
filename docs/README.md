# ERPNext — /opt/erpnext

ERPNext 16.37.0, deployed with the official `frappe_docker` compose files.

## What runs here

Compose project name: `erpnext`.

10 services, from a **pinned** frappe_docker checkout:

| file | role |
| --- | --- |
| `frappe_docker/compose.yaml` | the 7 core services |
| `frappe_docker/overrides/compose.mariadb.yaml` | MariaDB 11.8 |
| `frappe_docker/overrides/compose.redis.yaml` | redis-cache + redis-queue |
| `docker-compose.override.yaml` | **our** deviations (see below) |

The frappe_docker commit is recorded in `FRAPPE_DOCKER_COMMIT`. Update the
checkout deliberately; do not let `main` drift under the deployment.

## Operating it

Always use the wrapper — it passes the right `-f`/`--env-file` flags:

    /opt/erpnext/dc.sh ps
    /opt/erpnext/dc.sh logs -f backend
    /opt/erpnext/dc.sh exec backend bench --site erp.example.com list-apps
    /opt/erpnext/dc.sh down          # stop
    /opt/erpnext/dc.sh up -d         # start

`bench` only exists inside the containers; there is no host bench.

## Access

- Public: **https://erp.example.com** (Cloudflare Tunnel → `http://localhost:8080`)
- Origin: `127.0.0.1:8080` only — never published on 0.0.0.0
- The tunnel (`<tunnel>`) also serves `crm.example.com`; routing is by hostname
  in `/etc/cloudflared/config.yml`
- Login: `Administrator` — password is in `.env` (`ADMIN_PASSWORD`)

## Deliberate deviations from upstream defaults

In `docker-compose.override.yaml`, each with its reason:

1. **frontend published on `127.0.0.1:8080`** instead of using
   `overrides/compose.noproxy.yaml` (whose default `8080:8080` binds 0.0.0.0).
   Do NOT add `compose.noproxy.yaml` back: compose merges `ports` by appending,
   so you would publish the same host port twice and the deploy fails.
2. **`queue-long` runs `--queue long`** only. Upstream ships `queue-short` as
   `--queue short,default` and `queue-long` as `--queue long,default,short`, so
   `default` and `short` are each consumed by two containers. On this 2 vCPU host
   that is two wasted worker processes.
3. **`mem_limit` on every service** so ERPNext cannot exhaust the host and OOM
   the another app stack on the same machine.

## Settings that are wrong by default — already fixed

- **Scheduler**: `bench new-site` leaves it **disabled**. Enabled with
  `bench --site erp.example.com enable-scheduler`. Without this, recurring
  invoices, stock updates and the email queue never run.
- **time_zone**: Frappe defaults to **Asia/Kolkata** (its own origin), which
  shifts every document date and accounting period. Set to **Asia/Bangkok
  (UTC+7)** in System Settings. Verify with:
  `dc.sh exec backend bench --site erp.example.com execute frappe.utils.now`
  and compare against `date -u`.
- **`host_name`**: set to `https://erp.example.com` so links and emails do not
  point at http.
- **`socketio_port: 9000`**: harmless — leave it. The client only uses that value
  when `window.dev_server` is true (dev mode). In production it connects to
  `window.location.origin/socket.io`, which nginx proxies to `websocket:9000`.

## Backups

`/etc/cron.d/erpnext-backup` runs `/opt/erpnext/backup.sh` daily at 03:15:
`bench --site all backup --with-files`, then prunes backups older than 14 days.

Backups land inside the `sites` volume at `<site>/private/backups/`. They are on
the **same host** — copy them off-host (rsync/restic/rclone) if the data matters.
Log: `/var/log/erpnext-backup.log`.

Not used: upstream's `overrides/compose.backup-cron.yaml`, because it runs the
`mcuadros/ofelia` image with `/var/run/docker.sock` mounted — that hands
container-root to a third-party image on an otherwise locked-down host.

## Upgrading

    # 1. back up first
    /opt/erpnext/backup.sh
    # 2. bump ERPNEXT_VERSION in .env to the new concrete tag
    # 3. pull + recreate
    /opt/erpnext/dc.sh pull && /opt/erpnext/dc.sh up -d
    # 4. migrate
    /opt/erpnext/dc.sh exec backend bench --site erp.example.com migrate

Never run an unpinned tag (`latest` / `v16`): `PULL_POLICY=missing` is set here on
purpose so a plain restart cannot silently change the version.

## Capacity note

This host has **2 vCPU / 7.7 GiB**, shared with another app. Fine for 2-3
occasional users. Reporting, month-end closing and stock reconciliation will be
slow. If usage grows, move to a 4+ vCPU machine.
