/* Touch signatures: compact on the phone, send with the submit/sign request, time each step.
 *
 * Shared copy: edit scripts/shared_js/signature_compact.js, then run scripts/sync_shared_js.py.
 *
 *   ErpSignature.open(opts)           -> the one signature dialog every module uses (4:3 pad,
 *                                        清除 / 取消 / 确认). Resolves with what opts.onConfirm returns
 *                                        (or {signature, signer_name, remarks, values}); rejects
 *                                        Error("cancelled") when closed. See open() below for options.
 *   ErpSignature.compact(canvas)      -> PNG data URL: cropped to the ink, fitted into 480×240,
 *                                        4 gray levels (a few KB). The server stores it as a
 *                                        2-bit PNG file (see signature_store.py), so no separate
 *                                        upload request is needed.
 *   ErpSignature.timer(app, flow)     -> t.mark("compress") / t.mark("request") / t.mark("render"),
 *                                        t.done(extra): console line + POST to <app>.signature_store.log_timing.
 *   ErpSignature.applyDoc(frm, doc)   -> show the doc a sign API returned without reloading it.
 */
(function () {
	"use strict";
	if (window.ErpSignature) return;

	var MAX_W = 480;
	var MAX_H = 240;
	var PAD_CSS = 12;

	function now() {
		return window.performance && performance.now ? performance.now() : Date.now();
	}

	function inkBox(canvas) {
		var w = canvas.width;
		var h = canvas.height;
		var data = canvas.getContext("2d").getImageData(0, 0, w, h).data;
		var minX = w, minY = h, maxX = -1, maxY = -1;
		for (var y = 0; y < h; y += 2) {
			for (var x = 0; x < w; x += 2) {
				var i = (y * w + x) * 4;
				// ink = visible and dark; transparent and white backgrounds are both skipped
				if (data[i + 3] > 40 && data[i] + data[i + 1] + data[i + 2] < 480) {
					if (x < minX) minX = x;
					if (x > maxX) maxX = x;
					if (y < minY) minY = y;
					if (y > maxY) maxY = y;
				}
			}
		}
		if (maxX < 0) return { x: 0, y: 0, w: w, h: h };
		var pad = Math.round((PAD_CSS * w) / Math.max(1, canvas.clientWidth || w));
		var sx = Math.max(0, minX - pad);
		var sy = Math.max(0, minY - pad);
		return { x: sx, y: sy, w: Math.min(w, maxX + 2 + pad) - sx, h: Math.min(h, maxY + 2 + pad) - sy };
	}

	function compact(canvas, opts) {
		var o = opts || {};
		var maxW = o.maxWidth || MAX_W;
		var maxH = o.maxHeight || MAX_H;
		var box = inkBox(canvas);
		var scale = Math.min(1, maxW / box.w, maxH / box.h);
		var out = document.createElement("canvas");
		out.width = Math.max(1, Math.round(box.w * scale));
		out.height = Math.max(1, Math.round(box.h * scale));
		var ctx = out.getContext("2d");
		ctx.fillStyle = "#fff";
		ctx.fillRect(0, 0, out.width, out.height);
		ctx.imageSmoothingEnabled = true;
		ctx.imageSmoothingQuality = "high";
		ctx.drawImage(canvas, box.x, box.y, box.w, box.h, 0, 0, out.width, out.height);
		// 4 gray levels: the PNG gets much smaller and the server re-encodes it as 2-bit anyway
		var img = ctx.getImageData(0, 0, out.width, out.height);
		var px = img.data;
		for (var i = 0; i < px.length; i += 4) {
			var g = (px[i] * 299 + px[i + 1] * 587 + px[i + 2] * 114) / 1000;
			var level = Math.min(3, Math.floor(g / 64)) * 85;
			px[i] = px[i + 1] = px[i + 2] = level;
			px[i + 3] = 255;
		}
		ctx.putImageData(img, 0, 0);
		return out.toDataURL("image/png");
	}

	function dataUrlBytes(url) {
		var comma = (url || "").indexOf(",");
		return comma < 0 ? 0 : Math.round(((url.length - comma - 1) * 3) / 4);
	}

	function timer(app, flow) {
		var start = now();
		var last = start;
		var info = { app: app, flow: flow };
		return {
			mark: function (step) {
				var t = now();
				info[step + "_ms"] = Math.round(t - last);
				last = t;
				return this;
			},
			has: function (step) {
				return info[step + "_ms"] !== undefined;
			},
			/* close the open step: "request" if the caller did not mark it, else "render" */
			finish: function (extra) {
				if (!this.has("request")) this.mark("request");
				else if (!this.has("render")) this.mark("render");
				return this.done(extra);
			},
			set: function (key, value) {
				info[key] = value;
				return this;
			},
			done: function (extra) {
				var k;
				if (extra) for (k in extra) info[k] = extra[k];
				info.total_ms = Math.round(now() - start);
				if (info.ok === undefined) info.ok = true;
				if (window.console && console.info) console.info("[signature]", JSON.stringify(info));
				try {
					var token = (window.frappe && frappe.csrf_token) || "";
					var body = new URLSearchParams();
					body.append("data", JSON.stringify(info));
					fetch("/api/method/" + app + ".signature_store.log_timing", {
						method: "POST",
						keepalive: true,
						credentials: "same-origin",
						headers: { "X-Frappe-CSRF-Token": token, Accept: "application/json" },
						body: body,
					}).catch(function () {});
				} catch (e) {
					/* timing is best effort */
				}
				return info;
			},
		};
	}

	var CSS =
		".erp-sig-wrap{display:flex;flex-direction:column;gap:10px}" +
		".erp-sig-hint{font-size:14px;color:#64748b;line-height:1.4}" +
		".erp-sig-pad{position:relative;width:100%;max-width:calc(55vh * 4 / 3);margin:0 auto;aspect-ratio:4/3;" +
		"background:#fff;border:2px dashed #c3ccd6;border-radius:10px;overflow:hidden}" +
		".erp-sig-pad canvas{position:absolute;inset:0;width:100%;height:100%;touch-action:none;cursor:crosshair;display:block}" +
		".erp-sig-ph{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;color:#cbd5e1;" +
		"font-size:20px;pointer-events:none;user-select:none}" +
		/* 清除 / 确认 两个按钮一样大（Ping 2026-12-07） */
		".erp-sig-actions{display:grid;grid-template-columns:1fr 1fr;gap:12px}" +
		".erp-sig-actions .btn{width:100%;min-width:0;min-height:56px;padding:6px 8px;font-size:16px;font-weight:700;" +
		"white-space:normal;line-height:1.2;display:flex;flex-direction:column;align-items:center;justify-content:center}" +
		".erp-sig-en{display:block;font-size:.85em;font-weight:inherit;opacity:.85;line-height:1.25}" +
		".erp-sig-actions .btn .erp-sig-en{font-size:12px;font-weight:600;margin-top:2px}" +
		".modal-title .erp-sig-en{font-size:13px;font-weight:600;margin-top:2px}" +
		".erp-sig-ph{flex-direction:column;text-align:center}" +
		".erp-sig-actions .erp-sig-ok,.erp-sig-actions .erp-sig-ok:hover,.erp-sig-actions .erp-sig-ok:focus{" +
		"background:#1e8449!important;border-color:#1e8449!important;color:#fff!important}" +
		".erp-sig-actions .btn[disabled]{opacity:.75}";

	function t(text) {
		return window.__ ? __(text) : text;
	}

	function esc(text) {
		return String(text == null ? "" : text).replace(/[&<>"']/g, function (c) {
			return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
		});
	}

	/* 中英双语，英文另起一行（Ping 2026-12-07）。
	 * 调用方传的「中文 English」混合文字按最后一个中文字拆开；纯中文补上默认英文。 */
	var SPLIT_RE = /^(.*[\u3000-\u303f\u3400-\u9fff\uf900-\ufaff\uff00-\uffef][^A-Za-z]*?)\s*\/?\s*([A-Za-z].*)$/;

	function parts(zh, en) {
		var text = String(t(zh) == null ? "" : t(zh)).trim();
		var m = SPLIT_RE.exec(text);
		if (m) return [m[1].trim(), m[2].trim()];
		if (/[A-Za-z]/.test(text)) return [text, ""];
		return [text, en || ""];
	}

	/* 纯文字（aria-label 等不能换行的地方） */
	function bi(zh, en) {
		var p = parts(zh, en);
		return p[1] ? p[0] + " / " + p[1] : p[0];
	}

	/* HTML：中文一行，英文下一行 */
	function biHtml(zh, en) {
		var p = parts(zh, en);
		return esc(p[0]) + (p[1] ? '<span class="erp-sig-en">' + esc(p[1]) + "</span>" : "");
	}

	function ensureCss() {
		if (document.getElementById("erp-sig-css")) return;
		var style = document.createElement("style");
		style.id = "erp-sig-css";
		style.textContent = CSS;
		document.head.appendChild(style);
	}

	/* opts:
	 *   title (+ titleEn), hint (+ hintEn), summaryHtml (trusted HTML above the pad), placeholder
	 *   okLabel (+ okLabelEn, default "Confirm") / clearLabel / busyLabel
	 *   Every text is Chinese with the English on the next line; "中文 English" labels from callers are split
	 *   at the last Chinese character, Chinese-only ones get the default English.
	 *   Two equal buttons (清除 Clear / 确认); the dialog's × closes it (= cancel).
	 *   fields: extra frappe.ui.Dialog fields shown above the pad; onRender(dialog) fills HTML ones
	 *   askSignerName, signerLabel, defaultSignerName
	 *   askRemarks, remarksLabel, remarksRequired
	 *   validate(values) -> error message or falsy (checked before compressing)
	 *   onConfirm(result) -> value or Promise; the dialog stays open (button busy) until it settles,
	 *                        closes on success, re-enables on failure.
	 *                        result = {signature, signer_name, remarks, values, timer}
	 *   app, flow, doctype: names for the timing log (timing is skipped without app)
	 */
	function open(opts) {
		var o = opts || {};
		ensureCss();
		return new Promise(function (resolve, reject) {
			var settled = false;
			var busy = false;
			var fields = (o.fields || []).slice();
			if (o.askSignerName) {
				fields.push({
					fieldtype: "Data",
					fieldname: "signer_name",
					label: parts(o.signerLabel || "签名人姓名", "Signer name")[0],
					default: o.defaultSignerName || "",
				});
			}
			if (o.askRemarks) {
				fields.push({
					fieldtype: "Small Text",
					fieldname: "remarks",
					label: parts(o.remarksLabel || "说明 / 备注", "Remarks")[0],
					reqd: o.remarksRequired ? 1 : 0,
				});
			}
			fields.push({ fieldtype: "HTML", fieldname: "erp_sig_pad" });
			var dlg = new frappe.ui.Dialog({ title: bi(o.title || "签名确认", o.titleEn || "Signature"), size: "large", fields: fields });
			dlg.$wrapper.find(".modal-title").html(biHtml(o.title || "签名确认", o.titleEn || "Signature"));
			if (o.askSignerName) {
				dlg.fields_dict.signer_name.$wrapper.find(".control-label").html(biHtml(o.signerLabel || "签名人姓名", "Signer name"));
			}
			if (o.askRemarks) {
				dlg.fields_dict.remarks.$wrapper.find(".control-label").html(biHtml(o.remarksLabel || "说明 / 备注", "Remarks"));
			}
			var $w = dlg.fields_dict.erp_sig_pad.$wrapper;
			var okHtml = biHtml(o.okLabel || "确认签名", o.okLabelEn || "Confirm");
			var busyHtml = biHtml(o.busyLabel || "保存中…", "Saving…");
			$w.html(
				'<div class="erp-sig-wrap">' +
					(o.summaryHtml || "") +
					'<div class="erp-sig-hint">' + biHtml(o.hint || "请用手指或鼠标在框内签名", o.hintEn || "Please sign with your finger or mouse") + "</div>" +
					'<div class="erp-sig-pad"><canvas></canvas><div class="erp-sig-ph">' +
					biHtml(o.placeholder || "在此签名", "Sign here") + "</div></div>" +
					'<div class="erp-sig-actions">' +
					'<button type="button" class="btn btn-default erp-sig-clear">' + biHtml(o.clearLabel || "清除", "Clear") + "</button>" +
					'<button type="button" class="btn erp-sig-ok">' + okHtml + "</button>" +
					"</div></div>"
			);
			var pad = $w.find(".erp-sig-pad")[0];
			var canvas = $w.find("canvas")[0];
			canvas.setAttribute("aria-label", bi("触屏签名", "Signature pad"));
			var ctx = canvas.getContext("2d");
			var $ok = $w.find(".erp-sig-ok");
			var $ph = $w.find(".erp-sig-ph");
			var inked = 0;
			var drawing = null;
			var last = null;

			function setup() {
				var r = pad.getBoundingClientRect();
				var dpr = window.devicePixelRatio || 1;
				var w = Math.max(1, Math.round(r.width * dpr));
				var h = Math.max(1, Math.round(r.height * dpr));
				if (canvas.width === w && canvas.height === h && inked) return;
				canvas.width = w;
				canvas.height = h;
				ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
				ctx.fillStyle = "#fff";
				ctx.fillRect(0, 0, r.width, r.height);
				ctx.lineWidth = 2.6;
				ctx.lineCap = "round";
				ctx.lineJoin = "round";
				ctx.strokeStyle = "#0f172a";
				inked = 0;
				$ph.show();
			}
			function pos(e) {
				var r = canvas.getBoundingClientRect();
				return { x: e.clientX - r.left, y: e.clientY - r.top };
			}
			canvas.addEventListener("pointerdown", function (e) {
				if (busy || drawing !== null || (e.button !== undefined && e.button > 0)) return;
				e.preventDefault();
				if (!canvas.width || canvas.width < 2) setup();
				drawing = e.pointerId;
				last = pos(e);
				if (canvas.setPointerCapture) canvas.setPointerCapture(e.pointerId);
				ctx.beginPath();
				ctx.arc(last.x, last.y, ctx.lineWidth / 2, 0, Math.PI * 2);
				ctx.fillStyle = ctx.strokeStyle;
				ctx.fill();
				inked += 1;
				$ph.hide();
			});
			canvas.addEventListener("pointermove", function (e) {
				if (drawing !== e.pointerId) return;
				e.preventDefault();
				var p = pos(e);
				ctx.beginPath();
				ctx.moveTo(last.x, last.y);
				ctx.lineTo(p.x, p.y);
				ctx.stroke();
				inked += Math.abs(p.x - last.x) + Math.abs(p.y - last.y);
				last = p;
			});
			["pointerup", "pointercancel", "lostpointercapture"].forEach(function (type) {
				canvas.addEventListener(type, function (e) {
					if (drawing === e.pointerId) drawing = null;
				});
			});
			canvas.addEventListener("touchmove", function (e) { e.preventDefault(); }, { passive: false });

			function setBusy(on) {
				busy = on;
				$w.find("button").prop("disabled", on);
				$ok.html(on ? busyHtml : okHtml);
				dlg.$wrapper.find(".modal-header .btn-modal-close").prop("disabled", on);
			}

			$w.on("click", ".erp-sig-clear", function () {
				canvas.width = 0;
				setup();
			});
			$ok.on("click", function () {
				if (busy) return;
				if (inked < 12) {
					frappe.show_alert({ message: biHtml("请先签名", "Please sign first"), indicator: "orange" });
					return;
				}
				var values = dlg.get_values(true) || {};
				var signer = o.askSignerName ? String(values.signer_name || "").trim() : "";
				var remarks = o.askRemarks ? String(values.remarks || "").trim() : "";
				if (o.askRemarks && o.remarksRequired && !remarks) {
					frappe.msgprint(biHtml("请填写原因或说明", "Please enter the reason"));
					return;
				}
				var problem = o.validate ? o.validate(values) : null;
				if (problem) {
					frappe.msgprint(problem);
					return;
				}
				setBusy(true);
				var tm = o.app ? timer(o.app, o.flow || "") : null;
				if (tm && o.doctype) tm.set("doctype", o.doctype);
				var signature;
				try {
					signature = compact(canvas);
				} catch (err) {
					setBusy(false);
					frappe.msgprint(biHtml("签名生成失败，请重试", "Could not read the signature, please try again"));
					return;
				}
				if (tm) tm.mark("compress").set("bytes", dataUrlBytes(signature));
				var result = { signature: signature, signer_name: signer, remarks: remarks, values: values, timer: tm };
				Promise.resolve()
					.then(function () {
						return o.onConfirm ? o.onConfirm(result) : result;
					})
					.then(function (value) {
						if (tm) tm.finish();
						settled = true;
						busy = false;
						dlg.hide();
						resolve(value);
					})
					.catch(function (err) {
						if (tm) tm.finish({ ok: false });
						setBusy(false);
						if (err && err.message && err.message !== "cancelled" && !err._server_messages) {
							frappe.show_alert({ message: biHtml("签名未保存，请重试", "Signature not saved, please try again"), indicator: "red" });
						}
					});
			});

			if (o.onRender) o.onRender(dlg);
			dlg.onhide = function () {
				if (!settled) {
					settled = true;
					reject(new Error("cancelled"));
				}
				setTimeout(function () {
					if (dlg.$wrapper) dlg.$wrapper.remove();
				}, 400);
			};
			dlg.$wrapper.one("shown.bs.modal", function () {
				canvas.width = 0;
				setup();
			});
			dlg.show();
			setTimeout(function () {
				if (!inked) setup();
			}, 300);
		});
	}

	function applyDoc(frm, doc) {
		if (doc && doc.doctype === frm.doctype && doc.name === frm.doc.name) {
			var synced = frappe.model.sync(doc);
			if (Array.isArray(synced) && synced[0]) frm.doc = synced[0];
			if (frm.doc) delete frm.doc.__unsaved;
			frm.refresh();
			return Promise.resolve(frm);
		}
		return frm.reload_doc();
	}

	window.ErpSignature = {
		MAX_W: MAX_W,
		MAX_H: MAX_H,
		open: open,
		compact: compact,
		bytes: dataUrlBytes,
		timer: timer,
		applyDoc: applyDoc,
	};
})();
