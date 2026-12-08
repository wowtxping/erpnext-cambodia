(function () {
	"use strict";

	const MAX_PHOTO_BYTES = 100 * 1024;

	const WORK_GROUP_ROWS = [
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

	function injectCommonStyles() {
		if (document.getElementById("yarn-common-css")) return;
		$("<style id='yarn-common-css'>").html(`
.yarn-panel { display: flex; flex-direction: column; gap: 12px; font-size: 14px; color: #111827; }
.yarn-card { border: 1px solid #cbd5e1; border-radius: 12px; background: #fff; padding: 14px; box-shadow: 0 1px 3px rgba(15,23,42,0.05); }
.yarn-card-head { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px; padding-bottom: 10px; margin-bottom: 12px; border-bottom: 1px solid #e2e8f0; }
.yarn-card-title { font-size: 15.5px; font-weight: 700; color: #0f172a; }
.yarn-pill { display: inline-flex; align-items: center; padding: 3px 9px; border-radius: 999px; font-size: 12px; font-weight: 700; white-space: nowrap; }
.yarn-pill.blue { background: #dbeafe; color: #1d4ed8; }
.yarn-pill.amber { background: #fef3c7; color: #b45309; }
.yarn-pill.red { background: #fee2e2; color: #b91c1c; }
.yarn-pill.green { background: #dcfce7; color: #15803d; }
.yarn-pill.gray { background: #f1f5f9; color: #475569; }
.yarn-pill.purple { background: #f3e8ff; color: #7e22ce; }
.yarn-actions { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 10px; }
.yarn-actions .btn { white-space: normal; overflow-wrap: anywhere; min-height: 44px; font-size: 14px; font-weight: 700; border-radius: 8px; }
.yarn-actions .btn-success, .yarn-actions .btn-success:hover { background: #1e8449 !important; border-color: #1e8449 !important; color: #fff !important; }
.yarn-shelf-zone { margin-bottom: 14px; }
.yarn-shelf-zone-title { font-weight: 700; font-size: 13.5px; color: #334155; margin-bottom: 6px; }
.yarn-shelf-grid { display: grid; gap: 8px; }
.yarn-shelf-bin { border: 1px solid #cbd5e1; border-radius: 10px; padding: 8px; background: #fff; text-align: left; cursor: pointer; transition: all 0.15s; min-height: 68px; }
.yarn-shelf-bin:hover { border-color: #2563eb; background: #eff6ff; }
.yarn-shelf-bin.occupied { background: #f0fdf4; border-color: #86efac; }
.yarn-shelf-bin.selected { border: 2px solid #2563eb; background: #dbeafe; }
.yarn-shelf-code { font-weight: 800; font-size: 13px; color: #0f172a; }
.yarn-shelf-sub { font-size: 11px; color: #475569; margin-top: 2px; line-height: 1.3; }
@media (max-width: 767px) {
	.yarn-actions { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); }
	.yarn-shelf-grid { grid-template-columns: repeat(2, minmax(0, 1fr)) !important; }
}
		`).appendTo("head");
	}

	function escapeHtml(val) {
		return frappe.utils.escape_html(val == null ? "" : String(val));
	}

	function statusPill(text) {
		const t = String(text || "");
		let cls = "gray";
		if (["合格", "已确认", "已签收", "已完成", "在库", "齐重", "PASS", "无明显色差-可混用"].includes(t)) cls = "green";
		else if (["特采放行", "部分出库", "在途", "超重", "待入库", "轻微色差-需分缸排产"].includes(t)) cls = "blue";
		else if (["待QA审核", "待QA确认", "待签收", "待仓库签收", "待生产经理签字", "草稿", "待质检", "待检验", "质检中", "待制卡", "短重"].includes(t)) cls = "amber";
		else if (["不合格", "已退回", "FAIL", "色差严重-不可混用"].includes(t)) cls = "red";
		else if (["已退回结案", "已出库"].includes(t)) cls = "purple";
		return '<span class="yarn-pill ' + cls + '">' + escapeHtml(t ? __(t) : "-") + "</span>";
	}

	function openWorkGroupPicker(currentGroup, onSelect) {
		const cur = String(currentGroup || "A").trim();
		const dlg = new frappe.ui.Dialog({
			title: __("选择组别"),
			fields: [{ fieldtype: "HTML", fieldname: "body" }],
		});
		const $grid = $('<div style="display:flex;flex-direction:column;gap:8px;padding:4px 0;width:100%;"></div>');
		WORK_GROUP_ROWS.forEach((row) => {
			const $row = $("<div></div>")
				.css({ display: "grid", "grid-template-columns": "repeat(" + row.length + ", minmax(0, 1fr))", gap: "6px", width: "100%" })
				.appendTo($grid);
			row.forEach((g) => {
				$('<button type="button" class="btn"></button>')
					.addClass(cur === g ? "btn-primary" : "btn-default")
					.css({ "min-height": "48px", "min-width": "0", padding: "0 2px", "font-size": "14px", "font-weight": "600", width: "100%" })
					.text(g)
					.on("click", function () {
						dlg.hide();
						if (onSelect) onSelect(g);
					})
					.appendTo($row);
			});
		});
		dlg.fields_dict.body.$wrapper.empty().append($grid);
		dlg.show();
	}

	/* 签名弹窗：公用模块 ErpSignature.open（signature_compact.js，中转仓同款压缩：裁白边 ≤480×240 4 级灰度 PNG）。
	 *
	 * 用法不变：openSignaturePad(opts).then((res) => frappe.xcall(..., { signature_url: res.file_url })).then((doc) => ...)
	 * - res.file_url / res.signature 是压缩后的 PNG data URL，随签字接口一起发，服务器存成文件
	 *   （signature_store.store_inline_signatures），不再单独 upload_file。
	 * - 紧跟的第一个 .then 回调在弹窗里执行：按钮显示「保存中…」，接口成功才关窗，失败可直接重试；
	 *   它的返回值（接口返回的单据）传给下一个 .then，用 applyDoc(frm, doc) 显示，不用再 reload_doc。
	 */
	function openSignaturePad(opts) {
		const cfg = opts || {};
		let firstStep = null;
		const done = window.ErpSignature.open({
			app: "yarn_management",
			flow: cfg.filePrefix || "sign",
			doctype: cfg.doctype || "",
			title: cfg.title || __("签名确认"),
			hint: cfg.hint || __("请使用手指或鼠标签名"),
			okLabel: cfg.okLabel || __("确认签名"),
			askSignerName: cfg.askSignerName,
			signerLabel: cfg.signerLabel || __("签名人姓名（可选/现场交接可填对方姓名）"),
			defaultSignerName: cfg.defaultSignerName || "",
			askRemarks: cfg.askRemarks,
			remarksLabel: cfg.remarksLabel,
			remarksRequired: cfg.remarksRequired,
			onConfirm(res) {
				const result = { file_url: res.signature, signature: res.signature, signer_name: res.signer_name, remarks: res.remarks };
				if (!firstStep) return result;
				return Promise.resolve(firstStep(result)).then((value) => {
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

	function applyDoc(frm, doc) {
		return window.ErpSignature.applyDoc(frm, doc);
	}

	// Compression + upload live in shared photo_compress.js & photo_camera.js,
	// loaded on every desk page by app_include_js.
	function compressImageToMaxBytes(fileOrBlob, maxBytes = MAX_PHOTO_BYTES, onProgress) {
		if (!fileOrBlob) return Promise.reject(new Error("No file"));
		const targetBytes = Number(maxBytes) > 0 ? Number(maxBytes) : MAX_PHOTO_BYTES;
		if (typeof onProgress === "function") onProgress(10, __("正在读取图片..."));
		return window.ErpPhotoCompress.compressFile(fileOrBlob, { maxBytes: targetBytes, onProgress });
	}

	function compressAndUploadPhoto(file, opts) {
		const cfg = opts || {};
		if (!window.ErpCamera || !window.ErpCamera.uploadFile) {
			return Promise.reject(new Error(__("上传组件未加载，请刷新页面")));
		}
		return window.ErpCamera.uploadFile(file, {
			maxBytes: Number(cfg.maxBytes) > 0 ? Number(cfg.maxBytes) : MAX_PHOTO_BYTES,
			filePrefix: cfg.filePrefix || "yarn_photo",
			isPrivate: true,
			doctype: cfg.doctype,
			docname: cfg.docname,
			overlayId: "yarn-photo-upload-progress",
		});
	}

	function openShelfPickerDialog(currentCode, onSelect) {
		injectCommonStyles();
		frappe.xcall("yarn_management.api.get_shelf_map_for_picker").then((locations) => {
			const dlg = new frappe.ui.Dialog({
				title: __("点选纱线货架位置 / Select Yarn Shelf"),
				size: "large",
				fields: [{ fieldtype: "HTML", fieldname: "map_html" }],
			});
			const byZone = {};
			(locations || []).forEach((loc) => {
				const z = loc.zone || "其他区";
				if (!byZone[z]) byZone[z] = [];
				byZone[z].push(loc);
			});
			const $wrap = $('<div style="max-height:70vh;overflow:auto;padding:4px;"></div>');
			Object.keys(byZone).forEach((zone) => {
				const bins = byZone[zone];
				const maxCol = Math.max(2, ...bins.map((b) => Number(b.col_index) || 1));
				const $zone = $('<div class="yarn-shelf-zone"></div>').appendTo($wrap);
				$('<div class="yarn-shelf-zone-title"></div>').text(zone).appendTo($zone);
				const $grid = $('<div class="yarn-shelf-grid"></div>')
					.css("grid-template-columns", "repeat(" + Math.min(maxCol, 6) + ", minmax(0, 1fr))")
					.appendTo($zone);

				bins.forEach((b) => {
					const occ = Number(b.item_count || 0);
					const isSel = currentCode && currentCode === b.location_code;
					const $btn = $('<button type="button" class="yarn-shelf-bin"></button>')
						.toggleClass("occupied", occ > 0)
						.toggleClass("selected", Boolean(isSel))
						.on("click", function () {
							dlg.hide();
							if (onSelect) onSelect(b.location_code, b);
						})
						.appendTo($grid);
					$('<div class="yarn-shelf-code"></div>').text(b.location_code).appendTo($btn);
					$('<div class="yarn-shelf-sub"></div>').text(occ > 0 ? "在库 " + occ + " 批 · " + (b.summary_text || "") : "空闲货位").appendTo($btn);
				});
			});
			dlg.fields_dict.map_html.$wrapper.empty().append($wrap);
			dlg.onhide = () => setTimeout(() => dlg.$wrapper && dlg.$wrapper.remove(), 250);
			dlg.show();
		});
	}

	function openFiberStandardsModal(onSaved) {
		injectCommonStyles();
		frappe.xcall("yarn_management.api.get_fiber_standards").then((rows) => {
			const dlg = new frappe.ui.Dialog({
				title: __("纱线成分公定回潮率与洗水缩率标准（可直接修改保存）"),
				size: "extra-large",
				fields: [{ fieldtype: "HTML", fieldname: "body" }],
			});
			const $w = dlg.fields_dict.body.$wrapper;

			function renderRows(list) {
				let html = '<div style="max-height:65vh;overflow:auto;">';
				html += '<div style="font-size:12px;color:#475569;margin-bottom:8px;">默认依据 GB/T 9994-2018 公定回潮率及毛衫缩率标准；混纺纱线将按各成分占比自动加权计算。修改后点击对应行【保存】立即生效。</div>';
				html += '<table style="width:100%;border-collapse:collapse;font-size:12.5px;">';
				html += '<thead><tr style="background:#f8fafc;"><th>成分</th><th>公定回潮率%</th><th>含水率%(自动)</th><th>允差±%</th><th>长缩率下限%</th><th>长缩率上限%</th><th>宽缩率下限%</th><th>宽缩率上限%</th><th>操作</th></tr></thead><tbody>';
				(list || []).forEach((r, i) => {
					const regain = Number(r.official_regain_pct || 0);
					const moist = regain > 0 ? ((regain / (100 + regain)) * 100).toFixed(2) : "0.00";
					html += '<tr style="border-bottom:1px solid #e2e8f0;">';
					html += '<td style="padding:5px;"><b>' + escapeHtml(r.fiber_name) + '</b><br><small style="color:#64748b;">' + escapeHtml(r.fiber_name_en || "") + "</small></td>";
					html += '<td style="padding:4px;"><input type="number" step="0.01" class="form-control input-xs" style="width:72px;" data-std-idx="' + i + '" data-f="official_regain_pct" value="' + regain + '"></td>';
					html += '<td style="padding:4px;" data-moist-idx="' + i + '">' + moist + "%</td>";
					html += '<td style="padding:4px;"><input type="number" step="0.1" class="form-control input-xs" style="width:62px;" data-std-idx="' + i + '" data-f="regain_tolerance_pct" value="' + Number(r.regain_tolerance_pct || 1.5) + '"></td>';
					html += '<td style="padding:4px;"><input type="number" step="0.5" class="form-control input-xs" style="width:62px;" data-std-idx="' + i + '" data-f="shrinkage_len_min" value="' + Number(r.shrinkage_len_min ?? -5) + '"></td>';
					html += '<td style="padding:4px;"><input type="number" step="0.5" class="form-control input-xs" style="width:62px;" data-std-idx="' + i + '" data-f="shrinkage_len_max" value="' + Number(r.shrinkage_len_max ?? 3) + '"></td>';
					html += '<td style="padding:4px;"><input type="number" step="0.5" class="form-control input-xs" style="width:62px;" data-std-idx="' + i + '" data-f="shrinkage_wid_min" value="' + Number(r.shrinkage_wid_min ?? -5) + '"></td>';
					html += '<td style="padding:4px;"><input type="number" step="0.5" class="form-control input-xs" style="width:62px;" data-std-idx="' + i + '" data-f="shrinkage_wid_max" value="' + Number(r.shrinkage_wid_max ?? 3) + '"></td>';
					html += '<td style="padding:4px;"><button type="button" class="btn btn-xs btn-primary" data-save-std="' + i + '">保存</button></td>';
					html += "</tr>";
				});
				html += "</tbody></table></div>";
				$w.html(html);

				$w.find("[data-std-idx]").on("change", function () {
					const idx = Number($(this).attr("data-std-idx"));
					const field = $(this).attr("data-f");
					list[idx][field] = parseFloat($(this).val() || "0") || 0;
					if (field === "official_regain_pct") {
						const r = Number(list[idx].official_regain_pct || 0);
						const m = r > 0 ? ((r / (100 + r)) * 100).toFixed(2) : "0.00";
						$w.find('[data-moist-idx="' + idx + '"]').text(m + "%");
					}
				});

				$w.find("[data-save-std]").on("click", function () {
					const idx = Number($(this).attr("data-save-std"));
					const row = list[idx];
					frappe
						.xcall("yarn_management.api.save_fiber_standard", {
							fiber_name: row.fiber_name,
							official_regain_pct: row.official_regain_pct,
							regain_tolerance_pct: row.regain_tolerance_pct,
							shrinkage_len_min: row.shrinkage_len_min,
							shrinkage_len_max: row.shrinkage_len_max,
							shrinkage_wid_min: row.shrinkage_wid_min,
							shrinkage_wid_max: row.shrinkage_wid_max,
							count_tolerance_pct: row.count_tolerance_pct || 3.5,
						})
						.then(() => {
							frappe.show_alert({ message: __("已更新【{0}】标准", [row.fiber_name]), indicator: "green" });
							if (onSaved) onSaved();
						});
				});
			}

			renderRows(rows || []);
			dlg.onhide = () => setTimeout(() => dlg.$wrapper && dlg.$wrapper.remove(), 250);
			dlg.show();
		});
	}

	window.YarnUI = {
		MAX_PHOTO_BYTES,
		injectCommonStyles,
		escapeHtml,
		statusPill,
		openWorkGroupPicker,
		openSignaturePad,
		applyDoc,
		compressImageToMaxBytes,
		compressAndUploadPhoto,
		openShelfPickerDialog,
		openFiberStandardsModal,
		WORK_GROUP_ROWS,
	};
})();
