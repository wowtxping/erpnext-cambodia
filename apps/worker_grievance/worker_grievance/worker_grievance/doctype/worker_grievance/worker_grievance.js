frappe.ui.form.on("Worker Grievance", {
	refresh(frm) {
		frm.page.set_indicator(frm.doc.status, {
			待处理: "orange",
			调查中: "blue",
			已解决: "green",
			已关闭: "gray",
		});

		if (frm.is_new()) return;

		if (frm.doc.status !== "已关闭") {
			frm.add_custom_button(__("回复举报人"), () => open_reply_dialog(frm));
		}
		frm.add_custom_button(__("复制举报编号"), () => {
			frappe.utils.copy_to_clipboard(frm.doc.name);
			frappe.show_alert({ message: __("已复制 {0}").format(frm.doc.name), indicator: "green" });
		});
		render_messages(frm);
	},
});

function render_messages(frm) {
	const wrapper = frm.fields_dict.messages_html && frm.fields_dict.messages_html.$wrapper;
	if (!wrapper) return;

	frappe.db
		.get_list("Worker Grievance Message", {
			filters: { grievance: frm.doc.name },
			fields: ["name", "direction", "content", "sent_on", "evidence_count", "author_user"],
			order_by: "sent_on asc",
			limit: 200,
		})
		.then((rows) => {
			const msgNames = rows.filter((r) => Number(r.evidence_count || 0) > 0).map((r) => r.name);
			const filesPromise = msgNames.length
				? frappe.db
						.get_list("File", {
							filters: {
								attached_to_doctype: "Worker Grievance Message",
								attached_to_name: ["in", msgNames],
							},
							fields: ["name", "file_name", "file_url", "attached_to_name"],
							order_by: "creation asc",
							limit: 500,
						})
						.catch(() => [])
				: Promise.resolve([]);

			return filesPromise.then((files) => {
				const filesByMsg = {};
				for (const f of files || []) {
					if (!filesByMsg[f.attached_to_name]) filesByMsg[f.attached_to_name] = [];
					filesByMsg[f.attached_to_name].push(f);
				}

				const parts = [
					`<div style="margin:4px 0 10px;font-size:12px;color:#6b7280">${__(
						"仅以下公开消息会展示给举报人；内部调查结果与纠正措施不会出现在举报人页面。"
					)}</div>`,
				];
				if (!rows.length) {
					parts.push(
						`<div style="padding:14px;border:1px dashed #d1d5db;border-radius:8px;color:#6b7280;font-size:12px">${__(
							"暂无消息。点击「回复举报人」开始匿名沟通。"
						)}</div>`
					);
				}
				for (const row of rows) {
					const is_worker = row.direction === "举报人";
					const who = is_worker
						? __("举报人")
						: `${__("合规部门")}${row.author_user ? " · " + frappe.utils.escape_html(row.author_user) : ""}`;
					const background = is_worker ? "#f3f4f6" : "#eff6ff";
					const border = is_worker ? "#e5e7eb" : "#bfdbfe";
					const msgFiles = filesByMsg[row.name] || [];
					let attachment = "";
					if (msgFiles.length) {
						const links = msgFiles
							.map((f) => {
								const label = frappe.utils.escape_html(f.file_name || f.name);
								const url = frappe.utils.escape_html(f.file_url || "");
								return url
									? `<a href="${url}" target="_blank" rel="noopener noreferrer" style="margin-right:10px;color:#2563eb;text-decoration:underline">${label}</a>`
									: `<span style="margin-right:10px;color:#2563eb">${label}</span>`;
							})
							.join("");
						attachment = `<div style="margin-top:6px;font-size:11.5px;display:flex;flex-wrap:wrap;gap:4px;align-items:center">${links}</div>`;
					} else if (row.evidence_count) {
						attachment = `<div style="margin-top:6px;font-size:11px;color:#2563eb">${__(
							"附件 {0} 个"
						).format(row.evidence_count)}</div>`;
					}
					parts.push(`
						<div style="margin:8px 0;padding:10px 12px;background:${background};border:1px solid ${border};border-radius:10px">
							<div style="display:flex;justify-content:space-between;gap:10px;font-size:11px;color:#6b7280;margin-bottom:4px">
								<span>${who}</span>
								<span>${frappe.datetime.str_to_user(row.sent_on) || ""}</span>
							</div>
							<div style="white-space:pre-wrap;font-size:13px;line-height:1.55;color:#111827">${frappe.utils.escape_html(
								row.content || ""
							)}</div>
							${attachment}
						</div>
					`);
				}
				wrapper.html(parts.join(""));
			});
		});
}

function open_reply_dialog(frm) {
	const dialog = new frappe.ui.Dialog({
		title: __("匿名回复举报人"),
		size: "large",
		fields: [
			{
				fieldtype: "HTML",
				fieldname: "reply_notice",
				options: `<div style="background:#eff6ff;border-left:4px solid #2563eb;padding:10px 12px;border-radius:6px;color:#1e3a8a;font-size:12px;line-height:1.6;margin-bottom:8px">
					${__(
						"回复将通过举报人查询页面公开显示。请勿在回复中填写内部调查细节、其他工人信息或处理人身份。"
					)}
				</div>`,
			},
			{
				fieldtype: "Small Text",
				fieldname: "content",
				label: __("回复内容"),
				reqd: 1,
				description: __("举报人只能看到这里的文字，无法看到内部调查结果。"),
			},
			{
				fieldtype: "HTML",
				fieldname: "attachment_html",
				options: `<label style="display:block;font-size:12px;color:#374151;margin-bottom:4px">${__(
					"照片（可选，仅图片）"
				)}</label><input type="file" accept="image/jpeg,image/png,image/webp" id="wg-reply-file" style="font-size:12px">`,
			},
		],
		primary_action_label: __("发送回复"),
		primary_action(values) {
			const input = dialog.$wrapper.find("#wg-reply-file")[0];
			const file = input && input.files && input.files[0];
			const send = (attachments) => {
				frappe
					.xcall("worker_grievance.api.add_compliance_reply", {
						grievance: frm.doc.name,
						content: values.content,
						attachments,
					})
					.then(() => {
						dialog.hide();
						frappe.show_alert({ message: __("回复已发送"), indicator: "green" });
						frm.reload_doc();
					})
					.catch(() => {
						dialog.get_primary_btn().prop("disabled", false);
						// Frappe shows the server message; keep the dialog open.
					});
			};

			dialog.get_primary_btn().prop("disabled", true);
			if (!file) {
				send([]);
				return;
			}
			if (file.size > 8 * 1024 * 1024) {
				frappe.msgprint(__("照片不能超过 8 MB"));
				dialog.get_primary_btn().prop("disabled", false);
				return;
			}
			const reader = new FileReader();
			reader.onload = () =>
				send([{ name: file.name, data: String(reader.result).split(",")[1] }]);
			reader.onerror = () => {
				frappe.msgprint(__("无法读取照片，请重试"));
				dialog.get_primary_btn().prop("disabled", false);
			};
			reader.readAsDataURL(file);
		},
	});
	dialog.show();
}
