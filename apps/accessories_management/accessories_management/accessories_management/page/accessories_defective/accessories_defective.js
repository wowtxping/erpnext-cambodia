frappe.pages["accessories-defective"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("不合格辅料记录 Defective Trims"),
		single_column: true,
	});

	const UI = () => window.AccessoriesUI;
	UI().injectCommonStyles();

	if (!document.getElementById("acc-def-css")) {
		$("<style id='acc-def-css'>").html(`
.acc-def-wrap { display: flex; flex-direction: column; gap: 14px; padding: 10px 4px 28px; }
.acc-def-banner { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px;
	background: #fef2f2; border: 1px solid #fecaca; border-radius: 12px; padding: 12px 14px; }
.acc-def-stats { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }
.acc-def-stat { background: #fff; border: 1px solid #cbd5e1; border-radius: 12px; padding: 10px 12px; }
.acc-def-stat-lbl { font-size: 12px; color: #475569; font-weight: 600; }
.acc-def-stat-val { font-size: 22px; font-weight: 800; margin-top: 2px; font-variant-numeric: tabular-nums; }
.acc-def-filters { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8px;
	background: #fff; border: 1px solid #cbd5e1; border-radius: 12px; padding: 12px; }
.acc-def-list { display: flex; flex-direction: column; gap: 10px; }
.acc-def-item { border: 1px solid #cbd5e1; border-radius: 12px; background: #fff; padding: 12px;
	display: flex; flex-direction: column; gap: 8px; box-shadow: 0 1px 2px rgba(15,23,42,0.04); }
.acc-def-item.batch { border-left: 4px solid #dc2626; }
.acc-def-item.sporadic { border-left: 4px solid #f59e0b; }
.acc-def-top { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-start; gap: 8px; }
.acc-def-meta { display: flex; flex-wrap: wrap; gap: 6px 14px; font-size: 12.5px; color: #475569; }
.acc-def-cabinet { display: inline-flex; align-items: center; gap: 4px; padding: 3px 9px; border-radius: 999px;
	background: #fee2e2; color: #b91c1c; font-size: 12px; font-weight: 700; white-space: nowrap; }
@media (max-width: 991px) {
	.acc-def-filters { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 767px) {
	.acc-def-stats { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
	.acc-def-stats .acc-def-stat:last-child { grid-column: 1 / -1; }
	.acc-def-filters { grid-template-columns: 1fr; }
}
		`).appendTo("head");
	}

	const $root = $('<div class="acc-def-wrap"></div>').appendTo(page.body);
	const state = {
		style_no: "",
		customer: "",
		accessory_type: "",
		disposition_filter: "all",
		data: null,
	};

	function openAddDefectiveDialog() {
		let uploadedPhotoUrl = "";
		let photoPending = false;
		const dlg = new frappe.ui.Dialog({
			title: __("添加少量不合格辅料（QC 单独登记）"),
			size: "large",
			fields: [
				{
					fieldtype: "Link",
					fieldname: "production_order",
					label: __("生产单 / 款号"),
					options: "Production Order",
					reqd: 1,
					onchange() {
						const po = dlg.get_value("production_order");
						if (!po) {
							dlg.set_value("po_preview", "");
							return;
						}
						frappe.db.get_value("Production Order", po, ["style_no", "customer"]).then((r) => {
							const d = (r && r.message) || {};
							dlg.set_value("po_preview", [d.style_no || "-", d.customer || "-"].join(" · "));
						});
					},
				},
				{
					fieldtype: "Data",
					fieldname: "po_preview",
					label: __("款号 / 客户"),
					read_only: 1,
				},
				{
					fieldtype: "Link",
					fieldname: "accessory_type",
					label: __("辅料类型"),
					options: "Accessory Type",
					reqd: 1,
				},
				{
					fieldtype: "Int",
					fieldname: "defective_qty",
					label: __("具体不合格数量"),
					default: 1,
					reqd: 1,
				},
				{
					fieldtype: "Data",
					fieldname: "storage_location",
					label: __("存放位置（统一隔离柜）"),
					default: "不合格辅料柜",
					read_only: 1,
				},
				{
					fieldtype: "Date",
					fieldname: "found_date",
					label: __("发现日期"),
					default: frappe.datetime.get_today(),
					reqd: 1,
				},
				{
					fieldtype: "Small Text",
					fieldname: "defect_reason",
					label: __("不合格原因 / 备注"),
				},
				{
					fieldtype: "HTML",
					fieldname: "photo_upload_html",
				},
			],
			primary_action_label: __("保存并存入不合格辅料柜"),
			primary_action(vals) {
				const qty = parseInt(vals.defective_qty || "0", 10);
				if (!qty || qty <= 0) {
					frappe.msgprint(__("不合格数量必须大于 0"));
					return;
				}
				// 照片在后台上传：保存前等它传完
				const photoReady =
					photoPending && window.ErpCamera && window.ErpCamera.waitForUploads
						? window.ErpCamera.waitForUploads()
						: Promise.resolve();
				photoReady
					.then(() => frappe.xcall("accessories_management.api.create_sporadic_defective_record", {
						production_order: vals.production_order,
						accessory_type: vals.accessory_type,
						defective_qty: qty,
						defect_reason: vals.defect_reason || "",
						photo: uploadedPhotoUrl,
						found_date: vals.found_date,
					}))
					.then(() => {
						dlg.hide();
						frappe.show_alert({ message: __("已登记并统一存放至【不合格辅料柜】"), indicator: "green" });
						loadData();
					});
			},
		});

		const $pw = dlg.fields_dict.photo_upload_html.$wrapper;
		$pw.html(
			'<div style="display:flex;align-items:center;gap:10px;padding:6px 0;flex-wrap:wrap;">' +
				'<button type="button" class="btn btn-sm btn-primary" id="acc-def-photo-btn">📷 拍摄/选择不合格照片</button>' +
				'<span id="acc-def-photo-status" style="font-size:12px;color:#64748b;">可选</span>' +
				"</div>"
		);
		$pw.find("#acc-def-photo-btn").on("click", function () {
			if (!window.ErpCamera || !window.ErpCamera.open) {
				frappe.msgprint(__("拍照组件未加载，请刷新页面"));
				return;
			}
			window.ErpCamera.open({
				title: __("不合格辅料拍照"),
				landscape: true,
				filePrefix: "acc_defective",
				isPrivate: true,
				// 点完成马上关框，后台上传
				background: true,
				doneMessage: __("照片已上传"),
				onPreview: () => {
					photoPending = true;
					$pw.find("#acc-def-photo-status").html('<span style="color:#2563eb;font-weight:700;">' + __("照片上传中…") + "</span>");
				},
				onUploaded: (url) => {
					photoPending = false;
					uploadedPhotoUrl = url;
					$pw.find("#acc-def-photo-status").html('<span style="color:#15803d;font-weight:700;">已上传 ✓</span>');
				},
				onFailed: () => {
					photoPending = false;
					$pw.find("#acc-def-photo-status").html('<span style="color:#b91c1c;font-weight:700;">' + __("照片上传失败，可在左下角重试") + "</span>");
				},
				onDropped: () => {
					photoPending = false;
					$pw.find("#acc-def-photo-status").text(__("可选"));
				},
			});
		});

		dlg.onhide = () => setTimeout(() => dlg.$wrapper && dlg.$wrapper.remove(), 250);
		dlg.show();
	}

	page.set_primary_action(__("+ 添加少量不合格辅料"), () => openAddDefectiveDialog());
	page.add_inner_button(__("返回辅料主页"), () => frappe.set_route("Workspaces", "Accessories Management"));
	page.add_inner_button(__("刷新"), () => loadData());

	function render() {
		const data = state.data;
		if (!data) return;
		const sum = data.summary || {};
		const batch = data.batch_failed_items || [];
		const sporadic = data.sporadic_items || [];
		const filters = data.filters || {};

		let html = "";
		html += '<div class="acc-def-banner">';
		html += '<div><div style="font-weight:800;font-size:15px;color:#991b1b;">不合格辅料统一隔离管理 / Defective Trims Control</div>';
		html += '<div style="font-size:12.5px;color:#7f1d1d;margin-top:2px;">优先展示未通过 AQL 2.5 质检的整批不合格辅料；日常零星发现的不合格品可由 QC 单独登记。</div></div>';
		html += '<span class="acc-def-cabinet">统一存放位置：' + UI().escapeHtml(sum.storage_location || "不合格辅料柜") + "</span>";
		html += "</div>";

		html += '<div class="acc-def-stats">';
		html += '<div class="acc-def-stat"><div class="acc-def-stat-lbl">AQL 整批不合格（批）</div><div class="acc-def-stat-val" style="color:#dc2626;">' + Number(sum.batch_failed_count || 0) + ' <small style="font-size:13px;color:#64748b;">(' + Number(sum.batch_failed_qty || 0) + " 件)</small></div></div>";
		html += '<div class="acc-def-stat"><div class="acc-def-stat-lbl">零星发现登记（条）</div><div class="acc-def-stat-val" style="color:#b45309;">' + Number(sum.sporadic_count || 0) + ' <small style="font-size:13px;color:#64748b;">(' + Number(sum.sporadic_qty || 0) + " 件)</small></div></div>";
		html += '<div class="acc-def-stat"><div class="acc-def-stat-lbl">存放位置</div><div class="acc-def-stat-val" style="font-size:17px;color:#991b1b;">' + UI().escapeHtml(sum.storage_location || "不合格辅料柜") + "</div></div>";
		html += "</div>";

		html += '<div class="acc-def-filters">';
		html += '<div><label style="font-size:12px;color:#475569;">款号 / 生产单</label><input type="text" class="form-control input-sm" id="acc-df-style" placeholder="输入款号或生产单" value="' + UI().escapeHtml(state.style_no) + '"></div>';
		html += '<div><label style="font-size:12px;color:#475569;">客户</label><select class="form-control input-sm" id="acc-df-cust"><option value="">全部客户</option>';
		(filters.customers || []).forEach((c) => {
			html += '<option value="' + UI().escapeHtml(c) + '"' + (state.customer === c ? " selected" : "") + ">" + UI().escapeHtml(c) + "</option>";
		});
		html += "</select></div>";
		html += '<div><label style="font-size:12px;color:#475569;">辅料类型</label><select class="form-control input-sm" id="acc-df-type"><option value="">全部辅料类型</option>';
		(filters.accessory_types || []).forEach((t) => {
			html += '<option value="' + UI().escapeHtml(t) + '"' + (state.accessory_type === t ? " selected" : "") + ">" + UI().escapeHtml(t) + "</option>";
		});
		html += "</select></div>";
		html += '<div><label style="font-size:12px;color:#475569;">零星品处理状态</label><select class="form-control input-sm" id="acc-df-disp"><option value="all">全部状态</option>';
		(filters.dispositions || []).forEach((d) => {
			html += '<option value="' + UI().escapeHtml(d) + '"' + (state.disposition_filter === d ? " selected" : "") + ">" + UI().escapeHtml(d) + "</option>";
		});
		html += "</select></div></div>";

		// Section 1: Batch AQL-failed accessories FIRST
		html += '<div class="acc-card"><div class="acc-card-head"><div class="acc-card-title">1. 未通过 AQL 质检的整批不合格辅料（优先展示）</div><span class="acc-pill red">' + batch.length + " 批</span></div>";
		if (!batch.length) {
			html += '<div style="color:#64748b;">当前筛选条件下暂无 AQL 整批不合格辅料。</div>';
		} else {
			html += '<div class="acc-def-list">';
			batch.forEach((b) => {
				html += '<div class="acc-def-item batch">';
				html += '<div class="acc-def-top"><div><b style="font-size:15px;">' + UI().escapeHtml(b.style_no || b.production_order) + " · " + UI().escapeHtml(b.accessory_type) + '</b> <span class="acc-pill red">AQL 不合格</span></div>';
				html += '<span class="acc-def-cabinet">存放：' + UI().escapeHtml(b.storage_location || "不合格辅料柜") + "</span></div>";
				html += '<div class="acc-def-meta">';
				html += "<span>生产单：" + UI().escapeHtml(b.production_order) + "</span>";
				html += "<span>客户：" + UI().escapeHtml(b.customer || "-") + "</span>";
				html += "<span>整批数量：<b>" + Number(b.received_qty || 0) + " " + UI().escapeHtml(b.uom || "PCS") + "</b></span>";
				html += "<span>检验日期：" + UI().escapeHtml(b.inspection_date || "-") + "</span>";
				html += "<span>缺陷(C/Maj/Min)：" + Number(b.critical_count || 0) + " / " + Number(b.major_count || 0) + " / " + Number(b.minor_count || 0) + "</span>";
				html += "</div>";
				if (b.qa_remarks) {
					html += '<div style="font-size:12.5px;color:#991b1b;background:#fef2f2;padding:6px 8px;border-radius:6px;">QA 说明：' + UI().escapeHtml(b.qa_remarks) + "</div>";
				}
				html += '<div style="display:flex;flex-wrap:wrap;gap:8px;">';
				if (b.latest_inspection) {
					html += '<a class="btn btn-xs btn-primary" href="/desk/accessory-quality-inspection/' + encodeURIComponent(b.latest_inspection) + '">查看质检单</a>';
				}
				html += '<a class="btn btn-xs btn-default" href="/desk/accessory-record/' + encodeURIComponent(b.name) + '">查看辅料记录</a>';
				html += "</div></div>";
			});
			html += "</div>";
		}
		html += "</div>";

		// Section 2: Sporadic QC defective records
		html += '<div class="acc-card"><div class="acc-card-head"><div class="acc-card-title">2. 工作中发现的少量不合格辅料（QC 单独登记）</div>';
		html += '<div style="display:flex;align-items:center;gap:8px;"><span class="acc-pill amber">' + sporadic.length + " 条</span>";
		if (data.can_add) {
			html += '<button type="button" class="btn btn-xs btn-danger" id="acc-def-add-inline">+ 添加少量不合格</button>';
		}
		html += "</div></div>";

		if (!sporadic.length) {
			html += '<div style="color:#64748b;">暂无零星不合格登记记录；如仓库工作中发现少量不良品，可点击【+ 添加少量不合格】。</div>';
		} else {
			html += '<div class="acc-def-list">';
			sporadic.forEach((s) => {
				html += '<div class="acc-def-item sporadic">';
				html += '<div class="acc-def-top"><div><b style="font-size:15px;">' + UI().escapeHtml(s.style_no || s.production_order) + " · " + UI().escapeHtml(s.accessory_type) + "</b> " + UI().statusPill(s.disposition_status || "待处理") + "</div>";
				html += '<span class="acc-def-cabinet">存放：' + UI().escapeHtml(s.storage_location || "不合格辅料柜") + "</span></div>";
				html += '<div class="acc-def-meta">';
				html += "<span>单号：" + UI().escapeHtml(s.name) + "</span>";
				html += "<span>生产单：" + UI().escapeHtml(s.production_order) + "</span>";
				html += "<span>客户：" + UI().escapeHtml(s.customer || "-") + "</span>";
				html += '<span>不合格数量：<b style="color:#dc2626;font-size:14px;">' + Number(s.defective_qty || 0) + " " + UI().escapeHtml(s.uom || "PCS") + "</b></span>";
				html += "<span>发现日期：" + UI().escapeHtml(s.found_date || "-") + "</span>";
				html += "<span>登记人：" + UI().escapeHtml(s.recorded_by_name || "-") + "</span>";
				html += "</div>";
				if (s.defect_reason) {
					html += '<div style="font-size:12.5px;color:#334155;background:#f8fafc;padding:6px 8px;border-radius:6px;">原因说明：' + UI().escapeHtml(s.defect_reason) + "</div>";
				}
				if (s.photo) {
					html += '<div><img src="' + UI().escapeHtml(s.photo) + '" style="max-height:90px;border-radius:6px;border:1px solid #cbd5e1;"></div>';
				}
				if (data.can_add) {
					html += '<div style="display:flex;flex-wrap:wrap;align-items:center;gap:8px;">';
					html += '<label style="margin:0;font-size:12px;color:#475569;">更新处理状态：</label>';
					html += '<select class="form-control input-sm" style="width:140px;" data-disp-name="' + UI().escapeHtml(s.name) + '">';
					(filters.dispositions || []).forEach((opt) => {
						html += '<option value="' + UI().escapeHtml(opt) + '"' + (s.disposition_status === opt ? " selected" : "") + ">" + UI().escapeHtml(opt) + "</option>";
					});
					html += "</select></div>";
				}
				html += "</div>";
			});
			html += "</div>";
		}
		html += "</div>";

		$root.html(html);

		$root.find("#acc-def-add-inline").on("click", () => openAddDefectiveDialog());
		$root.find("#acc-df-style").on("keydown", function (e) {
			if (e.key === "Enter") {
				state.style_no = $(this).val().trim();
				loadData();
			}
		}).on("change", function () {
			state.style_no = $(this).val().trim();
			loadData();
		});
		$root.find("#acc-df-cust").on("change", function () {
			state.customer = $(this).val();
			loadData();
		});
		$root.find("#acc-df-type").on("change", function () {
			state.accessory_type = $(this).val();
			loadData();
		});
		$root.find("#acc-df-disp").on("change", function () {
			state.disposition_filter = $(this).val();
			loadData();
		});
		$root.find("[data-disp-name]").on("change", function () {
			const name = $(this).attr("data-disp-name");
			const status = $(this).val();
			frappe
				.xcall("accessories_management.api.update_defective_disposition", {
					name: name,
					disposition_status: status,
				})
				.then(() => {
					frappe.show_alert({ message: __("处理状态已更新为 {0}", [status]), indicator: "green" });
					loadData();
				});
		});
	}

	function loadData() {
		frappe
			.xcall("accessories_management.api.get_defective_accessories", {
				style_no: state.style_no,
				customer: state.customer,
				accessory_type: state.accessory_type,
				disposition_filter: state.disposition_filter,
			})
			.then((res) => {
				state.data = res;
				render();
			});
	}

	loadData();
};
