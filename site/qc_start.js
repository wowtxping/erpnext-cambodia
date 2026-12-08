/* QC quick-start: click the workspace tile, search a style, pick the stage. */
(function () {
	if (window.frappe && frappe.qc_start_installed) return;
	if (typeof frappe === "undefined") return;
	frappe.qc_start_installed = true;

	frappe.provide("frappe.qc");

	var STAGES = [
		["织机 Knitting", "织片下机检查"],
		["缝盘 Linking", "缝盘 / 套口检查"],
		["后整 Finishing", "后整 / 整理检查"],
		["首件 Initial", "首件检验"],
		["中期 In-line", "生产中期"],
		["预尾期 Prefinal", "出货前预检"],
		["尾期 Final", "尾期 / 出货前"]
	];

	function inject_draft_css() {
		if (document.getElementById("qc-draft-card-css")) return;
		$('<style id="qc-draft-card-css">').html(
			".qc-draft-list{background:#f4f6f8;padding:8px;border-radius:8px;margin-bottom:10px}" +
			".qc-draft-head{display:flex;align-items:center;justify-content:space-between;margin-bottom:6px;font-size:12px;font-weight:600;color:#475569}" +
			".qc-draft-card{background:#fff;border:1px solid #e2e8f0;border-radius:10px;padding:9px 11px;margin-bottom:7px;box-shadow:0 1px 2px rgba(15,23,42,0.04);cursor:pointer}" +
			".qc-draft-card:last-of-type{margin-bottom:0}" +
			".qc-draft-card:hover{border-color:#94a3b8}" +
			".qc-draft-grid{display:grid;grid-template-columns:auto auto minmax(0,1fr) auto;align-items:center;gap:5px 6px;width:100%;min-width:0}" +
			".qc-draft-name{grid-row:1;grid-column:1/3;font-size:12.5px;font-weight:700;line-height:1.25;color:#111827;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}" +
			".qc-draft-inspector{grid-row:1;grid-column:3;font-size:11.5px;color:#475569;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}" +
			".qc-draft-docstatus{grid-row:1;grid-column:4;justify-self:end;display:inline-flex;align-items:center}" +
			".qc-draft-style{grid-row:2;grid-column:1;max-width:125px;font-size:12px;font-weight:600;color:#1e293b;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}" +
			".qc-draft-customer{grid-row:2;grid-column:2/4;font-size:12px;color:#475569;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}" +
			".qc-draft-rstatus{grid-row:2;grid-column:4;justify-self:end;display:inline-flex;align-items:center;font-size:11.5px;white-space:nowrap}" +
			".qc-draft-dt{grid-row:3;grid-column:1;font-size:11px;color:#64748b;white-space:nowrap;font-variant-numeric:tabular-nums}" +
			".qc-draft-stage{grid-row:3;grid-column:2/4;font-size:11.5px;color:#475569;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}" +
			".qc-draft-sign{grid-row:3;grid-column:4;justify-self:end;display:inline-flex;align-items:center;font-size:11px;white-space:nowrap}" +
			".qc-draft-list .qc-sign-badge{display:inline-block;padding:1px 7px;border-radius:10px;font-size:11px;font-weight:600}" +
			".qc-draft-list .qc-sign-badge.ok{background:#ecfdf5;border:1px solid #a7f3d0;color:#1e8449}" +
			".qc-draft-list .qc-sign-badge.no{background:#fef2f2;border:1px solid #fecaca;color:#c0392b}" +
			".qc-draft-pager{display:flex;align-items:center;justify-content:space-between;margin-top:8px;font-size:12px;color:#475569}"
		).appendTo("head");
	}

	function esc(v) {
		return frappe.utils.escape_html(v == null ? "" : String(v));
	}

	function fmt_dt(raw) {
		if (!raw) return "";
		var txt = frappe.datetime.str_to_user(raw) || "";
		return txt.replace(/(:\d{2}):\d{2}$/, "$1");
	}

	function fmt_rstatus(val) {
		if (!val) return "";
		var colors = { "接受": "#1e8449", "不接受": "#c0392b", "担保": "#b9770e", "待复": "#b9770e", "待检": "#8a8a8a" };
		var c = colors[val] || "#8a8a8a";
		return '<span style="color:' + c + ';font-size:12px;line-height:1;margin-right:3px">\u25cf</span>' +
			'<span style="color:' + c + ';font-weight:600">' + esc(val) + "</span>";
	}

	function render_draft_card(doc) {
		var signed = !!doc.supervisor_signature;
		var sign_html = '<span class="qc-sign-badge ' + (signed ? "ok" : "no") + '">' + (signed ? "已签" : "未签") + "</span>";
		return '<div class="qc-draft-card" data-name="' + esc(doc.name) + '"><div class="qc-draft-grid">' +
			'<div class="qc-draft-name">' + esc(doc.name) + "</div>" +
			'<div class="qc-draft-inspector">' + esc(doc.qc_inspector || "") + "</div>" +
			'<div class="qc-draft-docstatus"><span class="indicator-pill red no-margin"><span>' + __("草稿") + "</span></span></div>" +
			'<div class="qc-draft-style">' + esc(doc.customer_style || "") + "</div>" +
			'<div class="qc-draft-customer">' + esc(doc.customer || "") + "</div>" +
			'<div class="qc-draft-rstatus">' + fmt_rstatus(doc.report_status) + "</div>" +
			'<div class="qc-draft-dt">' + esc(fmt_dt(doc.inspection_datetime || doc.creation)) + "</div>" +
			'<div class="qc-draft-stage">' + esc(doc.inspection_stage || "") + "</div>" +
			'<div class="qc-draft-sign">' + sign_html + "</div>" +
			"</div></div>";
	}

	frappe.qc.open_start = function () {
		inject_draft_css();
		var d = new frappe.ui.Dialog({
			title: __("开始验货 Start Inspection"),
			size: "large",
			fields: [{ fieldtype: "HTML", fieldname: "body" }]
		});
		var $w = d.fields_dict.body.$wrapper;
		$w.html(
			'<div style="padding:2px">' +
			'<div class="qc-drafts-wrap" style="display:none"></div>' +
			'<input type="search" class="form-control qc-po-search" ' +
			'placeholder="搜索款号 / 生产单号 · Search style or order" ' +
			'style="height:44px;font-size:16px;margin-bottom:10px">' +
			'<div class="qc-po-results" style="max-height:320px;overflow:auto"></div>' +
			'<div class="qc-po-stages" style="margin-top:10px"></div>' +
			"</div>"
		);

		var $drafts = $w.find(".qc-drafts-wrap");
		var $stages = $w.find(".qc-po-stages");
		var current = null, page_idx = 0, draft_req_seq = 0, creating_qi = false;

		function load_drafts(p) {
			var req_id = ++draft_req_seq;
			frappe.xcall("frappe.client.get_list", {
				doctype: "Quality Inspection",
				fields: ["name", "qc_inspector", "customer_style", "customer", "report_status",
					"inspection_datetime", "creation", "inspection_stage", "supervisor_signature"],
				filters: { docstatus: 0 },
				or_filters: [
					["Quality Inspection", "owner", "=", frappe.session.user],
					["Quality Inspection", "inspected_by", "=", frappe.session.user]
				],
				order_by: "modified desc",
				limit_start: p * 5,
				limit_page_length: 6
			}).then(function (rows) {
				if (req_id !== draft_req_seq) return;
				page_idx = p;
				rows = rows || [];
				var has_next = rows.length > 5;
				var items = rows.slice(0, 5);
				if (!items.length && p === 0) {
					$drafts.empty().hide();
					return;
				}
				var html = '<div class="qc-draft-list"><div class="qc-draft-head"><span>' +
					__("未提交草稿（点击继续）") + "</span></div>" +
					items.map(render_draft_card).join("");
				if (p > 0 || has_next) {
					html += '<div class="qc-draft-pager">' +
						'<button type="button" class="btn btn-xs btn-default qc-draft-prev"' + (p === 0 ? " disabled" : "") + ">" + __("上一页") + "</button>" +
						'<span>' + __("第 ") + (p + 1) + __(" 页") + "</span>" +
						'<button type="button" class="btn btn-xs btn-default qc-draft-next"' + (!has_next ? " disabled" : "") + ">" + __("下一页") + "</button>" +
						"</div>";
				}
				html += "</div>";
				$drafts.html(html).show();
			}).catch(function () {
				if (req_id !== draft_req_seq) return;
			});
		}

		$drafts.on("click", ".qc-draft-card", function () {
			var name = $(this).attr("data-name");
			d.hide();
			if (name) frappe.set_route("Form", "Quality Inspection", name);
		});
		$drafts.on("click", ".qc-draft-prev", function () { if (page_idx > 0) load_drafts(page_idx - 1); });
		$drafts.on("click", ".qc-draft-next", function () { load_drafts(page_idx + 1); });
		load_drafts(0);

		function show_stages(po, style) {
			current = po;
			$stages.html('<div style="margin:6px 0;color:#666">' +
				__("生产单") + ": <b>" + esc(po) + "</b> " + (style ? "· " + esc(style) : "") + "</div>");
			frappe.call({
				method: "qc_build",
				args: { production_order: po, mode: "summary" },
				callback: function (r) {
					if (current !== po) return;
					var counts = ((r.message && r.message.qc) || {}).counts || {};
					var html = STAGES.map(function (s) {
						return '<button class="btn btn-default qc-stage" data-stage="' + s[0] + '"' +
							' style="width:100%;min-width:0;min-height:72px;margin:0;padding:8px 10px;text-align:left;font-size:15px;white-space:normal;display:flex;flex-direction:column;justify-content:center;box-sizing:border-box">' +
							'<div style="font-weight:600;line-height:1.25">' + s[0] + "</div>" +
							'<div style="font-size:12px;color:#777;margin-top:3px;line-height:1.25">' + s[1] + " · " +
							__("已开") + " " + (counts[s[0]] || 0) + "</div></button>";
					}).join("");
					$stages.append('<div class="qc-stage-grid" style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px">' + html + "</div>");
				}
			});
		}

		$stages.on("click", ".qc-stage", function () {
			if (creating_qi) return;
			var stage = $(this).attr("data-stage");
			if (!current) return;
			creating_qi = true;
			$stages.find(".qc-stage").prop("disabled", true);
			d.hide();
			frappe.call({
				method: "qc_build",
				args: { production_order: current, mode: "create", stage: stage },
				freeze: true,
				callback: function (r) {
					creating_qi = false;
					var qc = (r.message && r.message.qc) || {};
					if (qc.name) frappe.set_route("Form", "Quality Inspection", qc.name);
					else frappe.msgprint(qc.message || __("无法创建质检单"));
				},
				error: function () {
					creating_qi = false;
					$stages.find(".qc-stage").prop("disabled", false);
				}
			});
		});

		frappe.qc.bind_production_order_picker(d, function (order) {
			$stages.empty();
			show_stages(order.name, order.style_no);
		}, function () {
			current = null;
			$stages.empty();
		});
		d.$wrapper.one("hidden.bs.modal", function () { d.$wrapper.remove(); });
		d.show();
	};

	// capture-phase handler beats the workspace widget's own click handler
	document.addEventListener("click", function (e) {
		var box = e.target.closest && e.target.closest(".shortcut-widget-box");
		if (!box) return;
		var txt = box.innerText || "";
		if (txt.indexOf("开始验货") === -1 && txt.indexOf("Start Inspection") === -1) return;
		e.preventDefault();
		e.stopPropagation();
		frappe.qc.open_start();
	}, true);
})();


/* Land every user with a default workspace on that workspace when the app opens,
   no matter which entry URL was used (/desk, /desk/home, home-screen icon, or sidebar Home). */
(function () {
	if (window.frappe && frappe.qc_ws_redirect_installed) return;
	if (typeof frappe !== "undefined") frappe.qc_ws_redirect_installed = true;
	var REDIRECT_GUARD_KEY = "cx_ws_redirect_guard";
	function getDefaultWsSlug(ws) {
		var raw = (frappe.router && frappe.router.slug)
			? frappe.router.slug(ws.name)
			: ws.name.toLowerCase().replace(/\s+/g, "-");
		return encodeURIComponent(raw);
	}
	function canAttemptRedirect(targetSlug) {
		try {
			if (!window.sessionStorage) return true;
			var raw = window.sessionStorage.getItem(REDIRECT_GUARD_KEY);
			if (!raw) return true;
			var parsed = JSON.parse(raw);
			if (parsed && parsed.slug === targetSlug && (Date.now() - Number(parsed.ts || 0)) < 30000) {
				return false;
			}
		} catch (e) {}
		return true;
	}
	function markRedirectAttempt(targetSlug) {
		try {
			if (window.sessionStorage) {
				window.sessionStorage.setItem(REDIRECT_GUARD_KEY, JSON.stringify({ slug: targetSlug, ts: Date.now() }));
			}
		} catch (e) {}
	}
	function check() {
		if (!window.frappe || !frappe.boot) return;
		try {
			var ws = frappe.boot.user && frappe.boot.user.default_workspace;
			if (!ws || !ws.name || ws.name === "Home") return;
			var r = frappe.get_route() || [];
			if (r[0] === "Workspaces" && r[1] === ws.name) {
				try { if (window.sessionStorage) window.sessionStorage.removeItem(REDIRECT_GUARD_KEY); } catch (e) {}
				return;
			}
			var at_root = !r[0];
			var on_generic_home = r[0] === "Workspaces" && r[1] === "Home";
			var on_replaced_quality = ws.name === "缝盘主管" && r[0] === "Workspaces" && r[1] === "Quality";
			if (!at_root && !on_generic_home && !on_replaced_quality) return;
			var slug = getDefaultWsSlug(ws);
			if (!canAttemptRedirect(slug)) return;
			markRedirectAttempt(slug);
			window.location.replace("/desk/" + slug);
		} catch (e) {}
	}
	document.addEventListener("click", function (e) {
		if (!window.frappe || !frappe.boot) return;
		var ws = frappe.boot.user && frappe.boot.user.default_workspace;
		if (!ws || ws.name !== "缝盘主管") return;
		var link = e.target.closest && e.target.closest("a[href]");
		if (!link) return;
		var href = link.getAttribute("href") || "";
		if (href === "/desk/home" || href === "/desk/quality" || href === "/app/home" || href === "/app/quality") {
			e.preventDefault();
			e.stopPropagation();
			window.location.assign("/desk/" + getDefaultWsSlug(ws));
		}
	}, true);
	$(document).on("app_ready", function () { setTimeout(check, 400); });
	$(document).on("page-change", function () { setTimeout(check, 60); });
})();
