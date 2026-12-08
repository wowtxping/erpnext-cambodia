"""Two quantities per QC defect row: 疵品数量 (qty) and 疵点数量 (defect_qty).

- 添加疵品 rows create a defective-piece group: qty = covered pieces (badge shows
  the range, e.g. 1-5) and the next 添加疵品 starts after the last covered piece.
- 添加疵点 rows on existing pieces become child rows (is_child = 1) inserted right
  below their parent: no badge/number, qty defaults to 1 and stays editable, and
  they only upgrade the parent group's worst defect grade.
- defect_qty defaults to 1; editing qty copies it; defect_qty may be larger but
  never smaller than qty.

Offline checks over the customisation sources.
"""

import json
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[3]
FIXTURES = ROOT / "fixtures" / "customisations.json"


def fixture(section, name):
    data = json.loads(FIXTURES.read_text(encoding="utf-8"))
    for row in data[section]:
        if row.get("name") == name:
            return row
    raise AssertionError(f"missing {section}: {name}")


class DefectRowSchemaTests(unittest.TestCase):
    def test_two_quantity_fields_exist(self):
        data = json.loads(FIXTURES.read_text(encoding="utf-8"))
        fields = {cf["fieldname"]: cf for cf in data["Custom Field"] if cf.get("dt") == "QC Defect Log"}
        self.assertIn("defect_qty", fields)
        self.assertEqual(fields["defect_qty"]["fieldtype"], "Int")
        self.assertEqual(fields["defect_qty"]["default"], "1")
        self.assertEqual(fields["defect_qty"].get("in_list_view"), 1)
        self.assertIn("is_child", fields)
        self.assertEqual(fields["is_child"]["fieldtype"], "Check")
        self.assertEqual(fields["is_child"].get("hidden"), 1)

    def test_qty_is_relabelled_to_defective_pieces(self):
        data = json.loads(FIXTURES.read_text(encoding="utf-8"))
        setters = {ps["name"]: ps for ps in data["Property Setter"]}
        ps = setters["QC Defect Log-qty-label"]
        self.assertEqual(ps["property"], "label")
        self.assertIn("疵品数量", ps["value"])


class DefectRowClientTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.js = fixture("Client Script", "Quality Inspection: defect by grade")["script"]

    def test_add_garment_creates_piece_group_with_two_quantities(self):
        self.assertIn("frappe.qc_picker.get_max_garment_end = function (frm) {", self.js)
        self.assertIn("if (parseInt(r.is_child || 0, 10)) return;", self.js)
        self.assertIn("qty: target.qty,", self.js)
        self.assertIn("defect_qty: 1,", self.js)
        self.assertIn("is_child: is_child", self.js)

    def test_add_defect_creates_child_row_below_parent(self):
        self.assertIn("frappe.qc_picker.get_active_piece_group = function (frm) {", self.js)
        self.assertIn("var is_child = opts.new_garment ? 0 : (parent ? 1 : 0);", self.js)
        self.assertIn("frappe.qc_picker.move_row_after_parent(frm, newRow);", self.js)
        self.assertIn("rows.splice(parentIdx + 1, 0, row);", self.js)

    def test_child_row_has_no_badge(self):
        self.assertIn("if (is_child || start <= 0 || qty <= 0) {", self.js)
        self.assertIn('var label = qty > 1 ? (start + "-" + (start + qty - 1)) : String(start);', self.js)
        self.assertIn(".qc-garment-badge svg{width:36px;height:30px;display:block}", self.js)

    def test_qty_edit_copies_defect_qty(self):
        self.assertIn('frappe.model.set_value(cdt, cdn, "defect_qty", qty);', self.js)

    def test_defect_qty_cannot_be_lower_than_qty(self):
        self.assertIn("if (defectQty < qty) {", self.js)
        self.assertIn("疵点数量不能小于疵品数量", self.js)

    def test_save_validation_normalises_rows(self):
        self.assertIn("validate: function (frm) {", self.js)
        self.assertIn('frappe.model.set_value(r.doctype, r.name, "defect_qty", qty);', self.js)

    def test_counts_upgrade_parent_group_from_child_rows(self):
        self.assertIn("var groupQty = {};", self.js)
        self.assertIn("span = groupQty[gno] || qty;", self.js)
        self.assertIn("for (var piece = gno; piece < gno + Math.max(1, span); piece++) {", self.js)


class DefectRowServerTests(unittest.TestCase):
    def test_server_enforces_and_counts_same_way(self):
        src = fixture("Server Script", "Knitwear QC verdict")["script"]
        self.assertIn("defect_qty", src)
        self.assertIn("疵点数量不能小于疵品数量", src)
        self.assertIn("if int(row.get(\"is_child\") or 0):", src)
        self.assertIn("span = group_qty.get(gno, qty)", src)
        self.assertIn("counts[cat] = counts.get(cat, 0) + qty", src)
        self.assertNotIn("garment_sev", src)


class DefectRowLabelsTests(unittest.TestCase):
    def test_add_garment_button_is_named_add_defective_piece(self):
        js = fixture("Client Script", "Quality Inspection: defect by grade")["script"]
        self.assertIn('__("＋ 添加疵品 Add Garment")', js)
        self.assertIn('__("添加疵品"), true, "Add Garment"', js)
        self.assertNotIn("添加次品", js)

    def test_child_rows_hide_the_defective_pieces_quantity(self):
        js = fixture("Client Script", "Quality Inspection: defect by grade")["script"]
        self.assertIn('toggleClass("qc-qty-blank", !!is_child)', js)
        self.assertIn(".qc-qty-blank{visibility:hidden!important}", js)


class DefectTableColumnLayoutTests(unittest.TestCase):
    def test_defect_number_column_is_hidden(self):
        ts = fixture("Client Script", "Quality Inspection: tablet grid")["script"]
        self.assertEqual(ts.count("row-index {\n\tdisplay: none !important;\n}"), 2)
        self.assertNotIn("order: 0; flex: 0 0 38px", ts)

    def test_garment_badge_is_wider_with_smaller_numbers(self):
        js = fixture("Client Script", "Quality Inspection: defect by grade")["script"]
        self.assertIn(".qc-garment-badge svg{width:36px;height:30px;display:block}", js)
        self.assertIn("var size = label.length <= 2 ? 9.5 : (label.length <= 4 ? 8.0 : 6.8);", js)
        ts = fixture("Client Script", "Quality Inspection: tablet grid")["script"]
        self.assertIn("flex: 0 0 46px !important; max-width: 46px !important;", ts)


class DefectTableBadgeInteractionTests(unittest.TestCase):
    def test_garment_badge_cell_is_click_proof(self):
        js = fixture("Client Script", "Quality Inspection: defect by grade")["script"]
        self.assertIn("wrapper_el.__qc_badge_guard = true;", js)
        self.assertIn("ev.stopImmediatePropagation()", js)
        self.assertIn('target.closest(".col[data-fieldname=\'garment_no\']")', js)
        self.assertIn('gdf.read_only = 1;', js)
        ts = fixture("Client Script", "Quality Inspection: tablet grid")["script"]
        self.assertIn("col[data-fieldname='garment_no'] {\n\tpointer-events: none !important;", ts)

    def test_quantity_numbers_are_centred(self):
        ts = fixture("Client Script", "Quality Inspection: tablet grid")["script"]
        self.assertIn("col[data-fieldname='qty'] input", ts)
        self.assertIn("col[data-fieldname='defect_qty'] input", ts)
        self.assertIn("text-align: center !important;", ts)


class GarmentBadgeStyleTests(unittest.TestCase):
    def test_badge_is_light_red_without_outline(self):
        js = fixture("Client Script", "Quality Inspection: defect by grade")["script"]
        self.assertIn('fill="#fecaca" stroke="none"', js)
        self.assertIn('fill="#b91c1c" font-size="' + "' + size + '" + '"', js)
        self.assertNotIn("#dbeafe", js)
        self.assertNotIn('stroke="#2563eb"', js)

    def test_badge_repaints_after_grid_rerender(self):
        js = fixture("Client Script", "Quality Inspection: defect by grade")["script"]
        self.assertIn("wrapper_el.__qc_badge_obs = new MutationObserver(", js)
        self.assertIn("$area.attr(\"data-qc-badge\") === label", js)
        self.assertIn("setTimeout(function () { frappe.qc_picker.render_garment_badges(frm); }, 120);", js)


class DefectBadgeEditModeTests(unittest.TestCase):
    def test_badge_stays_visible_while_row_is_being_edited(self):
        ts = fixture("Client Script", "Quality Inspection: tablet grid")["script"]
        self.assertIn(
            "col[data-fieldname='garment_no'] .field-area {\n\tdisplay: none !important;",
            ts,
        )
        self.assertIn(
            "col[data-fieldname='garment_no'] .static-area {\n\tdisplay: block !important;",
            ts,
        )

    def test_badge_repaints_from_current_dom_and_refresh_hooks(self):
        js = fixture("Client Script", "Quality Inspection: defect by grade")["script"]
        self.assertIn("var $rows = $(grid.wrapper).find(\".grid-body .grid-row\");", js)
        self.assertIn("frappe.qc_picker.badges_missing = function (frm) {", js)
        self.assertIn("frappe.qc_picker.bind_badge_repaint = function (frm) {", js)
        self.assertIn("grid.refresh_row.__qc_wrapped = true;", js)


class DefectTableHeaderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ts = fixture("Client Script", "Quality Inspection: tablet grid")["script"]

    def test_header_labels(self):
        for expected in (
            'set_head("garment_no", __("疵品编号"), "Garment No.", null, "Gar. No.")',
            'set_head("qty", __("疵品数量"), "Garment Qty.", null, "Gar. Qty.")',
            'set_head("defect_qty", __("疵点数量"), "Defect Qty.")',
            # 生产组质检单显示疵点名称（中/柬），表头「疵点」；QA 组仍是代号「疵点编号」
            'set_head("defect", production ? __("疵点") : __("疵点编号"), production ? "Defect" : "Defect Code")',
            'var production = frm.$wrapper.hasClass("qcr-production-defects");',
            'set_head("take_photo", "", "", icon_html("camera", __("📷")))',
            'set_head("preview_photo", "", "", icon_html("image", ""))',
        ):
            self.assertIn(expected, self.ts)

    def test_header_order_matches_row_order(self):
        for field, order in (
            ("garment_no", 1),
            ("qty", 2),
            ("take_photo", 3),
            ("preview_photo", 4),
            ("defect_qty", 5),
            ("defect", 7),
        ):
            self.assertIn(
                ".grid-heading-row .data-row > .col[data-fieldname='%s'] {\n\torder: %d;" % (field, order),
                self.ts,
            )
        self.assertIn(
            ".grid-heading-row .data-row > .col:not([data-fieldname]):not(.row-check):not(.row-index) {\n\torder: 6;",
            self.ts,
        )

    def test_four_character_headers_split_on_mobile(self):
        self.assertIn('$("<span>").addClass("qc-head-a").text(zh_label.slice(0, 2))', self.ts)
        self.assertIn('$("<span>").addClass("qc-head-b").text(zh_label.slice(2))', self.ts)
        self.assertIn("@media (max-width: 767px) {", self.ts)
        self.assertIn(".grid-heading-row .qc-head-a,", self.ts)
        self.assertIn("display: block !important;", self.ts)

    def test_mobile_header_font_is_smaller(self):
        mobile = self.ts.split("@media (max-width: 767px) {", 1)[1]
        self.assertIn("font-size: 11px !important;", mobile)
        self.assertIn(".grid-heading-row .data-row > .col[data-fieldname]", mobile)


class DefectRowRenumberTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.js = fixture("Client Script", "Quality Inspection: defect by grade")["script"]

    def test_renumber_helper_exists_and_is_called(self):
        js = self.js
        self.assertIn("frappe.qc_picker.renumber_piece_groups = function (frm) {", js)
        self.assertIn("parentStart = next;", js)
        self.assertIn("r.garment_no = parentStart;", js)
        self.assertIn("next = next + qty;", js)
        self.assertEqual(js.count("frappe.qc_picker.renumber_piece_groups(frm);"), 6)

    def test_child_rows_follow_their_parent_start(self):
        js = self.js
        self.assertIn("if (parentStart > 0 && (parseInt(r.garment_no || 0, 10) || 0) !== parentStart)", js)
        self.assertIn("if (parseInt(r.is_child || 0, 10)) {", js)


class DefectTableEnglishHeaderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ts = fixture("Client Script", "Quality Inspection: tablet grid")["script"]

    def test_english_labels_one_word_per_line(self):
        for expected in ("Garment No.", "Garment Qty.", "Defect Qty.", "Defect Code"):
            self.assertIn(expected, self.ts)
        self.assertIn('words.split(" ").forEach(function (word) {', self.ts)
        self.assertIn('.addClass("qc-head-en").text(word)', self.ts)
        self.assertIn(".grid-heading-row .qc-head-en {\n\tdisplay: block;", self.ts)

    def test_mobile_english_labels_are_shortened(self):
        self.assertIn(
            'set_head("garment_no", __("疵品编号"), "Garment No.", null, "Gar. No.");',
            self.ts,
        )
        self.assertIn(
            'set_head("qty", __("疵品数量"), "Garment Qty.", null, "Gar. Qty.");',
            self.ts,
        )
        self.assertIn("qc-head-full", self.ts)
        self.assertIn("qc-head-short", self.ts)
        mobile = self.ts.split("@media (max-width: 767px) {", 1)[1]
        self.assertIn(".qc-head-full {", mobile)
        self.assertIn(".qc-head-short {", mobile)

    def test_language_detected_from_boot(self):
        self.assertIn("frappe.boot && frappe.boot.lang", self.ts)
        self.assertIn('String(lang).toLowerCase().indexOf("en") === 0', self.ts)

    def test_quantities_always_centred(self):
        self.assertIn(".col.text-right[data-fieldname='qty']", self.ts)
        self.assertIn(".col.text-right[data-fieldname='defect_qty']", self.ts)


class DefectNumberAlignmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.js = fixture("Client Script", "Quality Inspection: defect by grade")["script"]
        cls.ts = fixture("Client Script", "Quality Inspection: tablet grid")["script"]

    def test_frappe_value_div_is_centred(self):
        # Frappe wraps grid numbers in <div style="text-align: right">; the CSS
        # must override that inline style, including on mobile.
        self.assertIn(".col[data-fieldname='qty'] .static-area > div,", self.ts)
        self.assertIn(".col[data-fieldname='defect_qty'] .static-area > div,", self.ts)
        self.assertIn(".col[data-fieldname='qty'] .static-area > div *", self.ts)

    def test_js_forces_inline_centre_on_every_render(self):
        self.assertIn("frappe.qc_picker.enforce_number_alignment = function (frm) {", self.js)
        self.assertIn('this.style.setProperty("text-align", "center", "important");', self.js)
        self.assertIn('"input, .static-area, .control-value, .like-disabled-input, div"', self.js)
        # called at the end of render_garment_badges (refresh/paint/observer/handlers all go through it)
        self.assertIn("frappe.qc_picker.enforce_number_alignment(frm);\n};", self.js)


class QIPageHeadTitleTests(unittest.TestCase):
    def test_document_number_font_is_smaller_and_cannot_shrink(self):
        ts = fixture("Client Script", "Quality Inspection: tablet grid")["script"]
        self.assertIn('body[data-route^="Form/Quality Inspection"] .page-head .title-area .es-breadcrumbs li:last-child', ts)
        self.assertIn("font-size: 13px !important;", ts)
        self.assertIn("min-width: max-content;", ts)
        self.assertIn("font-size: 12px !important;", ts)

    def test_mobile_sign_button_uses_short_label(self):
        js = fixture("Client Script", "Quality Inspection: supervisor signature")["script"]
        self.assertIn('var label = frm.doc.supervisor_signature ? __("重新签名") : __("主管签名");', js)


if __name__ == "__main__":
    unittest.main()
