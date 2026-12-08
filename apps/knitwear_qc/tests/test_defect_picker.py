import json
import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[3]


def _load_customisations() -> dict:
    return json.loads((ROOT / "fixtures" / "customisations.json").read_text(encoding="utf-8"))


def _get_defect_picker_script() -> str:
    data = _load_customisations()
    for item in data.get("Client Script", []):
        if item.get("name") == "Quality Inspection: defect by grade":
            return item["script"]
    raise AssertionError("Quality Inspection: defect by grade not found in fixtures/customisations.json")


class DefectPickerFilterTests(unittest.TestCase):
    def test_mobile_compact_one_row_severity_and_two_row_departments(self):
        script = _get_defect_picker_script()
        self.assertIn("@media (max-width:767px)", script)
        mobile_part = script.split("@media (max-width:767px)", 1)[1]
        self.assertIn(".qc-picker-tabs{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:4px", mobile_part)
        self.assertIn(".qc-proc-tabs{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:4px", mobile_part)
        self.assertIn("min-height:32px;padding:3px 2px", mobile_part)

    def test_bilingual_severity_and_department_labels(self):
        script = _get_defect_picker_script()
        for zh, en in [("全部", "All"), ("大疵点", "Major"), ("小疵点", "Minor"), ("严重", "Critical")]:
            self.assertIn(f'__("{zh}"), "{en}"', script)
        for proc_val, zh, en in [
            ("", "全部", "All"),
            ("Yarn", "纱线", "Yarn"),
            ("Knitting", "织机", "Knitting"),
            ("Linking", "缝盘", "Linking"),
            ("Washing", "洗水", "Washing"),
            ("Sewing", "缝合", "Sewing"),
            ("Finishing Packing", "后整", "Finishing"),
            ("Printing", "印花", "Printing"),
        ]:
            self.assertIn(f'["{proc_val}", __("{zh}"), "{en}"]', script)
        self.assertNotIn('"Finishing Packing"]', script)

    def test_printing_process_option_and_nine_trilingual_defects(self):
        data = _load_customisations()
        cf = next(
            (c for c in data.get("Custom Field", []) if c.get("dt") == "QC Defect" and c.get("fieldname") == "process"),
            None,
        )
        self.assertIsNotNone(cf)
        self.assertIn("Printing", (cf.get("options") or "").splitlines())

        printing = [d for d in data.get("QC Defect", []) if d.get("process") == "Printing"]
        expected_en = [
            "Print Misalignment",
            "Color Variation",
            "Missing Print",
            "Print Crack",
            "Print Peeling",
            "Ink Stain",
            "Ghost Printing",
            "Pinholes",
            "Print Bubbling",
        ]
        self.assertEqual([d["defect_name_en"] for d in printing], expected_en)
        for d in printing:
            self.assertTrue(d.get("defect_name_zh"), f"{d['name']} missing defect_name_zh")
            self.assertTrue(d.get("defect_name_kh"), f"{d['name']} missing defect_name_kh")
            self.assertEqual(d.get("description"), "", f"{d['name']} should not include detailed description")
            self.assertEqual(d.get("category"), "Major")

    def test_defect_log_hides_add_row_but_keeps_add_defect_button(self):
        script = _get_defect_picker_script()
        self.assertIn('.frappe-control[data-fieldname="defect_log"] .grid-add-row{display:none!important}', script)
        self.assertIn("grid.cannot_add_rows = true;", script)
        self.assertIn('grid.add_custom_button(__("＋ 添加疵点 Add Defect")', script)

    def test_add_defect_buttons_wrap_english_onto_second_line_and_enlarge(self):
        script = _get_defect_picker_script()
        self.assertIn("frappe.qc_picker.format_add_button", script)
        self.assertIn("Add Garment", script)
        self.assertIn("Add Defect", script)
        self.assertIn("qc-add-garment-btn", script)
        self.assertIn("qc-add-defect-btn", script)
        self.assertIn("flex-direction:column", script)
        self.assertIn("min-height:54px;width:100%", script)
        self.assertIn("qc-add-icon", script)
        self.assertIn("linear-gradient(135deg,#2b8cf0 0%,#1668d6 100%)", script)
        self.assertIn("linear-gradient(135deg,#f59e0b 0%,#d97706 100%)", script)
        self.assertIn("frappe.qc_camera.open(frm, newRow.doctype, newRow.name)", script)
        self.assertIn("render_garment_badges", script)
        self.assertIn("qc-garment-badge", script)
        self.assertIn("<svg viewBox=\"0 0 32 28\"", script)
        self.assertIn("<text x=\"16\" y=\"18.2\"", script)

        data = json.loads((ROOT / "fixtures" / "customisations.json").read_text(encoding="utf-8"))
        tablet_cs = next(c["script"] for c in data["Client Script"] if c["name"] == "Quality Inspection: tablet grid")
        self.assertIn(".frappe-control[data-fieldname='defect_log'] .row-check {\n\tdisplay: none !important;", tablet_cs)
        self.assertIn("background-color: transparent !important;", tablet_cs)
        cam_cs = next(c["script"] for c in data["Client Script"] if c["name"] == "QC Defect Log: camera")
        # 后台上传：点完成即关框，只保存这一行的照片字段，成功后底部提示
        self.assertIn("window.ErpCamera.photoField(frm, { app: \"knitwear_qc\", fieldname: \"photo\"", cam_cs)
        # 只留一个 1 秒的「已保存」提示（ErpCamera 默认），不再自带第二条提示
        self.assertNotIn("doneMessage", cam_cs)
        self.assertNotIn("质检单已自动保存", cam_cs)
        self.assertIn("window.ErpCamera.open", cam_cs)
        shared_cam = (ROOT / "scripts" / "shared_js" / "photo_camera.js").read_text(encoding="utf-8")
        for token in (
            "erp_preferred_rear_cam",
            "enumerateDevices",
            "focusMode",
            "erp-cam-switch",
            "erp-cam-fallback-native",
            "hidden.bs.modal",
        ):
            self.assertIn(token, shared_cam)
        self.assertIn('set_head("garment_no", __("疵品编号"), "Garment No.", null, "Gar. No.")', tablet_cs)
        self.assertIn("position: static !important; left: auto !important;", tablet_cs)
        self.assertIn("overflow: visible !important;", tablet_cs)
        cf_garment = next(c for c in data["Custom Field"] if c.get("name") == "QC Defect Log-garment_no")
        self.assertEqual(cf_garment.get("read_only"), 1)

    def test_defect_counts_single_row_above_add_defect_button(self):
        script = _get_defect_picker_script()
        self.assertIn("frappe.qc_picker.render_defect_counts", script)
        self.assertIn(".qc-defect-counts-bar{display:grid;grid-template-columns:repeat(3,minmax(0,1fr))", script)
        self.assertIn("$bar.insertBefore($footer)", script)
        self.assertIn("qc-defect-count-en", script)
        for en in ('"Critical"', '"Major"', '"Minor"'):
            self.assertIn(en, script)
        self.assertIn("val + '/' + re", script)
        self.assertIn('frm.toggle_display(["critical_count", "major_count", "minor_count", "aql_section"], false)', script)

    def test_stage_default_defect_process_mapping(self):
        script = _get_defect_picker_script()
        self.assertIn("frappe.qc_picker.STAGE_DEFAULT_PROC", script)
        self.assertIn("frappe.qc_picker.default_process_for_stage", script)
        self.assertIn("default_process_for_stage(frm && frm.doc && frm.doc.inspection_stage)", script)
        self.assertIn("proc: defaultProc", script)
        for stage, proc in [
            ("织机 Knitting", "Knitting"),
            ("缝盘 Linking", "Linking"),
            ("首件 Initial", "Linking"),
            ("中期 In-line", "Linking"),
            ("后整 Finishing", "Finishing Packing"),
            ("预尾期 Prefinal", "Finishing Packing"),
            ("尾期 Final", "Finishing Packing"),
        ]:
            self.assertIn(f'"{stage}": "{proc}"', script)
        self.assertNotIn('"Finishing Packing"]', script)

    def test_qc_camera_compresses_to_100kb_and_supports_album_picker(self):
        data = _load_customisations()
        cam_cs = next(c["script"] for c in data["Client Script"] if c["name"] == "QC Defect Log: camera")
        self.assertIn("100 * 1024", cam_cs)
        self.assertIn("window.ErpCamera.open", cam_cs)
        shared_cam = (ROOT / "scripts" / "shared_js" / "photo_camera.js").read_text(encoding="utf-8")
        self.assertIn("100 * 1024", shared_cam)
        self.assertIn("compressSource", shared_cam)
        self.assertIn("erp-cam-album-btn", shared_cam)
        self.assertIn("erp-cam-album-icon-btn", shared_cam)
        self.assertIn("<svg viewBox=\"0 0 24 24\"", shared_cam)
        self.assertIn(".erp-cam-tools { display: flex; align-items: center; justify-content: center;", shared_cam)
        self.assertIn("从相册选择", shared_cam)
        self.assertIn('id="erp-cam-album"', shared_cam)
        album_tag_idx = shared_cam.index('id="erp-cam-album"')
        album_tag = shared_cam[shared_cam.rfind("<input", 0, album_tag_idx):shared_cam.find(">", album_tag_idx) + 1]
        self.assertIn("albumAttrs", album_tag)
        self.assertNotIn("capture", album_tag)
        snap_section = shared_cam.split('"#erp-cam-snap"', 1)[1].split('"#erp-cam-retake"', 1)[0]
        self.assertIn("compressSource", snap_section)
        self.assertNotIn('0.85', snap_section)
        for token in (
            "root.ErpPhotoCompress.compressSource",
            "root.ErpPhotoCompress.compressFile",
            "erp-cam-progress",
            "erp-cam-progress-bar",
            "erp-cam-progress-pct",
            "erp-cam-progress-text",
            "XMLHttpRequest",
            "xhr.upload",
            '$(window).off("focus." + ns + "_native focus." + ns + "_album")',
        ):
            self.assertIn(token, shared_cam)

    def test_qc_camera_uses_4_3_portrait_default_ccw_rotation_and_top_arrow(self):
        data = _load_customisations()
        cam_cs = next(c["script"] for c in data["Client Script"] if c["name"] == "QC Defect Log: camera")
        self.assertIn("Object.assign({ landscape: true }, opts || {})", cam_cs)
        shared_cam = (ROOT / "scripts" / "shared_js" / "photo_camera.js").read_text(encoding="utf-8")
        self.assertIn("width: { ideal: 960 }, height: { ideal: 1280 }, aspectRatio: { ideal: 3 / 4 }", shared_cam)
        self.assertNotIn("width: { ideal: 1920 }, height: { ideal: 1080 }", shared_cam)
        self.assertIn("calcPortraitCrop", shared_cam)
        self.assertIn(".erp-cam-frame", shared_cam)
        self.assertIn("aspect-ratio: 3 / 4", shared_cam)
        snap_section = shared_cam.split('"#erp-cam-snap"', 1)[1].split('"#erp-cam-retake"', 1)[0]
        self.assertIn("g.rotate(-Math.PI / 2)", snap_section)
        self.assertIn(".erp-cam-top-hint", shared_cam)
        self.assertIn('data-dir="\' + (opts.landscape ? "right" : "up") + \'"', shared_cam)
