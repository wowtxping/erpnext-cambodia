#!/usr/bin/env python3
"""One-change, fail-closed QA mobile image deployment. No schema/data writes.

Requires an unexpired one-use approval bound to this executor and its manifest.
The approval must be recorded from an actual user decision, never self-granted.
Only the six application services are recreated; DB/Redis/volumes are untouched.
"""
import argparse
import datetime as dt
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time


if not __debug__:
    raise RuntimeError("Optimized Python is forbidden: approval checks must remain enabled")

CHANGE = "CHG-20261113-QA-MOBILE"
SITE = "erp.example.com"
ENV = Path("/opt/erpnext/.env")
DC = "/opt/erpnext/dc.sh"
SERVICES = ["backend", "frontend", "websocket", "queue-short", "queue-long", "scheduler"]
PAGE = "/home/frappe/frappe-bench/apps/knitwear_qc/knitwear_qc/qc_dashboards/page/worker_quality_dashboard/worker_quality_dashboard.js"
ROOT = Path("/var/backups/scripts") / CHANGE


def sha(data):
    return hashlib.sha256(data).hexdigest()


def run(args, timeout=120):
    p = subprocess.run(args, text=True, capture_output=True, timeout=timeout)
    if p.returncode:
        # Never echo compose config, environment or raw command output.
        raise RuntimeError("Command failed: " + Path(args[0]).name)
    return p.stdout.strip()


def inspect(name):
    return json.loads(run(["docker", "inspect", name]))[0]


def read_json(path):
    return json.loads(Path(path).read_text())


def validate_approval(a, manifest_bytes, executor_bytes, now):
    assert a["change_id"] == CHANGE and a["site"] == SITE
    assert a["decision"] == "批准，通过全部检查后立即上线"
    assert a["manifest_sha256"] == sha(manifest_bytes)
    assert a["executor_sha256"] == sha(executor_bytes)
    assert a["independent_review_passed"] is True
    recorded = dt.datetime.fromisoformat(a["recorded_at"])
    expires = dt.datetime.fromisoformat(a["expires_at"])
    assert recorded <= now < expires
    assert dt.timedelta(0) < expires - recorded <= dt.timedelta(hours=2)


def image_env(body, tag):
    assert re.fullmatch(r"v16\.54\.0-wqd-[a-z0-9.-]+", tag)
    text = body.decode()
    for key, value in {"CUSTOM_IMAGE": "erpnext-hrms", "CUSTOM_TAG": tag}.items():
        pattern = r"(?m)^" + key + r"=.*$"
        assert len(re.findall(pattern, text)) == 1, "Missing/duplicate image key"
        text = re.sub(pattern, key + "=" + value, text)
    return text.encode()


def atomic_env(body):
    stat = ENV.stat()
    fd, name = tempfile.mkstemp(prefix="qa-env-", dir="/root/.hermes/cache/scratch")
    try:
        os.fchmod(fd, stat.st_mode & 0o777)
        os.fchown(fd, stat.st_uid, stat.st_gid)
        with os.fdopen(fd, "wb") as f:
            f.write(body)
            f.flush()
            os.fsync(f.fileno())
        os.replace(name, ENV)
        assert ENV.read_bytes() == body
    finally:
        if os.path.exists(name):
            os.unlink(name)


def config():
    return json.loads(run([DC, "config", "--format", "json"]))


def image_only_config(before, after, target):
    for name in [*SERVICES, "configurator"]:
        assert after["services"][name]["image"] == target
        after["services"][name]["image"] = before["services"][name]["image"]
    for extension in ["x-backend-defaults", "x-customizable-image"]:
        if extension in before or extension in after:
            assert after[extension]["image"] == target
            after[extension]["image"] = before[extension]["image"]
    assert before == after, "Unexpected compose/configuration change"


def live_fingerprint():
    script = "import frappe,hashlib,json;frappe.init(site='erp.example.com',sites_path='.');frappe.connect();print(json.dumps({'site':frappe.local.site,'task_script':hashlib.sha256(frappe.db.get_value('Client Script','QC Inspection Task: list','script').encode()).hexdigest(),'qi_count':frappe.db.count('Quality Inspection'),'task_count':frappe.db.count('QC Inspection Task')}));frappe.destroy()"
    return json.loads(run([DC, "exec", "-T", "-w", "/home/frappe/frappe-bench/sites", "backend", "/home/frappe/frappe-bench/env/bin/python", "-c", script]))


def runtime_page_hash():
    return run([DC, "exec", "-T", "backend", "sha256sum", PAGE]).split()[0]


def write_receipt(data):
    path = ROOT / "receipt.json"
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False))
    assert read_json(path) == data


def health(expected_image, page_hash):
    deadline = time.monotonic() + 100
    while True:
        try:
            for service in SERVICES:
                info = inspect("erpnext-" + service + "-1")
                assert info["State"]["Running"] and info["Image"] == expected_image
            assert runtime_page_hash() == page_hash
            for url in ["http://127.0.0.1:8080/login", "https://erp.example.com/login"]:
                # This site's edge rejects Python urllib but accepts curl.
                # --fail checks HTTP status; form presence rejects WAF pages.
                html = run(["curl", "--fail", "--silent", "--show-error", "--location",
                            "--max-time", "15", "-H", "Host: " + SITE,
                            "-H", "Accept: text/html", url], timeout=20)
                assert 'type="password"' in html
            return
        except Exception:
            if time.monotonic() >= deadline:
                raise RuntimeError("Post-deployment health verification failed")
            time.sleep(2)


def recreate():
    run([DC, "up", "-d", "--no-deps", "--pull", "never", *SERVICES], timeout=180)
    run([DC, "exec", "-T", "backend", "bench", "--site", SITE, "clear-cache"])


def preflight(m, allow_used=False):
    assert m["change_id"] == CHANGE and m["site"] == SITE
    assert m["staging_passed"] is True
    evidence = read_json(m["staging_evidence"])
    assert sha(Path(m["staging_evidence"]).read_bytes()) == m["staging_evidence_sha256"]
    assert evidence["pass"] is True and evidence["image_id"] == m["candidate_id"]
    assert evidence["socket_push"] is True and evidence["filters"] is True
    assert evidence["navigation_return"] is True and all(r["pass"] for r in evidence["layouts"])
    assert inspect(m["candidate_ref"])["Id"] == m["candidate_id"]
    assert inspect(m["rollback_ref"])["Id"] == m["rollback_id"]
    backup = Path(m["backup"])
    assert sha(backup.read_bytes()) == m["backup_sha256"]
    assert time.time() - backup.stat().st_mtime < 6 * 3600
    assert sha(ENV.read_bytes()) == m["env_sha256"], "Environment changed after approval preparation"
    cfg = config()
    port = cfg["services"]["frontend"]["ports"]
    assert len(port) == 1 and port[0]["host_ip"] == "127.0.0.1" and port[0]["published"] == "8080"
    for service in SERVICES:
        info = inspect("erpnext-" + service + "-1")
        assert info["Config"]["Labels"]["com.docker.compose.project"] == "erpnext"
        assert info["State"]["Running"] and info["Image"] == m["original_id"]
        assert any(v.get("Name") == "erpnext_sites" for v in info["Mounts"])
    assert runtime_page_hash() == m["original_page_sha256"]
    assert live_fingerprint()["site"] == SITE
    assert allow_used or not (ROOT / "approval.used").exists(), "Approval already consumed"
    return cfg


def validate_rollback_state(m):
    # Do not overwrite a newer deployment that happened after this change.
    for service in SERVICES:
        assert inspect("erpnext-" + service + "-1")["Image"] == m["candidate_id"]
    assert runtime_page_hash() == m["candidate_page_sha256"]


def rollback(m):
    # Keep current non-image settings, including changes made since deployment.
    # The old env snapshot is a recovery artifact, not a rollback payload.
    assert inspect(m["rollback_ref"])["Id"] == m["rollback_id"]
    current = ENV.read_bytes()
    before = config()
    assert ENV.read_bytes() == current, "Environment changed during rollback preparation"
    atomic_env(image_env(current, m["rollback_ref"].split(":", 1)[1]))
    image_only_config(before, config(), m["rollback_ref"])
    assert inspect(m["rollback_ref"])["Id"] == m["rollback_id"]
    recreate()
    health(m["rollback_id"], m["original_page_sha256"])
    write_receipt({"change_id": CHANGE, "status": "rolled_back", "image_id": m["rollback_id"]})
    print("Rollback verified; database was not restored")


def validate_resume_env(original, current, m):
    assert sha(original) == m["env_sha256"], "Original snapshot changed"
    allowed = [original] + [image_env(original, m[key].split(":", 1)[1])
                           for key in ["candidate_ref", "rollback_ref"]]
    assert current in allowed, "Unexpected environment drift; resume forbidden"
    values = dict(line.split("=", 1) for line in original.decode().splitlines()
                  if line.startswith(("CUSTOM_IMAGE=", "CUSTOM_TAG=")))
    return values["CUSTOM_IMAGE"] + ":" + values["CUSTOM_TAG"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--approval", required=True)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--rollback", action="store_true")
    parser.add_argument("--resume", action="store_true",
                        help="Continue a consumed attempt only if no app service was recreated")
    args = parser.parse_args()
    manifest_bytes = Path(args.manifest).read_bytes()
    m = json.loads(manifest_bytes)
    a = read_json(args.approval)
    validate_approval(a, manifest_bytes, Path(__file__).read_bytes(), dt.datetime.now(dt.timezone.utc))
    ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (ROOT / "deploy.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.resume:
            assert not args.check and not args.rollback
            assert (ROOT / "approval.used").read_text() == sha(manifest_bytes)
            assert not (ROOT / "receipt.json").exists(), "Completed attempt cannot be resumed"
            original = (ROOT / "production.env").read_bytes()
            current = ENV.read_bytes()
            original_ref = validate_resume_env(original, current, m)
            for service in SERVICES:
                info = inspect("erpnext-" + service + "-1")
                assert info["State"]["Running"] and info["Image"] == m["original_id"]
            assert runtime_page_hash() == m["original_page_sha256"]
            previous_config = config()
            assert ENV.read_bytes() == current
            atomic_env(original)
            image_only_config(previous_config, config(), original_ref)
        if args.rollback:
            assert not args.check
            assert (ROOT / "approval.used").read_text() == sha(manifest_bytes)
            assert read_json(ROOT / "receipt.json")["status"] == "deployed"
            validate_rollback_state(m)
            rollback(m)
            return
        before = preflight(m, allow_used=args.resume)
        if args.check:
            print("PASS: bound approval, staging evidence, backup, images, site, volumes, loopback port and environment")
            return
        original = ENV.read_bytes()
        fingerprint = live_fingerprint()
        shutil.copy2(ENV, ROOT / "production.env")
        os.chmod(ROOT / "production.env", 0o600)
        assert (ROOT / "production.env").read_bytes() == original
        validate_approval(a, manifest_bytes, Path(__file__).read_bytes(), dt.datetime.now(dt.timezone.utc))
        assert ENV.read_bytes() == original, "Environment changed after preflight"
        if not args.resume:
            with (ROOT / "approval.used").open("x") as used:
                used.write(sha(manifest_bytes))
        try:
            atomic_env(image_env(original, m["candidate_ref"].split(":", 1)[1]))
            image_only_config(before, config(), m["candidate_ref"])
            recreate()
            health(m["candidate_id"], m["candidate_page_sha256"])
            assert live_fingerprint()["task_script"] == fingerprint["task_script"]
            write_receipt({"change_id": CHANGE, "status": "deployed", "image_id": m["candidate_id"], "task_script_unchanged": True})
            print("Deployment verified; six app services updated; no migrate or business data writes")
        except Exception:
            rollback(m)
            raise RuntimeError("Deployment failed; verified image-only rollback completed") from None


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(type(error).__name__ + ": " + str(error), file=sys.stderr)
        sys.exit(1)
