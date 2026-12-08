import frappe, json

frappe.init(site="erp.example.com", sites_path=".")
frappe.connect()
frappe.set_user("Administrator")

REPORTS = {
    "QC Knitting Patrol Report": [
        "拉力/字码 Tension / Stitch Length", "拉长 Stretch", "组织与下数 Stitch Structure & Courses",
        "转数/支数 Courses / Yarn Count", "明收/暗收 Decreases", "收加针边留针 Edge Stitches",
        "提花/搬针 Jacquard / Transfer", "配色顺序 Colour Sequence", "油污/飞花 Oil & Fly",
    ],
    "QC Panel Inspection Report": [
        "织片尺寸 Panel Size", "漏针/破洞 Holes & Dropped Stitches", "花型 Pattern",
        "色差 Colour Shading", "污渍 Stain", "纱线粗细 Yarn Count", "布面手感 Hand Feel",
    ],
}

for dt, checks in REPORTS.items():
    name = dt + ": checklist"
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

    if frappe.db.exists("Client Script", name):
        d = frappe.get_doc("Client Script", name)
    else:
        d = frappe.new_doc("Client Script")
        d.name = name
        d.dt = dt
        d.view = "Form"
    d.script = js
    d.enabled = 1
    d.save(ignore_permissions=True)

frappe.db.commit()
frappe.clear_cache()
print("client scripts:", frappe.get_all("Client Script", filters={"dt": ["in", list(REPORTS)]}, fields=["name", "dt"]))
frappe.destroy()
