import frappe

frappe.init(site="erp.example.com", sites_path=".")
frappe.connect()
frappe.set_user("Administrator")

CHILD_FIELDS = [
    {"fieldname": "check_item", "fieldtype": "Data", "label": "检查项目 Check Item", "in_list_view": 1, "columns": 4},
    {"fieldname": "result", "fieldtype": "Select", "label": "结果 Result", "options": "\n接受 Accept\n不接受 Reject\n不适用 N/A", "in_list_view": 1, "columns": 2},
    {"fieldname": "remark", "fieldtype": "Small Text", "label": "说明 Remark"},
]

MAIN_FIELDS = [
    {"fieldname": "report_date", "fieldtype": "Date", "label": "日期 Date", "reqd": 1, "default": "Today", "in_list_view": 1, "columns": 2},
    {"fieldname": "shift", "fieldtype": "Select", "label": "班次 Shift", "options": "\n早班 Day\n晚班 Night", "in_list_view": 1, "columns": 1},
    {"fieldname": "machine_no", "fieldtype": "Data", "label": "机台号 Machine No.", "in_list_view": 1, "columns": 2},
    {"fieldname": "supervisor_name", "fieldtype": "Data", "label": "主管名 Supervisor", "in_list_view": 1, "columns": 2},
    {"fieldname": "production_order", "fieldtype": "Link", "options": "Production Order", "label": "生产单 Production Order"},
    {"fieldname": "lot_no", "fieldtype": "Data", "label": "批号 Lot No."},
    {"fieldname": "customer", "fieldtype": "Data", "label": "客人 Customer"},
    {"fieldname": "customer_style", "fieldtype": "Data", "label": "客人款号 Customer Style"},
    {"fieldname": "colour", "fieldtype": "Data", "label": "颜色 Colour"},
    {"fieldname": "inspected_qty", "fieldtype": "Int", "label": "检验数 Inspected Qty", "in_list_view": 1, "columns": 2},
    {"fieldname": "defect_qty", "fieldtype": "Int", "label": "疵点数 Defects", "in_list_view": 1, "columns": 2},
    {"fieldname": "checklist_section", "fieldtype": "Section Break", "label": "检查项目 Checklist"},
    {"fieldname": "checklist", "fieldtype": "Table", "label": "检查项目"},
    {"fieldname": "result_section", "fieldtype": "Section Break", "label": "结论 Result"},
    {"fieldname": "verdict", "fieldtype": "Select", "label": "判定 Verdict", "options": "\n接受 Accept\n不接受 Reject\n待复 Recheck", "in_list_view": 1, "columns": 2},
    {"fieldname": "remarks", "fieldtype": "Small Text", "label": "备注 Remarks"},
    {"fieldname": "supervisor_signature", "fieldtype": "Attach Image", "label": "主管签名 Supervisor Signature"},
    {"fieldname": "signed_on", "fieldtype": "Datetime", "label": "确认时间 Confirmed On", "read_only": 1},
]

REPORTS = [
    {
        "dt": "QC Knitting Patrol Report",
        "zh": "织机巡检QC报告",
        "role": "QC织机巡检",
        "prefix": "QC-WJ",
        "child": "QC Knitting Patrol Check",
        "checks": ["拉力/字码 Tension / Stitch Length", "拉长 Stretch", "组织与下数 Stitch Structure & Courses",
                   "转数/支数 Courses / Yarn Count", "明收/暗收 Decreases", "收加针边留针 Edge Stitches",
                   "提花/搬针 Jacquard / Transfer", "配色顺序 Colour Sequence", "油污/飞花 Oil & Fly"],
    },
    {
        "dt": "QC Panel Inspection Report",
        "zh": "查片报告",
        "role": "QC查片",
        "prefix": "QC-CP",
        "child": "QC Panel Check",
        "checks": ["织片尺寸 Panel Size", "漏针/破洞 Holes & Dropped Stitches", "花型 Pattern",
                   "色差 Colour Shading", "污渍 Stain", "纱线粗细 Yarn Count", "布面手感 Hand Feel"],
    },
]

for r in REPORTS:
    if not frappe.db.exists("Role", r["role"]):
        frappe.get_doc({"doctype": "Role", "role_name": r["role"], "desk_access": 1}).insert(ignore_permissions=True)

    if not frappe.db.exists("DocType", r["child"]):
        frappe.get_doc({
            "doctype": "DocType", "name": r["child"], "module": "Quality Management",
            "custom": 1, "istable": 1, "editable_grid": 1, "fields": CHILD_FIELDS,
        }).insert(ignore_permissions=True)

    if not frappe.db.exists("DocType", r["dt"]):
        fields = []
        for f in MAIN_FIELDS:
            f = dict(f)
            if f["fieldname"] == "checklist":
                f["options"] = r["child"]
            fields.append(f)

        frappe.get_doc({
            "doctype": "DocType", "name": r["dt"], "module": "Quality Management",
            "custom": 1, "autoname": "format:%s-{YYYY}-{####}" % r["prefix"],
            "naming_rule": "Expression", "is_submittable": 1, "track_changes": 1,
            "fields": fields,
            "permissions": [
                {"role": r["role"], "read": 1, "write": 1, "create": 1, "submit": 1, "cancel": 1,
                 "amend": 1, "print": 1, "email": 1, "report": 1, "export": 1, "share": 1},
                {"role": "System Manager", "read": 1, "write": 1, "create": 1, "submit": 1, "cancel": 1,
                 "amend": 1, "print": 1, "email": 1, "report": 1, "export": 1, "share": 1, "delete": 1},
            ],
        }).insert(ignore_permissions=True)

    # Chinese title
    for src, dst in ((r["dt"], r["zh"]),):
        if not frappe.db.exists("Translation", {"language": "zh", "source_text": src}):
            frappe.get_doc({"doctype": "Translation", "language": "zh",
                            "source_text": src, "translated_text": dst}).insert(ignore_permissions=True)

    frappe.db.commit()

frappe.clear_cache()
print("doctypes:", frappe.get_all("DocType", filters={"name": ["in", [r["dt"] for r in REPORTS]]}, pluck="name"))
print("roles:", [r["role"] for r in REPORTS])
print("perm rows:", frappe.db.count("DocPerm", {"parent": ["in", [r["dt"] for r in REPORTS]]}))
frappe.destroy()
