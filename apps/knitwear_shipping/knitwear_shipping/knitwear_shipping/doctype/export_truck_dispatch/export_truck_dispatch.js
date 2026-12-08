(() => {
	"use strict";

	const model = "Export Truck Dispatch";
	const api = "knitwear_shipping.knitwear_shipping.doctype.export_truck_dispatch.export_truck_dispatch";
	const pendingOrders = new Map();
	const call = (method, args) => frappe.xcall(api + "." + method, args);
	const hasRole = (...roles) => roles.some((role) => frappe.user.has_role(role));
	const shippingUser = () => hasRole("Shipping User", "Shipping Manager", "System Manager");
	const warehouseUser = () => hasRole("Export Warehouse", "System Manager");
	const financeUser = () => hasRole("Export Finance", "System Manager");
	const saved = (frm) => frm.is_new() || frm.is_dirty() ? frm.save() : Promise.resolve();

	function openActionDialog(title, fields, label, action) {
		const dlg = new frappe.ui.Dialog({ title, fields });
		let pending = false;
		dlg.set_primary_action(label, async (values) => {
			if (pending) return;
			pending = true;
			dlg.disable_primary_action();
			try {
				if (await action(values) !== false) dlg.hide();
			} catch (error) {
				// Frappe displays server-side validation errors.
				if (!error?.exc && !error?.responseJSON) {
					frappe.msgprint(__("操作未完成，请检查连接后重试。"));
				}
			} finally {
				pending = false;
				dlg.enable_primary_action();
			}
		});
		dlg.$wrapper.one("hidden.bs.modal", () => dlg.$wrapper.remove());
		return dlg;
	}

	// 公用签名弹窗（signature_compact.js：裁白边 ≤480×240 4 级灰度 PNG）；本 App 没有 app_include_js，按需加载
	const loadSignature = () => window.ErpSignature
		? Promise.resolve()
		: new Promise((resolve) => frappe.require("/assets/knitwear_shipping/js/signature_compact.js", resolve));

	async function openSigning(frm, revision) {
		if (!revision) await saved(frm);
		await loadSignature();
		const args = {
			name: frm.doc.name,
			expected_revision: Number(frm.doc.current_revision || 0),
			expected_modified: frm.doc.modified,
		};
		const hint = revision
			? __("本次修改会保留原编号，并签发带修订后缀的新版派车凭据。")
			: __("请核对预计件数、箱数和卡车数量，再使用手指或鼠标签名。");
		window.ErpSignature.open({
			app: "knitwear_shipping",
			flow: revision ? "dispatch_revision" : "dispatch_sign",
			doctype: model,
			title: revision ? __("修改卡车数量并签名") : __("派车签名"),
			hint,
			okLabel: __("确认签名"),
			clearLabel: __("清除签名"),
			fields: revision ? [{
				fieldname: "truck_count",
				fieldtype: "Int",
				label: __("修改后的卡车数量"),
				default: frm.doc.truck_count,
				reqd: 1,
			}] : [],
			validate: (values) => (revision && (Number(values.truck_count) < 1 || Number(values.truck_count) === Number(frm.doc.truck_count))
				? __("请输入与当前数量不同的正整数。") : null),
			async onConfirm({ signature, values, timer }) {
				await call("sign_dispatch", {
					...args,
					...(revision ? { truck_count: values.truck_count } : {}),
					signature_image: signature,
				});
				if (timer) timer.mark("request");
				frappe.show_alert({ message: __("派车凭据已签发。"), indicator: "green" });
				await frm.reload_doc();
			},
		}).catch(() => {});
	}

	function packingGroup(container, group, defaultCartons) {
		const inputs = {};
		const panel = document.createElement("div");
		panel.className = "border rounded p-2 mb-2";
		const fields = document.createElement("div");
		Object.assign(fields.style, { display: "grid", gap: "8px", gridTemplateColumns: "repeat(auto-fit, minmax(120px, 1fr))" });
		panel.append(fields);
		container.append(panel);

		const addField = (key, label, tag, value, mode) => {
			const labelElement = document.createElement("label");
			labelElement.className = "mb-0";
			const title = document.createElement("span");
			title.textContent = label;
			const input = document.createElement(tag);
			input.className = "form-control";
			if (tag === "input" && key !== "label") {
				input.inputMode = key === "cartons" ? "numeric" : "decimal";
			}
			input.value = value ?? "";
			labelElement.append(title, input);
			fields.append(labelElement);
			inputs[key] = { input, labelElement, mode };
			return input;
		};

		addField("label", __("箱型备注"), "input", group.label).placeholder = __("标准箱、配比箱、尾箱");
		addField("cartons", __("该组箱数"), "input", group.cartons ?? defaultCartons);
		const mode = addField("mode", __("体积录入方式"), "select");
		mode.add(new Option(__("按箱尺寸计算"), "dimensions"));
		mode.add(new Option(__("手填该组总体积"), "manual"));
		mode.value = group.manual_cbm ? "manual" : "dimensions";
		for (const [key, label] of [
			["length_cm", __("长（cm）")], ["width_cm", __("宽（cm）")], ["height_cm", __("高（cm）")],
		]) {
			addField(key, label, "input", group[key], "dimensions");
		}
		addField("manual_cbm", __("该组总体积（m³）"), "input", group.manual_cbm, "manual");
		const sync = () => {
			for (const field of Object.values(inputs)) {
				field.labelElement.hidden = Boolean(field.mode && field.mode !== mode.value);
			}
		};
		mode.addEventListener("change", sync);
		sync();

		const remove = document.createElement("button");
		remove.type = "button";
		remove.className = "btn btn-default btn-xs mt-2";
		remove.textContent = __("移除箱型");
		remove.addEventListener("click", () => panel.remove());
		panel.append(remove);
		return () => {
			if (!panel.parentElement) return null;
			return Object.fromEntries(Object.entries(inputs)
				.filter(([key, field]) => key !== "mode" && (!field.mode || field.mode === mode.value))
				.map(([key, field]) => [key, field.input.value.trim()]));
		};
	}

	function openPacking(frm) {
		const lines = [...(frm.doc.lines || [])];
		if (!lines.length || lines.some((line) => !line.production_order || pendingOrders.has(line.name))) {
			frappe.msgprint(__("请先选择出货明细中的生产单，等待款号资料带出。"));
			return;
		}
		const signatures = lines.map((line) => [line.name, line.production_order].join("\\n"));
		const editors = [];
		const dlg = openActionDialog(
			__("装箱尺寸与车型"),
			[{ fieldname: "packing", fieldtype: "HTML" }],
			__("应用装箱明细"),
			async () => {
				const packingLines = editors.map((groups) => groups.map((read) => read()).filter(Boolean));
				const result = await call("preview_packing", { packing_lines: JSON.stringify(packingLines) });
				if ((frm.doc.lines || []).length !== lines.length || frm.doc.lines.some(
					(line, index) => [line.name, line.production_order].join("\\n") !== signatures[index]
				)) {
					frappe.msgprint(__("出货明细已变化，请重新打开装箱明细。"));
					return false;
				}
				for (const [index, packed] of result.lines.entries()) {
					const row = lines[index];
					await frappe.model.set_value(row.doctype, row.name, {
						packing_groups_json: packed.groups.length ? JSON.stringify(packed.groups) : "",
						packing_cbm: Number(packed.cbm),
						...(packed.groups.length ? { planned_cartons: packed.cartons } : {}),
					});
				}
				await frm.set_value({
					estimated_cbm: Number(result.total_cbm),
					suggested_truck_count: result.suggested_count,
					truck_suggestion: result.suggestion,
				});
				frm.refresh_field("lines");
				const message = result.missing_lines
					? __("还有 {0} 行未录体积，补齐后会给出整单车型建议。", [result.missing_lines])
					: __("预计 {0} m³，建议 {1}。", [result.total_cbm, result.suggestion]);
				frappe.show_alert({ message });
			}
		);
		const container = dlg.fields_dict.packing.$wrapper[0];
		const hint = document.createElement("p");
		hint.className = "text-muted";
		hint.textContent = __("每组可输入同一种纸箱的尺寸和箱数，或只输入箱数与该组总体积。应用后更新预计箱数，实际约车数仍可手填。");
		container.append(hint);
		lines.forEach((line, index) => {
			const details = document.createElement("details");
			details.className = "border rounded p-2 mb-2";
			details.open = index === 0;
			const title = document.createElement("summary");
			title.textContent = [index + 1, line.style_no || line.production_order, line.customer, line.export_po]
				.filter(Boolean).join(" · ");
			const groupsContainer = document.createElement("div");
			groupsContainer.className = "mt-2";
			const add = document.createElement("button");
			add.type = "button";
			add.className = "btn btn-default btn-sm";
			add.textContent = __("添加箱型");
			details.append(title, groupsContainer, add);
			container.append(details);
			const groups = line.packing_groups_json ? JSON.parse(line.packing_groups_json) : [];
			const readers = groups.map((group) => packingGroup(groupsContainer, group));
			editors.push(readers);
			add.addEventListener("click", () => {
				const first = !groupsContainer.children.length;
				readers.push(packingGroup(groupsContainer, {}, first ? (line.planned_cartons || "") : ""));
			});
		});
		dlg.show();
	}

	function openShipment(frm) {
		const lines = [...(frm.doc.lines || [])];
		const expectedRevision = Number(frm.doc.current_revision || 0);
		const fields = [{
			fieldname: "shipped_on",
			fieldtype: "Date",
			label: __("实际出货日期"),
			default: frappe.datetime.get_today(),
			reqd: 1,
		}];
		lines.forEach((row, i) => {
			fields.push(
				{ fieldtype: "Section Break", fieldname: "line_" + i, label: frappe.utils.escape_html(
					[row.production_order, row.style_no, row.export_po].filter(Boolean).join(" · ")
				) },
				{ fieldname: "cartons_" + i, fieldtype: "Int", label: __("实际箱数"), default: row.planned_cartons, reqd: 1 },
				{ fieldname: "pieces_" + i, fieldtype: "Int", label: __("实际件数"), default: row.planned_pieces, reqd: 1 }
			);
		});
		const dlg = openActionDialog(__("登记实际出货"), fields, __("确认出货"), async (values) => {
			const quantities = lines.map((row, i) => ({
				name: row.name,
				actual_cartons: values["cartons_" + i],
				actual_pieces: values["pieces_" + i],
			}));
			await call("record_shipment", {
				name: frm.doc.name,
				shipped_on: values.shipped_on,
				quantities: JSON.stringify(quantities),
				expected_revision: expectedRevision,
			});
			frappe.show_alert({ message: __("实际出货已登记。"), indicator: "green" });
			await frm.reload_doc();
		});
		dlg.show();
	}

	function openFreight(frm) {
		const expectedModified = frm.doc.modified;
		const fields = [
			{ fieldname: "invoice_number", fieldtype: "Data", label: __("货代发票号码") },
			{ fieldname: "invoice_received_on", fieldtype: "Date", label: __("收到发票日期") },
			{ fieldname: "freight_paid_on", fieldtype: "Date", label: __("货代费支付日期") },
		].map((field) => ({ ...field, default: frm.doc[field.fieldname] || "" }));
		const dlg = openActionDialog(__("跟进货代费"), fields, __("保存"), async (values) => {
			await call("record_freight", {
				name: frm.doc.name,
				invoice_number: values.invoice_number || "",
				invoice_received_on: values.invoice_received_on || "",
				freight_paid_on: values.freight_paid_on || "",
				expected_modified: expectedModified,
			});
			frappe.show_alert({ message: __("货代费跟进已更新。"), indicator: "green" });
			await frm.reload_doc();
		});
		dlg.show();
	}

	function downloadVoucher(frm, revision) {
		const query = new URLSearchParams({ name: frm.doc.name, revision_no: String(revision) });
		window.open("/api/method/" + api + ".download_voucher?" + query, "_blank", "noopener");
	}

	function openVoucherHistory(frm) {
		const revisions = new Map((frm.doc.revisions || []).map((row) => [row.voucher_number, row.revision_no]));
		const dlg = openActionDialog(
			__("凭据版本"),
			[{
				fieldname: "voucher_number",
				fieldtype: "Select",
				label: __("凭据编号"),
				options: [...revisions.keys()].reverse(),
				default: frm.doc.voucher_number,
				reqd: 1,
			}],
			__("下载 PDF"),
			({ voucher_number }) => downloadVoucher(frm, revisions.get(voucher_number))
		);
		dlg.show();
	}

	function openCarrierDraft(frm) {
		const [mailbox, domain] = frm.doc.carrier_email.trim().split("@");
		const number = frm.doc.voucher_number;
		const subject = __("派车凭据 {0}", [number]);
		const body = __("请查收派车凭据 {0}。", [number]) + "\n\n" + __("发送前请附上该凭据的 PDF。");
		frappe.msgprint(__("邮件将以草稿打开。请下载当前凭据 PDF 并在邮件中附上。"));
		window.location.href = "mailto:" + encodeURIComponent(mailbox) + "@" + encodeURIComponent(domain) +
			"?subject=" + encodeURIComponent(subject) + "&body=" + encodeURIComponent(body);
	}

	frappe.ui.form.on(model, {
		setup(frm) {
			frm.set_query("production_order", "lines", () => ({
				query: "knitwear_shipping.dispatch_setup.search_production_orders",
			}));
		},
		refresh(frm) {
			const draft = !frm.doc.status || frm.doc.status === "Draft";
			const dispatched = frm.doc.status === "Dispatched";
			const canEditDraft = draft && shippingUser();
			if (canEditDraft) frm.enable_save();
			else frm.disable_save();
			for (const field of ["dispatch_date", "carrier_name", "carrier_email", "truck_count", "lines"]) {
				frm.set_df_property(field, "read_only", !canEditDraft);
			}
			if (canEditDraft) {
				frm.add_custom_button(__("装箱尺寸与车型"), () => openPacking(frm));
				frm.add_custom_button(__("签名并派车"), () => openSigning(frm, false).catch(() => {}));
				return;
			}
			if (!draft) {
				frm.add_custom_button(__("下载当前凭据 PDF"), () => downloadVoucher(frm, Number(frm.doc.current_revision || 0)));
				if ((frm.doc.revisions || []).length > 1) {
					frm.add_custom_button(__("下载历史凭据"), () => openVoucherHistory(frm));
				}
				if (shippingUser() && /^[^\s@,;]+@[^\s@,;]+$/.test(frm.doc.carrier_email || "")) {
					frm.add_custom_button(__("起草卡车公司邮件"), () => openCarrierDraft(frm));
				}
			}
			if (dispatched && shippingUser()) {
				frm.add_custom_button(__("修改卡车数量"), () => openSigning(frm, true).catch(() => {}));
			}
			if (dispatched && warehouseUser()) {
				frm.add_custom_button(__("登记实际出货"), () => openShipment(frm));
			}
			if (frm.doc.status === "Shipped" && financeUser()) {
				frm.add_custom_button(__("跟进货代费"), () => openFreight(frm));
			}
		},
		validate(frm) {
			if ((frm.doc.lines || []).some((row) => pendingOrders.has(row.name))) {
				frappe.throw(__("生产单资料正在加载，请稍后保存。"));
			}
		},
	});

	async function recomputePackingTotals(frm) {
		const lines = frm.doc.lines || [];
		if (!lines.length || !lines.some((line) => line.packing_groups_json)) {
			await frm.set_value({ estimated_cbm: 0, suggested_truck_count: 0, truck_suggestion: "" });
			return;
		}
		const result = await call("preview_packing", {
			packing_lines: JSON.stringify(lines.map((line) => line.packing_groups_json || "")),
		});
		await frm.set_value({
			estimated_cbm: Number(result.total_cbm),
			suggested_truck_count: result.suggested_count,
			truck_suggestion: result.suggestion,
		});
	}

	frappe.ui.form.on("Export Truck Dispatch Line", {
		async production_order(frm, cdt, cdn) {
			const row = frappe.get_doc(cdt, cdn);
			if (!row) return;
			const production_order = row.production_order;
			const token = {};
			pendingOrders.set(cdn, token);
			try {
				const defaults = production_order ? await call("get_order_defaults", { production_order }) : {};
				if (pendingOrders.get(cdn) !== token || !frm.doc.lines?.includes(row)) return;
				await frappe.model.set_value(cdt, cdn, {
					style_no: defaults.style_no || "",
					customer: defaults.customer || "",
					export_po: defaults.export_po || "",
					planned_cartons: defaults.planned_cartons || 0,
					planned_pieces: defaults.planned_pieces || 0,
					packing_groups_json: "",
					packing_cbm: 0,
				});
				await recomputePackingTotals(frm);
			} finally {
				if (pendingOrders.get(cdn) === token) pendingOrders.delete(cdn);
			}
		},
		lines_remove(frm) {
			recomputePackingTotals(frm).catch(() => {});
		},
	});
})();
