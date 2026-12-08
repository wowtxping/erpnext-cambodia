(function () {
	"use strict";

	const DEPARTMENTS = ["织机", "查片", "缝挑", "洗水", "车唛", "烫衣", "查补", "包装"];

	function injectListStyles() {
		if (!document.getElementById("co-list-css")) {
			$("<style id='co-list-css'>").html(`
.co-list .co-quick-filters {
	display: flex; flex-wrap: wrap; align-items: center; gap: 6px; padding: 8px 12px;
	background: var(--fg-color, #fff); border-bottom: 1px solid var(--border-color, #e2e8f0);
	font-size: 12.5px;
}
.co-list .co-qf-title { color: #5c6873; font-weight: 600; margin-right: 2px; }
.co-list .co-qf-chip {
	display: inline-flex; align-items: center; gap: 4px; padding: 4px 10px;
	border-radius: 14px; font-size: 12px; font-weight: 600; background: #f8fafc;
	color: #334155; border: 1px solid #cbd5e1; line-height: 1.3; cursor: pointer;
}
.co-list .co-qf-chip.active { background: #1d4ed8; color: #fff; border-color: #1d4ed8; }
.co-list .co-qf-chip.active-warn { background: #b45309; color: #fff; border-color: #b45309; }
.co-list .co-qf-chip.active-danger { background: #b91c1c; color: #fff; border-color: #b91c1c; }
.co-list .co-qf-chip.active-success { background: #15803d; color: #fff; border-color: #15803d; }

.co-progress-pill {
	display: inline-flex; align-items: center; padding: 2px 8px; border-radius: 999px;
	font-size: 11.5px; font-weight: 700; white-space: nowrap;
}
.co-progress-pill.draft { background: #fef3c7; color: #b45309; border: 1px solid #fcd34d; }
.co-progress-pill.pending { background: #dbeafe; color: #1d4ed8; border: 1px solid #93c5fd; }
.co-progress-pill.returned { background: #fee2e2; color: #b91c1c; border: 1px solid #fca5a5; }
.co-progress-pill.approval { background: #f3e8ff; color: #7e22ce; border: 1px solid #d8b4fe; }
.co-progress-pill.done { background: #dcfce7; color: #15803d; border: 1px solid #86efac; }

@media (max-width: 767px) {
	.co-list .co-quick-filters { padding: 7px 9px; gap: 5px; }
	.co-list .co-qf-chip { padding: 4px 9px; font-size: 11.5px; }
	.co-list .list-row-head { display: none !important; }
	.co-list .frappe-list .result { background: #f4f6f8; padding: 6px 8px; }
	.co-list .list-row-container { border: none !important; background: transparent !important; margin-bottom: 8px; }
	.co-list .list-row {
		display: block !important; height: auto !important; min-height: 0 !important;
		padding: 10px 11px !important; border: 1px solid #e2e8f0 !important;
		border-radius: 10px !important; background: #fff !important;
		box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04) !important;
	}
	.co-list .list-row .level-left {
		display: grid !important;
		grid-template-columns: auto minmax(0, 1fr) auto !important;
		align-items: center !important;
		gap: 5px 5px !important;
		width: 100% !important;
		min-width: 0 !important;
	}
	.co-list .list-row .level-right { display: none !important; }
	.co-list .list-row .level-left .mobile-layout { display: contents !important; }
	.co-list .list-row .level-left .mobile-layout::after { content: none !important; display: none !important; }
	.co-list .list-row .list-row-col,
	.co-list .list-row .list-row-col[data-fieldname] {
		display: none !important; margin: 0 !important; padding: 0 !important;
		width: auto !important; flex: none !important; min-width: 0 !important; max-width: 100% !important;
		overflow: hidden !important; text-overflow: ellipsis !important; white-space: nowrap !important;
	}
	/* Row 1: Left = 完工单号 + 生产单 | Top-Right = status_field (progress_label) */
	.co-list .list-row .list-subject,
	.co-list .list-row .list-row-col[data-fieldname="name"] {
		display: flex !important; grid-row: 1; grid-column: 1;
		align-items: center !important; gap: 3px;
	}
	.co-list .list-row .list-subject *,
	.co-list .list-row .list-row-col[data-fieldname="name"] * {
		font-size: 12px !important; font-weight: 700 !important; color: #111827 !important;
	}
	.co-list .list-row .list-subject .select-like { margin-right: 1px !important; padding: 0 !important; }
	.co-list .list-row .list-row-col[data-fieldname="production_order"] {
		display: block !important; grid-row: 1; grid-column: 2; justify-self: start !important;
		font-size: 11.5px !important; font-weight: 600 !important; color: #475569 !important;
	}
	.co-list .list-row .list-row-col[data-fieldname="status_field"],
	.co-list .list-row .list-row-col:nth-child(3) {
		display: inline-flex !important; grid-row: 1; grid-column: 3; justify-self: end !important;
		align-items: center !important; justify-content: flex-end !important; overflow: visible !important;
	}
	.co-list .list-row .list-row-col[data-fieldname="status_field"] .indicator-pill,
	.co-list .list-row .list-row-col:nth-child(3) .indicator-pill {
		font-size: 11px !important; font-weight: 700 !important; padding: 2px 7px !important;
	}
	/* Row 2: Left = 款号 + 客户 | Right = 款号数量/差值 */
	.co-list .list-row .list-row-col[data-fieldname="style_no"] {
		display: block !important; grid-row: 2; grid-column: 1; justify-self: start !important;
		max-width: 135px !important; font-size: 12.5px !important; font-weight: 600 !important; color: #1e293b !important;
	}
	.co-list .list-row .list-row-col[data-fieldname="customer"] {
		display: block !important; grid-row: 2; grid-column: 2; justify-self: start !important;
		font-size: 12px !important; color: #475569 !important;
	}
	.co-list .list-row .list-row-col[data-fieldname="order_qty"] {
		display: inline-flex !important; grid-row: 2; grid-column: 3; justify-self: end !important;
		font-size: 12px !important; font-variant-numeric: tabular-nums;
	}
	/* Row 3: Left = 工序 + 组别/进度 | Right = 最新完工日期 */
	.co-list .list-row .list-row-col[data-fieldname="route_process"] {
		display: block !important; grid-row: 3; grid-column: 1 / 3; justify-self: start !important;
		font-size: 11.5px !important; color: #64748b !important;
	}
	.co-list .list-row .list-row-col[data-fieldname="last_completion_date"] {
		display: inline-flex !important; grid-row: 3; grid-column: 3; justify-self: end !important;
		font-size: 11px !important; color: #64748b !important; font-variant-numeric: tabular-nums;
	}
}
			`).appendTo("head");
		}
	}

	function progressBadgeHtml(value) {
		const txt = value || "";
		if (!txt) return "";
		let cls = "pending";
		if (txt === "已完成") cls = "done";
		else if (txt === "待经理审批") cls = "approval";
		else if (txt.includes("已退回")) cls = "returned";
		else if (txt.includes("草稿") || txt.includes("多行中")) cls = "draft";
		return '<span class="co-progress-pill ' + cls + '">' + frappe.utils.escape_html(txt) + "</span>";
	}

	frappe.listview_settings["Completion Order"] = {
		add_fields: [
			"production_order",
			"style_no",
			"customer",
			"order_qty",
			"route_process",
			"overall_status",
			"current_department",
			"current_stage_status",
			"progress_label",
			"current_work_group",
			"completed_stages_count",
			"applicable_stages_count",
			"last_completed_department",
			"last_completed_qty",
			"last_order_variance",
			"last_completion_date",
		],

		get_indicator(doc) {
			const status = doc.overall_status || "进行中";
			const label = doc.progress_label || status;
			if (status === "已完成") return [label, "green", "overall_status,=,已完成"];
			if (status === "待经理审批") return [label, "purple", "overall_status,=,待经理审批"];
			if (status === "已退回") return [label, "red", "overall_status,=,已退回"];
			if (label.includes("草稿") || label.includes("多行中")) return [label, "orange", "overall_status,=,进行中"];
			return [label, "blue", "overall_status,=,进行中"];
		},

		formatters: {
			progress_label(value) {
				return progressBadgeHtml(value);
			},
			order_qty(value, df, doc) {
				const qty = value != null ? Number(value) : 0;
				const ov = doc && doc.last_order_variance;
				if (!doc || !doc.last_completed_department || ov == null || ov === "") {
					return '<span style="color:#334155;">' + qty + "件</span>";
				}
				const n = Number(ov);
				const color = n < 0 ? "#dc2626" : n > 0 ? "#15803d" : "#475569";
				const diffStr = n > 0 ? "+" + n : String(n);
				return (
					'<span style="color:#334155;">' +
					qty +
					'件 </span><span style="color:' +
					color +
					';font-weight:700;">(' +
					diffStr +
					")</span>"
				);
			},
			route_process(value, df, doc) {
				const group = doc && doc.current_work_group ? doc.current_work_group + "组" : "";
				const done = doc && doc.completed_stages_count != null ? doc.completed_stages_count : 0;
				const total = doc && doc.applicable_stages_count != null ? doc.applicable_stages_count : 8;
				const parts = [value || "", group, done + "/" + total].filter(Boolean);
				return frappe.utils.escape_html(parts.join(" · "));
			},
			last_completion_date(value, df, doc) {
				const dept = doc && doc.last_completed_department ? doc.last_completed_department + " " : "";
				if (!value) return dept ? frappe.utils.escape_html(dept.trim()) : "";
				return frappe.utils.escape_html(dept + (frappe.datetime.str_to_user(value) || value));
			},
		},

		onload(listview) {
			injectListStyles();
			listview.page.wrapper.addClass("co-list");

			let userCtx = { departments: [], can_manage: false };

			function applyFilters(filters) {
				if (!listview.filter_area) return;
				listview.filter_area.clear(false).then(() => {
					if (filters.length) {
						return listview.filter_area.add(filters, false);
					}
				}).then(() => listview.refresh());
			}

			function activeFilterVal(fieldname) {
				const fs = (listview.filter_area && listview.filter_area.get()) || [];
				const hit = fs.find((f) => f && f[1] === fieldname);
				return hit ? { op: hit[2], val: hit[3] } : null;
			}

			function renderQuickFilters() {
				const $host = listview.$frappe_list;
				if (!$host || !$host.length) return;
				let $bar = $host.find(".co-quick-filters");
				if (!$bar.length) {
					$bar = $('<div class="co-quick-filters"></div>').prependTo($host);
				}
				$bar.empty();
				$('<span class="co-qf-title">筛选：</span>').appendTo($bar);

				const fs = (listview.filter_area && listview.filter_area.get()) || [];
				const statusF = activeFilterVal("overall_status");
				const deptF = activeFilterVal("current_department");

				const isAll = fs.length === 0;
				const addChip = (label, activeCls, handler) => {
					$('<button type="button" class="co-qf-chip"></button>')
						.addClass(activeCls || "")
						.text(label)
						.on("click", handler)
						.appendTo($bar);
				};

				if (userCtx.departments.length || userCtx.can_manage) {
					const isAllDeptsAdmin = userCtx.departments.length === DEPARTMENTS.length;
					const isMine = isAllDeptsAdmin
						? Boolean(statusF && statusF.val === "待经理审批")
						: Boolean(
								(userCtx.can_manage && statusF && statusF.val === "待经理审批") ||
									(userCtx.departments.length &&
										deptF &&
										((deptF.op === "=" && userCtx.departments.includes(deptF.val)) || deptF.op === "in"))
						  );
					addChip("我的待办", isMine ? "active" : "", () => {
						if (userCtx.can_manage && userCtx.departments.length === DEPARTMENTS.length) {
							applyFilters([["Completion Order", "overall_status", "=", "待经理审批"]]);
						} else if (userCtx.departments.length === 1) {
							applyFilters([["Completion Order", "current_department", "=", userCtx.departments[0]]]);
						} else if (userCtx.departments.length > 1) {
							applyFilters([["Completion Order", "current_department", "in", userCtx.departments]]);
						} else if (userCtx.can_manage) {
							applyFilters([["Completion Order", "overall_status", "=", "待经理审批"]]);
						}
					});
				}

				addChip("全部", isAll ? "active" : "", () => applyFilters([]));
				addChip(
					"待经理审批",
					statusF && statusF.val === "待经理审批" ? "active-warn" : "",
					() => applyFilters([["Completion Order", "overall_status", "=", "待经理审批"]])
				);
				addChip(
					"已退回",
					statusF && statusF.val === "已退回" ? "active-danger" : "",
					() => applyFilters([["Completion Order", "overall_status", "=", "已退回"]])
				);
				addChip(
					"已完成",
					statusF && statusF.val === "已完成" ? "active-success" : "",
					() => applyFilters([["Completion Order", "overall_status", "=", "已完成"]])
				);

				DEPARTMENTS.forEach((dept) => {
					const active = deptF && deptF.op === "=" && deptF.val === dept;
					addChip(dept, active ? "active" : "", () =>
						applyFilters([["Completion Order", "current_department", "=", dept]])
					);
				});
			}

			if (!listview.__co_hooked) {
				listview.__co_hooked = true;
				const origRefresh = listview.refresh.bind(listview);
				listview.refresh = function () {
					renderQuickFilters();
					return origRefresh.apply(this, arguments);
				};
			}

			frappe
				.xcall("completion.completion.doctype.completion_order.completion_order.get_user_completion_context")
				.then((ctx) => {
					if (ctx) userCtx = ctx;
					renderQuickFilters();
				})
				.catch(() => renderQuickFilters());

			renderQuickFilters();
		},
	};
})();
