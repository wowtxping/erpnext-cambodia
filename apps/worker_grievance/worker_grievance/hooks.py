app_name = "worker_grievance"
app_title = "Worker Grievance"
app_publisher = "Compliance Team"
app_description = "Anonymous worker grievance intake, tracking and two-way communication"
app_email = "compliance@example.invalid"
app_license = "MIT"

# Roles, workflow, notifications, workspace and settings defaults are created
# idempotently by install.py. No fixtures are used so nothing leaks into other
# apps' metadata bundles.
after_install = "worker_grievance.install.after_install"
after_migrate = "worker_grievance.install.after_migrate"

# Security headers for the public worker page and its API responses.
after_request = ["worker_grievance.security.apply_public_page_headers"]
before_request = ["worker_grievance.security.block_guest_settings_api"]

has_permission = {
	"Worker Grievance Settings": "worker_grievance.permissions.settings_has_permission",
}

# No app_include_js: the Worker Grievance desk form and dashboard page load
# their scripts from the module folders, and the public page loads
# /assets/worker_grievance/js/grievance.js directly.
