# Privacy and anonymity notes

This document is written for the compliance owner and the IT administrator. It
describes what the application stores, what it deliberately does not store, and
which infrastructure logs remain outside the application's control.

## 1. Data minimisation

The public form asks for three things only:

1. an optional category;
2. the report text (required);
3. up to three photos (optional).

It does **not** ask for, derive or store:

- name, employee number, department, phone, email, address;
- GPS coordinates or IP-derived location;
- device model, advertising id, fingerprint, canvas/WebGL signature;
- ERPNext user, session user, owner or `modified_by` of the reporter;
- the plaintext query code after the response is sent.

## 2. Where anonymity is enforced

- `Worker Grievance.owner` and `.modified_by` are forced to
  `grievance-system@example.invalid` both in the controller and inside
  `security.anonymous_identity()`. The role-less intake user has no password and no
  desk roles.
- `File.owner`, `Email Queue.owner` and every other side effect created inside a
  submission happen under the same intake identity.
- The public API never returns `handler`, `first_response_on`,
  `internal_findings`, `corrective_action`, `query_code_hash`, `owner`, `modified_by`
  or any raw `as_dict()`. The projection is an allow-list in `domain/public.py`.
- No DocType grants any permission to `Guest`. The only guest surface is four
  POST-only whitelisted methods.
- The worker page is a standalone HTML document: no ERPNext navbar, no website
  search, no login widget, no analytics, no external font/CDN request.
- The page is excluded from the sitemap and marked `noindex, nofollow, noarchive`.

## 3. Query code handling

- 12 characters from Crockford base32 = 60 bits, generated with `secrets.choice`.
- The digest is `HMAC-SHA256(site_encryption_key, "worker-grievance:v1:" + code)`.
  The key lives in `site_config.json`, not in the database, so a database dump alone
  cannot be brute-forced offline.
- The plaintext code exists only in the HTTP response body. It must never be added
  to a URL, a log line, an email, a notification, a comment or a Desk field.
- Guest endpoints accept only `POST`; the page never writes the code to
  `localStorage`, `sessionStorage`, a URL parameter or browser history. A page reload
  loses the code by design.
- Losing the code is irreversible. There is no name/phone/email recovery path.

## 4. Application logs

- Frappe `Error Log`: unhandled exceptions store a traceback without local variable
  values. Application code never includes the query code in an exception message.
- Frappe `Access Log`: the app does not call `make_access_log` for submissions,
  lookups or evidence downloads.
- `Notification Log`, `Email Queue` and native Notification bodies contain the report
  number only — never the report text, category, attachment names or the code.
- Rate-limit keys contain a truncated HMAC of the source IP, never the plaintext IP,
  and expire with the rate-limit window.

## 5. Infrastructure limits (outside the app)

These layers are operated by IT/Cloudflare and are **not** anonymised by this app:

- **nginx access log** records IP, timestamp, method, path, status, user agent and
  referrer. The path is always `/grievance` or
  `/api/method/worker_grievance.api.*`; POST bodies (which contain the report text and
  code) are not logged. The timestamp still correlates a visit with a submission.
- **Cloudflare** (tunnel/proxy) records IP, TLS metadata, request path, user agent and
  may keep security event logs. Cloudflare Access must not be enabled on `/grievance`
  (it would require an identity).
- **MariaDB backups** contain report content, message content and the query-code
  digest (not the code). Protect backups like HR investigation records.
- **Private files** live on the `sites` volume under `private/files`. They are
  excluded from public URLs but are included in filesystem/volume backups.
- **Frappe scheduler/worker logs** may record job arguments; our notification jobs
  receive only a report name.

If the threat model requires hiding the *fact* of a visit, the only complete answer is
to disable or truncate access logging for `/grievance` at nginx/Cloudflare and to
rotate/limit backup access. That is an infrastructure decision recorded here so it is
not mistaken for an application guarantee.

## 6. Attachments

- Accepted formats: JPEG, PNG, WebP. Animated images are rejected.
- Maximum: 3 files per submission/reply, 8 MB each (configurable).
- Every image is decoded and re-encoded: EXIF, GPS, XMP, IPTC, embedded thumbnails
  and PNG text chunks are dropped; orientation is baked into pixels; the long edge is
  capped at 2400 px.
- Files are private `File` records attached to the report or message. The only
  download path is `download_attachment`, which requires a valid query code and
  checks that the file belongs to that report (directly or through one of its
  messages). Guest access to `/private/files/...` is denied by Frappe.

## 7. Notifications

Two native Frappe Notifications fire on:

- a new report: subject "新的匿名举报", body contains the report number only;
- a new **worker** message: subject "举报人补充消息", body contains the report number
  only.

Recipients are users holding `Compliance Officer`. Notification Log rows are created
by a background job after commit, so their owner is the system worker identity, not
the reporter's session.

## 8. Retention

The app does not auto-delete records. Recommended policy (to be approved by the
compliance owner and legal):

- keep open cases until closure plus the local limitation period;
- after closure, keep the desensitized register and delete `content`, messages and
  attachments when the investigation retention period ends;
- keep database and volume backups on the same retention schedule, because deleting a
  row does not remove it from an older backup.

## 9. Worker-facing notice

The page states, in Khmer and English:

- no name, worker id, phone, email, location or device information is collected;
- retaliation, threats or discrimination against a reporter are prohibited;
- only the compliance team can see the report;
- the secret code is shown once and cannot be recovered.
