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
		if (document.getElementById("acc-common-css")) return;
		$("<style id='acc-common-css'>").html(`
.acc-panel { display: flex; flex-direction: column; gap: 12px; font-size: 14px; color: #111827; }
.acc-card { border: 1px solid #cbd5e1; border-radius: 12px; background: #fff; padding: 14px; box-shadow: 0 1px 3px rgba(15,23,42,0.05); }
.acc-card-head { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px; padding-bottom: 10px; margin-bottom: 12px; border-bottom: 1px solid #e2e8f0; }
.acc-card-title { font-size: 15.5px; font-weight: 700; color: #0f172a; }
.acc-pill { display: inline-flex; align-items: center; padding: 3px 9px; border-radius: 999px; font-size: 12px; font-weight: 700; white-space: nowrap; }
.acc-pill.blue { background: #dbeafe; color: #1d4ed8; }
.acc-pill.amber { background: #fef3c7; color: #b45309; }
.acc-pill.red { background: #fee2e2; color: #b91c1c; }
.acc-pill.green { background: #dcfce7; color: #15803d; }
.acc-pill.gray { background: #f1f5f9; color: #475569; }
.acc-pill.purple { background: #f3e8ff; color: #7e22ce; }
.acc-actions { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 10px; }
.acc-actions .btn { white-space: normal; overflow-wrap: anywhere; min-height: 44px; font-size: 14px; font-weight: 700; border-radius: 8px; }
.acc-actions .btn-success, .acc-actions .btn-success:hover { background: #1e8449 !important; border-color: #1e8449 !important; color: #fff !important; }
.acc-shelf-toolbar { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-bottom: 10px; }
.acc-shelf-search { max-width: 220px; min-width: 150px; flex: 1 1 160px; }
.acc-shelf-pills { display: flex; flex-wrap: wrap; gap: 4px; align-items: center; }
.acc-shelf-racks { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; align-items: start; }
.acc-shelf-pair { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; border: 1px solid #cbd5e1; border-radius: 10px; background: #f8fafc; padding: 8px; min-width: 0; }
.acc-shelf-pair.single { grid-template-columns: 1fr; }
.acc-shelf-col { min-width: 0; display: flex; flex-direction: column; gap: 5px; }
.acc-shelf-pair:not(.single) .acc-shelf-col:nth-child(2) { padding-left: 8px; border-left: 1px solid #cbd5e1; }
.acc-shelf-col-head { background: #e2e8f0; color: #0f172a; border-radius: 7px; padding: 6px 4px; text-align: center; font-weight: 800; font-size: 13.5px; }
.acc-shelf-col-list { display: flex; flex-direction: column; gap: 5px; }
.acc-shelf-bin { border: 1px solid #cbd5e1; border-radius: 10px; padding: 6px 8px; background: #fff; text-align: left; cursor: pointer; transition: all 0.15s; min-height: 44px; width: 100%; }
.acc-shelf-bin:hover { border-color: #2563eb; background: #eff6ff; }
.acc-shelf-bin.occupied { background: #f0fdf4; border-color: #86efac; }
.acc-shelf-bin.selected { border: 2px solid #2563eb; background: #dbeafe; }
.acc-shelf-code { font-weight: 800; font-size: 13px; color: #0f172a; }
.acc-shelf-sub { font-size: 11px; color: #475569; margin-top: 2px; line-height: 1.3; }
@media (max-width: 767px) {
	.acc-actions { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); }
	.acc-shelf-racks { grid-template-columns: 1fr; }
}
.acc-def-picker-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; max-height: 48vh; overflow: auto; padding: 2px; }
.acc-def-btn { min-width: 0; width: 100%; border: 1px solid #cbd5e1; border-radius: 12px; background: #fff; padding: 10px 10px;
	text-align: left; cursor: pointer; display: flex; flex-direction: column; gap: 3px; box-sizing: border-box; }
.acc-def-btn:hover { border-color: #2563eb; background: #eff6ff; }
.acc-def-btn.sev-Critical { border-left: 4px solid #dc2626; }
.acc-def-btn.sev-Major { border-left: 4px solid #ea580c; }
.acc-def-btn.sev-Minor { border-left: 4px solid #64748b; }
.acc-def-zh { font-size: 13.5px; font-weight: 800; color: #0f172a; line-height: 1.25; word-break: break-word; }
.acc-def-en { font-size: 11.5px; font-weight: 600; color: #475569; line-height: 1.25; word-break: break-word; }
.acc-def-km { font-size: 11.5px; color: #334155; line-height: 1.35; word-break: break-word;
	font-family: "Noto Sans Khmer", "Khmer OS", "Khmer OS System", system-ui, sans-serif; }
.acc-def-meta-row { display: flex; justify-content: space-between; align-items: center; gap: 4px; margin-top: 2px; font-size: 10.5px; color: #64748b; }
.acc-def-inputs { display: grid; grid-template-columns: 90px 90px minmax(0, 1fr); gap: 8px; margin-bottom: 10px; }
@media (max-width: 520px) {
	.acc-def-inputs { grid-template-columns: repeat(2, minmax(0, 1fr)); }
	.acc-def-inputs .acc-def-remark-wrap { grid-column: 1 / -1; }
	.acc-def-picker-grid { gap: 7px; }
	.acc-def-btn { padding: 9px 8px; }
}
		`).appendTo("head");
	}

	function escapeHtml(val) {
		return frappe.utils.escape_html(val == null ? "" : String(val));
	}

	function statusPill(text) {
		const t = String(text || "");
		let cls = "gray";
		if (["合格", "已确认", "已签收", "已完成", "在库", "齐数", "PASS"].includes(t)) cls = "green";
		else if (["特采放行", "部分出库", "超收", "待入库", "待制卡", "在途"].includes(t)) cls = "blue";
		else if (["待QA审核", "待QA确认", "待签收", "待仓库签收", "草稿", "待质检", "待检验", "质检中", "短缺"].includes(t)) cls = "amber";
		else if (["不合格", "已退回", "FAIL"].includes(t)) cls = "red";
		else if (["已退回结案", "已出库"].includes(t)) cls = "purple";
		return '<span class="acc-pill ' + cls + '">' + escapeHtml(t ? __(t) : "-") + "</span>";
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
		dlg.onhide = function () {
			setTimeout(() => {
				if (dlg.$wrapper) dlg.$wrapper.remove();
			}, 250);
		};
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
			app: "accessories_management",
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
			filePrefix: cfg.filePrefix || "acc_photo",
			isPrivate: true,
			doctype: cfg.doctype,
			docname: cfg.docname,
			overlayId: "acc-photo-upload-progress",
		});
	}

	function groupShelfColumns(locations) {
		const map = {};
		(locations || []).forEach((loc) => {
			const zone = String(loc.zone || "其他").trim() || "其他";
			const colIndex = Number(loc.col_index) || 999;
			if (!map[zone]) {
				map[zone] = { zone, colIndex, bins: [] };
			}
			if (colIndex < map[zone].colIndex) {
				map[zone].colIndex = colIndex;
			}
			map[zone].bins.push(loc);
		});
		const columns = Object.values(map).sort((a, b) => {
			if (a.colIndex !== b.colIndex) return a.colIndex - b.colIndex;
			return String(a.zone).localeCompare(String(b.zone));
		});
		columns.forEach((col) => {
			col.bins.sort((a, b) => {
				const ra = Number(a.row_index) || 0;
				const rb = Number(b.row_index) || 0;
				if (ra !== rb) return ra - rb;
				return String(a.location_code || "").localeCompare(String(b.location_code || ""));
			});
			const firstRow = col.bins.length ? Number(col.bins[0].row_index) || 0 : 0;
			const lastRow = col.bins.length ? Number(col.bins[col.bins.length - 1].row_index) || 0 : 0;
			col.rangeLabel =
				firstRow && lastRow
					? firstRow === lastRow
						? String(firstRow)
						: firstRow + "-" + lastRow
					: "";
		});
		return columns;
	}

	function pairShelfColumns(columns) {
		const pairs = [];
		const list = columns || [];
		for (let i = 0; i < list.length; i += 2) {
			pairs.push(list.slice(i, i + 2));
		}
		return pairs;
	}

	function filterShelfLocations(locations, zoneFilter, query) {
		const zf = String(zoneFilter || "ALL").trim();
		const q = String(query || "").trim().toLowerCase();
		return (locations || []).filter((loc) => {
			const zone = String(loc.zone || "其他").trim() || "其他";
			if (zf && zf !== "ALL" && zone !== zf) return false;
			if (!q) return true;
			const code = String(loc.location_code || "").toLowerCase();
			const label = String(loc.display_label || "").toLowerCase();
			const summary = String(loc.summary_text || "").toLowerCase();
			return code.includes(q) || label.includes(q) || summary.includes(q);
		});
	}

	function openShelfPickerDialog(currentCode, onSelect) {
		injectCommonStyles();
		frappe
			.xcall("accessories_management.api.get_shelf_map_for_picker")
			.then((locations) => {
				const allLocs = locations || [];
				const allCols = groupShelfColumns(allLocs);
				const zones = allCols.length ? allCols.map((c) => c.zone) : ["A", "B", "C", "D", "E", "F"];
				let activeZone = "ALL";
				let query = "";

				const dlg = new frappe.ui.Dialog({
					title: __("点选货架位置 / Select Shelf Location"),
					size: "large",
					fields: [{ fieldtype: "HTML", fieldname: "map_html" }],
				});

				const $root = $("<div></div>");
				const $toolbar = $('<div class="acc-shelf-toolbar"></div>').appendTo($root);
				const $search = $(
					'<input type="text" class="form-control input-sm acc-shelf-search" placeholder="搜索货位如 A-12 / 135">'
				).appendTo($toolbar);
				const $pills = $('<div class="acc-shelf-pills"></div>').appendTo($toolbar);
				const $racksWrap = $('<div style="max-height:64vh;overflow:auto;padding:4px 2px;"></div>').appendTo($root);

				function renderPills() {
					$pills.empty();
					const pills = [{ key: "ALL", label: "全部" }].concat(zones.map((z) => ({ key: z, label: z })));
					pills.forEach((p) => {
						$('<button type="button" class="btn btn-xs"></button>')
							.addClass(activeZone === p.key ? "btn-primary" : "btn-default")
							.attr("data-zone", p.key)
							.text(p.label)
							.on("click", function () {
								activeZone = p.key;
								renderPills();
								renderRacks();
							})
							.appendTo($pills);
					});
				}

				function renderRacks() {
					$racksWrap.empty();
					const filtered = filterShelfLocations(allLocs, activeZone, query);
					const pairs = pairShelfColumns(groupShelfColumns(filtered));
					if (!pairs.length) {
						$('<div style="padding:16px;text-align:center;color:#64748b;">未找到匹配的货位</div>').appendTo(
							$racksWrap
						);
						return;
					}
					const $racks = $('<div class="acc-shelf-racks"></div>').appendTo($racksWrap);
					pairs.forEach((pair) => {
						const $pair = $('<div class="acc-shelf-pair"></div>')
							.toggleClass("single", pair.length === 1)
							.appendTo($racks);
						pair.forEach((col) => {
							const $col = $('<div class="acc-shelf-col"></div>').appendTo($pair);
							const headText = col.rangeLabel ? col.zone + " (" + col.rangeLabel + ")" : col.zone;
							$('<div class="acc-shelf-col-head"></div>').text(headText).appendTo($col);
							const $list = $('<div class="acc-shelf-col-list"></div>').appendTo($col);
							col.bins.forEach((b) => {
								const occ = Number(b.item_count || 0);
								const isSel = currentCode && currentCode === b.location_code;
								const $btn = $('<button type="button" class="acc-shelf-bin"></button>')
									.toggleClass("occupied", occ > 0)
									.toggleClass("selected", Boolean(isSel))
									.on("click", function () {
										dlg.hide();
										if (onSelect) onSelect(b.location_code, b);
									})
									.appendTo($list);
								$('<div class="acc-shelf-code"></div>').text(b.location_code).appendTo($btn);
								$('<div class="acc-shelf-sub"></div>')
									.text(occ > 0 ? "在库 " + occ + " 项 · " + (b.summary_text || "") : "空闲货位")
									.appendTo($btn);
							});
						});
					});
				}

				$search.on("input", function () {
					query = $(this).val() || "";
					renderRacks();
				});

				renderPills();
				renderRacks();

				dlg.fields_dict.map_html.$wrapper.empty().append($root);
				dlg.onhide = function () {
					setTimeout(() => {
						if (dlg.$wrapper) dlg.$wrapper.remove();
					}, 250);
				};
				dlg.show();
			})
			.catch((err) => frappe.msgprint(__("加载货架位置失败: {0}", [err && err.message ? err.message : ""])));
	}

	function openCameraAutoSaveDialog(opts) {
		injectCommonStyles();
		const cfg = opts || {};
		const def = cfg.defect || {};
		if (!window.ErpCamera || !window.ErpCamera.open) {
			frappe.msgprint(__("拍照组件未加载，请刷新页面"));
			return;
		}
		const defectCardHtml =
			'<div class="acc-card" style="background:#f8fafc;padding:12px;">' +
			'<div style="font-size:13px;color:#475569;margin-bottom:4px;">' +
			escapeHtml(cfg.accessoryType || "") +
			" · " +
			statusPill(def.category || "Major") +
			"</div>" +
			'<div class="acc-def-zh">' +
			escapeHtml(def.defect_name_zh || def.name || "") +
			"</div>" +
			(def.defect_name_en ? '<div class="acc-def-en">' + escapeHtml(def.defect_name_en) + "</div>" : "") +
			(def.defect_name_km ? '<div class="acc-def-km">' + escapeHtml(def.defect_name_km) + "</div>" : "") +
			'<div style="font-size:12px;color:#475569;margin-top:6px;">' +
			__("疵品 {0} 件 · 疵点 {1} 点", [cfg.qty || 1, cfg.defect_qty || 1]) +
			(cfg.remark ? " · " + escapeHtml(cfg.remark) : "") +
			"</div></div>";

		const payloadWith = (photoUrl) => ({
			defect: def,
			qty: cfg.qty || 1,
			defect_qty: cfg.defect_qty || 1,
			remark: cfg.remark || "",
			photo: photoUrl || "",
		});
		const savePayload = (photoUrl) =>
			cfg.onSave({
				defect: def,
				qty: cfg.qty || 1,
				defect_qty: cfg.defect_qty || 1,
				remark: cfg.remark || "",
				photo: photoUrl || "",
			});

		return window.ErpCamera.open({
			title: __("拍照记录疵点并自动保存 / Defect Photo"),
			landscape: true,
			maxBytes: MAX_PHOTO_BYTES,
			filePrefix: "acc_qc_defect",
			isPrivate: true,
			doctype: cfg.doctype,
			docname: cfg.docname,
			headerHtml: defectCardHtml,
			skipLabel: __("跳过拍照直接保存"),
			onSkip: () => savePayload(""),
			onUploaded: (url) => savePayload(url),
			// 点完成马上关框，后台上传并保存疵点；cfg.onPreview 可先用本地照片显示一行
			background: true,
			doneMessage: cfg.doneMessage,
			onPreview: (localUrl) => cfg.onPreview && cfg.onPreview(payloadWith(localUrl)),
			onFailed: (localUrl) => cfg.onFailed && cfg.onFailed(payloadWith(localUrl)),
			// 放弃上传照片时，疵点照样保存（不带照片），不丢记录
			onDropped: (localUrl) => {
				if (cfg.onFailed) cfg.onFailed(payloadWith(localUrl));
				return Promise.resolve(savePayload("")).then(
					() => frappe.show_alert({ message: __("疵点已保存（无照片）"), indicator: "orange" }),
					(err) => frappe.msgprint((err && err.message) || __("保存失败，请重试"))
				);
			},
		});
	}

	function openTrilingualDefectFlow(opts) {
		injectCommonStyles();
		const cfg = opts || {};
		const loadDefects = cfg.defects
			? Promise.resolve(cfg.defects)
			: frappe.xcall(
					"accessories_management.accessories_management.doctype.accessory_quality_inspection.accessory_quality_inspection.get_active_defects"
			  );

		return loadDefects.then((defects) => {
			const dlg = new frappe.ui.Dialog({
				title: cfg.title || __("选择疵点（三语） / Select Defect"),
				size: "large",
				fields: [{ fieldtype: "HTML", fieldname: "picker_html" }],
			});

			let activeGrade = cfg.defaultGrade || "ALL";
			let qtyVal = Math.max(1, Number(cfg.defaultQty) || 1);
			let dqtyVal = Math.max(qtyVal, Number(cfg.defaultDefectQty) || qtyVal);
			let remarkVal = cfg.defaultRemark || "";
			const targetCat = cfg.accessoryCategory || "";

			const sortedDefects = (defects || []).slice().sort((a, b) => {
				const aMatch = targetCat && a.applicable_category === targetCat ? 0 : 1;
				const bMatch = targetCat && b.applicable_category === targetCat ? 0 : 1;
				if (aMatch !== bMatch) return aMatch - bMatch;
				return 0;
			});

			function render() {
				const $w = dlg.fields_dict.picker_html.$wrapper;
				const grades = [
					{ key: "ALL", label: __("全部 All") },
					{ key: "Critical", label: "Critical" },
					{ key: "Major", label: "Major" },
					{ key: "Minor", label: "Minor" },
				];
				let html =
					'<div class="acc-def-inputs">' +
					'<div><label style="font-size:11.5px;color:#475569;margin-bottom:2px;display:block;">' +
					__("疵品数(件)") +
					'</label><input type="number" min="1" class="form-control input-sm" data-inp="qty" value="' +
					qtyVal +
					'"></div>' +
					'<div><label style="font-size:11.5px;color:#475569;margin-bottom:2px;display:block;">' +
					__("疵点数(点)") +
					'</label><input type="number" min="1" class="form-control input-sm" data-inp="dqty" value="' +
					dqtyVal +
					'"></div>' +
					'<div class="acc-def-remark-wrap"><label style="font-size:11.5px;color:#475569;margin-bottom:2px;display:block;">' +
					__("备注") +
					'</label><input type="text" class="form-control input-sm" data-inp="remark" value="' +
					escapeHtml(remarkVal) +
					'" placeholder="' +
					__("可选说明") +
					'"></div></div>';

				html += '<div style="display:flex;flex-wrap:wrap;gap:6px;margin-bottom:10px;">';
				grades.forEach((g) => {
					html +=
						'<button type="button" class="btn btn-sm ' +
						(activeGrade === g.key ? "btn-primary" : "btn-default") +
						'" data-grade="' +
						g.key +
						'">' +
						escapeHtml(g.label) +
						"</button>";
				});
				html += "</div><div class='acc-def-picker-grid'>";

				sortedDefects
					.filter((d) => activeGrade === "ALL" || d.category === activeGrade)
					.forEach((d) => {
						html +=
							'<button type="button" class="acc-def-btn sev-' +
							escapeHtml(d.category || "Major") +
							'" data-defect="' +
							escapeHtml(d.name) +
							'">' +
							'<div class="acc-def-zh">' +
							escapeHtml(d.defect_name_zh || d.name) +
							"</div>" +
							(d.defect_name_en ? '<div class="acc-def-en">' + escapeHtml(d.defect_name_en) + "</div>" : "") +
							(d.defect_name_km ? '<div class="acc-def-km">' + escapeHtml(d.defect_name_km) + "</div>" : "") +
							'<div class="acc-def-meta-row"><span>' +
							escapeHtml(d.category || "Major") +
							"</span><span>" +
							escapeHtml(__(d.applicable_category || "全部")) +
							"</span></div></button>";
					});
				html += "</div>";
				$w.html(html);

				$w.find('[data-inp="qty"]').on("input", function () {
					qtyVal = Math.max(1, parseInt(this.value || "1", 10) || 1);
				});
				$w.find('[data-inp="dqty"]').on("input", function () {
					dqtyVal = Math.max(1, parseInt(this.value || "1", 10) || 1);
				});
				$w.find('[data-inp="remark"]').on("input", function () {
					remarkVal = this.value || "";
				});
				$w.find("[data-grade]").on("click", function () {
					activeGrade = $(this).attr("data-grade");
					render();
				});
				$w.find("[data-defect]").on("click", function () {
					const code = $(this).attr("data-defect");
					const def = sortedDefects.find((x) => x.name === code);
					if (!def) return;
					const finalQty = Math.max(1, qtyVal);
					const finalDqty = Math.max(finalQty, dqtyVal);
					dlg.hide();
					openCameraAutoSaveDialog({
						defect: def,
						qty: finalQty,
						defect_qty: finalDqty,
						remark: remarkVal,
						accessoryType: cfg.accessoryType,
						doctype: cfg.doctype,
						docname: cfg.docname,
						onSave: cfg.onSave,
						onPreview: cfg.onPreview,
						onFailed: cfg.onFailed,
						doneMessage: cfg.doneMessage,
					});
				});
			}

			render();
			dlg.onhide = () => setTimeout(() => dlg.$wrapper && dlg.$wrapper.remove(), 250);
			dlg.show();
		});
	}

	window.AccessoriesUI = {
		MAX_PHOTO_BYTES,
		injectCommonStyles,
		escapeHtml,
		statusPill,
		openWorkGroupPicker,
		openSignaturePad,
		applyDoc,
		compressImageToMaxBytes,
		compressAndUploadPhoto,
		groupShelfColumns,
		pairShelfColumns,
		filterShelfLocations,
		openShelfPickerDialog,
		openTrilingualDefectFlow,
		WORK_GROUP_ROWS,
	};
})();
