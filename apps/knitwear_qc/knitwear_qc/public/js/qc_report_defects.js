// QC 巡检/测试/核查报告：质检单风格的「添加疵品」「添加疵点」两个入口 + 三语疵点选择器（选完不拍照），
// 疵点表下方「添加照片」，最多 2 张，左右两个缩略图，点开可预览。
// 报告是 Custom DocType，不走 doctype_js，所以本文件放在 app_include_js 里按 DocType 注册。
(function () {
	if (typeof frappe === "undefined" || window.__qcReportDefectsInstalled) return;
	window.__qcReportDefectsInstalled = true;
	frappe.provide("frappe.qc_report_defects");

	const STYLE_ID = "qcr-defect-style";
	const BTN_GARMENT = "＋ 添加疵品 Add Garment";
	const BTN_DEFECT = "＋ 添加疵点 Add Defect";
	const PHOTO_FIELDS = ["defect_photo_1", "defect_photo_2"];
	const PHOTO_MAX_BYTES = 100 * 1024; // 与质检单疵点、样衣、辅料、纱线照片统一

	// 每类报告默认显示的工序（选择器里可切到「全部」或其他工序）
	const DEFAULT_PROCESS = {
		"QC Knitting Patrol Report": "Knitting",
		"QC Panel Inspection Report": "Knitting",
		"QC Linking Patrol Report": "Linking",
		"QC Linking Light Inspection": "Linking",
		"QC Seam Inspection Report": "Linking",
		"QC Label Patrol Report": "Sewing",
		"QC Wash Process Sheet": "Washing",
		"QC Washing Patrol Report": "Washing",
		"QC Button Pull Test Record": "Finishing Packing",
		"QC Pre-Final Inspection": "Finishing Packing",
		"QC Pre-Final Light Inspection": "Finishing Packing",
		"QC Pressing Measurement Report": "Finishing Packing",
		"QC Recheck Report": "Finishing Packing",
		"QC Final Inspection": "Finishing Packing",
		"QC Packing Tag Audit": "Finishing Packing",
		"QC Nine-Point Test Report": "Finishing Packing",
		"QC Needle Detection Report": "Finishing Packing",
		"QC Garment Moisture Test Report": "Finishing Packing",
	};
	// 必须与 knitwear_qc/qc_report_signature.py 的 REPORT_DOCTYPES 一致（有测试校验）
	const REPORT_DOCTYPES = Object.keys(DEFAULT_PROCESS);
	frappe.qc_report_defects.doctypes = REPORT_DOCTYPES;

	// app 内的报告（特殊工序报告）用 register(doctype, opts) 注册：
	// opts.default_process 选择器默认工序；opts.tags(frm) 返回「特殊工序」标签列表（选疵点时标记）；
	// opts.tag_field 标签写入的行字段；opts.on_added(frm, row) 加完一行后回调（如拍照）。
	const EXTRA = {};
	const defect_name_grids = new WeakSet();
	// 与 qc_group.py 的 QA_STAGES 保持一致。
	const QA_STAGES = new Set(["首件 Initial", "中期 In-line", "预尾期 Prefinal", "尾期 Final"]);
	let defect_list_request;

	const PROCESSES = [
		["", "全部", "All"],
		["Yarn", "纱线", "Yarn"],
		["Knitting", "织机", "Knitting"],
		["Linking", "缝盘", "Linking"],
		["Washing", "洗水", "Washing"],
		["Sewing", "缝合", "Sewing"],
		["Finishing Packing", "后整", "Finishing"],
		["Printing", "印花", "Printing"],
	];
	const CATEGORIES = [
		["", "全部", "All"],
		["Major", "大疵点", "Major"],
		["Minor", "小疵点", "Minor"],
		["Critical", "严重", "Critical"],
	];

	function esc(v) {
		return frappe.utils.escape_html(v == null ? "" : String(v));
	}

	function inject_style() {
		if (document.getElementById(STYLE_ID)) return;
		$(
			'<style id="' + STYLE_ID + '">' +
			'.qcr-form .frappe-control[data-fieldname="defect_log"] .grid-add-row{display:none!important}' +
			'.qcr-form .frappe-control[data-fieldname="defect_log"] .grid-footer .grid-buttons{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;align-items:stretch;width:100%}' +
			'.qcr-defect-names{display:block}.qcr-defect-names>span{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:11px;line-height:1.5;font-weight:400}' +
			'.qcr-add-btn{display:inline-flex;align-items:center;justify-content:center;gap:8px;margin:4px 0;min-height:52px;width:100%;padding:8px 12px;border-radius:12px!important;color:#fff!important;font-weight:600;line-height:1.2;white-space:normal;border:0;box-shadow:0 4px 12px rgba(15,23,42,.16)}' +
			'.qcr-add-btn:active{transform:translateY(1px) scale(.99)}' +
			'.qcr-add-garment{background:linear-gradient(135deg,#f59e0b 0%,#d97706 100%)!important}' +
			'.qcr-add-defect{background:linear-gradient(135deg,#2b8cf0 0%,#1668d6 100%)!important}' +
			'.qcr-add-btn .qcr-plus{display:inline-flex;align-items:center;justify-content:center;width:26px;height:26px;border-radius:50%;background:rgba(255,255,255,.22);font-size:16px;flex:0 0 26px}' +
			'.qcr-add-btn .qcr-lbl{display:flex;flex-direction:column;align-items:flex-start;gap:1px}' +
			'.qcr-add-btn .qcr-lbl-zh{font-size:15px;font-weight:700}' +
			'.qcr-add-btn .qcr-lbl-en{font-size:11px;font-weight:500;opacity:.9}' +
			'.qcr-picker .qcr-tabs{display:flex;gap:6px;flex-wrap:wrap;margin:0 0 8px}' +
			'.qcr-picker .qcr-tab{min-height:34px;padding:4px 12px;border-radius:16px;border:1px solid #dde3e8;background:#f4f6f8;color:#4a5560;font-size:12.5px;font-weight:600}' +
			'.qcr-picker .qcr-cat.active{background:#2490ef;border-color:#2490ef;color:#fff}' +
			'.qcr-picker .qcr-proc.active{background:#1f6f43;border-color:#1f6f43;color:#fff}' +
			'.qcr-picker .qcr-tag-title{font-size:12px;font-weight:700;color:#7c2d12;margin:0 0 4px}' +
			'.qcr-picker .qcr-tag{background:#fff7ed;border-color:#fdba74;color:#9a3412}' +
			'.qcr-picker .qcr-tag.active{background:#ea580c;border-color:#ea580c;color:#fff}' +
			'.qcr-picker .qcr-tags-need{outline:2px solid #f97316;outline-offset:3px;border-radius:12px}' +
			'.qcr-picker .qcr-search{height:42px;font-size:16px;margin-bottom:8px}' +
			'.qcr-picker .qcr-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:10px;max-height:58vh;overflow-y:auto;padding-right:4px}' +
			'.qcr-picker .qcr-item{text-align:left;width:100%;min-height:72px;padding:7px 9px;border:1px solid #d1d8dd;border-left-width:6px;border-radius:9px;background:#fff}' +
			'.qcr-picker .qcr-item:active{background:#eef4f9}' +
			'.qcr-picker .qcr-item.qcr-Critical{border-left-color:#c0392b}' +
			'.qcr-picker .qcr-item.qcr-Major{border-left-color:#e67e22}' +
			'.qcr-picker .qcr-item.qcr-Minor{border-left-color:#7f8c8d}' +
			'.qcr-picker .qcr-code{font-size:10px;font-weight:600;color:#8a8a8a;letter-spacing:.3px;line-height:1.1}' +
			'.qcr-picker .qcr-zh{font-size:14px;font-weight:700;color:#1f272e;line-height:1.25}' +
			'.qcr-picker .qcr-en{font-size:12px;font-weight:600;color:#334155;line-height:1.2}' +
			'.qcr-picker .qcr-kh{font-size:12px;color:#475569;line-height:1.25}' +
			'.qcr-picker .qcr-empty{padding:14px;color:#64748b}' +
			'.qcr-photos{display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin:4px 0 8px}' +
			'.qcr-photo-add{display:inline-flex;align-items:center;gap:8px;min-height:48px;padding:8px 16px;border-radius:12px!important;font-weight:700;font-size:15px;color:#fff!important;border:0;background:linear-gradient(135deg,#10b981 0%,#059669 100%)!important;box-shadow:0 4px 12px rgba(15,23,42,.14)}' +
			'.qcr-photo-add[disabled]{opacity:.55}' +
			'.qcr-photo-add .qcr-photo-add-en{font-size:11px;font-weight:500;opacity:.9}' +
			'.qcr-thumbs{display:flex;gap:10px}' +
			'.qcr-thumb{position:relative;width:64px;height:64px;border-radius:12px;border:2px solid #cbd5e1;background:#f8fafc center/cover no-repeat;padding:0;overflow:hidden}' +
			'.qcr-thumb.is-empty{border-style:dashed;background:#f8fafc;color:#94a3b8;font-size:12px;font-weight:600;cursor:default}' +
			'.qcr-thumb .qcr-thumb-no{position:absolute;left:3px;top:3px;min-width:18px;height:18px;border-radius:9px;background:rgba(15,23,42,.72);color:#fff;font-size:11px;font-weight:700;line-height:18px;text-align:center}' +
			'.qcr-photo-hint{font-size:12px;color:#64748b}' +
			'.qcr-preview img{display:block;max-width:100%;max-height:70vh;margin:0 auto;border-radius:8px}' +
			'.qcr-preview-nav{display:flex;justify-content:space-between;align-items:center;gap:8px;margin-top:10px}' +
			'@media (max-width:767px){' +
			'.qcr-form [data-fieldname="defect_log"] .grid-static-col[data-fieldname="defect"]{min-width:150px}' +
			'.qcr-form .frappe-control[data-fieldname="defect_log"] .grid-footer .grid-buttons{grid-template-columns:1fr}' +
			'.qcr-add-btn{min-height:56px}' +
			'.qcr-picker .qcr-tabs{gap:4px}.qcr-picker .qcr-tab{min-height:30px;padding:3px 9px;font-size:11.5px}' +
			'.qcr-picker .qcr-grid{grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;max-height:54vh}' +
			'.qcr-picker .qcr-zh{font-size:13px}.qcr-picker .qcr-en,.qcr-picker .qcr-kh{font-size:11px}' +
			'.qcr-photos{gap:10px}.qcr-photo-add{flex:1 1 auto;justify-content:center}' +
			'}' +
			'@media (max-width:400px){' +
			'.qcr-production-defects .frappe-control[data-fieldname="defect_log"] .grid-row>.data-row>.col:is([data-fieldname="garment_no"],[data-fieldname="qty"],[data-fieldname="defect_qty"]){flex:0 0 40px!important;max-width:40px!important}' +
			'}' +
			"</style>"
		).appendTo("head");
	}

	function load_defects(frm) {
		if (frappe.qc_report_defects._list) return Promise.resolve(frappe.qc_report_defects._list);
		if (!defect_list_request) {
			defect_list_request = frappe
				.xcall("knitwear_qc.qc_report_defects.get_defect_options", { doctype: frm.doctype })
				.then((rows) => {
					frappe.qc_report_defects._list = rows || [];
					return frappe.qc_report_defects._list;
				})
				.finally(() => {
					defect_list_request = null;
				});
		}
		return defect_list_request;
	}

	function show_defect_names(frm) {
		const grid = frm.fields_dict.defect_log?.grid;
		if (!grid || defect_name_grids.has(grid)) return;
		defect_name_grids.add(grid);

		load_defects(frm).then((rows) => {
			const names = new Map(rows.map((row) => [row.name, row]));
			function paint() {
				if (frm.doctype === "Quality Inspection" && !frm.$wrapper.hasClass("qcr-production-defects")) return;
				for (const row of Object.values(grid.grid_rows_by_docname || {})) {
					const code = row.doc.defect;
					const defect = names.get(code);
					const cell = row.columns.defect?.static_area;
					if (!cell || (!defect?.defect_name_zh && !defect?.defect_name_kh)) continue;
					if (cell.find(".qcr-defect-names").attr("data-code") === code) continue;

					const label = $("<span>", { class: "qcr-defect-names", "data-code": code });
					label.attr("title", [defect.defect_name_zh, defect.defect_name_kh].filter(Boolean).join("\n"));
					if (defect.defect_name_zh) $("<span>", { lang: "zh" }).text(defect.defect_name_zh).appendTo(label);
					if (defect.defect_name_kh) $("<span>", { lang: "km" }).text(defect.defect_name_kh).appendTo(label);
					const link = cell.children("a").first();
					(link.length ? link : cell).empty().append(label);
				}
			}
			// Frappe replaces static cells on pagination, inline edits and async Link title refreshes.
			new MutationObserver(paint).observe(grid.wrapper[0], { childList: true, subtree: true });
			paint();
		}).catch(() => defect_name_grids.delete(grid));
	}

	function show_production_inspection_names(frm) {
		const production = !QA_STAGES.has(frm.doc.inspection_stage);
		const was_production = frm.$wrapper.hasClass("qcr-production-defects");
		frm.$wrapper.toggleClass("qcr-production-defects", production);
		if (was_production !== production) frm.refresh_field("defect_log");
		if (production) {
			inject_style();
			show_defect_names(frm);
		}
	}

	// ---------- 疵点选择器 ----------

	function max_garment_no(frm) {
		let max = 0;
		(frm.doc.defect_log || []).forEach(function (r) {
			if (parseInt(r.is_child || 0, 10)) return;
			max = Math.max(max, parseInt(r.garment_no || 0, 10) || 0);
		});
		return max;
	}

	// 新疵品 = 最大疵品号 + 1；添加疵点 = 挂到最后一个疵品下（还没有疵品时自动建第 1 件）
	function add_defect_row(frm, pick, new_garment, remark, tag) {
		const last = max_garment_no(frm);
		const child = new_garment || last === 0 ? 0 : 1;
		const values = {
			defect: pick.name,
			category: pick.category || "",
			garment_no: child ? last : last + 1,
			qty: 1,
			defect_qty: 1,
			is_child: child,
			remark: remark || "",
		};
		const extra = EXTRA[frm.doctype];
		if (extra && extra.tag_field && tag) values[extra.tag_field] = tag;
		const row = frm.add_child("defect_log", values);
		frm.refresh_field("defect_log");
		frm.dirty();
		if (extra && extra.on_added) extra.on_added(frm, row);
	}

	function open_picker(frm, new_garment) {
		inject_style();
		if (frm.__qcr_dialog) frm.__qcr_dialog.hide();
		const dialog = new frappe.ui.Dialog({
			title: new_garment ? __("添加疵品 · 选择疵点") : __("添加疵点 · 选择疵点"),
			size: "extra-large",
			fields: [{ fieldtype: "HTML", fieldname: "body" }],
		});
		frm.__qcr_dialog = dialog;
		dialog.onhide = function () {
			setTimeout(function () { dialog.$wrapper.remove(); }, 400);
			if (frm.__qcr_dialog === dialog) frm.__qcr_dialog = null;
		};
		const extra = EXTRA[frm.doctype] || {};
		const tags = extra.tags ? extra.tags(frm) : [];
		if (frm.__qcr_tag && tags.indexOf(frm.__qcr_tag) < 0) frm.__qcr_tag = "";
		const state = {
			cat: "",
			proc: (extra.default_process != null ? extra.default_process : DEFAULT_PROCESS[frm.doctype]) || "",
			q: "",
			data: [],
			tag: frm.__qcr_tag || (tags.length === 1 ? tags[0] : ""),
		};
		const $w = dialog.fields_dict.body.$wrapper;
		$w.html(
			'<div class="qcr-picker">' +
			(tags.length ? '<div class="qcr-tag-title">' + __("特殊工序") + " Special Process</div>" +
				'<div class="qcr-tabs qcr-tags"></div>' : "") +
			'<div class="qcr-tabs qcr-cats"></div>' +
			'<div class="qcr-tabs qcr-procs"></div>' +
			'<input type="search" class="form-control qcr-search" placeholder="搜索：中文 / English / ខ្មែរ / 代号">' +
			'<div class="qcr-grid"><div class="qcr-empty">' + __("加载中…") + "</div></div></div>"
		);

		function render_tabs() {
			$w.find(".qcr-tags").html(tags.map(function (t) {
				return '<button type="button" class="qcr-tab qcr-tag' + (state.tag === t ? " active" : "") +
					'" data-tag="' + esc(t) + '">' + esc(t) + "</button>";
			}).join(""));
			$w.find(".qcr-cats").html(CATEGORIES.map(function (t) {
				return '<button type="button" class="qcr-tab qcr-cat' + (state.cat === t[0] ? " active" : "") +
					'" data-cat="' + t[0] + '">' + __(t[1]) + " " + t[2] + "</button>";
			}).join(""));
			$w.find(".qcr-procs").html(PROCESSES.map(function (t) {
				return '<button type="button" class="qcr-tab qcr-proc' + (state.proc === t[0] ? " active" : "") +
					'" data-proc="' + t[0] + '">' + __(t[1]) + " " + t[2] + "</button>";
			}).join(""));
		}

		function render_grid() {
			const q = (state.q || "").toLowerCase();
			const rows = state.data.filter(function (r) {
				if (state.cat && r.category !== state.cat) return false;
				if (state.proc && (r.process || "") !== state.proc) return false;
				if (!q) return true;
				return ((r.name || "") + " " + (r.defect_name_zh || "") + " " + (r.defect_name_en || "") + " " +
					(r.defect_name_kh || "")).toLowerCase().indexOf(q) >= 0;
			});
			const $g = $w.find(".qcr-grid").empty();
			if (!rows.length) {
				$g.html('<div class="qcr-empty">' + __("没有匹配的疵点") + "</div>");
				return;
			}
			$g.html(rows.map(function (r) {
				return '<button type="button" class="qcr-item qcr-' + esc(r.category || "Minor") + '" data-name="' + esc(r.name) + '">' +
					'<div class="qcr-code">' + esc(r.name) + "</div>" +
					'<div class="qcr-zh">' + esc(r.defect_name_zh || "") + "</div>" +
					'<div class="qcr-en">' + esc(r.defect_name_en || "") + "</div>" +
					(r.defect_name_kh ? '<div class="qcr-kh">' + esc(r.defect_name_kh) + "</div>" : "") +
					"</button>";
			}).join(""));
		}

		render_tabs();
		load_defects(frm).then(function (rows) {
			state.data = rows;
			render_grid();
		});
		$w.on("click", ".qcr-tag", function () {
			state.tag = $(this).attr("data-tag") || "";
			frm.__qcr_tag = state.tag;
			render_tabs();
		});
		$w.on("click", ".qcr-cat", function () {
			state.cat = $(this).attr("data-cat") || "";
			render_tabs();
			render_grid();
		});
		$w.on("click", ".qcr-proc", function () {
			state.proc = $(this).attr("data-proc") || "";
			render_tabs();
			render_grid();
		});
		$w.on("input", ".qcr-search", function () {
			state.q = this.value;
			render_grid();
		});
		$w.on("click", ".qcr-item", function () {
			const name = $(this).attr("data-name");
			const pick = state.data.find(function (r) { return r.name === name; });
			if (!pick) return;
			if (tags.length && !state.tag) {
				frappe.show_alert({ message: __("请先选择特殊工序 / Choose the special process first"), indicator: "orange" }, 3);
				$w.find(".qcr-tags").addClass("qcr-tags-need");
				return;
			}
			frm.__qcr_tag = state.tag;
			dialog.hide();
			// 「其他」疵点要写名称；选完直接回到表单，不弹拍照
			if (name.indexOf("OTH-") === 0) {
				frappe.prompt(
					[{ fieldname: "txt", fieldtype: "Data", label: __("疵点名称 Defect name"), reqd: 1 }],
					function (v) { add_defect_row(frm, pick, new_garment, "其他：" + (v.txt || "").trim(), state.tag); },
					__("其他疵点"),
					__("确定")
				);
				return;
			}
			add_defect_row(frm, pick, new_garment, "", state.tag);
		});
		dialog.show();
	}

	function attach_buttons(frm) {
		const grid = frm.fields_dict.defect_log && frm.fields_dict.defect_log.grid;
		if (!grid || grid.__qcr_buttons) return;
		grid.__qcr_buttons = true;
		grid.cannot_add_rows = true;
		const make = function (label, cls, zh, en, new_garment) {
			return grid.add_custom_button(label, function () { open_picker(frm, new_garment); })
				.addClass("qcr-add-btn " + cls)
				.html('<span class="qcr-plus">＋</span><span class="qcr-lbl"><span class="qcr-lbl-zh">' + zh +
					'</span><span class="qcr-lbl-en">' + en + "</span></span>");
		};
		make(BTN_DEFECT, "qcr-add-defect", __("添加疵点"), "Add Defect", false);
		make(BTN_GARMENT, "qcr-add-garment", __("添加疵品"), "Add Garment", true);
	}

	// ---------- 疵点照片（最多 2 张） ----------

	function photo_urls(frm) {
		return PHOTO_FIELDS.map(function (f) { return frm.doc[f] || ""; });
	}

	function add_photo(frm) {
		const slot = PHOTO_FIELDS.find(function (f) { return !frm.doc[f]; });
		if (!slot) {
			frappe.msgprint(__("最多 2 张照片 / Up to 2 photos"));
			return;
		}
		if (!window.ErpCamera || !window.ErpCamera.open) {
			frappe.msgprint(__("拍照组件未加载，请刷新页面"));
			return;
		}
		window.ErpCamera.open({
			title: __("添加照片 Add Photo"),
			landscape: true,
			maxBytes: PHOTO_MAX_BYTES,
			filePrefix: "defect_" + (frm.doc.name || "new"),
			isPrivate: true,
			doctype: !frm.is_new() ? frm.doctype : null,
			docname: !frm.is_new() ? frm.doc.name : null,
			legacyPrefKey: "knitwear_preferred_rear_cam_id",
			// 点完成马上关框：本地照片先显示（虚线闪烁=上传中），后台上传后只保存这个字段
			...window.ErpCamera.photoField(frm, {
				app: "knitwear_qc",
				fieldname: slot,
				render: function () { render_photos(frm); },
			}),
		});
	}

	function remove_photo(frm, index) {
		// 删第 1 张时第 2 张往前挪，左边总是第 1 张
		const urls = photo_urls(frm).filter(function (u, i) { return u && i !== index; });
		const values = {};
		PHOTO_FIELDS.forEach(function (f, i) { values[f] = urls[i] || ""; });
		frm.set_value(values).then(function () {
			render_photos(frm);
			if (!frm.is_new()) frm.save();
		});
	}

	function open_preview(frm, index) {
		const urls = photo_urls(frm).filter(Boolean);
		if (!urls[index]) return;
		const editable = frm.doc.docstatus === 0 && !!frm.perm[0]?.write;
		// 公用照片弹窗：左右按钮 / 键盘 / 手机左右滑切换
		if (window.ErpCamera && window.ErpCamera.openGallery) {
			window.ErpCamera.openGallery(
				urls.map(function (u, i) { return { url: u, title: __("疵点照片") + " " + (i + 1) + " / " + urls.length }; }),
				index,
				{
					actions: editable ? [{
						label: __("删除 Delete"),
						cls: "btn-danger",
						onClick: function (_item, i, dlg) { dlg.hide(); remove_photo(frm, i); },
					}] : [],
				}
			);
			return;
		}
		let current = index;
		const dialog = new frappe.ui.Dialog({
			title: __("疵点照片 Defect Photo"),
			size: "large",
			fields: [{ fieldtype: "HTML", fieldname: "img" }],
		});
		const $w = dialog.fields_dict.img.$wrapper;
		function render() {
			$w.html(
				'<div class="qcr-preview"><img alt="" src="' + esc(urls[current]) + '">' +
				'<div class="qcr-preview-nav">' +
				'<button type="button" class="btn btn-default qcr-prev"' + (current === 0 ? " disabled" : "") + ">‹ " + __("上一张") + "</button>" +
				"<span>" + (current + 1) + " / " + urls.length + "</span>" +
				(editable ? '<button type="button" class="btn btn-danger btn-sm qcr-del">' + __("删除 Delete") + "</button>" : "") +
				'<button type="button" class="btn btn-default qcr-next"' + (current >= urls.length - 1 ? " disabled" : "") + ">" + __("下一张") + " ›</button>" +
				"</div></div>"
			);
		}
		$w.on("click", ".qcr-prev", function () { current = Math.max(0, current - 1); render(); });
		$w.on("click", ".qcr-next", function () { current = Math.min(urls.length - 1, current + 1); render(); });
		$w.on("click", ".qcr-del", function () {
			dialog.hide();
			remove_photo(frm, current);
		});
		dialog.onhide = function () { setTimeout(function () { dialog.$wrapper.remove(); }, 400); };
		render();
		dialog.show();
	}

	function is_local(url) {
		return !!(window.ErpCamera && window.ErpCamera.isLocalPreview && window.ErpCamera.isLocalPreview(url));
	}

	function render_photos(frm) {
		const field = frm.fields_dict.defect_photos;
		if (!field || !field.$wrapper) return;
		inject_style();
		const urls = photo_urls(frm).filter(Boolean);
		const editable = frm.doc.docstatus === 0 && !!frm.perm[0]?.write;
		if (!editable && !urls.length) {
			field.$wrapper.empty();
			return;
		}
		let html = '<div class="qcr-photos">';
		if (editable) {
			html += '<button type="button" class="btn qcr-photo-add"' + (urls.length >= 2 ? " disabled" : "") + ">" +
				"<span>📷 " + __("添加照片") + '</span><span class="qcr-photo-add-en">Add Photo ' + urls.length + "/2</span></button>";
		}
		html += '<div class="qcr-thumbs">';
		[0, 1].forEach(function (i) {
			if (urls[i]) {
				html += '<button type="button" class="qcr-thumb' + (is_local(urls[i]) ? " erp-photo-uploading" : "") + '" data-idx="' + i + '" style="background-image:url(\'' +
					esc(urls[i]).replace(/'/g, "%27") + '\')" aria-label="' + __("预览照片") + " " + (i + 1) + '">' +
					'<span class="qcr-thumb-no">' + (i + 1) + "</span></button>";
			} else if (editable) {
				html += '<span class="qcr-thumb is-empty" aria-hidden="true"><span class="qcr-thumb-no">' + (i + 1) + "</span></span>";
			}
		});
		html += "</div>";
		if (editable && !urls.length) html += '<span class="qcr-photo-hint">' + __("可拍照或选相册，最多 2 张") + "</span>";
		html += "</div>";
		field.$wrapper.html(html);
		field.$wrapper.off(".qcr");
		field.$wrapper.on("click.qcr", ".qcr-photo-add", function () {
			add_photo(frm);
		});
		field.$wrapper.on("click.qcr", ".qcr-thumb[data-idx]", function () {
			open_preview(frm, parseInt($(this).attr("data-idx"), 10) || 0);
		});
	}

	const handlers = {
		refresh: function (frm) {
			inject_style();
			frm.$wrapper.addClass("qcr-form");
			show_defect_names(frm);
			if (frm.doc.docstatus === 0) attach_buttons(frm);
			render_photos(frm);
		},
		defect_photo_1: render_photos,
		defect_photo_2: render_photos,
	};
	REPORT_DOCTYPES.forEach(function (doctype) { frappe.ui.form.on(doctype, handlers); });
	frappe.ui.form.on("Quality Inspection", {
		refresh: show_production_inspection_names,
		inspection_stage: show_production_inspection_names,
	});

	frappe.qc_report_defects.register = function (doctype, opts) {
		EXTRA[doctype] = opts || {};
		frappe.ui.form.on(doctype, handlers);
	};
	frappe.qc_report_defects.render_photos = render_photos;
	frappe.qc_report_defects.inject_style = inject_style;
	frappe.qc_report_defects.load_defects = load_defects;
})();
