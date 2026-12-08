frappe.ui.form.on("Production Size Run", {
	refresh(frm) {
		if (frm.is_new()) return;
		frm.add_custom_button(__("Add sizes in bulk"), () => add_sizes(frm));
	},
	onload(frm) {
		if (frm.is_new() && !(frm.doc.sizes || []).length) add_sizes(frm);
	},
});

function add_sizes(frm) {
	frappe.prompt(
		[{
			fieldtype: "Small Text", fieldname: "sizes", label: __("Sizes"), reqd: 1,
			description: __("Separate with spaces, commas or new lines, for example: 6 8 10 12 14 16 18 20 22 24"),
		}],
		(values) => {
			const existing = new Set((frm.doc.sizes || []).map((row) => String(row.size).toLowerCase()));
			values.sizes.split(/[\s,，、\/]+/).map((s) => s.trim()).filter(Boolean).forEach((size) => {
				if (existing.has(size.toLowerCase())) return;
				existing.add(size.toLowerCase());
				frm.add_child("sizes", { size });
			});
			frm.refresh_field("sizes");
			frm.dirty();
		},
		__("Add sizes in bulk"),
		__("Add")
	);
}
