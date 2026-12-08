/* QA质检单 / 生产质检单 合并列表 — Desk Page /desk/qc-forms/qa | /desk/qc-forms/production */
(function () {
	if (typeof frappe === "undefined") return;
	frappe.provide("frappe.pages");
	frappe.pages["qc-forms"] = frappe.pages["qc-forms"] || {};

	var chinese = /^zh(?:[-_]|$)/i.test(frappe.boot?.lang || document.documentElement.lang);
	var label = (zh, en) => (chinese ? zh : en);
	var GROUPS = {
		qa: { zh: "QA质检单", en: "QA Inspection Forms" },
		production: { zh: "生产质检单", en: "Production QC Forms" },
	};
	var TYPE_COLORS = {
		initial: "#2563eb", inline: "#0891b2", prefinal: "#d97706", final: "#9333ea",
		knitting_patrol: "#0f766e", linking_patrol: "#7c3aed", label_patrol: "#be123c",
		knitting: "#0f766e", linking: "#7c3aed", finishing: "#b45309", panel: "#2563eb",
		seam: "#0f766e", linking_light: "#ca8a04", wash_sheet: "#0e7490", washing_patrol: "#0891b2",
		button_pull: "#b45309", prefinal_qc: "#4f46e5", prefinal_light: "#9333ea", pressing: "#c2410c",
		recheck: "#e11d48", final_qc: "#059669", packing_tag: "#d97706", nine_point: "#0284c7",
		needle: "#475569", moisture: "#0d9488", special_spot: "#ea580c", special_full: "#c2410c",
	};
	var VERDICT_COLORS = { "接受": "#1e8449", "不接受": "#c0392b", "担保": "#b9770e", "待复": "#b9770e", "待检": "#8a8a8a" };
	var PAGE_LENGTH = 30;

	var CSS = `
.qcf-wrap { padding: 10px 2px 30px; }
.qcf-switch { display: inline-flex; border: 1px solid #d1d8dd; border-radius: 10px; overflow: hidden; margin-bottom: 10px; }
.qcf-switch button { border: 0; background: #fff; padding: 7px 14px; font-size: 13px; font-weight: 600; color: #475569; }
.qcf-switch button[aria-pressed="true"] { background: #1665b8; color: #fff; }
.qcf-bar { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-bottom: 8px; }
.qcf-search { flex: 1 1 220px; min-width: 0; height: 36px; font-size: 14px; }
.qcf-chips { display: flex; flex-wrap: wrap; gap: 6px; }
.qcf-chip { min-height: 32px; padding: 3px 10px; border-radius: 16px; border: 1px solid #d1d5db; background: #f8fafc;
	color: #1f2937; font-size: 12.5px; line-height: 1.25; }
.qcf-chip[aria-pressed="true"] { background: #e8f3fe; color: #14599f; border-color: #a4cbf0; font-weight: 700; }
.qcf-chip .qcf-n { margin-left: 4px; font-size: 11px; opacity: .75; font-weight: 600; }
.qcf-chip .qcf-dot { display: inline-block; width: 7px; height: 7px; border-radius: 50%; margin-right: 5px; vertical-align: 1px; }
.qcf-types { margin: 4px 0 10px; padding: 8px; background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 12px; }
.qcf-summary { font-size: 12.5px; color: #64748b; margin: 4px 2px 8px; }
.qcf-list { display: flex; flex-direction: column; gap: 8px; }
.qcf-row { display: grid; grid-template-columns: 150px 170px 92px minmax(0, 1fr) minmax(0, 1fr) 70px 110px 64px;
	align-items: center; gap: 10px; padding: 10px 12px; background: #fff; border: 1px solid #e2e8f0;
	border-left: 4px solid var(--qcf-c); border-radius: 10px; cursor: pointer; text-align: left; width: 100%;
	font-size: 13px; color: #1e293b; box-shadow: 0 1px 2px rgba(15, 23, 42, .04); }
.qcf-row:hover { border-color: #94a3b8; border-left-color: var(--qcf-c); }
.qcf-row > * { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.qcf-type { font-weight: 700; color: var(--qcf-c); }
.qcf-name { font-weight: 700; font-variant-numeric: tabular-nums; }
.qcf-date, .qcf-qc { color: #64748b; font-variant-numeric: tabular-nums; }
.qcf-style { font-weight: 600; }
.qcf-cust { color: #475569; }
.qcf-status { justify-self: end; }
.qcf-pill { display: inline-block; padding: 1px 8px; border-radius: 10px; font-size: 11.5px; font-weight: 700; }
.qcf-pill.draft { background: #fef2f2; color: #c0392b; border: 1px solid #fecaca; }
.qcf-pill.unsigned { background: #fff7ed; color: #b45309; border: 1px solid #fed7aa; }
.qcf-pill.signed { background: #ecfdf5; color: #1e8449; border: 1px solid #a7f3d0; }
.qcf-chip.qcf-pick { border-style: dashed; }
.qcf-chip.qcf-pick[aria-pressed="true"] { border-style: solid; }
.qcf-opt-note { font-size: 12px; color: #64748b; margin-bottom: 8px; }
.qcf-opts { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 8px; }
.qcf-opts > .qcf-opt { min-width: 120px; min-height: 48px; text-align: start; white-space: normal; }
.qcf-opts-groups > .qcf-opt { min-width: 64px; text-align: center; }
.qcf-opt-title { font-weight: 700; font-size: 14px; }
.qcf-opt-sub { font-size: 11px; opacity: .8; }
@media (max-width: 767px) {
	.qcf-opts { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); }
	.qcf-opts-groups { grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 6px; }
	.qcf-opts > .qcf-opt, .qcf-opts-groups > .qcf-opt { min-width: 0; padding: 6px 4px; }
}
.qcf-empty { padding: 30px 10px; text-align: center; color: #94a3b8; }
.qcf-more { margin: 12px auto 0; display: block; }
@media (max-width: 991px) {
	.qcf-row { grid-template-columns: auto minmax(0, 1fr) auto; grid-template-areas:
		"type type status" "name name date" "style cust verdict" "qc qc qc"; gap: 4px 8px; padding: 9px 11px; }
	.qcf-type { grid-area: type; font-size: 12.5px; }
	.qcf-name { grid-area: name; font-size: 12.5px; }
	.qcf-date { grid-area: date; justify-self: end; font-size: 11.5px; }
	.qcf-style { grid-area: style; font-size: 12.5px; max-width: 150px; }
	.qcf-cust { grid-area: cust; font-size: 12px; }
	.qcf-verdict { grid-area: verdict; justify-self: end; font-size: 12px; }
	.qcf-qc { grid-area: qc; font-size: 11.5px; }
	.qcf-status { grid-area: status; }
	.qcf-chip { font-size: 12px; padding: 3px 9px; }
	.qcf-types { flex-wrap: nowrap; overflow-x: auto; -webkit-overflow-scrolling: touch; scrollbar-width: none; }
	.qcf-types .qcf-chip { flex: 0 0 auto; white-space: nowrap; }
}
`;

	function esc(v) {
		return frappe.utils.escape_html(v == null ? "" : String(v));
	}

	function groupFromRoute() {
		var r = frappe.get_route() || [];
		return GROUPS[r[1]] ? r[1] : "qa";
	}

	function setPick($btn, title, value) {
		$btn.attr("aria-pressed", String(!!value)).empty()
			.append(document.createTextNode(value ? title + "：" + value : title + " ▾"));
	}

	function optionDialog(title, note, options, current, onPick, extraClass) {
		var d = new frappe.ui.Dialog({ title: title, fields: [{ fieldtype: "HTML", fieldname: "body" }] });
		d.$wrapper.one("hidden.bs.modal", function () { d.$wrapper.remove(); });
		var $body = d.fields_dict.body.$wrapper;
		if (note) $('<div class="qcf-opt-note"></div>').text(note).appendTo($body);
		options.forEach(function (rowOrOpts, i) {
			// 第一行是「全部」，不套组别网格样式
			var $box = $('<div class="qcf-opts"></div>').addClass(i > 0 ? extraClass || "" : "").appendTo($body);
			rowOrOpts.forEach(function (o) {
				var on = o.value === current;
				var $b = $('<button type="button" class="btn qcf-opt"></button>').addClass(on ? "btn-primary" : "btn-default");
				$('<div class="qcf-opt-title"></div>').text(o.title + (on ? " ✓" : "")).css("color", on ? "" : o.color || "").appendTo($b);
				if (o.sub) $('<div class="qcf-opt-sub"></div>').text(o.sub).appendTo($b);
				$b.on("click", function () { d.hide(); onPick(o.value); }).appendTo($box);
			});
		});
		d.show();
		return d;
	}

	function QcForms(wrapper, page) {
		this.page = page;
		this.$body = $('<div class="qcf-wrap"></div>').appendTo(page.main);
		this.state = {
			group: "qa", types: [], period: "all", from_date: "", to_date: "", status: "", search: "",
			verdict: "", work_group: "", inspector: "", inspector_label: "", start: 0,
		};
		this.rows = [];
		this.seq = 0;
		this.build();
	}

	QcForms.prototype.build = function () {
		var me = this;
		if (!document.getElementById("qcf-css")) $("<style id='qcf-css'>").html(CSS).appendTo("head");
		var $switch = $('<div class="qcf-switch" role="group"></div>').appendTo(this.$body);
		Object.keys(GROUPS).forEach(function (g) {
			$('<button type="button"></button>').attr("data-group", g).text(label(GROUPS[g].zh, GROUPS[g].en))
				.on("click", function () { frappe.set_route("qc-forms", g); }).appendTo($switch);
		});
		this.$switch = $switch;

		var $bar = $('<div class="qcf-bar"></div>').appendTo(this.$body);
		this.$search = $('<input type="search" class="form-control qcf-search">')
			.attr("placeholder", label("搜索款号 / 单号 / 客户", "Search style / no. / customer")).appendTo($bar);
		var timer = null;
		this.$search.on("input", function () {
			clearTimeout(timer);
			timer = setTimeout(function () { me.state.search = me.$search.val().trim(); me.reload(); }, 350);
		});

		this.$periods = this.chipGroup([
			["all", label("全部日期", "All dates")], ["today", label("今天", "Today")],
			["week", label("本周", "This week")], ["month", label("本月", "This month")],
		], "period");
		this.$statuses = this.chipGroup([
			["", label("全部状态", "All status")], ["draft", label("草稿", "Draft")],
			["unsigned", label("未签名", "Unsigned")], ["signed", label("已签名", "Signed")],
		], "status");
		this.$range = $('<button type="button" class="qcf-chip qcf-pick"></button>')
			.on("click", function () { me.pickRange(); }).appendTo(this.$periods);
		this.$inspector = $('<button type="button" class="qcf-chip qcf-pick"></button>')
			.on("click", function () { me.pickInspector(); }).appendTo(this.$statuses);
		this.$verdict = $('<button type="button" class="qcf-chip qcf-pick"></button>')
			.on("click", function () { me.pickVerdict(); }).appendTo(this.$statuses);
		this.$group = $('<button type="button" class="qcf-chip qcf-pick"></button>')
			.on("click", function () { me.pickGroup(); }).appendTo(this.$statuses);
		$('<div class="qcf-bar"></div>').append(this.$periods).appendTo(this.$body);
		$('<div class="qcf-bar"></div>').append(this.$statuses).appendTo(this.$body);

		this.$types = $('<div class="qcf-types qcf-chips"></div>').appendTo(this.$body);
		this.$summary = $('<div class="qcf-summary"></div>').appendTo(this.$body);
		this.$list = $('<div class="qcf-list"></div>').appendTo(this.$body);
		this.$more = $('<button type="button" class="btn btn-default btn-sm qcf-more"></button>')
			.text(label("加载更多", "Load more")).hide().appendTo(this.$body)
			.on("click", function () { me.load(true); });
	};

	QcForms.prototype.chipGroup = function (options, key) {
		var me = this;
		var $box = $('<div class="qcf-chips"></div>');
		options.forEach(function ([value, text]) {
			$('<button type="button" class="qcf-chip"></button>').attr("data-value", value).text(text)
				.on("click", function () {
					me.state[key] = value;
					if (key === "period") { me.state.from_date = ""; me.state.to_date = ""; }
					me.reload();
				}).appendTo($box);
		});
		return $box;
	};

	QcForms.prototype.show = function () {
		var group = groupFromRoute();
		// 质量主页卡片可以带 route_options.types 直接选好类型（如「查片报告」卡 → types: "panel"）
		var preset = frappe.route_options && frappe.route_options.types;
		if (preset) frappe.route_options = null;
		if (group !== this.state.group || !this.loaded || preset) {
			this.state.group = group;
			this.state.types = preset ? String(preset).split(",").filter(Boolean) : [];
			this.loaded = true;
		}
		this.page.set_title(label(GROUPS[group].zh, GROUPS[group].en));
		this.reload();
	};

	QcForms.prototype.syncChips = function () {
		var s = this.state;
		this.$switch.find("button").each(function () { $(this).attr("aria-pressed", String($(this).data("group") === s.group)); });
		this.$periods.find(".qcf-chip:not(.qcf-pick)").each(function () { $(this).attr("aria-pressed", String(String($(this).data("value")) === s.period)); });
		this.$statuses.find(".qcf-chip:not(.qcf-pick)").each(function () { $(this).attr("aria-pressed", String(String($(this).data("value") || "") === s.status)); });
		var rangeOn = s.period === "custom";
		var fmt = function (d) { return d ? frappe.datetime.str_to_user(d) : "…"; };
		setPick(this.$range, label("日期范围", "Date range"), rangeOn ? fmt(s.from_date) + " ~ " + fmt(s.to_date) : "");
		setPick(this.$inspector, label("验货QC", "QC"), s.inspector ? s.inspector_label || s.inspector : "");
		setPick(this.$verdict, label("通过状态", "Result"), s.verdict);
		setPick(this.$group, label("组别", "Group"), s.work_group);
	};

	QcForms.prototype.renderTypes = function (types) {
		var me = this;
		var picked = this.state.types;
		var allN = types.reduce(function (sum, t) { return sum + (t.n || 0); }, 0);
		this.$types.empty();
		$('<button type="button" class="qcf-chip"></button>')
			.attr("aria-pressed", String(!picked.length))
			.append(document.createTextNode(label("全部类型", "All types")), $('<span class="qcf-n"></span>').text(allN))
			.on("click", function () { me.state.types = []; me.reload(); })
			.appendTo(this.$types);
		types.forEach(function (t) {
			var on = picked.includes(t.key);
			$('<button type="button" class="qcf-chip"></button>')
				.attr("aria-pressed", String(on))
				.append($('<span class="qcf-dot"></span>').css("background", TYPE_COLORS[t.key] || "#64748b"),
					document.createTextNode(label(t.zh, t.en)), $('<span class="qcf-n"></span>').text(t.n || 0))
				.on("click", function () {
					me.state.types = on ? picked.filter(function (k) { return k !== t.key; }) : picked.concat([t.key]);
					me.reload();
				})
				.appendTo(me.$types);
		});
	};

	QcForms.prototype.rowHtml = function (r) {
		var status = r.docstatus === 0 ? ["draft", label("草稿", "Draft")]
			: r.signed ? ["signed", label("已签", "Signed")] : ["unsigned", label("未签", "Unsigned")];
		var vc = VERDICT_COLORS[r.verdict] || "#8a8a8a";
		var inspector = r.inspector && r.inspector.includes("@") ? frappe.user.full_name(r.inspector) : r.inspector;
		return '<button type="button" class="qcf-row" style="--qcf-c:' + (TYPE_COLORS[r.type] || "#64748b") + '"' +
			' data-doctype="' + esc(r.doctype) + '" data-name="' + esc(r.name) + '">' +
			'<span class="qcf-type">' + esc(label(r.type_zh, r.type_en)) + "</span>" +
			'<span class="qcf-name">' + esc(r.name) + "</span>" +
			'<span class="qcf-date">' + esc(r.report_date ? frappe.datetime.str_to_user(r.report_date) : "") + "</span>" +
			'<span class="qcf-style">' + esc(r.customer_style) + "</span>" +
			'<span class="qcf-cust">' + esc(r.customer) + "</span>" +
			'<span class="qcf-verdict" style="color:' + vc + ';font-weight:600">' + esc(r.verdict) + "</span>" +
			'<span class="qcf-qc">' + esc([inspector, r.work_group ? label("组别 ", "Group ") + r.work_group : ""].filter(Boolean).join(" · ")) + "</span>" +
			'<span class="qcf-status"><span class="qcf-pill ' + status[0] + '">' + esc(status[1]) + "</span></span>" +
			"</button>";
	};

	QcForms.prototype.pickRange = function () {
		var me = this;
		var s = this.state;
		var d = new frappe.ui.Dialog({
			title: label("日期范围", "Date range"),
			fields: [
				{ fieldtype: "Date", fieldname: "from_date", label: label("开始日期", "From"), default: s.from_date || frappe.datetime.month_start() },
				{ fieldtype: "Column Break" },
				{ fieldtype: "Date", fieldname: "to_date", label: label("结束日期", "To"), default: s.to_date || frappe.datetime.get_today() },
			],
			primary_action_label: label("确定", "Apply"),
			primary_action: function (v) {
				d.hide();
				s.from_date = v.from_date || "";
				s.to_date = v.to_date || "";
				s.period = s.from_date || s.to_date ? "custom" : "all";
				me.reload();
			},
			secondary_action_label: label("清除", "Clear"),
			secondary_action: function () {
				d.hide();
				s.from_date = s.to_date = "";
				if (s.period === "custom") s.period = "all";
				me.reload();
			},
		});
		d.$wrapper.one("hidden.bs.modal", function () { d.$wrapper.remove(); });
		d.show();
	};

	QcForms.prototype.filterOptions = function () {
		var s = this.state;
		return frappe.xcall("knitwear_qc.qc_form_list.get_qc_form_filter_options", {
			group: s.group, period: s.period, from_date: s.from_date, to_date: s.to_date,
		});
	};

	QcForms.prototype.pickInspector = function () {
		var me = this;
		this.filterOptions().then(function (res) {
			// value = 筛选键（user:<账号> / name:<查货QC原值>），title 只做显示
			var titles = {};
			var opts = [{ value: "", title: label("全部QC", "All QC") }].concat((res.inspectors || []).map(function (r) {
				var value = r.value || r.label;
				titles[value] = r.label;
				return { value: value, title: r.label, sub: r.n + label(" 张", " forms") };
			}));
			optionDialog(label("验货QC", "QC inspector"), label("所选日期内的单据张数", "Forms in the selected dates"),
				[opts], me.state.inspector, function (v) {
					me.state.inspector = v;
					me.state.inspector_label = titles[v] || "";
					me.reload();
				});
		});
	};

	QcForms.prototype.pickVerdict = function () {
		var me = this;
		var opts = [{ value: "", title: label("全部", "All") }].concat(["接受", "不接受", "待复", "担保", "待检"].map(function (v) {
			return { value: v, title: v, color: VERDICT_COLORS[v] };
		}));
		optionDialog(label("通过状态", "Result"), label("担保、待检只有质检单有", "担保 / 待检 exist on Quality Inspection only"),
			[opts], this.state.verdict, function (v) { me.state.verdict = v; me.reload(); });
	};

	QcForms.prototype.pickGroup = function () {
		var me = this;
		this.filterOptions().then(function (res) {
			var counts = res.work_group_counts || {};
			var rows = [[{ value: "", title: label("全部组别", "All groups") }]].concat((res.work_group_rows || []).map(function (row) {
				return row.map(function (g) { return { value: g, title: g, sub: counts[g] ? String(counts[g]) : "" }; });
			}));
			optionDialog(label("组别", "Group"), label("只有质检单和特殊工序报告有组别，选了组别只显示这些单据", "Only Quality Inspection and special-process reports have a group"),
				rows, me.state.work_group, function (v) { me.state.work_group = v; me.reload(); }, "qcf-opts-groups");
		});
	};

	QcForms.prototype.reload = function () {
		this.state.start = 0;
		this.rows = [];
		this.syncChips();
		this.load(false);
	};

	// 只选了一个类型、且它是巡检报告时，右上角显示「新建 <类型>」（质检单类型走「开始验货」）
	QcForms.prototype.syncNewButton = function (types) {
		var picked = this.state.types;
		var t = picked.length === 1 && types.find(function (x) { return x.key === picked[0]; });
		var dt = t && t.new_doctype;
		if (dt === this.newDoctype) return;
		this.newDoctype = dt;
		this.page.clear_primary_action();
		if (dt) this.page.set_primary_action(label("新建" + t.zh, "New " + t.en), function () { frappe.new_doc(dt); }, "add");
	};

	QcForms.prototype.load = function (more) {
		var me = this;
		var seq = ++this.seq;
		var s = this.state;
		if (more) s.start = this.rows.length;
		if (!more) this.$list.html('<div class="qcf-empty">' + esc(label("加载中…", "Loading…")) + "</div>");
		frappe.xcall("knitwear_qc.qc_form_list.get_qc_form_list", {
			group: s.group, types: JSON.stringify(s.types), period: s.period, status: s.status,
			from_date: s.from_date, to_date: s.to_date, verdict: s.verdict, work_group: s.work_group, inspector: s.inspector,
			search: s.search, start: s.start, page_length: PAGE_LENGTH,
		}).then(function (res) {
			if (seq !== me.seq) return;
			me.renderTypes(res.types || []);
			me.syncNewButton(res.types || []);
			me.rows = me.rows.concat(res.rows || []);
			me.$summary.text(label("共 " + res.total + " 张，显示 " + me.rows.length + " 张",
				res.total + " forms, showing " + me.rows.length));
			if (!me.rows.length) {
				me.$list.html('<div class="qcf-empty">' + esc(label("没有单据", "No forms")) + "</div>");
			} else {
				me.$list.html(me.rows.map(function (r) { return me.rowHtml(r); }).join(""));
				me.$list.find(".qcf-row").on("click", function () {
					frappe.set_route("Form", $(this).attr("data-doctype"), $(this).attr("data-name"));
				});
			}
			me.$more.toggle(!!res.has_more);
		}).catch(function () {
			if (seq === me.seq) me.$list.html('<div class="qcf-empty">' + esc(label("加载失败", "Failed to load")) + "</div>");
		});
	};

	frappe.pages["qc-forms"].on_page_load = function (wrapper) {
		var page = frappe.ui.make_app_page({ parent: wrapper, title: label("质检单列表", "QC Forms"), single_column: true });
		wrapper.qc_forms = new QcForms(wrapper, page);
	};

	frappe.pages["qc-forms"].on_page_show = function (wrapper) {
		if (wrapper.qc_forms) wrapper.qc_forms.show();
	};
})();
