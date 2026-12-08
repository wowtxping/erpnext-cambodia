import frappe, json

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
    ("QC Linking Patrol Report", "缝盘巡检QC报告", "QC缝盘巡检", "QC-SP",
     ["锁眼 Lockstitch", "对膊 Shoulder Match", "上袖 Sleeve Attaching", "埋夹 Side Seam",
      "上领 Collar Attaching", "上胸贴 Chest Facing", "上夹圈 Armhole Trim", "上口袋 Pocket Attaching",
      "缝中骨 Center Back Seam", "上衫脚 Bottom Hem", "上帽 Hood Attaching"]),
    ("QC Linking Light Inspection", "缝盘照灯报告", "QC缝盘照灯", "QC-SL",
     ["照灯漏针 Light - Dropped Stitch", "破洞 Holes", "纱线瑕疵 Yarn Faults", "污渍 Stain",
      "织片分层 Delamination", "缝合不良 Poor Seam"]),
    ("QC Label Patrol Report", "车唛巡检QC报告", "QC车唛巡检", "QC-CM",
     ["主唛 Main Label", "尺码标 Size Label", "洗水唛 Care Label", "价钱牌 Price Ticket",
      "挂牌 Hang Tag", "车唛位置 Label Position", "车线 Stitching"]),
    ("QC Washing Patrol Report", "洗水巡检QC报告", "QC洗水巡检", "QC-XS",
     ["手感 Hand Feel", "缩水率 Shrinkage", "色差 Shading", "起球 Pilling",
      "污渍 Stain", "水痕 Water Mark", "柔软度 Softness"]),
    ("QC Pre-Final Inspection", "前查QC报告", "QC前查", "QC-QC",
     ["尺寸 Measurement", "外观 Appearance", "车缝 Seams", "主唛 Main Label",
      "洗水唛 Care Label", "配辅料 Accessories", "色差 Shading", "线头 Trimming"]),
    ("QC Pre-Final Light Inspection", "前查照灯报告", "QC前查照灯", "QC-QL",
     ["照灯漏针 Light - Dropped Stitch", "破洞 Holes", "跳线 Skipped Stitch",
      "油污 Oil Stain", "针孔 Needle Hole"]),
    ("QC Pressing Measurement Report", "烫衣度尺报告", "QC烫衣度尺", "QC-TY",
     ["胸宽 Chest Width", "身长 Body Length", "袖长 Sleeve Length", "肩宽 Shoulder Width",
      "下摆 Hem Width", "领阔 Collar Width", "尺寸公差 Tolerance", "熨烫效果 Pressing"]),
    ("QC Final Inspection", "总查QC报告", "QC总查", "QC-ZC",
     ["尺寸 Measurement", "外观 Appearance", "车缝 Seams", "主唛 Main Label",
      "洗水唛 Care Label", "配辅料 Accessories", "包装 Packing", "色差 Shading",
      "线头 Trimming", "整体 Overall"]),
    ("QC Packing Tag Audit", "包装挂牌抽查报告", "QC包装挂牌抽查", "QC-BZ",
     ["挂牌 Hang Tag", "价钱牌 Price Ticket", "条码 Barcode", "包装方式 Packing Method",
      "胶袋 Polybag", "箱唛 Carton Mark", "装箱数 Carton Qty"]),
    ("QC Needle Detection Report", "检针报告", "QC检针", "QC-JZ",
     ["检针机灵敏度 Sensitivity", "金属检出 Metal Found", "过机数量 Qty Passed",
      "检针记录 Needle Record", "复检 Re-check"]),
    ("QC Nine-Point Test Report", "九点测试报告", "QC九点测试", "QC-JD",
     ["1号点 Point 1", "2号点 Point 2", "3号点 Point 3", "4号点 Point 4", "5号点 Point 5",
      "6号点 Point 6", "7号点 Point 7", "8号点 Point 8", "9号点 Point 9"]),
    ("QC Garment Moisture Test Report", "服装湿度测试报告", "QC服装湿度测试", "QC-SD",
     ["湿度 Moisture %", "烘箱温度 Oven Temp", "测试时间 Duration", "样品 Sample", "结论 Verdict"]),
]

created_dt, created_role = [], []

for dt, zh, role, prefix, checks in REPORTS:
    if not frappe.db.exists("Role", role):
        frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": 1}).insert(ignore_permissions=True)
        created_role.append(role)

    child = dt + " Check"
    if not frappe.db.exists("DocType", child):
        frappe.get_doc({
            "doctype": "DocType", "name": child, "module": "Quality Management",
            "custom": 1, "istable": 1, "editable_grid": 1, "fields": CHILD_FIELDS,
        }).insert(ignore_permissions=True)

    if not frappe.db.exists("DocType", dt):
        fields = []
        for f in MAIN_FIELDS:
            f = dict(f)
            if f["fieldname"] == "checklist":
                f["options"] = child
            fields.append(f)
        frappe.get_doc({
            "doctype": "DocType", "name": dt, "module": "Quality Management",
            "custom": 1, "autoname": "format:%s-{YYYY}-{####}" % prefix,
            "naming_rule": "Expression", "is_submittable": 1, "track_changes": 1,
            "fields": fields,
            "permissions": [
                {"role": role, "read": 1, "write": 1, "create": 1, "submit": 1, "cancel": 1,
                 "amend": 1, "print": 1, "email": 1, "report": 1, "export": 1, "share": 1},
                {"role": "System Manager", "read": 1, "write": 1, "create": 1, "submit": 1,
                 "cancel": 1, "amend": 1, "print": 1, "email": 1, "report": 1, "export": 1,
                 "share": 1, "delete": 1},
            ],
        }).insert(ignore_permissions=True)
        created_dt.append(dt)

    if not frappe.db.exists("Translation", {"language": "zh", "source_text": dt}):
        frappe.get_doc({"doctype": "Translation", "language": "zh",
                        "source_text": dt, "translated_text": zh}).insert(ignore_permissions=True)

    cs_name = dt + ": checklist"
    js = """
frappe.ui.form.on("%s", {
	refresh: function (frm) {
		if (frm.is_new() && (!frm.doc.checklist || !frm.doc.checklist.length)) {
			frm.clear_table("checklist");
			%s.forEach(function (item) {
				frm.add_child("checklist", { check_item: item, result: "" });
			});
			frm.refresh_field("checklist");
		}
	}
});
""" % (dt, json.dumps(checks, ensure_ascii=False))
    if frappe.db.exists("Client Script", cs_name):
        d = frappe.get_doc("Client Script", cs_name)
    else:
        d = frappe.new_doc("Client Script")
        d.name = cs_name
        d.dt = dt
        d.view = "Form"
    d.script = js
    d.enabled = 1
    d.save(ignore_permissions=True)

    frappe.db.commit()

frappe.clear_cache()
all_dt = [r[0] for r in REPORTS]
print("created doctypes:", len(created_dt), "| created roles:", len(created_role))
print("all present:", len(frappe.get_all("DocType", filters={"name": ["in", all_dt]}, pluck="name")), "/", len(all_dt))
frappe.destroy()
