# Worker Grievance（匿名举报）

Anonymous worker grievance intake, tracking and two-way communication for ERPNext v16.
The public page is a standalone mobile-first document at **`/grievance`** and requires
no app, account, email address or phone number.

## What it does

- Worker scans one fixed QR code, chooses **Submit a report** or **Check a report**.
- Khmer is the default language; English is one tap away.
- On submit the server returns a **report number** and a one-time **12-character
  secret code**. Only an HMAC-SHA256 digest of the code is stored.
- The worker can reopen the report with the code, read compliance replies, reply
  back, and attach more photos.
- Compliance staff work in Desk: `匿名举报` workspace, report list, processing
  dashboard (`/desk/worker-grievance-dashboard`) and a desensitized register report.
- Status flow: `待处理 → 调查中 → 已解决 → 已关闭` (native Frappe Workflow).

## DocTypes

| DocType | Purpose |
|---|---|
| `Worker Grievance` | One anonymous report. Public content, status, internal investigation fields, query-code digest. |
| `Worker Grievance Message` | One message in either direction (`举报人` / `合规部门`). A top-level DocType, not a child table. |
| `Worker Grievance Settings` | Single: enable/disable the page, attachment limits, rate limits. |

Evidence is stored as **private `File` records** attached to the report or message;
it is never a public URL. The public API returns only an allow-listed projection of
each report (see `domain/public.py`), so internal findings and corrective actions
cannot leak through a future field addition.

## Roles

- `Compliance Officer` — read/write/report/export on reports and messages. Assign it
  to every staff member who handles cases. The Chinese role profile `合规专员` is
  created for convenience.
- `System Manager` — full access, can delete and reopen closed cases.
- The intake user `grievance-system@example.invalid` owns anonymous records. It has
  **no roles and no password** and must never be given desk access.

## Security model (short)

- Query codes: 60 bits from `secrets`, Crockford base32, shown once, never in a URL.
- Stored digest: HMAC-SHA256 keyed with the site `encryption_key` (not in the DB).
- Guest endpoints are POST-only; no Guest DocType permissions exist.
- Every lookup resolves the code server-side; a client-supplied report id is only
  accepted when it matches the code.
- Lookups, submissions, replies and downloads are rate-limited per hashed IP.
- Attachments are re-encoded through Pillow to remove EXIF/GPS/XMP, capped at
  2400 px and 8 MB, and downloaded only through a code-checked endpoint.
- The public page sends `no-store`, `no-referrer`, `X-Frame-Options: DENY`,
  `X-Robots-Tag: noindex` and a strict CSP; it loads no third-party resources.
- See [PRIVACY.md](PRIVACY.md) for the complete data-flow and infrastructure
  limitations (nginx/Cloudflare access logs, database backups).

## Install (dev/staging)

The app is part of the repository image. Add it to the site once:

```bash
bench --site erp.localhost install-app worker_grievance
bench --site erp.localhost migrate
bench --site erp.localhost clear-cache
```

`install.py` is idempotent and creates the role, role profile, intake user, settings
default, workflow, two native Notifications, translations, workspace and desktop icon.
Assign `Compliance Officer` (or the `合规专员` Role Profile) to the real staff accounts.

After installing a new app in a running Docker stack, recreate the containers so the
`/assets/worker_grievance` symlink exists in the frontend image:

```bash
docker compose -f dev.compose.yml up -d
```

## Tests

Offline domain/schema tests (no Frappe site needed):

```bash
cd apps/worker_grievance
PYTHONPATH=$PWD python3 -m unittest discover -s tests -p 'test_*.py' -v
```

HTTP integration checks are in `tests/http_smoke.py`; run them against a dev site:

```bash
python3 tests/http_smoke.py --base https://dev.example.com --admin-user Administrator \
  --admin-password-file ~/erp-dev/.admin-password
```

## QR code

`artifacts/grievance-qr.svg` and `artifacts/grievance-qr.png` encode the production
URL `https://erp.example.com/grievance`. `artifacts/grievance-qr-dev.*` encode the dev
URL for testing. Regenerate after a hostname change:

```bash
python3 scripts/generate_qr.py --url https://erp.example.com/grievance \
  --svg artifacts/grievance-qr.svg --png artifacts/grievance-qr.png
```

The generator uses [segno](https://pypi.org/project/segno/) only at build time; the
runtime app has no QR dependency.

## Deliberate non-goals (phase 1)

- No worker login, name, employee id, phone, email, location or device fingerprint.
- No per-department/per-person QR parameters: one static code for the whole factory.
- No third-party analytics, error-tracking SDK or CDN.
- No public attachment URL, no public DocType permission, no anonymous list/search.
