// 特殊工序报告：QA「特殊工序抽查报告」/ 生产部「特殊工序全检报告」。
// 添加报告 → 搜索款号 → 带出这个款的特殊工序（计件单价审批里的特殊工序细项 + 产前会议特殊要求）→ 逐项查验。
// 疵点用「添加疵品 / 添加疵点」（qc_report_defects.js），选疵点时先点属于哪个特殊工序。
// QA 抽查：每条疵点加完就拍照（质检单同款拍照框）；生产全检：疵点表下面最多 2 张照片。
(function () {
	if (typeof frappe === "undefined" || window.__qcSpecialProcessInstalled) return;
	window.__qcSpecialProcessInstalled = true;
	frappe.provide("frappe.qc_special_process");

	const METHOD = "knitwear_qc.special_process.";
	// 必须与 knitwear_qc/special_process.py 的 DOCTYPES 一致（有测试校验）
	const DOCTYPES = ["QC Special Process Spot Check", "QC Special Process Full Inspection"];
	const ROW_PHOTO_DOCTYPES = ["QC Special Process Spot Check"];
	const TITLES = {
		"QC Special Process Spot Check": ["特殊工序抽查报告", "Special Process Spot Check"],
		"QC Special Process Full Inspection": ["特殊工序全检报告", "Special Process Full Inspection"],
	};
	const PHOTO_MAX_BYTES = 100 * 1024;
	const STYLE_ID = "qcsp-style";
	frappe.qc_special_process.doctypes = DOCTYPES;

	function esc(v) {
		return frappe.utils.escape_html(v == null ? "" : String(v));
	}

	function row_photo(frm) {
		return ROW_PHOTO_DOCTYPES.indexOf(frm.doctype) >= 0;
	}

	function inject_style() {
		if (document.getElementById(STYLE_ID)) return;
		$("<style id='" + STYLE_ID + "'>").html(`
.qcsp-start .qc-po-results { max-height: 50vh; overflow-y: auto; margin-top: 8px; }
.qcsp-start .qcsp-loading { padding: 10px 2px; color: #64748b; }
.qcsp-hint { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 12px; margin: 2px 0 6px; font-size: 12.5px; color: #475569; }
.qcsp-hint .qcsp-src { display: inline-flex; align-items: center; gap: 4px; }
.qcsp-hint .qcsp-dot { width: 8px; height: 8px; border-radius: 50%; display: inline-block; }
.qcsp-reload { min-height: 40px; border-radius: 10px !important; font-weight: 600; }
.qcsp-empty { padding: 10px 12px; border: 1px dashed #fdba74; border-radius: 10px; background: #fff7ed; color: #9a3412; width: 100%; }
.qcsp-photos { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 10px; margin: 4px 0 8px; }
.qcsp-card { display: flex; gap: 8px; align-items: center; padding: 6px; border: 1px solid #e2e8f0; border-radius: 12px; background: #fff; min-width: 0; }
.qcsp-thumb { flex: 0 0 56px; width: 56px; height: 56px; border-radius: 10px; border: 2px solid #cbd5e1; background: #f8fafc center/cover no-repeat; padding: 0; }
.qcsp-thumb.is-empty { border-style: dashed; color: #0f766e; font-size: 20px; }
.qcsp-meta { min-width: 0; font-size: 12px; line-height: 1.3; color: #334155; }
.qcsp-meta b { display: block; font-size: 13px; color: #0f172a; overflow-wrap: anywhere; }
.qcsp-meta .qcsp-proc { color: #c2410c; font-weight: 600; overflow-wrap: anywhere; }
.qcsp-missing { color: #b45309; font-weight: 600; }
.qcsp-preview img { display: block; max-width: 100%; max-height: 70vh; margin: 0 auto; border-radius: 8px; }
@media (max-width: 767px) {
	.qcsp-photos { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
	.qcsp-thumb { flex-basis: 48px; width: 48px; height: 48px; }
}
`).appendTo("head");
	}

	// ---------- 添加报告：搜索款号 ----------

	function add_processes(doc, rows) {
		(rows || []).forEach(function (r) {
			const child = frappe.model.add_child(doc, "QC Special Process Item", "process_items");
			child.process_name = r.process_name;
			child.requirement = r.requirement || "";
			child.source = r.source || "";
		});
	}

	frappe.qc_special_process.open_start = function (doctype) {
		inject_style();
		const t = TITLES[doctype] || [doctype, ""];
		const dialog = new frappe.ui.Dialog({
			title: __("添加") + " " + __(t[0]),
			size: "large",
			fields: [{ fieldtype: "HTML", fieldname: "body" }],
		});
		const $body = dialog.fields_dict.body.$wrapper.addClass("qcsp-start");
		$('<input class="form-control qc-po-search" type="search">')
			.attr({ placeholder: __("搜索款号或生产单号"), "aria-label": __("搜索款号或生产单号") })
			.appendTo($body);
		$('<div class="qc-po-results"></div>').appendTo($body);
		const $status = $('<div class="qcsp-loading"></div>').appendTo($body);
		let busy = false;
		dialog.$wrapper.one("hidden.bs.modal", function () { dialog.$wrapper.remove(); });
		frappe.qc.bind_production_order_picker(dialog, function (order) {
			if (busy) return;
			busy = true;
			$status.text(__("正在读取款号的特殊工序…"));
			frappe.xcall(METHOD + "draft_details", { doctype: doctype, production_order: order.name })
				.then(function (d) {
					dialog.hide();
					const processes = d.processes || [];
					delete d.processes;
					frappe.new_doc(doctype, {}, function (doc) {
						Object.assign(doc, d);
						add_processes(doc, processes);
					});
				})
				.catch(function () { $status.text(__("读取生产单失败，请重试")); })
				.finally(function () { busy = false; });
		}, function () { $status.empty(); });
		dialog.show();
	};

	// ---------- 特殊工序表 ----------

	function process_tags(frm) {
		const out = [];
		(frm.doc.process_items || []).forEach(function (r) {
			const n = (r.process_name || "").trim();
			if (n && out.indexOf(n) < 0) out.push(n);
		});
		return out;
	}

	function reload_processes(frm) {
		if (!frm.doc.production_order) return;
		frappe.xcall(METHOD + "get_style_processes", { doctype: frm.doctype, production_order: frm.doc.production_order })
			.then(function (rows) {
				const have = process_tags(frm);
				let added = 0;
				(rows || []).forEach(function (r) {
					if (have.indexOf(r.process_name) >= 0) return;
					frm.add_child("process_items", { process_name: r.process_name, requirement: r.requirement || "", source: r.source || "" });
					added++;
				});
				frm.refresh_field("process_items");
				render_hint(frm);
				if (added) frm.dirty();
				frappe.show_alert({
					message: added ? __("已加载 {0} 个特殊工序", [added]) : __("没有新的特殊工序"),
					indicator: added ? "green" : "blue",
				}, 3);
			});
	}

	function render_hint(frm) {
		const field = frm.fields_dict.process_hint;
		if (!field || !field.$wrapper) return;
		inject_style();
		const editable = frm.doc.docstatus === 0;
		let html = '<div class="qcsp-hint">';
		if (!(frm.doc.process_items || []).length) {
			html += '<div class="qcsp-empty">' + (editable
				? __("这个款没有备注特殊工序。可以点「重新加载」，或在下表手动添加要查验的工序。")
				: __("没有特殊工序")) + "</div>";
		} else {
			html += "<span>" + __("逐项查验，判定每个工序的结果；疵点会按工序统计。") + "</span>";
		}
		if (editable && frm.doc.production_order) {
			html += '<button type="button" class="btn btn-default btn-sm qcsp-reload">↻ ' + __("重新加载特殊工序") + "</button>";
		}
		html += "</div>";
		field.$wrapper.html(html);
		field.$wrapper.off(".qcsp").on("click.qcsp", ".qcsp-reload", function () { reload_processes(frm); });
	}

	// ---------- QA：每条疵点拍照 ----------

	function take_row_photo(frm, row) {
		if (!row || frm.doc.docstatus !== 0) return;
		if (!window.ErpCamera || !window.ErpCamera.open) {
			frappe.msgprint(__("拍照组件未加载，请刷新页面"));
			return;
		}
		window.ErpCamera.open({
			title: __("拍照"),
			landscape: true,
			maxBytes: PHOTO_MAX_BYTES,
			filePrefix: "qc",
			isPrivate: true,
			doctype: !frm.is_new() ? frm.doctype : null,
			docname: !frm.is_new() ? frm.doc.name : null,
			legacyPrefKey: "knitwear_preferred_rear_cam_id",
			// 点完成马上关框：本地照片先显示，后台上传后只保存这一行的照片字段
			...window.ErpCamera.photoField(frm, {
				app: "knitwear_qc",
				fieldname: "photo",
				cdt: row.doctype,
				cdn: row.name,
				render: function () { render_row_photos(frm); },
			}),
		});
	}
	frappe.qc_special_process.take_row_photo = take_row_photo;

	function defect_label(code) {
		const list = (frappe.qc_report_defects && frappe.qc_report_defects._list) || [];
		const hit = list.find(function (d) { return d.name === code; });
		return hit && hit.defect_name_zh ? hit.defect_name_zh : code || "";
	}

	function open_row_preview(frm, row) {
		const editable = frm.doc.docstatus === 0;
		// 公用照片弹窗：本单所有带照片的疵点之间左右切换（手机左右滑）
		const rows = (frm.doc.defect_log || []).filter(function (r) { return r.photo; });
		if (window.ErpCamera && window.ErpCamera.openGallery && rows.length) {
			const start = Math.max(0, rows.findIndex(function (r) { return r.name === row.name; }));
			window.ErpCamera.openGallery(
				rows.map(function (r) {
					return {
						url: r.photo,
						title: "#" + (r.garment_no || "") + " · " + defect_label(r.defect),
						sub: r.special_process || "",
					};
				}),
				start,
				{
					actions: editable ? [{
						label: __("重拍 Retake"),
						cls: "btn-primary",
						onClick: function (_item, i, dlg) { dlg.hide(); take_row_photo(frm, rows[i]); },
					}] : [],
				}
			);
			return;
		}
		const dialog = new frappe.ui.Dialog({
			title: __("疵点照片 Defect Photo") + " · #" + (row.garment_no || ""),
			size: "large",
			fields: [{ fieldtype: "HTML", fieldname: "img" }],
		});
		dialog.fields_dict.img.$wrapper.html(
			'<div class="qcsp-preview"><img alt="" src="' + esc(row.photo) + '"></div>'
		);
		if (editable) {
			dialog.set_primary_action(__("重拍 Retake"), function () {
				dialog.hide();
				take_row_photo(frm, row);
			});
		}
		dialog.onhide = function () { setTimeout(function () { dialog.$wrapper.remove(); }, 400); };
		dialog.show();
	}

	function render_row_photos(frm) {
		const field = frm.fields_dict.defect_row_photos;
		if (!field || !field.$wrapper) return;
		inject_style();
		const rows = frm.doc.defect_log || [];
		const editable = frm.doc.docstatus === 0;
		if (!rows.length) {
			field.$wrapper.html(editable ? '<div class="text-muted small">' + __("每添加一条疵品/疵点都会打开相机拍照。") + "</div>" : "");
			return;
		}
		let html = '<div class="qcsp-photos">';
		rows.forEach(function (r) {
			const thumb = r.photo
				? '<button type="button" class="qcsp-thumb' + (window.ErpCamera && window.ErpCamera.isLocalPreview && window.ErpCamera.isLocalPreview(r.photo) ? " erp-photo-uploading" : "") + '" data-row="' + esc(r.name) + '" style="background-image:url(\'' + esc(r.photo).replace(/'/g, "%27") + '\')" aria-label="' + __("预览照片") + '"></button>'
				: (editable
					? '<button type="button" class="qcsp-thumb is-empty" data-shoot="' + esc(r.name) + '" aria-label="' + __("拍照") + '">📷</button>'
					: '<span class="qcsp-thumb is-empty"></span>');
			html += '<div class="qcsp-card">' + thumb + '<div class="qcsp-meta"><b>#' + esc(r.garment_no || "") +
				(parseInt(r.is_child || 0, 10) ? " · " + __("疵点") : " · " + __("疵品")) + "</b>" +
				esc(defect_label(r.defect)) +
				(r.special_process ? '<div class="qcsp-proc">' + esc(r.special_process) + "</div>" : "") +
				(!r.photo ? '<div class="qcsp-missing">' + __("未拍照") + "</div>" : "") +
				"</div></div>";
		});
		html += "</div>";
		field.$wrapper.html(html);
		field.$wrapper.off(".qcsp");
		field.$wrapper.on("click.qcsp", "[data-row]", function () {
			const row = rows.find(function (r) { return r.name === $(this).attr("data-row"); }.bind(this));
			if (row) open_row_preview(frm, row);
		});
		field.$wrapper.on("click.qcsp", "[data-shoot]", function () {
			const row = rows.find(function (r) { return r.name === $(this).attr("data-shoot"); }.bind(this));
			if (row) take_row_photo(frm, row);
		});
	}

	// ---------- 表单 ----------

	function sync_header(frm) {
		if (frm.doc.docstatus !== 0 || !frm.doc.production_order) return;
		frappe.xcall(METHOD + "draft_details", { doctype: frm.doctype, production_order: frm.doc.production_order })
			.then(function (d) {
				frm.set_value({ customer: d.customer, customer_style: d.customer_style, colour: frm.doc.colour || d.colour });
				const have = process_tags(frm);
				(d.processes || []).forEach(function (r) {
					if (have.indexOf(r.process_name) < 0) {
						frm.add_child("process_items", { process_name: r.process_name, requirement: r.requirement || "", source: r.source || "" });
					}
				});
				frm.refresh_field("process_items");
				render_hint(frm);
			});
	}

	const handlers = {
		refresh: function (frm) {
			inject_style();
			const grid = frm.fields_dict.defect_log && frm.fields_dict.defect_log.grid;
			if (grid && !row_photo(frm)) grid.update_docfield_property("photo", "hidden", 1);
			render_hint(frm);
			if (row_photo(frm)) {
				render_row_photos(frm);
				// 先把疵点名称拉下来，照片卡片显示中文名
				if (frappe.qc_report_defects && !frappe.qc_report_defects._list && (frm.doc.defect_log || []).length) {
					frappe.qc_report_defects.load_defects(frm).then(() => render_row_photos(frm));
				}
			}
		},
		production_order: sync_header,
		process_items_add: function (frm) { render_hint(frm); },
		process_items_remove: function (frm) { render_hint(frm); },
		defect_log_add: function (frm) { if (row_photo(frm)) render_row_photos(frm); },
		defect_log_remove: function (frm) { if (row_photo(frm)) render_row_photos(frm); },
	};

	frappe.ui.form.on("QC Special Process Defect", {
		photo: function (frm) { if (row_photo(frm)) render_row_photos(frm); },
		special_process: function (frm) { if (row_photo(frm)) render_row_photos(frm); },
	});

	DOCTYPES.forEach(function (doctype) {
		frappe.ui.form.on(doctype, handlers);
		if (frappe.qc_report_defects && frappe.qc_report_defects.register) {
			frappe.qc_report_defects.register(doctype, {
				default_process: "",
				tag_field: "special_process",
				tags: process_tags,
				on_added: function (frm, row) {
					if (row_photo(frm)) {
						render_row_photos(frm);
						take_row_photo(frm, row);
					}
				},
			});
		}
		if (frappe.qc_report_sign && frappe.qc_report_sign.register) frappe.qc_report_sign.register(doctype);
		frappe.listview_settings[doctype] = {
			onload: function (listview) {
				listview.make_new_doc = function () { frappe.qc_special_process.open_start(doctype); };
			},
			refresh: function (listview) {
				if (frappe.model.can_create(doctype)) {
					listview.page.set_primary_action(__("添加报告"), function () { frappe.qc_special_process.open_start(doctype); }, "add");
				}
			},
		};
	});
})();
