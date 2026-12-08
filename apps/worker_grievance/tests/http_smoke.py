#!/usr/bin/env python3
"""End-to-end HTTP checks for the worker grievance app.

Runs against a dev site (default http://127.0.0.1:8080) and creates temporary
reports/users, then removes them. Never run it against production.

    python3 tests/http_smoke.py --admin-password-file ~/erp-dev/.admin-password
"""

from __future__ import annotations

import argparse
import base64
import html
import io
import json
import random
import re
import secrets
import string
import sys
import time
from pathlib import Path
from urllib.parse import quote

import requests
from PIL import Image, ImageDraw

PASSED = 0
FAILED = 0
NOTES: list[str] = []


def check(name: str, condition: bool, detail: str = "") -> bool:
	global PASSED, FAILED
	if condition:
		PASSED += 1
		print(f"  PASS  {name}")
		return True
	FAILED += 1
	print(f"  FAIL  {name}" + (f" :: {detail}" if detail else ""))
	return False


def section(title: str) -> None:
	print(f"\n== {title} ==")


def mask_code(code: str) -> str:
	return (code[:4] + "…") if code else "(none)"


class Client:
	def __init__(self, base: str):
		self.base = base.rstrip("/")
		self.session = requests.Session()
		self.csrf = ""

	def url(self, path: str) -> str:
		return f"{self.base}{path}"

	def method(self, name: str, payload: dict, *, expected=(200,), csrf: bool = False):
		headers = {"Accept": "application/json"}
		if csrf and self.csrf:
			headers["X-Frappe-CSRF-Token"] = self.csrf
		response = self.session.post(
			self.url(f"/api/method/{name}"), json=payload, headers=headers, timeout=60
		)
		if response.status_code not in expected:
			raise AssertionError(
				f"{name}: HTTP {response.status_code} {response.text[:400]}"
			)
		return response

	def api_post(self, name: str, payload: dict, *, expected=(200,)):
		return self.method(name, payload, expected=expected, csrf=True)

	def login(self, user: str, password: str) -> bool:
		response = self.session.post(
			self.url("/api/method/login"), data={"usr": user, "pwd": password}, timeout=30
		)
		return response.status_code == 200

	def load_csrf(self) -> str:
		response = self.session.get(self.url("/grievance"), timeout=30)
		match = re.search(r'name="csrf-token" content="([^"]*)"', response.text)
		self.csrf = html.unescape(match.group(1)) if match else ""
		return self.csrf

	def json_get(self, path: str, params: dict | None = None):
		return self.session.get(self.url(path), params=params, timeout=30)


def make_jpeg(marker: str) -> bytes:
	image = Image.new("RGB", (480, 360), (random.randint(0, 255), random.randint(0, 255), 60))
	draw = ImageDraw.Draw(image)
	for _ in range(12):
		x = random.randint(0, 440)
		y = random.randint(0, 320)
		draw.rectangle((x, y, x + 30, y + 30), fill=(random.randint(0, 255), 20, 200))
	exif = Image.Exif()
	exif[0x0131] = f"SMOKE-{marker}"  # Software
	exif[0x010E] = f"GPS-SECRET-{marker}"  # ImageDescription
	buffer = io.BytesIO()
	image.save(buffer, format="JPEG", quality=90, exif=exif)
	return buffer.getvalue()


def jpeg_payload(marker: str) -> dict:
	raw = make_jpeg(marker)
	return {
		"name": f"evidence-{marker}.jpg",
		"data": base64.b64encode(raw).decode("ascii"),
		"_raw": raw,
	}


def server_text(response) -> str:
	try:
		data = response.json()
	except Exception:
		return response.text[:300]
	messages = data.get("_server_messages")
	if messages:
		try:
			parsed = json.loads(messages)
			return " ".join(
				json.loads(item).get("message", "") if item.startswith("{") else item
				for item in parsed
			)
		except Exception:
			return str(messages)[:300]
	return str(data.get("message") or data.get("exc_type") or "")[:300]


def create_user(admin: Client, role: str | None, tag: str) -> tuple[str, str]:
	email = f"wg.qa.{tag}.{secrets.token_hex(3)}@example.invalid"
	password = "Qa!" + "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(16))
	payload = {
		"email": email,
		"first_name": f"WG QA {tag}",
		"user_type": "System User",
		"send_welcome_email": 0,
		"roles": [{"role": role}] if role else [],
	}
	response = admin.session.post(
		admin.url("/api/resource/User"),
		json=payload,
		headers={"X-Frappe-CSRF-Token": admin.csrf},
		timeout=30,
	)
	if response.status_code not in (200, 201):
		raise AssertionError(f"create user {email}: {response.status_code} {response.text[:400]}")
	response = admin.session.put(
		admin.url(f"/api/resource/User/{quote(email, safe='')}"),
		json={"new_password": password},
		headers={"X-Frappe-CSRF-Token": admin.csrf},
		timeout=30,
	)
	if response.status_code != 200:
		raise AssertionError(f"set password {email}: {response.status_code} {response.text[:400]}")
	return email, password


def delete_resource(admin: Client, doctype: str, name: str) -> None:
	admin.session.delete(
		admin.url(f"/api/resource/{quote(doctype, safe='')}/{quote(name, safe='')}"),
		headers={"X-Frappe-CSRF-Token": admin.csrf},
		timeout=30,
	)


def main() -> int:
	parser = argparse.ArgumentParser()
	parser.add_argument("--base", default="http://127.0.0.1:8080")
	parser.add_argument("--admin-user", default="Administrator")
	parser.add_argument("--admin-password-file", default=str(Path.home() / "erp-dev/.admin-password"))
	args = parser.parse_args()

	admin_password = Path(args.admin_password_file).read_text(encoding="utf-8").strip()
	base = args.base.rstrip("/")
	marker = secrets.token_hex(4)
	created: dict[str, dict] = {}
	users: list[str] = []
	message_names: list[str] = []

	guest = Client(base)
	admin = Client(base)

	try:
		section("Public page")
		response = guest.session.get(guest.url("/grievance"), timeout=30)
		check("page returns 200", response.status_code == 200, str(response.status_code))
		check("page is HTML", "text/html" in response.headers.get("Content-Type", ""))
		check("page shows Khmer", "ការរាយការណ៍អនាមិក" in response.text)
		check("page has no ERPNext desk chrome", "/desk" not in response.text and "app_include_js" not in response.text)
		check("page has no third-party script", "http://" not in response.text and "https://" not in response.text)
		check("CSP forbids framing", "frame-ancestors 'none'" in response.headers.get("Content-Security-Policy", ""))
		check("page sets no-referrer meta", 'name="referrer" content="no-referrer"' in response.text)
		check("CSP present", "default-src 'none'" in response.headers.get("Content-Security-Policy", ""))
		check("Cache-Control no-store", "no-store" in response.headers.get("Cache-Control", ""))
		check("robots noindex", "noindex" in response.headers.get("X-Robots-Tag", ""))
		check("CSRF meta present", bool(guest.load_csrf()) or "csrf-token" in response.text)

		section("Guest submission")
		first_image = jpeg_payload(marker + "a")
		result = guest.api_post(
			"worker_grievance.api.submit_grievance",
			{
				"category": "工资与福利",
				"content": f"Smoke test A {marker}: the line stopped and overtime was not paid.",
				"attachments": [{"name": first_image["name"], "data": first_image["data"]}],
			},
		).json()["message"]
		a_id = result["grievance_id"]
		a_code = result["query_code"]
		created["A"] = {"id": a_id, "code": a_code}
		check("report id format", bool(re.fullmatch(r"WG-\d{4}-\d{5}", a_id)), a_id)
		check("query code format", bool(re.fullmatch(r"[0-9A-Z]{4}-[0-9A-Z]{4}-[0-9A-Z]{4}", a_code)), mask_code(a_code))
		check("one evidence file", len(result.get("evidence") or []) == 1, str(result.get("evidence")))

		second = guest.api_post(
			"worker_grievance.api.submit_grievance",
			{
				"category": "职业健康与安全",
				"content": f"Smoke test B {marker}: a guard was missing on the press.",
				"attachments": [],
			},
		).json()["message"]
		b_id = second["grievance_id"]
		b_code = second["query_code"]
		created["B"] = {"id": b_id, "code": b_code}
		check("second report is distinct", a_id != b_id)

		section("Anonymous tracking")
		tracked = guest.api_post(
			"worker_grievance.api.track_grievance", {"code": a_code}
		).json()["message"]
		check("content round-trips", f"Smoke test A {marker}" in tracked["content"])
		check("status is pending", tracked["status"] == "待处理", tracked["status"])
		check("evidence metadata returned", len(tracked["evidence"]) == 1)
		for forbidden in (
			"internal_findings",
			"corrective_action",
			"query_code_hash",
			"handler",
			"first_response_on",
			"owner",
			"modified_by",
		):
			check(f"internal field hidden: {forbidden}", forbidden not in tracked)

		wrong = guest.method(
			"worker_grievance.api.track_grievance",
			{"code": "AAAA-BBBB-CCCC"},
			expected=(400, 401, 403, 417),
		)
		check("wrong code is rejected", "Smoke test" not in wrong.text)
		bad_format = guest.method(
			"worker_grievance.api.track_grievance",
			{"code": "hello"},
			expected=(400, 401, 403, 417),
		)
		check("malformed code is rejected", "Smoke test" not in bad_format.text)
		cross = guest.method(
			"worker_grievance.api.track_grievance",
			{"code": a_code, "grievance_id": b_id},
			expected=(400, 401, 403, 417),
		)
		check("code cannot be paired with another id", "Smoke test" not in cross.text)

		section("Evidence download")
		file_id = tracked["evidence"][0]["id"]
		file_name = tracked["evidence"][0]["name"]
		download = guest.api_post(
			"worker_grievance.api.download_attachment",
			{"code": a_code, "grievance_id": a_id, "file_id": file_id},
		)
		check("download returns bytes", download.content[:2] == b"\xff\xd8", download.headers.get("Content-Type", ""))
		check("EXIF marker removed", b"SMOKE-" + marker.encode() not in download.content)
		check("EXIF description removed", b"GPS-SECRET-" + marker.encode() not in download.content)
		meta = Image.open(io.BytesIO(download.content))
		check("downloaded image has no EXIF", len(meta.getexif()) == 0, str(meta.getexif()))

		guest.method(
			"worker_grievance.api.download_attachment",
			{"code": b_code, "grievance_id": a_id, "file_id": file_id},
			expected=(400, 401, 403, 417),
		)
		check("other code cannot download this file", True)
		private = guest.session.get(guest.url(f"/private/files/{quote(file_name, safe='')}"), timeout=30)
		check("direct private file URL is denied", private.status_code in (401, 403, 404), str(private.status_code))

		section("Guest permission surface")
		for doctype in ("Worker Grievance", "Worker Grievance Message", "Worker Grievance Settings"):
			response = guest.json_get(f"/api/resource/{quote(doctype, safe='')}")
			check(f"guest cannot list {doctype}", response.status_code in (401, 403), str(response.status_code))

		section("Worker reply")
		reply = guest.api_post(
			"worker_grievance.api.post_worker_message",
			{
				"code": a_code,
				"grievance_id": a_id,
				"content": f"Additional detail {marker}: night shift on 12 Nov.",
				"attachments": [],
			},
		).json()["message"]
		check("worker reply direction", reply["message"]["direction"] == "举报人")
		message_names.append(reply["message"]["id"])
		tracked = guest.api_post(
			"worker_grievance.api.track_grievance", {"code": a_code}
		).json()["message"]
		check("worker reply is visible", len(tracked["messages"]) == 1)

		section("Admin login and anonymity")
		check("admin login", admin.login(args.admin_user, admin_password))
		admin.load_csrf()
		admin_submit = admin.api_post(
			"worker_grievance.api.submit_grievance",
			{
				"category": "其他",
				"content": f"Smoke test C {marker}: submitted while signed in.",
				"attachments": [],
			},
		).json()["message"]
		c_id = admin_submit["grievance_id"]
		c_code = admin_submit["query_code"]
		created["C"] = {"id": c_id, "code": c_code}
		admin_doc = admin.json_get(f"/api/resource/Worker Grievance/{quote(c_id, safe='')}").json()["data"]
		check("owner is intake user", admin_doc.get("owner") == "grievance-system@example.invalid", str(admin_doc.get("owner")))
		check("modified_by is intake user", admin_doc.get("modified_by") == "grievance-system@example.invalid", str(admin_doc.get("modified_by")))
		check("handler is empty", not admin_doc.get("handler"))

		section("Temporary users")
		compliance_email, compliance_password = create_user(admin, "Compliance Officer", "c" + marker)
		users.append(compliance_email)
		worker_email, worker_password = create_user(admin, None, "w" + marker)
		users.append(worker_email)
		check("compliance user created", bool(compliance_email))
		check("non-compliance user created", bool(worker_email))

		section("Notification on new report")
		notify = guest.api_post(
			"worker_grievance.api.submit_grievance",
			{
				"category": "贪污与舞弊",
				"content": f"Smoke test D {marker}: a payment was requested for a job.",
				"attachments": [],
			},
		).json()["message"]
		d_id = notify["grievance_id"]
		created["D"] = {"id": d_id, "code": notify["query_code"]}

		compliance = Client(base)
		check("compliance login", compliance.login(compliance_email, compliance_password))
		compliance.load_csrf()
		listed = compliance.json_get("/api/resource/Worker Grievance", params={"limit_page_length": 5})
		check("compliance can list reports", listed.status_code == 200, str(listed.status_code))
		worker_client = Client(base)
		check("non-compliance login", worker_client.login(worker_email, worker_password))
		denied = worker_client.json_get("/api/resource/Worker Grievance")
		check("non-compliance cannot list reports", denied.status_code in (401, 403), str(denied.status_code))

		found_notification = False
		deadline = time.time() + 25
		while time.time() < deadline and not found_notification:
			rows = compliance.json_get(
				"/api/resource/Notification Log",
				params={
					"filters": json.dumps([["for_user", "=", compliance_email]]),
					"fields": json.dumps(["name", "subject", "document_name", "email_content"]),
					"limit_page_length": 50,
				},
			)
			if rows.status_code == 200:
				for row in rows.json().get("data", []):
					if row.get("subject") == "新的匿名举报" and d_id in (
						row.get("email_content") or ""
					) + (row.get("document_name") or ""):
						found_notification = True
						break
			if not found_notification:
				time.sleep(2)
		check("new-report notification delivered to compliance", found_notification)

		section("Compliance reply and internal fields")
		reply_result = compliance.api_post(
			"worker_grievance.api.add_compliance_reply",
			{"grievance": b_id, "content": f"We are investigating {marker}.", "attachments": []},
			expected=(200,),
		).json()["message"]
		message_names.append(reply_result["name"])
		check("compliance reply direction", reply_result["message"]["direction"] == "合规部门")

		internal_text = f"INTERNAL-ONLY-{marker}"
		update = compliance.session.put(
			compliance.url(f"/api/resource/Worker Grievance/{quote(a_id, safe='')}"),
			json={"internal_findings": internal_text, "corrective_action": f"ACTION-{marker}"},
			headers={"X-Frappe-CSRF-Token": compliance.csrf},
			timeout=30,
		)
		check("compliance can write internal findings", update.status_code == 200, f"{update.status_code} {update.text[:200]}")
		tracked_a = guest.api_post(
			"worker_grievance.api.track_grievance", {"code": a_code}
		).json()["message"]
		check("internal findings are not public", internal_text not in json.dumps(tracked_a))
		check("corrective action is not public", f"ACTION-{marker}" not in json.dumps(tracked_a))

		section("Workflow")
		bad_status = compliance.session.put(
			compliance.url(f"/api/resource/Worker Grievance/{quote(a_id, safe='')}"),
			json={"status": "已关闭"},
			headers={"X-Frappe-CSRF-Token": compliance.csrf},
			timeout=30,
		)
		check("direct status change is blocked", bad_status.status_code in (403, 417), str(bad_status.status_code))

		def apply_action(name: str, action: str):
			doc = compliance.json_get(f"/api/resource/Worker Grievance/{quote(name, safe='')}").json()["data"]
			doc["doctype"] = "Worker Grievance"
			return compliance.method(
				"frappe.model.workflow.apply_workflow",
				{"doc": doc, "action": action},
				expected=(200,),
				csrf=True,
			)

		apply_action(a_id, "开始调查")
		state = guest.api_post("worker_grievance.api.track_grievance", {"code": a_code}).json()["message"]["status"]
		check("workflow: investigating", state == "调查中", state)
		apply_action(a_id, "标记已解决")
		state = guest.api_post("worker_grievance.api.track_grievance", {"code": a_code}).json()["message"]["status"]
		check("workflow: resolved", state == "已解决", state)
		apply_action(a_id, "关闭举报")
		closed = guest.api_post("worker_grievance.api.track_grievance", {"code": a_code}).json()["message"]
		check("workflow: closed", closed["status"] == "已关闭", closed["status"])
		check("closed date is set", bool(closed["closed_on"]), str(closed["closed_on"]))
		blocked_reply = guest.method(
			"worker_grievance.api.post_worker_message",
			{"code": a_code, "grievance_id": a_id, "content": "too late", "attachments": []},
			expected=(400, 403, 417),
		)
		check("closed report rejects worker replies", "too late" not in blocked_reply.text)

		section("Worker reply notification")
		guest.api_post(
			"worker_grievance.api.post_worker_message",
			{
				"code": b_code,
				"grievance_id": b_id,
				"content": f"Worker follow-up {marker} for notification.",
				"attachments": [],
			},
		)
		found_message_notification = False
		deadline = time.time() + 25
		while time.time() < deadline and not found_message_notification:
			rows = compliance.json_get(
				"/api/resource/Notification Log",
				params={
					"filters": json.dumps(
						[["for_user", "=", compliance_email], ["subject", "=", "举报人补充消息"]]
					),
					"fields": json.dumps(["name", "subject", "email_content", "document_name"]),
					"limit_page_length": 50,
				},
			)
			if rows.status_code == 200:
				for row in rows.json().get("data", []):
					if b_id in (row.get("email_content") or "") + (row.get("document_name") or ""):
						found_message_notification = True
						break
			if not found_message_notification:
				time.sleep(2)
		check("worker-message notification delivered", found_message_notification)

		section("Rate limit")
		limited = False
		for _ in range(40):
			response = guest.session.post(
				guest.url("/api/method/worker_grievance.api.track_grievance"),
				json={"code": "AAAA-BBBB-CCCC"},
				timeout=30,
			)
			if response.status_code == 429:
				limited = True
				break
		check("lookup rate limit returns 429", limited)

	finally:
		section("Cleanup")
		try:
			for entry in created.values():
				messages = admin.json_get(
					"/api/resource/Worker Grievance Message",
					params={
						"filters": json.dumps([["grievance", "=", entry["id"]]]),
						"fields": json.dumps(["name"]),
						"limit_page_length": 100,
					},
				)
				if messages.status_code == 200:
					for row in messages.json().get("data", []):
						delete_resource(admin, "Worker Grievance Message", row["name"])
			ids = [entry["id"] for entry in created.values()]
			if ids:
				files = admin.json_get(
					"/api/resource/File",
					params={
						"filters": json.dumps([["attached_to_name", "in", ids]]),
						"fields": json.dumps(["name"]),
						"limit_page_length": 100,
					},
				)
				if files.status_code == 200:
					for row in files.json().get("data", []):
						delete_resource(admin, "File", row["name"])
			for entry in created.values():
				delete_resource(admin, "Worker Grievance", entry["id"])
			print(f"  removed {len(created)} test reports")
		except Exception as exc:
			NOTES.append(f"cleanup reports: {exc}")
			print(f"  cleanup warning: {exc}")

		try:
			for email in users:
				delete_resource(admin, "User", email)
			print(f"  removed {len(users)} test users")
		except Exception as exc:
			NOTES.append(f"cleanup users: {exc}")
			print(f"  cleanup warning: {exc}")

	print(f"\nRESULT: {PASSED} passed, {FAILED} failed")
	for note in NOTES:
		print(f"note: {note}")
	return 0 if FAILED == 0 else 1


if __name__ == "__main__":
	sys.exit(main())
