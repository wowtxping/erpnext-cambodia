"""Shared business constants.

Values are stored in Chinese (matching the rest of this ERPNext project) and
mapped to Khmer/English only at the public web boundary.
"""

from __future__ import annotations

APP_NAME = "worker_grievance"
MODULE_NAME = "Worker Grievance"

# A dedicated, role-less system user owns every anonymous record. It is created
# idempotently by install.py and is never given desk access.
SYSTEM_USER = "grievance-system@example.invalid"
SYSTEM_USER_FIRST_NAME = "Grievance System"

COMPLIANCE_ROLE = "Compliance Officer"
COMPLIANCE_ROLE_PROFILE = "合规专员"

DOCTYPES = ("Worker Grievance", "Worker Grievance Message", "Worker Grievance Settings")

CATEGORIES = (
	"工资与福利",
	"工作时间与加班",
	"骚扰、歧视与不公平待遇",
	"职业健康与安全",
	"贪污与舞弊",
	"其他",
)

STATUSES = ("待处理", "调查中", "已解决", "已关闭")
STATUS_PENDING = STATUSES[0]
STATUS_INVESTIGATING = STATUSES[1]
STATUS_RESOLVED = STATUSES[2]
STATUS_CLOSED = STATUSES[3]

DIRECTIONS = ("举报人", "合规部门")
DIRECTION_WORKER = DIRECTIONS[0]
DIRECTION_COMPLIANCE = DIRECTIONS[1]

CATEGORY_LABELS = {
	"工资与福利": {"km": "ប្រាក់ឈ្នួល និងអត្ថប្រយោជន៍", "en": "Wages and benefits"},
	"工作时间与加班": {"km": "ម៉ោងធ្វើការ និងម៉ោងបន្ថែម", "en": "Working hours and overtime"},
	"骚扰、歧视与不公平待遇": {
		"km": "ការយាយី ការរើសអើង និងការប្រព្រឹត្តមិនយុត្តិធម៌",
		"en": "Harassment, discrimination and unfair treatment",
	},
	"职业健康与安全": {"km": "សុខភាព និងសុវត្ថិភាពការងារ", "en": "Occupational health and safety"},
	"贪污与舞弊": {"km": "អំពើពុករលួយ និងការបន្លំ", "en": "Corruption and fraud"},
	"其他": {"km": "ផ្សេងៗ", "en": "Other"},
}

STATUS_LABELS = {
	"待处理": {"km": "កំពុងរង់ចាំ", "en": "Pending"},
	"调查中": {"km": "កំពុងស៊ើបអង្កេត", "en": "Under investigation"},
	"已解决": {"km": "បានដោះស្រាយ", "en": "Resolved"},
	"已关闭": {"km": "បានបិទ", "en": "Closed"},
}

DIRECTION_LABELS = {
	"举报人": {"km": "អ្នកដាក់ពាក្យបណ្ដឹង", "en": "Reporter"},
	"合规部门": {"km": "ក្រុមការងារអនុលោមភាព", "en": "Compliance team"},
}

# Public page limits are also stored in Worker Grievance Settings; these are the
# safe defaults used when the single record or a field is missing.
DEFAULT_MAX_ATTACHMENT_MB = 8
DEFAULT_MAX_ATTACHMENTS = 3
# Limits are per client IP. Workers on the factory Wi-Fi share one public IP,
# so these leave room for the whole floor rather than one phone.
DEFAULT_LOOKUP_PER_MINUTE = 60
DEFAULT_LOOKUP_PER_HOUR = 1200
DEFAULT_SUBMIT_PER_HOUR = 60
DEFAULT_MESSAGE_PER_HOUR = 300

ALLOWED_IMAGE_FORMATS = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}
