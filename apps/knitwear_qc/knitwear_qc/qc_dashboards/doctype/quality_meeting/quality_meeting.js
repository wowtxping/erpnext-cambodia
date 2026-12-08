(() => {
	"use strict";

	const facts = [
		["客户", "customer"], ["款号", "style_no"], ["款式描述", "style_description"],
		["颜色", "colours"], ["针型", "gauge"], ["码数", "sizes"], ["数量", "order_qty"],
	];

	function closeWithCleanup(dialog) {
		dialog.$wrapper.one("hidden.bs.modal", () => dialog.$wrapper.remove());
	}

	function showSummary(frm) {
		const $overview = frm.fields_dict.overview.$wrapper.empty();
		if (!frm.doc.production_order) {
			$('<button type="button" class="btn btn-primary"></button>').text(__("选择款号")).on("click", () => {
				frappe.qc_meeting.open_start(async (details) => {
					await frm.set_value(details);
					showSummary(frm);
				});
			}).appendTo($overview);
			return;
		}
		const $summary = $('<div class="qc-meeting-summary"></div>').appendTo($overview);
		const $heading = $('<div class="qc-meeting-heading"></div>').appendTo($summary);
		$("<h2></h2>").text(__("{0}记录", [__(frm.doc.meeting_type)])).appendTo($heading);
		const date = frm.doc.meeting_datetime ? frappe.datetime.str_to_user(frm.doc.meeting_datetime) : "";
		$("<p></p>").text(__("开会日期时间") + " · " + date).appendTo($heading);
		$("<p></p>").text(__("生产单") + " · " + frm.doc.production_order).appendTo($heading);
		if (Number(frm.doc.docstatus) === 1) {
			const query = new URLSearchParams({name: frm.doc.name});
			$('<a class="btn btn-default btn-sm qc-meeting-export"></a>').attr({
				href: "/api/method/" + frappe.qc_meeting.method + ".download_pdf?" + query,
				download: frm.doc.name + ".pdf",
			}).text(__("导出 PDF")).appendTo($heading);
		}
		const $grid = $('<dl class="qc-meeting-facts"></dl>').appendTo($summary);
		for (const [label, field] of facts) {
			const $fact = $("<div></div>").appendTo($grid);
			$("<dt></dt>").text(__(label)).appendTo($fact);
			const value = frm.doc[field];
			$("<dd></dd>").text(value === 0 ? value : value || "—").appendTo($fact);
		}
	}

	function editRoster(frm) {
		const current = new Map((frm.doc.attendees || []).map((row) => [row.position, row]));
		const positions = frappe.meta.get_docfield("Quality Meeting Attendee", "position", frm.doc.name).options.split("\n");
		const dialog = new frappe.ui.Dialog({
			title: __("设置参会职位"),
			fields: [{fieldtype: "HTML", fieldname: "positions"}],
			primary_action_label: __("保存名单"),
			async primary_action() {
				dialog.get_primary_btn().prop("disabled", true);
				try {
					frm.clear_table("attendees");
					for (const position of selectedPositions()) {
						const old = current.get(position);
						const row = frm.add_child("attendees", {position});
						if (old?.signature_image) {
							Object.assign(row, {
								attendee_name: old.attendee_name,
								signature_image: old.signature_image,
								signed_on: old.signed_on,
							});
						}
					}
					frm.dirty();
					await frm.save();
					if (!frm.is_dirty()) dialog.hide();
				} finally {
					dialog.get_primary_btn().prop("disabled", false);
				}
			},
		});
		const $options = $('<div class="qc-meeting-position-options"></div>').appendTo(dialog.fields_dict.positions.$wrapper);
		for (const position of positions) {
			const row = current.get(position);
			const $label = $('<label class="qc-meeting-position"></label>').appendTo($options);
			$('<input type="checkbox">').val(position).prop({
				checked: Boolean(row), disabled: Boolean(row?.signature_image),
			}).appendTo($label);
			$("<span></span>").text(__(position)).appendTo($label);
		}
		const selectedPositions = () => $options.find("input:checked").get().map((input) => input.value);
		closeWithCleanup(dialog);
		dialog.show();
	}

	function sign(frm, pending) {
		let $options = null;
		window.ErpSignature.open({
			app: "knitwear_qc",
			flow: "quality_meeting_attendee",
			doctype: frm.doctype,
			title: __("添加签名"),
			titleEn: "Add signature",
			okLabel: __("完成"),
			okLabelEn: "Done",
			clearLabel: __("清除签名"),
			fields: [{fieldtype: "HTML", fieldname: "positions"}],
			onRender(dialog) {
				$options = $('<div class="qc-meeting-position-options" role="radiogroup"></div>')
					.attr("aria-label", __("选择一个职位")).appendTo(dialog.fields_dict.positions.$wrapper);
				for (const row of pending) {
					const $label = $('<label class="qc-meeting-position"></label>').appendTo($options);
					$('<input type="radio" name="qc-meeting-position">').val(row.position).appendTo($label);
					$("<span></span>").text(__(row.position)).appendTo($label);
				}
			},
			validate: () => ($options.find("input:checked").val() ? null : __("请先选择一个职位。")),
			async onConfirm({signature, timer}) {
				const position = $options.find("input:checked").val();
				if (frm.is_dirty()) await frm.save();
				if (frm.is_dirty()) throw new Error("cancelled");
				const doc = await frappe.xcall(frappe.qc_meeting.method + ".sign_attendee", {
					name: frm.doc.name, position, signature,
				});
				if (timer) timer.mark("request");
				await window.ErpSignature.applyDoc(frm, doc);
				frappe.show_alert({message: __("签名已保存"), indicator: "green"});
			},
		}).catch(() => {});
	}

	function showAttendees(frm) {
		const rows = frm.doc.attendees || [];
		const pending = rows.filter((row) => !row.signature_image);
		const canEdit = Number(frm.doc.docstatus || 0) === 0 && frm.doc.production_order &&
			(frm.is_new() || frm.perm[0]?.write);
		const $panel = frm.fields_dict.attendee_panel.$wrapper.empty();
		const $head = $('<div class="qc-meeting-attendee-tools"></div>').appendTo($panel);
		$("<span></span>").text(rows.length ? __("{0}/{1} 已签名", [rows.length - pending.length, rows.length]) :
			__("尚未设置参会职位")).appendTo($head);
		if (canEdit) {
			$('<button type="button" class="btn btn-default btn-sm"></button>').text(__("设置参会职位"))
				.on("click", () => editRoster(frm)).appendTo($head);
			$('<button type="button" class="btn btn-primary btn-sm"></button>').text(__("添加签名"))
				.prop("disabled", !pending.length).on("click", () => sign(frm, pending)).appendTo($head);
		}
		const $grid = $('<div class="qc-meeting-attendee-grid"></div>').appendTo($panel);
		for (const row of rows) {
			const $card = $('<div class="qc-meeting-attendee"></div>').appendTo($grid);
			$("<strong></strong>").text(__(row.position)).appendTo($card);
			if (row.signature_image) {
				$("<img>").attr({src: row.signature_image, alt: __("签名")}).appendTo($card);
				if (row.attendee_name) $("<span></span>").text(row.attendee_name).appendTo($card);
			} else {
				$('<span class="text-muted"></span>').text(__("待签名")).appendTo($card);
			}
		}
	}

	// 提交后再打开：特殊要求整块高亮，提醒各部门注意
	function highlightSpecial(frm) {
		const field = frm.fields_dict.special_requirements;
		if (!field) return;
		const submitted = Number(frm.doc.docstatus) === 1;
		const text = (frm.doc.special_requirements || "").trim();
		field.$wrapper.toggleClass("qc-meeting-special-highlight", submitted && Boolean(text));
	}

	frappe.ui.form.on("Quality Meeting", {
		setup(frm) {
			const toolbar = frm.toolbar;
			const standardAction = toolbar.get_action_status.bind(toolbar);
			toolbar.get_action_status = () => {
				const action = standardAction();
				const rows = frm.doc.attendees || [];
				const fullySigned = rows.length > 0 && rows.every((row) => row.signature_image);
				if (action === "Submit" && !fullySigned) return "Save";
				if (action === "Save" && fullySigned && !frm.is_new() && frm.perm[0]?.submit &&
					!toolbar.has_workflow()) return "Submit";
				return action;
			};
		},
		refresh(frm) {
			frm.$wrapper.addClass("qc-meeting-form");
			showSummary(frm);
			showAttendees(frm);
			highlightSpecial(frm);
		},
	});
})();
