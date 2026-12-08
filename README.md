# Knitwear ERP — ERPNext customisations for a knitwear factory

A set of Frappe / ERPNext v16 custom apps, database customisations and tooling used to run a sweater (knitwear) garment factory in Cambodia: quality control, piece rates, production completion, yarn and trims warehouses, a transit warehouse for outsourced work, shipping, garment measurement and an anonymous worker grievance channel.

The user interface is mainly Simplified Chinese, with English and Khmer (ខ្មែរ) labels for shop-floor users. Most screens are built for phones and tablets used on the factory floor.

**Current version: 1.3.89** (see `VERSION`). Licensed under **GPL-3.0** (see `LICENSE`).

> All company names, staff accounts, domains and logos in this repository are placeholders (`EXAMPLE KNITWEAR CO., LTD.`, `*@example.com`, `erp.example.com`). No production data is included.

---

## Stack

| Component | Version |
|---|---|
| Frappe / ERPNext | v16 (built on the `frappe/erpnext:v16.62.0` image) |
| HRMS | v16.60.x |
| Database / cache | MariaDB 11.8, Redis |
| Python / Node | as shipped in the official ERPNext v16 image |

## Repository layout

```
apps/                 Custom Frappe apps (one folder per app, see below)
fixtures/             customisations.json: Custom Fields, Client/Server Scripts, custom DocTypes
                      (QC reports), Print Formats, Reports, Workspaces, Roles, Permissions, Translations
site/                 Site-level assets: qc_start.js, PWA manifest/icons, branding images
local/                Local Docker Compose dev stack (build, start, restore a backup)
build/                Historical Dockerfile chain for production images
scripts/              Import/export of customisations, shared JS/Python sync, i18n builders, DB scripts
android/              Android WebView client (Kotlin) for the ERP site
docs/                 Operating rules, upgrade checklist, deployment notes
tests/                Repository-level offline tests (Python + Node)
AGENTS.md             Contribution rules (approval levels, never touch production without approval)
ARCHITECTURE.md       Architecture overview
MODULES.md            Index of modules and reusable components
DATA_MODEL.md         DocTypes and key field semantics
CHANGELOG.md          Full, detailed change log (Chinese)
```

## Apps

| App | What it does |
|---|---|
| `knitwear_qc` | Quality control: Quality Inspection (QC form) customisation with a tri-lingual defect library, defect photos, QC and supervisor touch signatures and return-to-draft; 18 patrol / test / audit report types (knitting, linking, label, washing, pressing, needle detection, nine-point test, moisture, button pull, seam, panel inspection, pre-final / final, recheck…); special-process spot check (QA) and full inspection (production) reports; QC inspection task dispatch; pre-production and quality meetings; real-time QA quality dashboard (Socket.IO) with defect-rate KPIs and multi-select filters; combined QC form list; Khmer UI; "remember me" login; shared camera, photo compression and signature components. |
| `knitwear_piece_rate` | Piece-rate approval per style and process (knitting, linking, finishing) with a submit / approve / return workflow, IE standard minutes, per-group approvals and locked production piece cost. Knitting rates are per dozen. |
| `completion` | Production completion orders across 8 sequential departments (knitting → panel check → linking → washing → labelling → pressing → mending → packing), shortfall reasons, skipped steps, multi-row submission per department, manager approval and return. |
| `yarn_management` | Yarn receiving (blended compositions, dye lots, nylon), AQL 2.5 sampling and lab tests, dye-lot shade cards, 2D shelf put-away, issue / return, top-up requests with three signatures and in-transit stock, dashboard. |
| `accessories_management` | Trims receiving by size run and PO, allocation of trims shared across styles, AQL 2.5 QC with photo reports, trim cards, 2D shelf map, issue (in transit after sign-off) / return, PP thread tracking, dashboard. |
| `transit_warehouse` | Send work out to knitting / linking / finishing groups and receive it back: shipments with colour rows, factory receivers, piece arrivals, outstanding quantities per group, data dashboard with Excel export. |
| `knitwear_shipping` | Truck dispatch with carton sizes and truck suggestions, signed PDF with revision history, finished-goods shipment confirmation, forwarder invoice follow-up, import / export documents and permit ledgers (prototype; document submission is still blocked). |
| `garment_measurement` | Colour / size quantity breakdown per production order, size specification sheets, piece-by-piece measurement reports with Bluetooth (HID keyboard) rulers. |
| `worker_grievance` | Anonymous worker grievance intake at `/grievance` (Khmer first, no account needed); the one-time secret code is stored only as an HMAC-SHA256 digest; two-way replies and a compliance workflow in Desk. |

> Note: several apps link to a custom `Production Order` DocType that belongs to the original site and is **not** included here. Create a compatible DocType (or a stub) before installing those apps.

## Quick start (local Docker)

Requirements: Docker Engine with `docker compose` v2 (Linux, or Windows 11 with WSL2).

```bash
cp local/.env.example local/.env      # optional: change ports / passwords
chmod +x local/*.sh
./local/up.sh                         # add --with-shipping to also install knitwear_shipping
```

The script builds the image (ERPNext + HRMS + custom apps, CJK and Khmer fonts), starts all services, creates the site `localhost`, installs the apps, copies `site/qc_start.js` and the branding images, imports `fixtures/customisations.json` and sets the timezone.

Open **http://localhost:8080** and log in as `Administrator` / `admin` (configurable in `local/.env`).

Useful commands:

```bash
./local/dc.sh exec backend bench --site localhost migrate
./local/dc.sh restart backend queue-short queue-long scheduler websocket
./local/dc.sh down          # stop, keep data
./local/dc.sh down -v       # stop and delete local data
```

See `local/README.md` for restoring a backup into the local stack.

## Deploying changes to a site

1. Update the custom apps in your image or bench.
2. Run `bench --site <site> migrate` when a release note says *migrate* (new DocTypes, fields or patches).
3. Import fixture changes with `scripts/import_customisations.py fixtures/customisations.json`.
4. Run `bench build --apps <app>` for front-end changes and clear the cache.
5. Follow `docs/UPGRADES.md` for the upgrade and rollback checklist.

## Tests

The tests run offline, without a Frappe site:

```bash
python3 -m pytest tests
for d in apps/*/tests; do python3 -m pytest "$d"; done
(cd apps/worker_grievance && python3 -m pytest tests)   # 2 tests need a real Frappe site
node apps/knitwear_shipping/tests/test_shipping_pages_offline.js
```

## Conventions

- Bump `VERSION` (semantic versioning) and add an entry at the top of `CHANGELOG.md` for every change: date, version, what changed, scope, rollback.
- Commit messages: `<type>: <summary>` (feat / fix / chore / docs / db).
- New apps must be brand-free. Do not modify `apps/frappe` or `apps/erpnext` source. Never commit secrets, `site_config.json`, `.env` files or backups.

---

## Release history

A condensed English summary. The detailed log (Chinese) is in [`CHANGELOG.md`](CHANGELOG.md). *Migrate* means `bench migrate` is needed after updating.

### 1.3.x (2026-11-30 → 2026-12-08)

- **1.3.89** — Saving a form after adding a photo to a new defect row no longer reports "saved" when the save failed.
- **1.3.88** — After a photo uploads and auto-saves, a single "Saved" toast shows for 1 second.
- **1.3.87** — Faster photos: the camera closes as soon as you tap "Done", the photo uploads in the background and only the photo field is saved; failed uploads can be retried.
- **1.3.86** — Transit shipments: separate "Add style" and "Add row" buttons, rows split by colour (bags / pieces), and receiving by colour. *Migrate.*
- **1.3.85** — Shared camera module `window.ErpCamera`: remembers the rear camera on multi-camera phones, direct gallery picker, audit fixes.
- **1.3.84** — Production-group reports show the defect column as Chinese + Khmer on two small lines.
- **1.3.83** — The "Panel inspection report" filter on the quality home now also finds submitted panel inspection reports.
- **1.3.81** — The Desk icon style defaults to "soft" on install, and once on migrate.
- **1.3.80** — Fixed the mobile Desk icon layout: equal columns, three per row, "more apps" collapsed.
- **1.3.79** — Pre-production meeting attendees add technician and merchandiser roles.
- **1.3.78** — Fixes for every finding of the v1.3.77 bug and performance audit; signatures and photos moved to private files.
- **1.3.77** — QA dashboard English titles; defect-rate colour threshold at 8%.
- **1.3.76** — Faster signatures and one shared signature dialog for all forms.
- **1.3.75** — Two new major knitting defects (tri-lingual) in the defect library.
- **1.3.73** — Transit piece arrivals can be signed and submitted.
- **1.3.72** — Every QC form and report gets a "QC group" (QA / production), with a backfill patch. *Migrate.*
- **1.3.71** — Transit receiving: filters for knitting / linking / finishing, group and process.
- **1.3.70** — Four fixes from the v1.3.69 audit.
- **1.3.69** — Filters on the QA and production QC form lists (group, inspector, verdict, date range).
- **1.3.68** — New special-process spot check (QA, one photo per item) and full inspection (production) reports. *Migrate.*
- **1.3.66** — The PWA and home-screen shortcut refresh automatically after an update (version guard, stamped assets).
- **1.3.65** — Yarn receipt: new "Add nylon" section.
- **1.3.64** — Yarn receipt: "Add dye lot" remembers the previous colour.
- **1.3.63** — Yarn receipt: dye-lot rows are entered in an "Add dye lot" dialog instead of six inputs per row.
- **1.3.62** — Yarn top-up requests with three signatures; stock moves to in transit when the production manager signs. *Migrate.*
- **1.3.61** — Yarn receipt: customer search first, and styles that share yarn as free text. *Migrate.*
- **1.3.60** — Transit "Piece arrival" button for panels arriving from other sites; hotfix for desktop icon colour errors.
- **1.3.59** — Complete list of linking processes in the transit warehouse.
- **1.3.58** — QA and production QC forms open a combined document list page. *Migrate.*
- **1.3.57** — Quality home split into "QA QC forms" and "Production QC forms".
- **1.3.56** — Khmer users see Khmer and Chinese side by side on documents.
- **1.3.55** — Transit dashboard: quantities sent out per style broken down by date.
- **1.3.54** — New transit data dashboard `/desk/transit-stats` with factory permissions and Excel export. *Migrate.*
- **1.3.53** — Completion orders: multiple rows per department, plus knitting / linking issue quantities. *Migrate.*
- **1.3.52** — Process QC accounts can search production orders.
- **1.3.51** — Khmer (ខ្មែរ) added as a user language.
- **1.3.50** — Permissions are no longer rewritten by the migrate hook.
- **1.3.49** — Defect positions shown in English and Khmer.
- **1.3.48** — Transit shipments accept two optional photos.
- **1.3.47** — Pre-production meeting "Special requirements" field, highlighted after submission. *Migrate.*
- **1.3.46** — Build image upgraded to the ERPNext / HRMS versions of the new production server.
- **1.3.45** — Transit shipments add bag count and truck plate number.
- **1.3.44** — Transit home quick filters: today / this week / this month.
- **1.3.43** — Supervisors can return a submitted, not yet signed QC form to draft.
- **1.3.42** — Trims receiving: trims shared across styles are filled in automatically for the other styles.
- **1.3.41** — One-time links / QR sign-off for shipments retired; factory receivers sign in the app.
- **1.3.40** — Shipment signatures are compressed.
- **1.3.39** — QC report defect photos capped at 100 KB, the same as other photos.
- **1.3.38** — Buttons can be shared across styles when receiving trims.
- **1.3.37** — Transit shipments become draft → confirm documents.
- **1.3.36** — Transit send dialog in three steps: department, group search, items.
- **1.3.35** — Defect records added to all 18 QC report types.
- **1.3.34** — All 18 QC report types require a QC touch signature before submission.
- **1.3.33** — New `transit_warehouse` app with home page `/desk/transit-home`.
- **1.3.32** — Piece rates: IE standard minutes per piece for knitting, linking and finishing. *Migrate.*
- **1.3.31** — Production size runs and a per-PO colour / size breakdown on production orders, with import.
- **1.3.30** — QC form: defective pieces cannot exceed the sample size.
- **1.3.29** — Trims issue deducts stock on warehouse sign-off; status "in transit".
- **1.3.27** — Shared-trim dialog takes document and received quantities and splits them by order quantity. *Migrate.*
- **1.3.26** — Main, origin, size and special labels can be shared across styles. *Migrate.*
- **1.3.25** — Trims record cards: PP thread status moved to the bottom row.
- **1.3.24** — "Add PP thread" on trims records.
- **1.3.23** — Trims 2D board: three-line shelf cards with receipt-age colours.
- **1.3.21** — QA dashboard: "all QA group / all production group" shortcuts.
- **1.3.20** — QA dashboard wording changed to "defective pieces".
- **1.3.19** — QA dashboard customer filter; all filter dialogs become multi-select.
- **1.3.18** — Defect and sample cameras show the shot immediately and compress in the background.
- **1.3.17** — Trims record cards show every trim with batch totals and variances.
- **1.3.16** — New `garment_measurement` app.
- **1.3.15** — Security and permission hardening.
- **1.3.14** — QC form: an "AQL standard" selector (AQL 2.5 / 1.5) replaces the inspection level.
- **1.3.13** — Fixed group codes being cleared on save.
- **1.3.12** — Faster client-side photo compression.
- **1.3.11** — Piece rates: combined "sleeve attach / side seam" linking row.
- **1.3.10** — "Choose from gallery" in every camera screen.
- **1.3.9** — The QC inspection print format shows the group instead of the factory.
- **1.3.8** — Knitting piece rates fixed to per dozen (12 pieces).
- **1.3.7** — Linking piece rates split sleeve attach and side seam.
- **1.3.6** — Trims receiving breakdown adds a PO column.
- **1.3.5** — QA dashboard: fixed the local Socket.IO handshake; shows polling and failure states.
- **1.3.4** — QC form style picker lists styles with report counts and the latest date.
- **1.3.3** — Style quick filter on the QC form list.
- **1.3.2** — Standalone quality meetings with a pre-production meeting template.
- **1.3.1** — Group matrix extended to 15 linking / finishing and 18 knitting groups, defaulted by process.
- **1.3.0** — Worker grievance system, first complete phase.

### 1.2.x (2026-11-13 → 2026-11-30)

- **1.2.73** — Trims: new "PO label" type and a per-row category breakdown.
- **1.2.72** — The camera picks the main rear lens on multi-camera phones and can switch lenses.
- **1.2.71** — Piece rates: optional linking premium.
- **1.2.70** — Piece-rate process fields temporarily optional.
- **1.2.69** — Trims: size-run entry, completeness check per style, merged A4 QC report.
- **1.2.68** — Mobile card home page for QC inspectors.
- **1.2.66 – 1.2.67** — QC form list: quick filters, mobile cards and a mobile filter dialog.
- **1.2.65** — The ERP desktop shortcut can be installed as a standalone window.
- **1.2.60 – 1.2.64** — Completion orders: difference reasons, manager return scope, pressing / mending order swap, review fixes; trims size runs, shared trims and AQL auto-fill.
- **1.2.59** — New yarn management app.
- **1.2.58** — Shipping: truck dispatch, signed PDFs, warehouse shipment confirmation, forwarder fee follow-up.
- **1.2.57** — Trims: mobile tri-lingual home and quarantine for rejected trims.
- **1.2.56** — New brand-free accessories (trims) management app with a 2D shelf board.
- **1.2.54 – 1.2.55** — New completion order app and mobile tweaks.
- **1.2.51 – 1.2.53** — "Remember me" on the login page.
- **1.2.46 – 1.2.50** — Installable PWA experiments; the service worker was removed and a kill switch shipped.
- **1.2.18 – 1.2.45** — Many QC form refinements: defective pieces and defect counts in separate columns, garment badge column, mobile headers, group required before signing, sample size defaults, signature dialogs.
- **1.2.9 – 1.2.16** — QA real-time dashboard layout and bilingual KPIs; piece-rate applicant role and list filters.
- **1.2.7 – 1.2.8** — QC form changes; QA dashboard renamed and counted by sample pieces.
- **1.2.5 – 1.2.6** — New finishing defects and tri-lingual photo titles.
- **1.2.0 – 1.2.4** — QA dashboard mobile optimisation; inspection task fixes.

### 1.1.x and 1.0.x (2026-11-12 → 2026-11-13)

- **1.1.0 – 1.1.9** — QC inspection task dispatch to QC groups, plus list and mobile fixes.
- **1.0.2** — Branding and login page.
- **1.0.1** — Tooling and workflow.
- **1.0.0** — First version, archiving all earlier customisations.
