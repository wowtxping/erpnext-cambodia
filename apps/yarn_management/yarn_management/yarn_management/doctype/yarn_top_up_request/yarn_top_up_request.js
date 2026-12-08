(function () {
	"use strict";

	const UI = () => window.YarnUI;
	const API = "yarn_management.yarn_management.doctype.yarn_top_up_request.yarn_top_up_request.";

	const STEPS = [
		{ key: "request", label: "业务跟单", sig: "requester_signature", name: "requester_name", on: "requester_signed_on" },
		{ key: "approve", label: "生产经理", sig: "manager_signature", name: "manager_name", on: "manager_signed_on" },
		{ key: "receive", label: "收货人", sig: "receiver_signature", name: "receiver_name", on: "receiver_signed_on" },
	];
	const STEP_ROLES = {
		request: ["Yarn Merchandiser", "Yarn Warehouse Supervisor"],
		approve: ["Manufacturing Manager"],
		receive: ["Yarn Workshop User", "Yarn Warehouse Supervisor"],
	};
	const CANCEL_ROLES = ["Yarn Merchandiser", "Yarn Warehouse Supervisor", "Manufacturing Manager"];

	function hasAnyRole(roles) {
		const mine = frappe.user_roles || [];
		if (mine.includes("System Manager") || mine.includes("Administrator")) return true;
		return roles.some((r) => mine.includes(r));
	}

	function injectStyles() {
		if (document.getElementById("yarn-topup-css")) return;
		$("<style id='yarn-topup-css'>").html(`
.ytu-line { border: 1px solid #e2e8f0; border-radius: 10px; padding: 10px; background: #f8fafc; display: flex; flex-wrap: wrap; align-items: flex-end; justify-content: space-between; gap: 10px; }
.ytu-line.ytu-filled { border-color: #fcd34d; background: #fffbeb; }
.ytu-line-info { min-width: 0; flex: 1 1 240px; }
.ytu-line-title { font-weight: 700; color: #0f172a; overflow-wrap: anywhere; }
.ytu-line-sub { font-size: 12px; color: #475569; margin-top: 2px; }
.ytu-inputs { display: flex; gap: 8px; align-items: flex-end; flex: 0 1 auto; }
.ytu-inputs label { font-size: 11.5px; margin: 0 0 2px; color: #334155; display: block; }
.ytu-inputs .ytu-lot { width: 170px; }
.ytu-inputs .ytu-kg { width: 110px; }
.ytu-inputs .form-control { height: 38px; font-size: 15px; }
.ytu-mini { min-height: 38px; min-width: 84px; padding: 0 10px; white-space: nowrap; }
.ytu-readonly-val { font-size: 15px; font-weight: 700; color: #92400e; }
.ytu-warn { font-size: 12px; color: #b91c1c; font-weight: 700; margin-top: 2px; }
.ytu-total { margin-top: 10px; font-weight: 700; color: #0f172a; }
.ytu-steps { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; margin-top: 12px; }
.ytu-step { border: 1px solid #e2e8f0; border-radius: 10px; padding: 8px; text-align: center; background: #fff; min-width: 0; }
.ytu-step.done { border-color: #86efac; background: #f0fdf4; }
.ytu-step.current { border-color: #fbbf24; background: #fffbeb; }
.ytu-step-label { font-size: 12px; font-weight: 700; color: #334155; }
.ytu-step-name { font-size: 13px; color: #0f172a; margin-top: 2px; overflow-wrap: anywhere; }
.ytu-step-time { font-size: 11px; color: #64748b; }
.ytu-step img { max-width: 100%; max-height: 70px; object-fit: contain; margin-top: 4px; }
@media (max-width: 767px) {
	.ytu-inputs { width: 100%; display: grid; grid-template-columns: minmax(0, 1.5fr) minmax(0, 1fr) auto; }
	.ytu-inputs > div { min-width: 0; }
	.ytu-mini { min-width: 72px; padding: 0 8px; }
	.ytu-inputs .ytu-lot, .ytu-inputs .ytu-kg { width: 100%; }
	.ytu-step { padding: 6px 4px; }
}
		`).appendTo("head");
	}

	function fmtKg(v) {
		return Number(v || 0).toFixed(2);
	}

	// Same normalisation as domain/topup.py spec_key(): trim, collapse spaces, full-width → ASCII, casefold.
	function ytuKey(v) {
		return String(v || "")
			.replace(/／/g, "/")
			.replace(/　/g, " ")
			.replace(/[＊×]/g, "*")
			.trim()
			.split(/\s+/)
			.join(" ")
			.toLowerCase();
	}

	// 分缸号 candidates = same 成分 + 颜色 + 纱支/规格 as the 原出库明细 snapshot (topup_spec_problem on the server).
	// A line without 纱支 matches nothing: a person has to check it.
	function lotsFor(frm, r) {
		if (!ytuKey(r.yarn_count)) return [];
		return (frm.__ytu_lots || []).filter(
			(l) =>
				ytuKey(l.yarn_count) &&
				ytuKey(l.composition_summary) === ytuKey(r.composition_summary) &&
				ytuKey(l.color_name) === ytuKey(r.color_name) &&
				ytuKey(l.yarn_count) === ytuKey(r.yarn_count)
		);
	}

	function ensureLots(frm) {
		const po = frm.doc.production_order;
		if ((frm.doc.topup_status || "草稿") !== "草稿" || !po || frm.__ytu_lots_po === po) return;
		frm.__ytu_lots_po = po;
		frappe.xcall(API + "get_topup_lots", { production_order: po }).then((lots) => {
			frm.__ytu_lots = lots || [];
			render(frm);
		});
	}

	function loadIssueLines(frm) {
		if (!frm.doc.yarn_issue) {
			frm.clear_table("items");
			frm.refresh_field("items");
			render(frm);
			return;
		}
		frappe.xcall(API + "get_issue_lines", { yarn_issue: frm.doc.yarn_issue }).then((res) => {
			const h = (res && res.header) || {};
			frm.__ytu_lots = (res && res.lots) || [];
			frm.__ytu_lots_po = h.production_order || "";
			["production_order", "style_no", "customer", "work_group", "issue_date"].forEach((f) => frm.set_value(f, h[f] || null));
			frm.clear_table("items");
			((res && res.lines) || []).forEach((r) => frm.add_child("items", Object.assign({}, r, { topup_yarn_record: "", topup_dye_lot: "", topup_shelf_location: "", topup_stock_weight_kg: 0, topup_weight_kg: 0 })));
			frm.refresh_field("items");
			render(frm);
		}).catch(() => {
			frm.set_value("yarn_issue", "");
		});
	}

	function addLot(frm, idx) {
		const src = (frm.doc.items || [])[idx];
		if (!src) return;
		const fields = ["source_issue_item", "yarn_record", "composition_summary", "color_name", "yarn_count", "dye_lot", "issued_weight_kg"];
		const row = frm.add_child("items");
		fields.forEach((f) => { row[f] = src[f]; });
		row.topup_yarn_record = "";
		row.topup_dye_lot = "";
		row.topup_shelf_location = "";
		row.topup_stock_weight_kg = 0;
		row.topup_weight_kg = 0;
		// keep the new row right under its source line
		const items = frm.doc.items;
		items.splice(items.indexOf(row), 1);
		items.splice(idx + 1, 0, row);
		items.forEach((r, i) => { r.idx = i + 1; });
		frm.dirty();
		frm.refresh_field("items");
		render(frm);
	}

	function removeLot(frm, idx) {
		const row = (frm.doc.items || [])[idx];
		if (!row) return;
		frappe.model.clear_doc(row.doctype, row.name);
		frm.doc.items.forEach((r, i) => { r.idx = i + 1; });
		frm.dirty();
		frm.refresh_field("items");
		render(frm);
	}

	function signStep(frm, step) {
		const conf = STEPS.find((s) => s.key === step);
		const titles = { request: __("业务跟单签字提交申请"), approve: __("生产经理签字 · 补纱发出（扣库存）"), receive: __("收货人签字签收") };
		const before = frm.is_new() || frm.is_dirty() ? frm.save() : Promise.resolve();
		before.then(() =>
			UI()
				.openSignaturePad({
					title: titles[step],
					askSignerName: true,
					signerLabel: __(conf.label + "姓名"),
					defaultSignerName: frappe.session.user_fullname || "",
					doctype: "Yarn Top-up Request",
					docname: frm.doc.name,
					filePrefix: "ytu_" + step,
				})
				.then((res) => frappe.xcall(API + "sign_topup_request", { name: frm.doc.name, step: step, signature_url: res.file_url, signer_name: res.signer_name }))
				.then((doc) => {
					const msg = { request: __("已提交，等待生产经理签字"), approve: __("补纱已发出，库存已扣减，状态：在途"), receive: __("补纱已签收") }[step];
					frappe.show_alert({ message: msg, indicator: "green" });
					UI().applyDoc(frm, doc);
				})
				.catch(() => {})
		);
	}

	function cancelRequest(frm) {
		frappe.prompt(
			[{ fieldtype: "Small Text", fieldname: "reason", label: __("取消原因"), reqd: 1 }],
			(v) => frappe.xcall(API + "cancel_topup_request", { name: frm.doc.name, reason: v.reason }).then(() => {
				frappe.show_alert({ message: __("补纱申请已取消"), indicator: "orange" });
				frm.reload_doc();
			}),
			__("取消补纱申请"),
			__("确认取消")
		);
	}

	function render(frm) {
		const $wrap = frm.fields_dict.topup_panel_html && frm.fields_dict.topup_panel_html.$wrapper;
		if (!$wrap || !UI()) return;
		UI().injectCommonStyles();
		injectStyles();
		const d = frm.doc;
		const status = d.topup_status || "草稿";
		const isDraft = status === "草稿";
		const esc = UI().escapeHtml;
		const items = d.items || [];

		let html = '<div class="yarn-panel"><div class="yarn-card">';
		html += '<div class="yarn-card-head"><div class="yarn-card-title">补纱申请 · ' + esc(d.style_no || d.production_order || __("请选择纱线出库单")) + "</div>" + UI().statusPill(status) + "</div>";

		if (d.yarn_issue) {
			html += '<div style="color:#475569;margin-bottom:10px;">' + __("出库单") + " " + esc(d.yarn_issue) + (d.work_group ? " · " + esc(d.work_group) + " 组" : "") + (d.issue_date ? " · " + esc(frappe.datetime.str_to_user(d.issue_date)) : "") + "</div>";
		}

		if (!d.yarn_issue) {
			html += '<div style="color:#64748b;">' + __("先在上面选择一张已提交的纱线出库单，纱线会自动加载；然后在需要补纱的纱线上选分缸号、填补纱重量。") + "</div>";
		} else if (!items.length) {
			html += '<div style="color:#64748b;">' + __("该出库单没有纱线明细") + "</div>";
		} else {
			if (isDraft) html += '<div style="color:#64748b;font-size:12.5px;margin-bottom:8px;">' + __("只填需要补纱的纱线：选分缸号（该纱线有库存的缸），填补纱重量；不填的行签字时自动去掉。同一纱线要补多个缸，点「加一缸」。生产经理签字后补纱发出并扣库存。") + "</div>";
			html += '<div style="display:flex;flex-direction:column;gap:8px;">';
			const counts = {};
			items.forEach((r) => { counts[r.source_issue_item] = (counts[r.source_issue_item] || 0) + 1; });
			const seen = {};
			items.forEach((r, idx) => {
				const filled = Number(r.topup_weight_kg || 0) > 0 || !!r.topup_yarn_record;
				const isExtra = !!seen[r.source_issue_item];
				seen[r.source_issue_item] = true;
				html += '<div class="ytu-line' + (filled ? " ytu-filled" : "") + '">';
				html += '<div class="ytu-line-info"><div class="ytu-line-title">' + esc(r.composition_summary) + (r.color_name ? " · " + esc(r.color_name) : "") + "</div>";
				html += '<div class="ytu-line-sub">' + __("原缸号") + " " + esc(r.dye_lot || "-") + (r.yarn_count ? " · " + esc(r.yarn_count) : "") + " · " + __("原出库") + " " + fmtKg(r.issued_weight_kg) + " KG" + (isExtra ? ' · <span class="yarn-pill amber">' + __("加缸") + "</span>" : "") + "</div></div>";
				if (isDraft) {
					html += '<div class="ytu-inputs">';
					const lots = lotsFor(frm, r);
					let sel = '<select class="form-control ytu-lot" data-ytu-idx="' + idx + '" data-f="topup_yarn_record"' + (lots.length || r.topup_yarn_record ? "" : " disabled") + ">";
					const noSpec = !ytuKey(r.yarn_count);
					sel += '<option value="">' + (lots.length ? __("选分缸号") : noSpec ? __("缺纱支，请人工核对") : __("无库存")) + "</option>";
					let found = false;
					lots.forEach((l) => {
						const on = l.name === r.topup_yarn_record;
						found = found || on;
						sel += '<option value="' + esc(l.name) + '"' + (on ? " selected" : "") + ">" + esc(l.dye_lot || l.name) + " · " + fmtKg(l.current_stock_weight_kg) + "KG</option>";
					});
					if (r.topup_yarn_record && !found) sel += '<option value="' + esc(r.topup_yarn_record) + '" selected>' + esc(r.topup_dye_lot || r.topup_yarn_record) + " · " + __("已无库存") + "</option>";
					sel += "</select>";
					html += '<div><label>' + __("分缸号") + "</label>" + sel + "</div>";
					html += '<div><label>' + __("补纱重量(KG)") + '</label><input type="number" inputmode="decimal" min="0" step="0.01" class="form-control ytu-kg" data-ytu-idx="' + idx + '" data-f="topup_weight_kg" value="' + (Number(r.topup_weight_kg || 0) ? Number(r.topup_weight_kg) : "") + '" placeholder="0"></div>';
					html += isExtra
						? '<div><button type="button" class="btn btn-default btn-sm ytu-mini" data-ytu-del="' + idx + '">' + __("删除") + "</button></div>"
						: '<div><button type="button" class="btn btn-default btn-sm ytu-mini" data-ytu-add="' + idx + '">+ ' + __("加一缸") + "</button></div>";
					html += "</div>";
				} else {
					html += '<div style="text-align:right;"><div class="ytu-line-sub">' + __("分缸号") + ' <span class="ytu-readonly-val">' + esc(r.topup_dye_lot || "-") + "</span>" + (r.topup_shelf_location ? ' <span class="yarn-pill blue">' + esc(r.topup_shelf_location) + "</span>" : "") + "</div>";
					html += '<div class="ytu-line-sub">' + __("补纱") + ' <span class="ytu-readonly-val">' + fmtKg(r.topup_weight_kg) + " KG</span></div></div>";
				}
				html += "</div>";
			});
			html += "</div>";
			const total = items.reduce((s, r) => s + (Number(r.topup_weight_kg) || 0), 0);
			html += '<div class="ytu-total">' + __("补纱总重量") + "：" + fmtKg(total) + " KG</div>";
		}

		// signature progress
		const currentStep = { "草稿": "request", "待生产经理签字": "approve", "在途": "receive" }[status];
		html += '<div class="ytu-steps">';
		STEPS.forEach((s) => {
			const done = !!d[s.sig];
			const cls = done ? " done" : s.key === currentStep ? " current" : "";
			html += '<div class="ytu-step' + cls + '"><div class="ytu-step-label">' + (done ? "✓ " : "") + __(s.label) + "</div>";
			if (done) {
				html += '<div class="ytu-step-name">' + esc(d[s.name] || "") + "</div>";
				html += '<div class="ytu-step-time">' + esc(d[s.on] ? frappe.datetime.str_to_user(d[s.on]) : "") + "</div>";
				html += '<img src="' + esc(d[s.sig]) + '" alt="">';
			} else {
				html += '<div class="ytu-step-time">' + (s.key === currentStep ? __("待签字") : "—") + "</div>";
			}
			html += "</div>";
		});
		html += "</div>";

		if (status === "已取消" && d.cancel_reason) {
			html += '<div style="margin-top:10px;color:#b91c1c;">' + __("取消原因") + "：" + esc(d.cancel_reason) + "</div>";
		}

		html += '<div class="yarn-actions">';
		if (isDraft) {
			html += '<button type="button" class="btn btn-default" data-ytu-act="save">' + __("保存草稿") + "</button>";
			if (hasAnyRole(STEP_ROLES.request)) html += '<button type="button" class="btn btn-success" data-ytu-act="request" ' + (items.length ? "" : "disabled") + ">" + __("业务跟单签字提交") + "</button>";
		} else if (status === "待生产经理签字" && hasAnyRole(STEP_ROLES.approve)) {
			html += '<button type="button" class="btn btn-success" data-ytu-act="approve">' + __("生产经理签字发出 (扣减库存)") + "</button>";
		} else if (status === "在途" && hasAnyRole(STEP_ROLES.receive)) {
			html += '<button type="button" class="btn btn-success" data-ytu-act="receive">' + __("收货人签字签收") + "</button>";
		}
		if (!frm.is_new() && ["草稿", "待生产经理签字"].includes(status) && hasAnyRole(CANCEL_ROLES)) {
			html += '<button type="button" class="btn btn-default" data-ytu-act="cancel">' + __("取消申请") + "</button>";
		}
		html += "</div></div></div>";
		$wrap.html(html);

		$wrap.find("[data-ytu-idx]").on("change", function () {
			const idx = Number($(this).attr("data-ytu-idx"));
			const f = $(this).attr("data-f");
			const row = (frm.doc.items || [])[idx];
			if (!row) return;
			if (f === "topup_yarn_record") {
				const lot = (frm.__ytu_lots || []).find((l) => l.name === $(this).val());
				row.topup_yarn_record = lot ? lot.name : "";
				row.topup_dye_lot = lot ? lot.dye_lot : "";
				row.topup_shelf_location = lot ? lot.shelf_location : "";
				row.topup_stock_weight_kg = lot ? lot.current_stock_weight_kg : 0;
			} else {
				row[f] = Math.max(0, Math.round((parseFloat($(this).val() || "0") || 0) * 100) / 100);
			}
			const $line = $(this).closest(".ytu-line");
			$line.toggleClass("ytu-filled", Number(row.topup_weight_kg || 0) > 0 || !!row.topup_yarn_record);
			$line.find(".ytu-warn").remove();
			if (row.topup_yarn_record && Number(row.topup_weight_kg || 0) > Number(row.topup_stock_weight_kg || 0) + 1e-6) {
				$line.find(".ytu-line-info").append('<div class="ytu-warn">' + __("超过该缸库存") + " " + fmtKg(row.topup_stock_weight_kg) + " KG</div>");
			}
			const total = (frm.doc.items || []).reduce((s, r) => s + (Number(r.topup_weight_kg) || 0), 0);
			$wrap.find(".ytu-total").text(__("补纱总重量") + "：" + fmtKg(total) + " KG");
			frm.dirty();
		});
		$wrap.find("[data-ytu-add]").on("click", function () { addLot(frm, Number($(this).attr("data-ytu-add"))); });
		$wrap.find("[data-ytu-del]").on("click", function () { removeLot(frm, Number($(this).attr("data-ytu-del"))); });
		$wrap.find('[data-ytu-act="save"]').on("click", () => frm.save());
		["request", "approve", "receive"].forEach((step) => $wrap.find('[data-ytu-act="' + step + '"]').on("click", () => signStep(frm, step)));
		$wrap.find('[data-ytu-act="cancel"]').on("click", () => cancelRequest(frm));
	}

	frappe.ui.form.on("Yarn Top-up Request", {
		setup(frm) {
			frm.set_query("yarn_issue", () => ({ filters: { issue_status: ["in", ["待签收", "已签收"]] } }));
		},
		refresh(frm) {
			const locked = (frm.doc.topup_status || "草稿") !== "草稿";
			frm.set_df_property("yarn_issue", "read_only", locked ? 1 : 0);
			frm.set_df_property("request_date", "read_only", locked ? 1 : 0);
			frm.set_df_property("reason", "read_only", locked ? 1 : 0);
			frm.set_df_property("items", "read_only", 1);
			render(frm);
			ensureLots(frm);
		},
		yarn_issue(frm) {
			loadIssueLines(frm);
		},
	});
})();
