(function () {
	"use strict";

	const CO_DEPARTMENTS = ["织机", "查片", "缝挑", "洗水", "车唛", "烫衣", "查补", "包装"];
	const CO_WORK_GROUP_ROWS = [
		["A", "S", "C", "2", "3"],
		["1", "4", "6", "9", "11"],
		["12", "13", "16", "18", "19", "21"],
		["8", "10", "15", "20"],
		["YX", "SX", "JY", "XT", "SF"],
		["SYM", "FX", "YDJ", "YDC", "JN"],
		["JH", "LF", "GL", "GT", "YF"],
		["XY", "DFHD", "FQ", "JYF", "HX"],
		["HT", "HS", "XR", "BL", "ZCZ"],
	];
	const CO_DEPT_ROLES = {
		"织机": "Completion Knitting Supervisor",
		"查片": "Completion Panel Check Supervisor",
		"缝挑": "Completion Linking Supervisor",
		"洗水": "Completion Washing Supervisor",
		"车唛": "Completion Label Supervisor",
		"查补": "Completion Mending Supervisor",
		"烫衣": "Completion Pressing Supervisor",
		"包装": "Completion Packing Supervisor",
	};

	const COMPLETED_STATUSES = ["已完工", "已跳过"];
	// 织机填发织数、缝挑（缝盘）填发缝数：手动填写，仅记录，不参与欠数对比。
	const CO_ISSUED_LABELS = { "织机": "发织数", "缝挑": "发缝数" };
	const PRINT_FORMAT_NAME = "Completion Order A4";

	function injectStyles() {
		if (document.getElementById("co-form-css")) return;
		$("<style id='co-form-css'>").html(`
.co-panel { display: flex; flex-direction: column; gap: 14px; font-size: 14px; color: #111827; }
.co-stepper { display: grid; grid-template-columns: repeat(8, minmax(0, 1fr)); gap: 6px; padding: 4px 0 6px; }
.co-step { min-width: 0; padding: 7px 6px; border-radius: 10px; border: 1px solid #cbd5e1;
	background: #f8fafc; text-align: center; line-height: 1.25; }
.co-step-title { font-weight: 700; font-size: 13px; white-space: nowrap; }
.co-step-sub { font-size: 11px; margin-top: 2px; opacity: 0.9; white-space: nowrap; }
.co-step.done { background: #ecfdf5; border-color: #6ee7b7; color: #065f46; }
.co-step.skipped { background: #f1f5f9; border-color: #cbd5e1; color: #475569; }
.co-step.active { background: #eff6ff; border-color: #3b82f6; color: #1d4ed8; box-shadow: 0 0 0 2px rgba(59,130,246,0.16); }
.co-step.draft { background: #fffbeb; border-color: #f59e0b; color: #b45309; box-shadow: 0 0 0 2px rgba(245,158,11,0.16); }
.co-step.returned { background: #fef2f2; border-color: #ef4444; color: #b91c1c; box-shadow: 0 0 0 2px rgba(239,68,68,0.16); }
.co-step.na { background: #f8fafc; border-color: #e2e8f0; color: #94a3b8; opacity: 0.72; text-decoration: line-through; }

.co-card { border: 1px solid #cbd5e1; border-radius: 12px; background: #fff; padding: 14px;
	box-shadow: 0 1px 3px rgba(15, 23, 42, 0.05); }
.co-card-head { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
	gap: 8px; padding-bottom: 10px; margin-bottom: 12px; border-bottom: 1px solid #e2e8f0; }
.co-card-title { font-size: 16px; font-weight: 700; }
.co-pill { display: inline-flex; align-items: center; padding: 3px 10px; border-radius: 999px;
	font-size: 12px; font-weight: 700; white-space: nowrap; }
.co-pill.blue { background: #dbeafe; color: #1d4ed8; }
.co-pill.amber { background: #fef3c7; color: #b45309; }
.co-pill.red { background: #fee2e2; color: #b91c1c; }
.co-pill.green { background: #dcfce7; color: #15803d; }
.co-pill.gray { background: #f1f5f9; color: #475569; }
.co-pill.purple { background: #f3e8ff; color: #7e22ce; }

.co-alert { padding: 10px 12px; border-radius: 8px; font-size: 13.5px; margin-bottom: 12px; }
.co-alert.danger { background: #fef2f2; border: 1px solid #fecaca; color: #991b1b; }
.co-alert.info { background: #eff6ff; border: 1px solid #bfdbfe; color: #1e40af; }
.co-alert.success { background: #ecfdf5; border: 1px solid #a7f3d0; color: #065f46; }

.co-form-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; }
.co-field { display: flex; flex-direction: column; gap: 5px; }
.co-field label { font-size: 13px; font-weight: 600; color: #334155; margin: 0; }
.co-field .co-req { color: #dc2626; margin-left: 2px; }
.co-input, .co-textarea, .co-group-btn {
	width: 100%; min-height: 44px; border: 1px solid #cbd5e1; border-radius: 8px; padding: 8px 11px;
	font-size: 15px; background: #fff; color: #111827; box-sizing: border-box;
}
.co-textarea { min-height: 76px; resize: vertical; }
.co-group-btn { display: flex; align-items: center; justify-content: space-between; font-weight: 700; cursor: pointer; text-align: left; }
.co-group-btn:hover { border-color: #3b82f6; background: #f8fafc; }

.co-skip-bar { display: flex; align-items: center; gap: 10px; padding: 9px 12px; border-radius: 8px;
	background: #f8fafc; border: 1px solid #e2e8f0; margin-bottom: 12px; cursor: pointer; user-select: none; }
.co-skip-bar input { width: 18px; height: 18px; margin: 0; cursor: pointer; }
.co-skip-bar span { font-weight: 600; font-size: 14px; color: #334155; }

.co-var-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; margin: 12px 0; }
.co-var-box { min-width: 0; border: 1px solid #e2e8f0; border-radius: 10px; padding: 10px 12px; background: #f8fafc; }
.co-var-box.shortage { background: #fef2f2; border-color: #fca5a5; }
.co-var-box.surplus { background: #f0fdf4; border-color: #86efac; }
.co-var-label { font-size: 12px; color: #475569; font-weight: 600; }
.co-var-num { font-size: 18px; font-weight: 800; margin-top: 2px; font-variant-numeric: tabular-nums; white-space: nowrap; line-height: 1.25; }
.co-var-num.shortage { color: #dc2626 !important; }
.co-var-num.surplus { color: #15803d !important; }

.co-alloc-note { grid-column: 1 / -1; padding: 9px 11px; border-radius: 8px; border: 1px solid #e2e8f0;
	background: #f8fafc; color: #475569; font-size: 13px; font-weight: 600; line-height: 1.4; }
.co-alloc-note.warn { background: #fef2f2; border-color: #fca5a5; color: #b91c1c; }
.co-alloc-note.ok { background: #ecfdf5; border-color: #a7f3d0; color: #065f46; }

.co-actions { display: flex; flex-wrap: nowrap; gap: 10px; margin-top: 14px; }
.co-actions .btn { flex: 1 1 0; min-width: 0; min-height: 48px; padding: 8px 10px; font-size: 15px; font-weight: 700; border-radius: 8px; white-space: normal; line-height: 1.2; }
.co-actions .btn-success, .co-actions .btn-success:hover {
	background-color: #1e8449 !important; border-color: #1e8449 !important; color: #fff !important;
}

.co-stage-cards { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
.co-stage-card { border: 1px solid #e2e8f0; border-radius: 10px; padding: 11px 12px; background: #fff; }
.co-stage-card.na { background: #f8fafc; opacity: 0.72; }
.co-stage-card.active { border-color: #93c5fd; background: #f8fbff; }
.co-stage-top { display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-bottom: 6px; }
.co-stage-meta { font-size: 12.5px; color: #475569; display: flex; flex-wrap: wrap; gap: 6px 12px; line-height: 1.45; }
.co-stage-reason { margin-top: 6px; padding: 6px 8px; border-radius: 6px; background: #f8fafc; font-size: 12.5px; color: #334155; }
.co-sig-thumb { margin-top: 8px; display: inline-flex; flex-direction: column; gap: 2px; }
.co-sig-thumb img { width: 120px; height: 90px; object-fit: contain; border: 1px solid #cbd5e1;
	border-radius: 6px; background: #fff; cursor: zoom-in; }

.co-entry { margin-top: 10px; padding: 9px 10px; border: 1px dashed #cbd5e1; border-radius: 8px; background: #f8fafc; }
.co-entry-head { display: flex; justify-content: space-between; align-items: center; gap: 8px; font-size: 13px; font-weight: 700; color: #334155; margin-bottom: 4px; }
.co-entry .co-sig-thumb img { width: 96px; height: 72px; }
.co-dept-total { margin-top: 10px; padding: 8px 10px; border-radius: 8px; background: #eff6ff; border: 1px solid #bfdbfe;
	color: #1e3a8a; font-size: 13.5px; font-weight: 700; display: flex; flex-wrap: wrap; gap: 4px 14px; }

@media (max-width: 991px) {
	.co-stepper { grid-template-columns: repeat(4, minmax(0, 1fr)); }
}
@media (max-width: 767px) {
	.co-stepper { gap: 6px; }
	.co-step { padding: 7px 4px; }
	.co-step-title { font-size: 12.5px; }
	.co-var-grid { gap: 8px; }
	.co-var-box { padding: 8px; }
	.co-var-num { font-size: clamp(12.5px, 3.5vw, 14px); }
	.co-actions { gap: 8px; }
	.co-actions .btn { font-size: 14.5px; padding: 8px 6px; }
	.co-form-grid { grid-template-columns: 1fr; }
	.co-stage-cards { grid-template-columns: 1fr; }
}
		`).appendTo("head");
	}

	function escapeHtml(val) {
		return frappe.utils.escape_html(val == null ? "" : String(val));
	}

	function canEditDept(dept) {
		if (!dept) return false;
		if (frappe.user.has_role("System Manager") || frappe.user.has_role("Administrator")) return true;
		const role = CO_DEPT_ROLES[dept];
		return role ? frappe.user.has_role(role) : false;
	}

	function canManageOrder() {
		return (
			frappe.user.has_role("Completion Manager") ||
			frappe.user.has_role("System Manager") ||
			frappe.user.has_role("Administrator")
		);
	}

	function openWorkGroupPicker(currentGroup, onSelect) {
		const cur = (currentGroup || "A").trim();
		const dlg = new frappe.ui.Dialog({
			title: __("选择组别"),
			fields: [{ fieldtype: "HTML", fieldname: "body" }],
		});
		const $grid = $('<div style="display:flex;flex-direction:column;gap:8px;padding:4px 0;width:100%;"></div>');
		CO_WORK_GROUP_ROWS.forEach((row) => {
			const $row = $("<div></div>")
				.css({
					display: "grid",
					"grid-template-columns": "repeat(" + row.length + ", minmax(0, 1fr))",
					gap: "6px",
					width: "100%",
				})
				.appendTo($grid);
			row.forEach((g) => {
				$('<button type="button" class="btn"></button>')
					.addClass(cur === g ? "btn-primary" : "btn-default")
					.css({
						"min-height": "48px",
						"min-width": "0",
						padding: "0 2px",
						"font-size": "14px",
						"font-weight": "600",
						width: "100%",
					})
					.text(g)
					.on("click", function () {
						dlg.hide();
						onSelect(g);
					})
					.appendTo($row);
			});
		});
		dlg.fields_dict.body.$wrapper.empty().append($grid);
		dlg.show();
	}

	/* 签名弹窗：公用模块 ErpSignature.open（signature_compact.js，裁白边 ≤480×240 4 级灰度 PNG）。
	 * 返回的签名是 PNG data URL，随 complete_stage / add_department_entry / approve_order 一起发，
	 * 服务器保存前存成文件（signature_store.store_inline_signatures），不再单独 upload_file。
	 * 紧跟的第一个 .then 回调在弹窗里执行（按钮「保存中…」，失败可重试），返回值传给下一个 .then。 */
	function openSignaturePad({ title, hint, filePrefix }) {
		let firstStep = null;
		const done = window.ErpSignature.open({
			app: "completion",
			flow: filePrefix || "co_sign",
			doctype: "Completion Order",
			title: title || __("主管签名"),
			hint: hint || __("请用触屏或鼠标签名 / Please sign with your finger or mouse"),
			clearLabel: __("清除 Clear"),
			okLabel: __("完成签名 Sign"),
			busyLabel: __("提交中…"),
			onConfirm(res) {
				if (!firstStep) return res.signature;
				return Promise.resolve(firstStep(res.signature)).then((value) => {
					if (res.timer) res.timer.mark("request");
					return value;
				});
			},
		});
		return {
			then(onOk, onErr) {
				if (!firstStep && onOk) {
					firstStep = onOk;
					return done.then(undefined, onErr);
				}
				return done.then(onOk, onErr);
			},
			catch(onErr) {
				return done.catch(onErr);
			},
		};
	}

	function statusPillClass(status) {
		if (status === "已完工" || status === "已完成") return "green";
		if (status === "草稿" || status === "多行中") return "amber";
		if (status === "未完工") return "blue";
		if (status === "已退回") return "red";
		if (status === "待经理审批") return "purple";
		return "gray";
	}

	function stepStateClass(row, activeDept) {
		if (row.stage_status === "已完工") return "done";
		if (row.stage_status === "已跳过") return "skipped";
		if (row.stage_status === "不适用") return "na";
		if (row.department === activeDept || row.stage_status === "草稿" || row.stage_status === "多行中" || row.stage_status === "未完工" || row.stage_status === "已退回") {
			if (row.stage_status === "已退回") return "returned";
			if (row.stage_status === "草稿" || row.stage_status === "多行中") return "draft";
			return "active";
		}
		return "";
	}

	function findPrevCompleted(stages, targetDept) {
		const idx = stages.findIndex((r) => r.department === targetDept);
		for (let i = idx - 1; i >= 0; i -= 1) {
			if (stages[i].stage_status === "已完工") {
				return stages[i];
			}
		}
		return null;
	}

	function deptEntries(frm, dept) {
		return ((frm && frm.doc && frm.doc.extra_entries) || [])
			.filter((e) => e && e.department === dept)
			.sort((a, b) => (a.entry_no || 0) - (b.entry_no || 0));
	}

	// 部门合计完工数：多行时取服务器汇总，单行（含旧单据）仍用第 1 行完工数。
	function rowTotal(row) {
		if (!row) return null;
		if (Number(row.entry_count || 1) > 1 && row.total_completed_qty != null && row.total_completed_qty !== "") {
			return Number(row.total_completed_qty);
		}
		return row.completed_qty == null || row.completed_qty === "" ? null : Number(row.completed_qty);
	}

	function formatDiff(val) {
		if (val == null || val === "") return "-";
		const n = Number(val);
		if (Number.isNaN(n)) return "-";
		if (n > 0) return "+" + n + "（超产）";
		if (n < 0) return n + "（少产）";
		return "0（平产）";
	}

	function exportA4Pdf(docname) {
		const url =
			"/api/method/completion.completion.doctype.completion_order.completion_order.download_a4_pdf?name=" +
			encodeURIComponent(docname);
		window.open(url, "_blank");
	}

	function openReturnDialog(frm) {
		const stages = (frm.doc.stages || []).slice().sort((a, b) => (a.department_order || 0) - (b.department_order || 0));
		const returnable = stages.filter((r) => COMPLETED_STATUSES.includes(r.stage_status)).map((r) => r.department);
		if (!returnable.length) {
			frappe.msgprint(__("当前没有可退回的已完工或已跳过部门"));
			return;
		}
		const dlg = new frappe.ui.Dialog({
			title: __("退回指定部门修改"),
			fields: [
				{
					fieldname: "return_scope",
					fieldtype: "HTML",
					options: '<div class="co-alert info">' +
						escapeHtml(__("仅选定部门需修改并重新签名。提交后自动更新后续部门的数量对比。")) +
						"</div>",
				},
				{
					fieldname: "target_department",
					fieldtype: "Select",
					label: __("退回至部门"),
					options: returnable.join("\n"),
					default: returnable[returnable.length - 1],
					reqd: 1,
				},
				{
					fieldname: "return_reason",
					fieldtype: "Small Text",
					label: __("退回原因"),
					reqd: 1,
				},
			],
			primary_action_label: __("确认退回"),
			primary_action(values) {
				frappe.call({
					method: "completion.completion.doctype.completion_order.completion_order.return_order",
					args: {
						name: frm.doc.name,
						target_department: values.target_department,
						return_reason: values.return_reason,
					},
					freeze: true,
					callback() {
						dlg.hide();
						frappe.show_alert({ message: __("已退回至【{0}】", [values.target_department]), indicator: "orange" });
						frm.reload_doc();
					},
				});
			},
		});
		dlg.show();
	}

	function syncDocFromMethodResult(frm, docDict) {
		if (!docDict) return Promise.resolve();
		const synced = frappe.model.sync(docDict);
		if (Array.isArray(synced) && synced[0]) {
			frm.doc = synced[0];
		}
		if (frm.doc) {
			delete frm.doc.__unsaved;
		}
		frm.refresh();
		return Promise.resolve();
	}

	function renderActiveEditor($host, frm, { row, stages, orderQty, isNewDoc }) {
		const dept = row.department;
		const prevStage = findPrevCompleted(stages, dept);
		const prevTotal = prevStage ? rowTotal(prevStage) : null;
		const ownExtrasTotal = deptEntries(frm, dept).reduce((sum, e) => sum + Number(e.completed_qty || 0), 0);
		const issuedLabel = CO_ISSUED_LABELS[dept] || "";
		const isReturned = row.stage_status === "已退回";
		const hasEnteredQty =
			row.completed_qty != null &&
			row.completed_qty !== "" &&
			(["已退回", "已完工"].includes(row.stage_status) ||
				(row.stage_status === "草稿" && (Number(row.completed_qty) > 0 || Boolean((row.variance_reason || "").trim()))));
		const isPacking = dept === "包装";
		const draftState = {
			is_skipped: Number(row.is_skipped || 0) ? 1 : 0,
			skip_reason: row.skip_reason || "",
			work_group: row.work_group || "A",
			completion_date: row.completion_date || frappe.datetime.get_today(),
			completed_qty: hasEnteredQty ? String(row.completed_qty) : "",
			shipped_qty: isPacking && Number(row.shipped_qty || 0) ? String(row.shipped_qty) : "",
			stock_qty: isPacking && Number(row.stock_qty || 0) ? String(row.stock_qty) : "",
			issued_qty: issuedLabel && Number(row.issued_qty || 0) ? String(row.issued_qty) : "",
			variance_reason: row.variance_reason || "",
		};

		const $card = $('<div class="co-card"></div>').appendTo($host);
		$card.append(
			'<div class="co-card-head">' +
				'<div class="co-card-title">当前待办工序：' +
				escapeHtml(dept) +
				"</div>" +
				'<span class="co-pill ' +
				statusPillClass(row.stage_status) +
				'">' +
				escapeHtml(dept + "-" + row.stage_status) +
				"</span>" +
				"</div>"
		);

		if (isReturned && frm.doc.return_reason && (!frm.doc.returned_department || frm.doc.returned_department === dept)) {
			$card.append(
				'<div class="co-alert danger"><strong>经理退回原因：</strong>' +
					escapeHtml(frm.doc.return_reason) +
					"</div>"
			);
		}

		const canEdit = canEditDept(dept);
		if (row.stage_status === "多行中") {
			renderMultiRowPanel($card, frm, row, stages, canEdit);
			return;
		}
		if (!canEdit) {
			$card.append(
				'<div class="co-alert info">当前待【<strong>' +
					escapeHtml(dept) +
					"</strong>】主管（角色：" +
					escapeHtml(CO_DEPT_ROLES[dept] || "") +
					"）填写并签名提交。</div>"
			);
			return;
		}

		const $skipToggleWrap = $(
			'<label class="co-skip-bar"><input type="checkbox" id="co-skip-toggle" /><span>跳过本部门（不填完工数/日期/组别，需填原因并签名）</span></label>'
		).appendTo($card);
		const $skipToggle = $skipToggleWrap.find("#co-skip-toggle");
		const $multiWrap = $(
			'<label class="co-skip-bar co-multi-bar"><input type="checkbox" id="co-multi-toggle" /><span>本部门分多行提交（勾选后先签名提交本行，同部门主管继续添加行，全部加完才交下部门；欠数只在最后一行对比）</span></label>'
		).appendTo($card);
		const $multiToggle = $multiWrap.find("#co-multi-toggle");
		$multiToggle.prop("checked", Number(row.multi_row || 0) === 1);
		$skipToggle.prop("checked", Boolean(draftState.is_skipped));

		const $skipBox = $('<div id="co-skip-box"></div>').appendTo($card);
		$skipBox.html(
			'<div class="co-field">' +
				'<label>跳过原因 <span class="co-req">*</span></label>' +
				'<textarea class="co-textarea" id="co-skip-reason" placeholder="请填写本部门跳过原因…">' +
				escapeHtml(draftState.skip_reason) +
				"</textarea></div>"
		);

		const $normalBox = $('<div id="co-normal-box"></div>').appendTo($card);
		$normalBox.html(
			'<div class="co-form-grid">' +
				'<div class="co-field">' +
				'<label>组别 <span class="co-req">*</span></label>' +
				'<button type="button" class="co-group-btn" id="co-pick-group"><span id="co-group-val">' +
				escapeHtml(draftState.work_group) +
				'</span><span style="font-size:12px;color:#64748b;">点击选择</span></button>' +
				"</div>" +
				'<div class="co-field">' +
				'<label>完工日期 <span class="co-req">*</span></label>' +
				'<input type="date" class="co-input" id="co-completion-date" value="' +
				escapeHtml(draftState.completion_date) +
				'" />' +
				"</div>" +
				'<div class="co-field">' +
				'<label>完工数（件） <span class="co-req">*</span></label>' +
				'<input type="number" inputmode="numeric" min="0" step="1" class="co-input" id="co-completed-qty" placeholder="请输入完工数量" value="' +
				escapeHtml(draftState.completed_qty) +
				'" />' +
				"</div>" +
				"</div>" +
				(issuedLabel
					? '<div class="co-form-grid" style="margin-top:12px;">' +
						'<div class="co-field">' +
						"<label>" + escapeHtml(issuedLabel) + "（件）</label>" +
						'<input type="number" inputmode="numeric" min="0" step="1" class="co-input" id="co-issued-qty" placeholder="手动填写' +
						escapeHtml(issuedLabel) +
						'" value="' +
						escapeHtml(draftState.issued_qty) +
						'" />' +
						"</div></div>"
					: "") +
				(ownExtrasTotal
					? '<div class="co-alloc-note" style="margin-top:12px;">本部门另有追加行已提交 ' +
						escapeHtml(ownExtrasTotal) +
						" 件，对比按部门合计计算</div>"
					: "") +
				(isPacking
					? '<div class="co-form-grid" style="margin-bottom:10px;">' +
						'<div class="co-field">' +
						"<label>出货数（件）</label>" +
						'<input type="number" inputmode="numeric" min="0" step="1" class="co-input" id="co-shipped-qty" placeholder="已出货数量" value="' +
						escapeHtml(draftState.shipped_qty) +
						'" />' +
						"</div>" +
						'<div class="co-field">' +
						"<label>库存数（件）</label>" +
						'<input type="number" inputmode="numeric" min="0" step="1" class="co-input" id="co-stock-qty" placeholder="剩余库存数量" value="' +
						escapeHtml(draftState.stock_qty) +
						'" />' +
						"</div>" +
						"</div>" +
						'<div class="co-alloc-note" id="co-alloc-hint">完工数 − 出货数 − 库存数 = -</div>'
					: "") +
				'<div class="co-var-grid">' +
				'<div class="co-var-box" id="co-order-var-box">' +
				'<div class="co-var-label">对比款号数（款号数量：' +
				escapeHtml(orderQty) +
				"）</div>" +
				'<div class="co-var-num" id="co-order-var-val">-</div>' +
				"</div>" +
				'<div class="co-var-box" id="co-prev-var-box">' +
				'<div class="co-var-label" id="co-prev-var-label">' +
				(prevStage
					? "对比上部门（" + escapeHtml(prevStage.department) + "：" + escapeHtml(prevTotal == null ? "-" : prevTotal) + "）"
					: "对比上部门（首道适用工序，无前置完工数）") +
				"</div>" +
				'<div class="co-var-num" id="co-prev-var-val">-</div>' +
				"</div>" +
				"</div>" +
				'<div class="co-field">' +
				'<label id="co-reason-label">差异/少产原因 <span class="co-req" id="co-reason-req" style="display:none;">* 差异必填</span></label>' +
				'<textarea class="co-textarea" id="co-variance-reason" placeholder="少于前道或首道少产时说明原因…">' +
				escapeHtml(draftState.variance_reason) +
				"</textarea></div>"
		);

		const $actions = $(
			'<div class="co-actions">' +
				'<button type="button" class="btn btn-default" id="co-btn-save-draft">保存草稿</button>' +
				'<button type="button" class="btn btn-success" id="co-btn-sign-submit">主管签名提交</button>' +
				"</div>"
		).appendTo($card);

		function updateVariancePreview() {
			const raw = $normalBox.find("#co-completed-qty").val();
			const $orderBox = $normalBox.find("#co-order-var-box");
			const $orderVal = $normalBox.find("#co-order-var-val");
			const $prevBox = $normalBox.find("#co-prev-var-box");
			const $prevVal = $normalBox.find("#co-prev-var-val");
			const $reqStar = $normalBox.find("#co-reason-req");

			$orderBox.removeClass("shortage surplus");
			$orderVal.removeClass("shortage surplus");
			$prevBox.removeClass("shortage surplus");
			$prevVal.removeClass("shortage surplus");
			$reqStar.hide();

			if (raw === "" || raw == null || Number.isNaN(Number(raw))) {
				$orderVal.text("-");
				$prevVal.text("-");
				return;
			}
			const qty = Math.trunc(Number(raw)) + ownExtrasTotal;
			const ov = qty - Number(orderQty || 0);
			$orderVal.text(formatDiff(ov));
			if (ov < 0) {
				$orderBox.addClass("shortage");
				$orderVal.addClass("shortage");
			} else if (ov > 0) {
				$orderBox.addClass("surplus");
				$orderVal.addClass("surplus");
			}

			if (prevTotal != null) {
				const pv = qty - prevTotal;
				$prevVal.text(formatDiff(pv));
				if (pv < 0) {
					$prevBox.addClass("shortage");
					$prevVal.addClass("shortage");
					$reqStar.show();
				} else if (pv > 0) {
					$prevBox.addClass("surplus");
					$prevVal.addClass("surplus");
				}
			} else {
				$prevVal.text("-");
				if (ov < 0) $reqStar.show();
			}
		}

		function updateAllocationHint() {
			if (!isPacking) return;
			const $hint = $normalBox.find("#co-alloc-hint");
			if (!$hint.length) return;
			$hint.removeClass("warn ok");
			const completedRaw = $normalBox.find("#co-completed-qty").val();
			const shippedRaw = $normalBox.find("#co-shipped-qty").val();
			const stockRaw = $normalBox.find("#co-stock-qty").val();
			if (completedRaw === "" || completedRaw == null) {
				$hint.text("完工数 − 出货数 − 库存数 = -");
				return;
			}
			const completed = Number(completedRaw);
			const shipped = shippedRaw === "" || shippedRaw == null ? 0 : Number(shippedRaw);
			const stock = stockRaw === "" || stockRaw == null ? 0 : Number(stockRaw);
			if ([completed, shipped, stock].some((n) => Number.isNaN(n))) {
				$hint.text("完工数 − 出货数 − 库存数 = -");
				return;
			}
			const left = completed - shipped - stock;
			if (left < 0) {
				$hint.addClass("warn").text("超出完工数 " + Math.abs(left) + " 件，请调整出货数或库存数");
			} else if (left === 0) {
				$hint.addClass("ok").text("已全部分配：出货 " + shipped + " 件 + 库存 " + stock + " 件");
			} else {
				$hint.text("未分配 " + left + " 件（次品或待定）");
			}
		}

		function syncSkipVisibility() {
			const skipped = $skipToggle.is(":checked");
			const multi = !skipped && $multiToggle.is(":checked");
			$skipBox.toggle(skipped);
			$normalBox.toggle(!skipped);
			$multiWrap.toggle(!skipped);
			$normalBox.find(".co-var-grid").toggle(!multi);
			$normalBox.find("#co-reason-label").toggle(!multi);
			$normalBox.find("#co-variance-reason").toggle(!multi);
			$actions
				.find("#co-btn-sign-submit")
				.text(skipped ? "主管签名跳过" : multi ? "签名提交第 1 行（继续加行）" : "主管签名提交");
		}

		syncSkipVisibility();
		updateVariancePreview();
		updateAllocationHint();

		$skipToggle.on("change", () => {
			draftState.is_skipped = $skipToggle.is(":checked") ? 1 : 0;
			syncSkipVisibility();
		});
		$multiToggle.on("change", syncSkipVisibility);
		$normalBox.on("click", "#co-pick-group", () => {
			openWorkGroupPicker(draftState.work_group, (picked) => {
				draftState.work_group = picked;
				$normalBox.find("#co-group-val").text(picked);
			});
		});
		$normalBox.on("input", "#co-completed-qty, #co-shipped-qty, #co-stock-qty", () => {
			updateVariancePreview();
			updateAllocationHint();
		});

		function collectPayload() {
			const skipped = $skipToggle.is(":checked") ? 1 : 0;
			return {
				department: dept,
				is_skipped: skipped,
				skip_reason: ($skipBox.find("#co-skip-reason").val() || "").trim(),
				work_group: draftState.work_group || "A",
				completion_date: $normalBox.find("#co-completion-date").val() || "",
				completed_qty: $normalBox.find("#co-completed-qty").val(),
				shipped_qty: isPacking ? String($normalBox.find("#co-shipped-qty").val() || "").trim() : "",
				stock_qty: isPacking ? String($normalBox.find("#co-stock-qty").val() || "").trim() : "",
				issued_qty: issuedLabel ? String($normalBox.find("#co-issued-qty").val() || "").trim() : "",
				multi_row: !skipped && $multiToggle.is(":checked") ? 1 : 0,
				variance_reason: ($normalBox.find("#co-variance-reason").val() || "").trim(),
			};
		}

		function ensureSavedOrder(payload) {
			if (!isNewDoc && !frm.is_new()) {
				return Promise.resolve(frm.doc.name);
			}
			if (payload && Array.isArray(frm.doc.stages)) {
				const targetRow = frm.doc.stages.find((r) => r && r.department === dept);
				if (targetRow) {
					targetRow.is_skipped = payload.is_skipped ? 1 : 0;
					targetRow.skip_reason = payload.skip_reason || "";
					targetRow.work_group = payload.is_skipped ? "" : (payload.work_group || "A");
					targetRow.completion_date = payload.is_skipped ? null : (payload.completion_date || frappe.datetime.get_today());
					targetRow.completed_qty =
						!payload.is_skipped && payload.completed_qty !== "" && payload.completed_qty != null
							? Math.trunc(Number(payload.completed_qty))
							: null;
					targetRow.shipped_qty =
						isPacking && !payload.is_skipped && payload.shipped_qty !== "" && payload.shipped_qty != null
							? Math.trunc(Number(payload.shipped_qty))
							: null;
					targetRow.stock_qty =
						isPacking && !payload.is_skipped && payload.stock_qty !== "" && payload.stock_qty != null
							? Math.trunc(Number(payload.stock_qty))
							: null;
					targetRow.issued_qty =
						issuedLabel && !payload.is_skipped && payload.issued_qty !== "" && payload.issued_qty != null
							? Math.trunc(Number(payload.issued_qty))
							: null;
					targetRow.variance_reason = payload.is_skipped ? "" : (payload.variance_reason || "");
				}
			}
			return Promise.resolve(frm.save()).then(() => {
				if (frm.is_new()) {
					throw new Error("未能保存新完工单");
				}
				return frm.doc.name;
			});
		}

		$actions.on("click", "#co-btn-save-draft", () => {
			const payload = collectPayload();
			ensureSavedOrder(payload)
				.then((docname) =>
					frappe.call({
						method: "completion.completion.doctype.completion_order.completion_order.save_stage_draft",
						args: Object.assign({ name: docname }, payload),
						freeze: true,
					})
				)
				.then((r) => {
					syncDocFromMethodResult(frm, r && r.message);
					frappe.show_alert({ message: __("已保存【{0}】草稿", [dept]), indicator: "blue" });
				})
				.catch((err) => {
					if (err && err.message && err.message !== "未能保存新完工单") {
						frappe.msgprint(err.message);
					}
				});
		});

		$actions.on("click", "#co-btn-sign-submit", () => {
			const payload = collectPayload();
			if (payload.is_skipped) {
				if (!payload.skip_reason) {
					frappe.msgprint(__("勾选跳过本部门时必须填写跳过原因"));
					return;
				}
			} else {
				if (!payload.work_group) {
					frappe.msgprint(__("请选择组别"));
					return;
				}
				if (!payload.completion_date) {
					frappe.msgprint(__("请填写完工日期"));
					return;
				}
				const rawQty = String(payload.completed_qty ?? "").trim();
				const qtyNum = Number(rawQty);
				if (!rawQty || !Number.isInteger(qtyNum) || qtyNum < 0) {
					frappe.msgprint(__("请填写有效的非负整数完工数量"));
					return;
				}
				const qty = qtyNum;
				if (issuedLabel && payload.issued_qty) {
					const issuedNum = Number(payload.issued_qty);
					if (!Number.isInteger(issuedNum) || issuedNum < 0) {
						frappe.msgprint(__("请填写有效的非负整数" + issuedLabel));
						return;
					}
				}
				if (isPacking) {
					const checkOptionalQty = (raw, label) => {
						const text = String(raw ?? "").trim();
						if (!text) return null;
						const n = Number(text);
						if (!Number.isInteger(n) || n < 0) {
							frappe.msgprint(__("请填写有效的非负整数" + label));
							return undefined;
						}
						return n;
					};
					const shippedNum = checkOptionalQty(payload.shipped_qty, "出货数");
					const stockNum = checkOptionalQty(payload.stock_qty, "库存数");
					if (shippedNum === undefined || stockNum === undefined) return;
					if (shippedNum != null && stockNum != null && shippedNum + stockNum > qty) {
						frappe.msgprint(__("出货数与库存数之和不能大于完工数（{0} 件）", [qty]));
						return;
					}
				}
				const prevQty = prevTotal;
				const deptQty = qty + ownExtrasTotal;
				const needsReason = prevQty == null ? deptQty - Number(orderQty || 0) < 0 : deptQty - prevQty < 0;
				if (needsReason && !payload.variance_reason && !payload.multi_row) {
					frappe.msgprint(
						prevQty == null ? __("少产必须填写原因") : __("少于前道完工数量必须填写原因")
					);
					return;
				}
			}

			openSignaturePad({
				title: __("主管签名 · {0}", [dept]),
				hint: payload.is_skipped
					? __("确认跳过【{0}】工序并签名", [dept])
					: payload.multi_row
					? __("确认【{0}】第 1 行完工 {1} 件并签名（本部门继续加行）", [dept, payload.completed_qty])
					: __("确认【{0}】完工数量 {1} 件并签名提交", [dept, payload.completed_qty]),
				filePrefix: "co_dept_" + dept,
			})
				.then((sigUrl) =>
					ensureSavedOrder(payload).then((docname) =>
						frappe.call({
							method: "completion.completion.doctype.completion_order.completion_order.complete_stage",
							args: Object.assign({ name: docname, signature_url: sigUrl }, payload),
							freeze: true,
						})
					)
				)
				.then((r) => {
					syncDocFromMethodResult(frm, r && r.message);
					frappe.show_alert({
						message: payload.multi_row ? __("【{0}】第 1 行已提交，可继续添加行", [dept]) : __("【{0}】已完成签名提交", [dept]),
						indicator: "green",
					});
				})
				.catch((err) => {
					if (err && err.message === "cancelled") return;
				});
		});
	}

	function diffSpan(label, val) {
		if (val == null || val === "") return "<span>" + escapeHtml(label) + "：-</span>";
		const style = Number(val) < 0 ? "color:#dc2626;font-weight:700;" : "color:#15803d;font-weight:600;";
		return '<span style="' + style + '">' + escapeHtml(label) + "：" + escapeHtml(formatDiff(val)) + "</span>";
	}

	function sigThumbHtml(url, who) {
		if (!url) return "";
		return (
			'<div class="co-sig-thumb">' +
			'<img src="' + escapeHtml(url) + '" alt="主管签名" />' +
			'<span style="font-size:11px;color:#64748b;">' + escapeHtml(who || "") + "</span></div>"
		);
	}

	function issuedHtml(dept, val) {
		const label = CO_ISSUED_LABELS[dept];
		if (!label) return "";
		return "<span>" + escapeHtml(label) + "：<strong>" + escapeHtml(Number(val || 0) > 0 ? val : "-") + "</strong></span>";
	}

	function renderStageOverview($host, frm, stages, activeDept) {
		const $sec = $('<div class="co-card"></div>').appendTo($host);
		$sec.append(
			'<div class="co-card-head"><div class="co-card-title">8 部门完工进度明细</div></div>'
		);
		const $grid = $('<div class="co-stage-cards"></div>').appendTo($sec);

		stages.forEach((row) => {
			const isNa = row.stage_status === "不适用";
			const isActive = row.department === activeDept && !COMPLETED_STATUSES.includes(row.stage_status);
			const cls = "co-stage-card" + (isNa ? " na" : "") + (isActive ? " active" : "");
			const $item = $('<div class="' + cls + '"></div>').appendTo($grid);
			const extras = deptEntries(frm, row.department);
			const multi = extras.length > 0;

			let metaHtml = "";
			if (row.stage_status === "已跳过") {
				metaHtml = "<span><strong>已跳过</strong></span>";
			} else if (!isNa) {
				const isUnstarted =
					["待前序", "未完工"].includes(row.stage_status) ||
					(row.stage_status === "草稿" &&
						Number(row.completed_qty || 0) === 0 &&
						!row.variance_status &&
						!(row.variance_reason || "").trim());
				// 仅部门最后一行显示对比：有追加行时第 1 行不显示。
				const isMultiOpen = row.stage_status === "多行中";
				const showCompare = !isUnstarted && !multi && !isMultiOpen;
				const ovHtml = showCompare ? diffSpan("对比款号", row.order_variance) : multi || isMultiOpen ? "" : "<span>对比款号：-</span>";
				const pvHtml =
					showCompare && row.has_prev_dept && row.prev_variance != null && row.prev_variance !== ""
						? diffSpan("对比" + row.prev_department, row.prev_variance)
						: "";
				const packHasQty = !isUnstarted && (Number(row.shipped_qty || 0) > 0 || Number(row.stock_qty || 0) > 0);
				const packHtml =
					row.department === "包装"
						? "<span>出货：<strong>" +
							escapeHtml(packHasQty ? (row.shipped_qty || 0) : "-") +
							"</strong></span><span>库存：<strong>" +
							escapeHtml(packHasQty ? (row.stock_qty || 0) : "-") +
							"</strong></span>"
						: "";
				const completedDisplay =
					!isUnstarted && row.completed_qty != null && row.completed_qty !== ""
						? row.completed_qty
						: "-";
				metaHtml =
					(multi || isMultiOpen ? "<span><strong>第 1 行</strong></span>" : "") +
					"<span>组别：<strong>" +
					escapeHtml(row.work_group || "-") +
					"</strong></span>" +
					"<span>日期：" +
					escapeHtml(row.completion_date ? frappe.datetime.str_to_user(row.completion_date) : "-") +
					"</span>" +
					"<span>完工数：<strong>" +
					escapeHtml(completedDisplay) +
					"</strong></span>" +
					(isUnstarted ? "" : issuedHtml(row.department, row.issued_qty)) +
					packHtml +
					ovHtml +
					pvHtml;
			}

			let reasonHtml = "";
			if (row.is_skipped && row.skip_reason) {
				reasonHtml = '<div class="co-stage-reason"><strong>跳过原因：</strong>' + escapeHtml(row.skip_reason) + "</div>";
			} else if (row.variance_reason) {
				reasonHtml = '<div class="co-stage-reason"><strong>差异原因：</strong>' + escapeHtml(row.variance_reason) + "</div>";
			}

			let extrasHtml = "";
			extras.forEach((e, pos) => {
				const isLast = pos === extras.length - 1 && row.stage_status === "已完工";
				extrasHtml +=
					'<div class="co-entry">' +
					'<div class="co-entry-head"><span>第 ' + escapeHtml(e.entry_no) + " 行</span>" +
					'<span class="co-pill green">已提交</span></div>' +
					'<div class="co-stage-meta">' +
					"<span>组别：<strong>" + escapeHtml(e.work_group || "-") + "</strong></span>" +
					"<span>日期：" + escapeHtml(e.completion_date ? frappe.datetime.str_to_user(e.completion_date) : "-") + "</span>" +
					"<span>完工数：<strong>" + escapeHtml(e.completed_qty) + "</strong></span>" +
					issuedHtml(row.department, e.issued_qty) +
					(isLast ? diffSpan("对比款号", e.order_variance) : "") +
					(isLast && e.has_prev_dept ? diffSpan("对比" + e.prev_department, e.prev_variance) : "") +
					"</div>" +
					(e.variance_reason
						? '<div class="co-stage-reason"><strong>差异原因：</strong>' + escapeHtml(e.variance_reason) + "</div>"
						: "") +
					sigThumbHtml(e.supervisor_signature, e.signed_by_name || e.signed_by) +
					"</div>";
			});
			if (multi || row.stage_status === "多行中") {
				const issuedLabel = CO_ISSUED_LABELS[row.department];
				extrasHtml +=
					'<div class="co-dept-total"><span>部门合计完工数：' +
					escapeHtml(rowTotal(row)) +
					" 件（" + escapeHtml(extras.length + 1) + " 行" +
					(row.stage_status === "多行中" ? "，多行进行中" : "") +
					"）</span>" +
					(issuedLabel && Number(row.total_issued_qty || 0) > 0
						? "<span>" + escapeHtml(issuedLabel) + "合计：" + escapeHtml(row.total_issued_qty) + " 件</span>"
						: "") +
					"</div>";
			}

			$item.html(
				'<div class="co-stage-top">' +
					'<strong style="font-size:14.5px;">' +
					escapeHtml(row.department_order + ". " + row.department) +
					"</strong>" +
					'<span class="co-pill ' +
					statusPillClass(row.stage_status) +
					'">' +
					escapeHtml(row.stage_status) +
					"</span></div>" +
					'<div class="co-stage-meta">' +
					metaHtml +
					"</div>" +
					reasonHtml +
					sigThumbHtml(row.supervisor_signature, row.signed_by_name || row.signed_by) +
					extrasHtml
			);
		});
	}

	function renderMultiRowPanel($card, frm, row, stages, canEdit) {
		const dept = row.department;
		const extras = deptEntries(frm, dept);
		const issuedLabel = CO_ISSUED_LABELS[dept];
		$card.append(
			'<div class="co-alert info">【' +
				escapeHtml(dept) +
				"】分多行提交中：已提交 <strong>" +
				escapeHtml(extras.length + 1) +
				"</strong> 行，合计 <strong>" +
				escapeHtml(rowTotal(row) || 0) +
				"</strong> 件" +
				(issuedLabel && Number(row.total_issued_qty || 0) > 0
					? "，" + escapeHtml(issuedLabel) + "合计 " + escapeHtml(row.total_issued_qty) + " 件"
					: "") +
				"。全部加完后点「本部门完成」，才交下一部门；欠数在最后一行对比。</div>"
		);
		if (frm.doc.overall_status === "已完成") return;
		if (!canEdit) {
			$card.append(
				'<div class="co-alert info">等待【' + escapeHtml(dept) + "】主管继续添加行或完成本部门。</div>"
			);
			return;
		}
		const $actions = $(
			'<div class="co-actions">' +
				'<button type="button" class="btn btn-default" id="co-btn-add-row">＋ 添加一行</button>' +
				'<button type="button" class="btn btn-success" id="co-btn-finish-dept">本部门完成，交下部门</button>' +
				"</div>"
		).appendTo($card);
		$actions.on("click", "#co-btn-add-row", () => openAddEntryDialog(frm, row, stages));
		$actions.on("click", "#co-btn-finish-dept", () => openFinishDialog(frm, row, stages));
	}

	function varBoxHtml(label, val) {
		const cls = val == null ? "" : val < 0 ? " shortage" : val > 0 ? " surplus" : "";
		return (
			'<div class="co-var-box' + cls + '"><div class="co-var-label">' + escapeHtml(label) +
			'</div><div class="co-var-num' + cls + '">' + escapeHtml(val == null ? "-" : formatDiff(val)) + "</div></div>"
		);
	}

	function compareContext(frm, row, stages) {
		const prevStage = findPrevCompleted(stages, row.department);
		const prevTotal = prevStage ? rowTotal(prevStage) : null;
		const orderQty = Number(frm.doc.order_qty || 0);
		return {
			prevStage,
			prevTotal,
			orderQty,
			compute(total) {
				const ov = total - orderQty;
				const pv = prevTotal == null ? null : total - prevTotal;
				return { total, ov, pv, needsReason: pv == null ? ov < 0 : pv < 0 };
			},
			gridHtml(calc) {
				return (
					'<div class="co-var-grid">' +
					varBoxHtml("对比款号数（款号数量：" + orderQty + "）", calc.ov) +
					varBoxHtml(
						prevStage
							? "对比上部门（" + prevStage.department + "：" + (prevTotal == null ? "-" : prevTotal) + "）"
							: "对比上部门（首道适用工序）",
						calc.pv
					) +
					"</div>"
				);
			},
		};
	}

	function openFinishDialog(frm, row, stages) {
		const dept = row.department;
		const ctx = compareContext(frm, row, stages);
		const calc = ctx.compute(rowTotal(row) || 0);
		const dlg = new frappe.ui.Dialog({
			title: __("{0} · 本部门完成", [dept]),
			fields: [
				{ fieldtype: "HTML", fieldname: "summary" },
				{
					fieldtype: "Small Text",
					fieldname: "variance_reason",
					label: calc.needsReason ? __("差异/少产原因（必填）") : __("差异/少产原因"),
					reqd: calc.needsReason ? 1 : 0,
				},
			],
			primary_action_label: __("确认完成，交下部门"),
			primary_action(values) {
				const reason = (values.variance_reason || "").trim();
				if (calc.needsReason && !reason) {
					frappe.msgprint(ctx.prevTotal == null ? __("少产必须填写原因") : __("少于前道完工数量必须填写原因"));
					return;
				}
				frappe
					.call({
						method: "completion.completion.doctype.completion_order.completion_order.finish_department",
						args: { name: frm.doc.name, department: dept, variance_reason: reason },
						freeze: true,
					})
					.then((r) => {
						dlg.hide();
						syncDocFromMethodResult(frm, r && r.message);
						frappe.show_alert({ message: __("【{0}】已完成，交下部门", [dept]), indicator: "green" });
					});
			},
		});
		dlg.fields_dict.summary.$wrapper.html(
			'<div class="co-alert info">本部门共 ' +
				escapeHtml(deptEntries(frm, dept).length + 1) +
				" 行，合计 <strong>" +
				escapeHtml(calc.total) +
				"</strong> 件。确认后不能再加行，下一部门开始填写。</div>" +
				ctx.gridHtml(calc)
		);
		dlg.show();
	}

	function openAddEntryDialog(frm, row, stages) {
		const dept = row.department;
		const issuedLabel = CO_ISSUED_LABELS[dept] || "";
		const currentTotal = rowTotal(row) || 0;
		const ctx = compareContext(frm, row, stages);
		const prevTotal = ctx.prevTotal;
		const nextNo = deptEntries(frm, dept).length + 2;
		let workGroup = row.work_group || "A";

		const fields = [
			{ fieldtype: "HTML", fieldname: "intro" },
			{ fieldtype: "HTML", fieldname: "group" },
			{ fieldtype: "Date", fieldname: "completion_date", label: __("完工日期"), reqd: 1, default: frappe.datetime.get_today() },
			{ fieldtype: "Int", fieldname: "completed_qty", label: __("本行完工数（件）"), reqd: 1 },
		];
		if (issuedLabel) {
			fields.push({ fieldtype: "Int", fieldname: "issued_qty", label: __(issuedLabel + "（件）") });
		}
		fields.push(
			{
				fieldtype: "Check",
				fieldname: "is_last",
				label: __("这是最后一行（提交后本部门完成，交下部门）"),
			},
			{ fieldtype: "HTML", fieldname: "preview" },
			{ fieldtype: "Small Text", fieldname: "variance_reason", label: __("差异/少产原因") }
		);

		const dlg = new frappe.ui.Dialog({
			title: __("{0} · 添加第 {1} 行", [dept, nextNo]),
			fields,
			primary_action_label: __("主管签名提交"),
			primary_action(values) {
				const qty = Number(values.completed_qty);
				if (!Number.isInteger(qty) || qty <= 0) {
					frappe.msgprint(__("本行完工数必须为大于 0 的整数"));
					return;
				}
				if (!values.completion_date) {
					frappe.msgprint(__("请填写完工日期"));
					return;
				}
				const calc = compute(qty);
				const isLast = Number(values.is_last || 0) === 1;
				if (isLast && calc.needsReason && !(values.variance_reason || "").trim()) {
					frappe.msgprint(prevTotal == null ? __("少产必须填写原因") : __("少于前道完工数量必须填写原因"));
					return;
				}
				openSignaturePad({
					title: __("主管签名 · {0} 第 {1} 行", [dept, nextNo]),
					hint: __("确认【{0}】第 {1} 行完工 {2} 件，部门合计 {3} 件，并签名提交", [dept, nextNo, qty, calc.total]),
					filePrefix: "co_dept_" + dept + "_" + nextNo,
				})
					.then((sigUrl) =>
						frappe.call({
							method: "completion.completion.doctype.completion_order.completion_order.add_department_entry",
							args: {
								name: frm.doc.name,
								department: dept,
								signature_url: sigUrl,
								work_group: workGroup,
								completion_date: values.completion_date,
								completed_qty: qty,
								issued_qty: issuedLabel && values.issued_qty != null && values.issued_qty !== "" ? values.issued_qty : "",
								variance_reason: (values.variance_reason || "").trim(),
								is_last: isLast ? 1 : 0,
							},
							freeze: true,
						})
					)
					.then((r) => {
						dlg.hide();
						syncDocFromMethodResult(frm, r && r.message);
						frappe.show_alert({ message: __("【{0}】第 {1} 行已签名提交", [dept, nextNo]), indicator: "green" });
					})
					.catch((err) => {
						if (err && err.message === "cancelled") return;
					});
			},
		});

		function compute(qty) {
			return ctx.compute(currentTotal + (Number.isFinite(qty) ? qty : 0));
		}

		dlg.fields_dict.intro.$wrapper.html(
			'<div class="co-alert info">本部门已提交 ' +
				escapeHtml(nextNo - 1) +
				" 行，合计 <strong>" +
				escapeHtml(currentTotal) +
				"</strong> 件。新行提交后自动汇总；勾「最后一行」才对比欠数并交下部门。</div>"
		);
		const $groupWrap = dlg.fields_dict.group.$wrapper;
		$groupWrap.html(
			'<div class="co-field" style="margin-bottom:10px;"><label>组别 <span class="co-req">*</span></label>' +
				'<button type="button" class="co-group-btn" id="co-entry-group"><span id="co-entry-group-val">' +
				escapeHtml(workGroup) +
				'</span><span style="font-size:12px;color:#64748b;">点击选择</span></button></div>'
		);
		$groupWrap.on("click", "#co-entry-group", () => {
			openWorkGroupPicker(workGroup, (picked) => {
				workGroup = picked;
				$groupWrap.find("#co-entry-group-val").text(picked);
			});
		});

		function refreshPreview() {
			const raw = dlg.get_value("completed_qty");
			const qty = raw == null || raw === "" ? 0 : Number(raw);
			const calc = compute(qty);
			const isLast = Number(dlg.get_value("is_last") || 0) === 1;
			dlg.fields_dict.preview.$wrapper.html(
				'<div class="co-alloc-note" style="margin:6px 0 0;">部门合计：' + escapeHtml(calc.total) + " 件</div>" +
					(isLast ? ctx.gridHtml(calc) : "")
			);
		}
		dlg.fields_dict.completed_qty.$input.on("input change", refreshPreview);
		dlg.fields_dict.is_last.$input.on("change", refreshPreview);
		refreshPreview();
		dlg.show();
	}

	function renderWorkflowPanel(frm) {
		injectStyles();
		const field = frm.fields_dict && frm.fields_dict.workflow_panel;
		if (!field || !field.$wrapper) return;
		const $wrap = field.$wrapper.empty();
		const $panel = $('<div class="co-panel"></div>').appendTo($wrap);

		if (frm.is_new()) {
			const defaults = frm.__co_po_defaults;
			if (!frm.doc.production_order || !defaults) {
				$panel.append('<div class="co-alert info">请先选择【生产单】，系统将自动识别起始部门并初始化 8 道工序。</div>');
				return;
			}
			if (defaults.existing_completion_order) {
				const $al = $(
					'<div class="co-alert danger">生产单 <strong>' +
						escapeHtml(defaults.production_order) +
						"</strong> 已存在完工单（<strong>" +
						escapeHtml(defaults.existing_completion_order) +
						'</strong>）。<div style="margin-top:8px;"><button type="button" class="btn btn-sm btn-primary" id="co-open-existing">打开已有完工单</button></div></div>'
				).appendTo($panel);
				$al.find("#co-open-existing").on("click", () => {
					frappe.set_route("Form", "Completion Order", defaults.existing_completion_order);
				});
				return;
			}
			if (!defaults.can_create) {
				$panel.append(
					'<div class="co-alert danger">当前生产单工序为【' +
						escapeHtml(defaults.route_process || "默认") +
						"】，起始部门为【<strong>" +
						escapeHtml(defaults.start_department) +
						"</strong>】。仅【" +
						escapeHtml(defaults.start_department) +
						"】主管角色（" +
						escapeHtml(defaults.required_role) +
						"）可创建完工单。</div>"
				);
				return;
			}

			const hasValidStages =
				(frm.doc.stages || []).length === CO_DEPARTMENTS.length &&
				frm.doc.stages.every((r) => Boolean(r && r.department));
			const startIdx = CO_DEPARTMENTS.indexOf(defaults.start_department);
			const fakeStages = hasValidStages
				? frm.doc.stages
				: CO_DEPARTMENTS.map((dept, i) => ({
						department: dept,
						department_order: i + 1,
						stage_status: i < startIdx ? "不适用" : i === startIdx ? "草稿" : "待前序",
						work_group: i < startIdx ? "" : "A",
						completion_date: i === startIdx ? frappe.datetime.get_today() : null,
				  }));
			if (!hasValidStages && frm.clear_table && frm.add_child) {
				frm.clear_table("stages");
				fakeStages.forEach((s) => frm.add_child("stages", Object.assign({}, s)));
			}

			const $stepper = $('<div class="co-stepper"></div>').appendTo($panel);
			fakeStages.forEach((r) => {
				$stepper.append(
					'<div class="co-step ' +
						stepStateClass(r, defaults.start_department) +
						'"><div class="co-step-title">' +
						escapeHtml(r.department_order + "." + r.department) +
						'</div><div class="co-step-sub">' +
						escapeHtml(r.stage_status) +
						"</div></div>"
				);
			});

			const startRow = fakeStages.find((r) => r.department === defaults.start_department);
			if (startRow) {
				renderActiveEditor($panel, frm, {
					row: startRow,
					stages: fakeStages,
					orderQty: defaults.order_qty || 0,
					isNewDoc: true,
				});
			}
			return;
		}

		const stages = (frm.doc.stages || []).slice().sort((a, b) => (a.department_order || 0) - (b.department_order || 0));
		const activeDept = frm.doc.current_department || "";

		const $stepper = $('<div class="co-stepper"></div>').appendTo($panel);
		stages.forEach((r) => {
			$stepper.append(
				'<div class="co-step ' +
					stepStateClass(r, activeDept) +
					'"><div class="co-step-title">' +
					escapeHtml(r.department_order + "." + r.department) +
					'</div><div class="co-step-sub">' +
					escapeHtml(r.stage_status + (Number(r.entry_count || 1) > 1 ? " ×" + r.entry_count : "")) +
					"</div></div>"
			);
		});

		if (frm.doc.overall_status === "已完成") {
			const $done = $(
				'<div class="co-card" style="border-color:#6ee7b7;background:#ecfdf5;">' +
					'<div class="co-card-head" style="border-bottom-color:#a7f3d0;">' +
					'<div class="co-card-title" style="color:#065f46;">完工单已审批完成</div>' +
					'<span class="co-pill green">已完成</span>' +
					"</div>" +
					'<div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:12px;">' +
					'<div style="font-size:13.5px;color:#065f46;">审批经理：<strong>' +
					escapeHtml(frm.doc.approved_by_name || frm.doc.approved_by || "") +
					"</strong> · 审批时间：" +
					escapeHtml(frm.doc.approved_on ? frappe.datetime.str_to_user(frm.doc.approved_on) : "") +
					"</div>" +
					'<button type="button" class="btn btn-success" id="co-btn-export-pdf" style="min-height:46px;font-weight:700;">导出 A4 PDF</button>' +
					"</div>" +
					(frm.doc.manager_signature
						? '<div class="co-sig-thumb"><img src="' + escapeHtml(frm.doc.manager_signature) + '" alt="经理签名" /></div>'
						: "") +
					"</div>"
			).appendTo($panel);
			$done.find("#co-btn-export-pdf").on("click", () => exportA4Pdf(frm.doc.name));
		} else if (frm.doc.overall_status === "待经理审批") {
			const $mgr = $('<div class="co-card" style="border-color:#c084fc;"></div>').appendTo($panel);
			$mgr.append(
				'<div class="co-card-head">' +
					'<div class="co-card-title">8 道工序已全部完工 · 待经理审批</div>' +
					'<span class="co-pill purple">待经理审批</span></div>'
			);
			if (canManageOrder()) {
				const $btns = $(
					'<div class="co-actions">' +
						'<button type="button" class="btn btn-danger" id="co-btn-mgr-return">退回指定部门</button>' +
						'<button type="button" class="btn btn-success" id="co-btn-mgr-approve">经理审批签字通过</button>' +
						"</div>"
				).appendTo($mgr);
				$btns.on("click", "#co-btn-mgr-return", () => openReturnDialog(frm));
				$btns.on("click", "#co-btn-mgr-approve", () => {
					openSignaturePad({
						title: __("经理审批签字 · {0}", [frm.doc.name]),
						hint: __("确认批准此完工单并签名完成归档"),
						filePrefix: "co_mgr_" + frm.doc.name,
					})
						.then((sigUrl) =>
							frappe.call({
								method: "completion.completion.doctype.completion_order.completion_order.approve_order",
								args: { name: frm.doc.name, signature_url: sigUrl },
								freeze: true,
							})
						)
						.then((r) => {
							syncDocFromMethodResult(frm, r && r.message);
							frappe.show_alert({ message: __("完工单已审批完成，可导出 A4 PDF"), indicator: "green" });
						})
						.catch((err) => {
							if (err && err.message === "cancelled") return;
						});
				});
			} else {
				$mgr.append('<div class="co-alert info">等待完工单审批经理（Completion Manager）签字审批。</div>');
			}
		} else {
			const activeRow = stages.find((r) => r.department === activeDept) || stages.find((r) => !COMPLETED_STATUSES.includes(r.stage_status) && r.stage_status !== "不适用");
			if (activeRow) {
				renderActiveEditor($panel, frm, {
					row: activeRow,
					stages,
					orderQty: frm.doc.order_qty || 0,
					isNewDoc: false,
				});
			}
		}

		renderStageOverview($panel, frm, stages, activeDept);
	}

	function loadProductionOrderDefaults(frm) {
		frm.__co_po_req_seq = (frm.__co_po_req_seq || 0) + 1;
		const reqSeq = frm.__co_po_req_seq;
		const requestedPo = frm.doc.production_order;
		if (!requestedPo) {
			frm.__co_po_defaults = null;
			renderWorkflowPanel(frm);
			return;
		}
		frappe.call({
			method: "completion.completion.doctype.completion_order.completion_order.get_production_order_defaults",
			args: { production_order: requestedPo },
			callback(r) {
				if (reqSeq !== frm.__co_po_req_seq || frm.doc.production_order !== requestedPo) return;
				const d = r && r.message;
				if (!d) return;
				frm.__co_po_defaults = d;
				["factory", "customer", "style_no", "styling", "gauge", "route_process", "order_qty", "delivery_date", "start_department"].forEach((f) => {
					if (d[f] !== undefined && frm.doc[f] !== d[f]) {
						frm.doc[f] = d[f];
						frm.refresh_field(f);
					}
				});
				renderWorkflowPanel(frm);
			},
		});
	}

	frappe.ui.form.on("Completion Order", {
		refresh(frm) {
			frm.toggle_display("section_stages", false);
			frm.toggle_display("stages", false);
			if (!frm.is_new()) {
				frm.set_df_property("production_order", "read_only", 1);
				frm.add_custom_button(__("导出 A4 PDF"), () => exportA4Pdf(frm.doc.name));
				if (!["已完成", "已退回"].includes(frm.doc.overall_status) && canManageOrder()) {
					const hasDone = (frm.doc.stages || []).some((r) => COMPLETED_STATUSES.includes(r.stage_status));
					if (hasDone) {
						frm.add_custom_button(__("退回指定部门"), () => openReturnDialog(frm));
					}
				}
			} else if (
				frm.doc.production_order &&
				(!frm.__co_po_defaults || frm.__co_po_defaults.production_order !== frm.doc.production_order)
			) {
				loadProductionOrderDefaults(frm);
			}
			renderWorkflowPanel(frm);
		},
		production_order(frm) {
			if (frm.is_new()) {
				frm.__co_po_defaults = null;
				if (frm.clear_table) {
					frm.clear_table("stages");
				} else {
					frm.doc.stages = [];
				}
				loadProductionOrderDefaults(frm);
			}
		},
	});
})();
