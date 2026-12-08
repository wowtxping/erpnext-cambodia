// Shared camera & album photo picker + 100 KB compression + XHR upload.
// background: true closes the dialog at 完成 and uploads + saves in a small
// tray at the bottom (thumbnail, retry on failure, toast when saved).
// Canonical copy: scripts/shared_js/photo_camera.js. Each app that takes
// photos ships an identical copy in its public/js (apps are installed
// independently); run scripts/sync_shared_js.py after editing.
(function (root) {
	"use strict";
	var VERSION = 2;
	if (root.ErpCamera && root.ErpCamera.version >= VERSION) return;

	var MAX_PHOTO_BYTES = 100 * 1024;
	var PREF_KEY = "erp_preferred_rear_cam";
	var STYLE_ID = "erp-cam-css";

	function t(msg, args) {
		if (typeof root.__ === "function") return root.__(msg, args);
		return String(msg).replace(/\{(\d+)\}/g, function (m, i) {
			return args && args[i] !== undefined ? args[i] : m;
		});
	}

	function normalizeLabel(label) {
		return String(label || "")
			.trim()
			.toLowerCase()
			.replace(/\s+/g, " ");
	}

	function isFrontLabel(label) {
		return /front|user|前置|selfie|facetime/i.test(String(label || ""));
	}

	function scoreRearCamera(device, index) {
		var label = String((device && device.label) || "").toLowerCase();
		if (isFrontLabel(label)) return -9999;
		var score = 0;
		if (/tele|长焦|periscope|潜望|zoom/i.test(label)) score -= 1000;
		if (/macro|微距|depth|景深|mono|黑白|tof|\bir\b|红外/i.test(label)) score -= 800;
		if (/ultra|超广|0\.5|0\.6|wide\s*2|fisheye/i.test(label)) score -= 500;
		if (/\bcamera2?\s*0\b/i.test(label)) score += 500;
		if (/\bmain\b|primary|主摄|standard|\b1x\b/i.test(label)) score += 300;
		if (/back|rear|environment|后置/i.test(label)) score += 120;
		var camMatch = label.match(/\bcamera2?\s*(\d+)\b/i);
		if (camMatch) {
			score -= parseInt(camMatch[1], 10) * 20;
		}
		score -= index;
		return score;
	}

	function selectRearCandidates(devices) {
		var videos = (devices || [])
			.map(function (d, idx) {
				return { device: d, idx: idx };
			})
			.filter(function (x) {
				return x.device && x.device.kind === "videoinput" && x.device.deviceId;
			});
		if (!videos.length) return [];
		var nonFront = videos.filter(function (x) {
			return !isFrontLabel(x.device.label);
		});
		var pool = nonFront.length ? nonFront : videos;
		pool.sort(function (a, b) {
			return scoreRearCamera(b.device, b.idx) - scoreRearCamera(a.device, a.idx);
		});
		return pool.map(function (x) {
			return x.device;
		});
	}

	function stopStream(mediaStream) {
		if (!mediaStream || !mediaStream.getTracks) return;
		mediaStream.getTracks().forEach(function (track) {
			try {
				track.stop();
			} catch (_e) {}
		});
	}

	function applyLensConstraints(mediaStream) {
		try {
			var track = mediaStream && mediaStream.getVideoTracks && mediaStream.getVideoTracks()[0];
			if (!track || !track.getCapabilities || !track.applyConstraints) {
				return Promise.resolve();
			}
			var caps = track.getCapabilities() || {};
			var adv = {};
			if (Array.isArray(caps.focusMode) && caps.focusMode.indexOf("continuous") !== -1) {
				adv.focusMode = "continuous";
			}
			if (
				caps.zoom &&
				typeof caps.zoom.min === "number" &&
				typeof caps.zoom.max === "number" &&
				caps.zoom.min <= 1 &&
				caps.zoom.max >= 1
			) {
				adv.zoom = 1;
			}
			if (Object.keys(adv).length > 0) {
				return track.applyConstraints({ advanced: [adv] }).catch(function () {});
			}
		} catch (_e) {}
		return Promise.resolve();
	}

	function delay(ms) {
		if (!(ms > 0)) return Promise.resolve();
		return new Promise(function (resolve) {
			setTimeout(resolve, ms);
		});
	}

	function loadPreferredCamera(legacyPrefKey) {
		var raw = "";
		try {
			if (root.localStorage) {
				raw = root.localStorage.getItem(PREF_KEY) || "";
				if (!raw && legacyPrefKey) {
					var legacy = root.localStorage.getItem(legacyPrefKey) || "";
					if (legacy) raw = legacy;
				}
			}
		} catch (_e) {
			return null;
		}
		if (!raw) return null;
		try {
			var parsed = JSON.parse(raw);
			if (parsed && typeof parsed === "object") {
				return {
					deviceId: String(parsed.deviceId || ""),
					label: normalizeLabel(parsed.label || ""),
					groupId: String(parsed.groupId || ""),
					index: typeof parsed.index === "number" ? parsed.index : -1,
					total: typeof parsed.total === "number" ? parsed.total : 0,
				};
			}
		} catch (_e) {}
		return {
			deviceId: String(raw),
			label: "",
			groupId: "",
			index: -1,
			total: 0,
		};
	}

	function savePreferredCamera(cam, index, total) {
		if (!cam) return;
		var payload = {
			deviceId: String(cam.deviceId || ""),
			label: normalizeLabel(cam.label || ""),
			groupId: String(cam.groupId || ""),
			index: typeof index === "number" ? index : 0,
			total: typeof total === "number" ? total : 0,
			updatedAt: Date.now(),
		};
		try {
			if (root.localStorage) {
				root.localStorage.setItem(PREF_KEY, JSON.stringify(payload));
			}
		} catch (_e) {}
	}

	function findPreferredCamera(rearCameras, pref) {
		if (!rearCameras || !rearCameras.length || !pref) return null;
		var i;
		if (pref.deviceId) {
			for (i = 0; i < rearCameras.length; i++) {
				if (rearCameras[i].deviceId === pref.deviceId) return rearCameras[i];
			}
		}
		if (pref.label) {
			var labelMatches = [];
			for (i = 0; i < rearCameras.length; i++) {
				if (normalizeLabel(rearCameras[i].label) === pref.label) {
					labelMatches.push({ cam: rearCameras[i], idx: i });
				}
			}
			if (labelMatches.length === 1) return labelMatches[0].cam;
			if (labelMatches.length > 1) {
				if (pref.groupId) {
					for (i = 0; i < labelMatches.length; i++) {
						if (labelMatches[i].cam.groupId === pref.groupId) return labelMatches[i].cam;
					}
				}
				if (typeof pref.index === "number" && pref.index >= 0) {
					labelMatches.sort(function (a, b) {
						return Math.abs(a.idx - pref.index) - Math.abs(b.idx - pref.index);
					});
				}
				return labelMatches[0].cam;
			}
		}
		if (pref.groupId) {
			var groupMatches = [];
			for (i = 0; i < rearCameras.length; i++) {
				if (rearCameras[i].groupId === pref.groupId) {
					groupMatches.push(rearCameras[i]);
				}
			}
			if (groupMatches.length === 1) return groupMatches[0];
		}
		if (typeof pref.index === "number" && pref.index >= 0 && pref.index < rearCameras.length) {
			var allBlankLabels = rearCameras.every(function (d) {
				return !normalizeLabel(d.label);
			});
			if (pref.total === rearCameras.length || allBlankLabels) {
				return rearCameras[pref.index];
			}
		}
		return null;
	}

	function openDeviceStream(deviceId, delayMs) {
		var md = root.navigator && root.navigator.mediaDevices;
		if (!md || !md.getUserMedia) return Promise.reject(new Error("No camera"));
		return delay(delayMs || 0).then(function () {
			return md
				.getUserMedia({
					video: {
						deviceId: { exact: deviceId },
						width: { ideal: 960 },
						height: { ideal: 1280 },
						aspectRatio: { ideal: 3 / 4 },
					},
					audio: false,
				})
				.catch(function () {
					return delay(150).then(function () {
						return md.getUserMedia({
							video: { deviceId: { exact: deviceId } },
							audio: false,
						});
					});
				});
		});
	}

	function openPreferredStream(prefOrId) {
		var md = root.navigator && root.navigator.mediaDevices;
		if (!md || !md.getUserMedia) return Promise.reject(new Error("No camera"));
		var pref =
			prefOrId && typeof prefOrId === "object"
				? prefOrId
				: prefOrId
					? { deviceId: String(prefOrId), label: "", groupId: "", index: -1, total: 0 }
					: null;
		var fallbackEnv = function () {
			return md.getUserMedia({
				video: { facingMode: { ideal: "environment" }, width: { ideal: 960 }, height: { ideal: 1280 }, aspectRatio: { ideal: 3 / 4 } },
				audio: false,
			});
		};
		var safeEnum = function () {
			return md.enumerateDevices ? md.enumerateDevices().catch(function () { return []; }) : Promise.resolve([]);
		};
		var findIdx = function (list, id) {
			for (var i = 0; i < list.length; i++) {
				if (list[i].deviceId === id) return i;
			}
			return 0;
		};

		return safeEnum().then(function (devices) {
			var videoInputs = (devices || []).filter(function (d) {
				return d && d.kind === "videoinput";
			});
			var hasLabels = videoInputs.some(function (d) {
				return Boolean(d && d.label);
			});

			if (hasLabels) {
				var rearCameras = selectRearCandidates(devices);
				var saved = findPreferredCamera(rearCameras, pref);
				var ordered = saved
					? [saved].concat(
							rearCameras.filter(function (d) {
								return d.deviceId !== saved.deviceId;
							})
						)
					: rearCameras;

				var tryNext = function (idx) {
					if (idx >= ordered.length) {
						return fallbackEnv().then(function (s) {
							return { stream: s, rearCameras: rearCameras, activeIndex: 0 };
						});
					}
					var cand = ordered[idx];
					return openDeviceStream(cand.deviceId, 0)
						.then(function (s) {
							var activeIndex = findIdx(rearCameras, cand.deviceId);
							if (saved && cand.deviceId === saved.deviceId) {
								savePreferredCamera(cand, activeIndex, rearCameras.length);
							}
							return {
								stream: s,
								rearCameras: rearCameras,
								activeIndex: activeIndex,
							};
						})
						.catch(function () {
							return tryNext(idx + 1);
						});
				};
				return tryNext(0).then(function (res) {
					return applyLensConstraints(res.stream).then(function () {
						return res;
					});
				});
			}

			return fallbackEnv().then(function (probeStream) {
				return safeEnum().then(function (postDevices) {
					var rearCameras = selectRearCandidates(postDevices);
					var probeTrack = probeStream && probeStream.getVideoTracks && probeStream.getVideoTracks()[0];
					var activeId = (probeTrack && probeTrack.getSettings && probeTrack.getSettings().deviceId) || "";
					var activeLabel = normalizeLabel(probeTrack && probeTrack.label);
					var matched = findPreferredCamera(rearCameras, pref);
					var preferred = matched || rearCameras[0];

					var needsSwitch = Boolean(
						preferred &&
						preferred.deviceId &&
						preferred.deviceId !== activeId
					);

					if (needsSwitch) {
						stopStream(probeStream);
						return openDeviceStream(preferred.deviceId, 120)
							.catch(function () {
								return fallbackEnv();
							})
							.then(function (finalStream) {
								var activeIndex = findIdx(rearCameras, preferred.deviceId);
								if (matched) {
									savePreferredCamera(preferred, activeIndex, rearCameras.length);
								}
								return applyLensConstraints(finalStream).then(function () {
									return {
										stream: finalStream,
										rearCameras: rearCameras,
										activeIndex: activeIndex,
									};
								});
							});
					}
					var idx = findIdx(rearCameras, activeId);
					if (matched && rearCameras[idx]) {
						savePreferredCamera(rearCameras[idx], idx, rearCameras.length);
					}
					return applyLensConstraints(probeStream).then(function () {
						return {
							stream: probeStream,
							rearCameras: rearCameras,
							activeIndex: idx,
						};
					});
				});
			});
		});
	}

	function calcPortraitCrop(vw, vh) {
		var targetRatio = 3 / 4;
		var srcRatio = vw / vh;
		var sx = 0,
			sy = 0,
			sw = vw,
			sh = vh;
		if (Math.abs(srcRatio - targetRatio) > 0.01) {
			if (srcRatio > targetRatio) {
				sw = Math.max(1, Math.round(vh * targetRatio));
				sx = Math.max(0, Math.round((vw - sw) / 2));
			} else {
				sh = Math.max(1, Math.round(vw / targetRatio));
				sy = Math.max(0, Math.round((vh - sh) / 2));
			}
		}
		return { sx: sx, sy: sy, sw: sw, sh: sh };
	}

	function albumInputAttrs(ua) {
		var s = String(ua !== undefined ? ua : (root.navigator && root.navigator.userAgent) || "");
		var isAndroid = /android/i.test(s);
		var isWebView = /;\s*wv\)/i.test(s);
		return isAndroid && !isWebView ? 'accept="image/*" multiple' : 'accept="image/*"';
	}

	function compressSource(srcEl, origW, origH, maxBytes, onProgress, onSourceDone) {
		if (!root.ErpPhotoCompress || !root.ErpPhotoCompress.compressSource) {
			return Promise.reject(new Error(t("图片压缩组件未加载，请刷新页面")));
		}
		return root.ErpPhotoCompress.compressSource(srcEl, origW, origH, {
			maxBytes: maxBytes || MAX_PHOTO_BYTES,
			onProgress: onProgress,
			onSourceDone: onSourceDone,
		});
	}

	function compressFile(file, maxBytes, onProgress) {
		if (!root.ErpPhotoCompress || !root.ErpPhotoCompress.compressFile) {
			return Promise.reject(new Error(t("图片压缩组件未加载，请刷新页面")));
		}
		return root.ErpPhotoCompress.compressFile(file, {
			maxBytes: maxBytes || MAX_PHOTO_BYTES,
			onProgress: onProgress,
		});
	}

	function uploadBlobXhr(blob, opts, onProgress, onXhrCreated) {
		var cfg = opts || {};
		var maxBytes = Number(cfg.maxBytes) > 0 ? Number(cfg.maxBytes) : MAX_PHOTO_BYTES;
		var isImage = !blob.type || blob.type.indexOf("image/") === 0;
		var ensureReady =
			isImage && typeof blob.size === "number" && blob.size > maxBytes
				? compressFile(blob, maxBytes, onProgress)
				: Promise.resolve(blob);

		return ensureReady.then(function (readyBlob) {
			if (!readyBlob || (typeof readyBlob.size === "number" && readyBlob.size > maxBytes)) {
				var sizeErr = new Error(
					t("图片压缩后仍超过 {0} KB，请重新拍摄或选择更小图片", [Math.round(maxBytes / 1024)])
				);
				sizeErr._is_compress_error = true;
				throw sizeErr;
			}
			var sizeKb = Math.max(1, Math.round(readyBlob.size / 1024));
			if (typeof onProgress === "function") {
				onProgress(55, t("已压缩至 {0} KB，正在上传 {1}%", [sizeKb, 0]));
			}
			var fd = new FormData();
			var prefix = String(cfg.filePrefix || "photo").replace(/[^a-zA-Z0-9_-]/g, "_");
			fd.append("file", readyBlob, prefix + "_" + Date.now() + ".jpg");
			fd.append("is_private", cfg.isPrivate === false ? "0" : "1");
			if (cfg.folder) fd.append("folder", cfg.folder);
			if (cfg.doctype && cfg.docname) {
				fd.append("doctype", cfg.doctype);
				fd.append("docname", cfg.docname);
			}
			return new Promise(function (resolve, reject) {
				var xhr = new XMLHttpRequest();
				if (typeof onXhrCreated === "function") onXhrCreated(xhr);
				xhr.open("POST", "/api/method/upload_file", true);
				xhr.withCredentials = true;
				if (typeof frappe !== "undefined" && frappe.csrf_token) {
					xhr.setRequestHeader("X-Frappe-CSRF-Token", frappe.csrf_token);
				}
				xhr.setRequestHeader("Accept", "application/json");
				if (xhr.upload && typeof onProgress === "function") {
					xhr.upload.onprogress = function (e) {
						if (e && e.lengthComputable && e.total > 0) {
							var uploadPct = Math.min(100, Math.round((e.loaded / e.total) * 100));
							var barPct = Math.min(96, 55 + Math.round((e.loaded / e.total) * 41));
							onProgress(barPct, t("已压缩至 {0} KB，正在上传 {1}%", [sizeKb, uploadPct]));
						}
					};
				}
				xhr.onload = function () {
					if (typeof onXhrCreated === "function") onXhrCreated(null);
					if (xhr.status >= 200 && xhr.status < 300) {
						try {
							var res = JSON.parse(xhr.responseText || "{}");
							var url = res && res.message && res.message.file_url;
							if (!url) {
								reject(new Error((res && res._server_messages) || t("上传失败")));
								return;
							}
							if (typeof onProgress === "function") {
								onProgress(100, t("上传完成"));
							}
							resolve(url);
						} catch (parseErr) {
							reject(parseErr);
						}
					} else {
						reject(new Error("HTTP " + xhr.status));
					}
				};
				xhr.onerror = function () {
					if (typeof onXhrCreated === "function") onXhrCreated(null);
					reject(new Error(t("上传失败，请检查网络或相机权限")));
				};
				xhr.onabort = function () {
					if (typeof onXhrCreated === "function") onXhrCreated(null);
					var abortErr = new Error(t("上传已取消"));
					abortErr._aborted = true;
					reject(abortErr);
				};
				xhr.ontimeout = function () {
					if (typeof onXhrCreated === "function") onXhrCreated(null);
					reject(new Error(t("上传超时，请重试")));
				};
				xhr.send(fd);
			});
		});
	}

	function createProgressOverlay(overlayId) {
		if (typeof document === "undefined") {
			return { update: function () {}, remove: function () {} };
		}
		var existing = document.getElementById(overlayId);
		if (existing && existing.parentNode) existing.parentNode.removeChild(existing);

		var wrap = document.createElement("div");
		wrap.id = overlayId;
		wrap.setAttribute("role", "status");
		wrap.setAttribute("aria-live", "polite");
		wrap.style.cssText =
			"position:fixed;inset:0;z-index:2050;background:rgba(15,23,42,0.45);display:flex;align-items:center;justify-content:center;padding:16px;";

		var card = document.createElement("div");
		card.style.cssText =
			"width:100%;max-width:340px;background:#ffffff;border-radius:14px;padding:18px 20px;box-shadow:0 18px 42px rgba(15,23,42,0.24);border:1px solid #e2e8f0;";

		var title = document.createElement("div");
		title.style.cssText = "font-size:15px;font-weight:700;color:#0f172a;margin-bottom:10px;";
		title.textContent = t("正在处理并上传照片");

		var track = document.createElement("div");
		track.style.cssText =
			"width:100%;height:10px;background:#e2e8f0;border-radius:999px;overflow:hidden;margin-bottom:10px;";

		var bar = document.createElement("div");
		bar.style.cssText = "width:5%;height:100%;background:#2563eb;border-radius:999px;transition:width 0.18s ease;";
		track.appendChild(bar);

		var footer = document.createElement("div");
		footer.style.cssText = "display:flex;align-items:center;justify-content:space-between;gap:10px;font-size:12.5px;";

		var statusEl = document.createElement("span");
		statusEl.style.cssText = "color:#475569;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;";
		statusEl.textContent = t("正在读取图片...");

		var pctEl = document.createElement("span");
		pctEl.style.cssText = "font-weight:700;color:#0f172a;flex-shrink:0;";
		pctEl.textContent = "5%";

		footer.appendChild(statusEl);
		footer.appendChild(pctEl);
		card.appendChild(title);
		card.appendChild(track);
		card.appendChild(footer);
		wrap.appendChild(card);
		(document.body || document.documentElement).appendChild(wrap);

		return {
			update: function (pct, text) {
				var clamped = Math.max(0, Math.min(100, Math.round(Number(pct) || 0)));
				bar.style.width = clamped + "%";
				pctEl.textContent = clamped + "%";
				if (text) statusEl.textContent = text;
			},
			remove: function () {
				if (wrap.parentNode) wrap.parentNode.removeChild(wrap);
			},
		};
	}

	function uploadFile(file, opts) {
		var cfg = opts || {};
		var maxBytes = Number(cfg.maxBytes) > 0 ? Number(cfg.maxBytes) : MAX_PHOTO_BYTES;
		if (!file) return Promise.reject(new Error("No file"));
		var overlay = createProgressOverlay(cfg.overlayId || "erp-photo-upload-progress");
		overlay.update(10, t("正在读取图片..."));
		return compressFile(file, maxBytes, function (pct, msg) {
			overlay.update(pct, msg);
		})
			.then(function (blob) {
				return uploadBlobXhr(blob, cfg, function (pct, msg) {
					overlay.update(pct, msg);
				});
			})
			.then(
				function (url) {
					overlay.remove();
					return url;
				},
				function (err) {
					overlay.remove();
					throw err;
				}
			);
	}

	// ---- Background uploads -------------------------------------------------
	// With opts.background the dialog closes at 完成; the photo is compressed,
	// uploaded and handed to opts.onUploaded here, one at a time, while a tray
	// at the bottom shows a thumbnail. Failures stay in the tray with 重试/放弃.
	var TRAY_ID = "erp-photo-tray";
	var bgJobs = [];
	var bgRunning = false;
	var unloadGuard = false;

	function trayEl() {
		if (typeof document === "undefined") return null;
		var el = document.getElementById(TRAY_ID);
		if (!el) {
			el = document.createElement("div");
			el.id = TRAY_ID;
			el.className = "erp-photo-tray";
			el.setAttribute("role", "status");
			el.setAttribute("aria-live", "polite");
			(document.body || document.documentElement).appendChild(el);
		}
		return el;
	}

	function pendingJobs() {
		return bgJobs.filter(function (j) {
			return j.state !== "done" && j.state !== "dropped";
		});
	}

	function ensureUnloadGuard() {
		if (unloadGuard || typeof root.addEventListener !== "function") return;
		unloadGuard = true;
		root.addEventListener("beforeunload", function (e) {
			var busy = pendingJobs().some(function (j) {
				return j.state !== "failed";
			});
			if (!busy) return;
			e.preventDefault();
			e.returnValue = t("照片还在上传，确定离开吗？");
			return e.returnValue;
		});
	}

	function renderJob(job) {
		var tray = trayEl();
		if (!tray) return;
		if (!job.el) {
			job.el = document.createElement("div");
			job.el.className = "erp-photo-tray-item";
			job.el.innerHTML =
				'<img alt="">' +
				'<span class="erp-photo-tray-text"></span>' +
				'<button type="button" class="btn btn-xs btn-primary erp-photo-tray-retry">' + t("重试") + "</button>" +
				'<button type="button" class="btn btn-xs btn-default erp-photo-tray-drop">' + t("放弃") + "</button>";
			if (job.thumb) job.el.querySelector("img").src = job.thumb;
			job.el.querySelector(".erp-photo-tray-retry").onclick = function () {
				job.state = "queued";
				job.error = "";
				renderJob(job);
				pumpJobs();
			};
			job.el.querySelector(".erp-photo-tray-drop").onclick = function () {
				finishJob(job, "dropped");
				if (job.reject) {
					var err = new Error(t("已放弃上传"));
					err._aborted = true;
					job.reject(err);
				}
			};
			tray.appendChild(job.el);
		}
		var text = {
			queued: t("等待上传..."),
			uploading: t("照片上传中..."),
			saving: t("正在保存..."),
			failed: job.error || t("上传失败"),
		}[job.state] || "";
		job.el.querySelector(".erp-photo-tray-text").textContent = text;
		job.el.setAttribute("data-state", job.state);
	}

	function callHook(fn, args) {
		if (typeof fn !== "function") return;
		try {
			fn.apply(null, args);
		} catch (e) {
			if (root.console) root.console.error(e);
		}
	}

	function finishJob(job, state) {
		job.state = state;
		if (job.el && job.el.parentNode) job.el.parentNode.removeChild(job.el);
		job.el = null;
		bgJobs = bgJobs.filter(function (j) {
			return j !== job;
		});
		if (state === "dropped") callHook(job.opts.onDropped, [job.localUrl]);
		var localUrl = job.localUrl;
		if (localUrl && typeof URL !== "undefined") {
			// Give the page time to swap the preview for the uploaded file first.
			setTimeout(function () {
				try {
					URL.revokeObjectURL(localUrl);
				} catch (_e) {}
			}, state === "done" ? 8000 : 0);
		}
		var tray = typeof document !== "undefined" && document.getElementById(TRAY_ID);
		if (tray && !tray.children.length && tray.parentNode) tray.parentNode.removeChild(tray);
	}

	function startBlob(job) {
		job.blobPromise = Promise.resolve()
			.then(job.getBlob)
			.then(function (b) {
				if (!b) throw new Error(t("图片压缩失败，请重试"));
				if (!job.localUrl && typeof URL !== "undefined" && URL.createObjectURL) {
					job.localUrl = URL.createObjectURL(b);
					job.thumb = job.localUrl;
					if (job.el) job.el.querySelector("img").src = job.localUrl;
				}
				if (!job.previewed && job.state !== "dropped") {
					job.previewed = true;
					callHook(job.opts.onPreview, [job.localUrl]);
				}
				return b;
			});
		job.blobPromise.catch(function () {});
	}

	var DONE_TOAST_SECONDS = 1;
	var muteDepth = 0;
	var realAlert = null;
	var realToast = null;

	function isSuccessToast(arg, kind) {
		if (!arg || typeof arg !== "object") return false;
		if (kind === "alert") return arg.indicator === "green";
		return arg.type === "success" || arg.indicator === "green";
	}

	// Drop green / success toasts until the returned function is called.
	function muteSuccessToasts() {
		if (typeof frappe === "undefined" || typeof frappe.show_alert !== "function") return function () {};
		if (muteDepth === 0) {
			realAlert = frappe.show_alert;
			frappe.show_alert = frappe.toast = function (msg) {
				if (isSuccessToast(msg, "alert")) return typeof $ !== "undefined" ? $() : null;
				return realAlert.apply(this, arguments);
			};
			if (frappe.ui && typeof frappe.ui.toast === "function") {
				realToast = frappe.ui.toast;
				var wrapped = function (msg) {
					if (isSuccessToast(msg, "toast")) return null;
					return realToast.apply(this, arguments);
				};
				Object.keys(realToast).forEach(function (k) {
					wrapped[k] = realToast[k];
				});
				frappe.ui.toast = wrapped;
			}
		}
		muteDepth += 1;
		var done = false;
		return function () {
			if (done) return;
			done = true;
			muteDepth -= 1;
			if (muteDepth > 0) return;
			frappe.show_alert = frappe.toast = realAlert;
			if (realToast) frappe.ui.toast = realToast;
			realAlert = realToast = null;
		};
	}

	function runJob(job) {
		job.state = "uploading";
		renderJob(job);
		var cfg = job.opts;
		if (job.blobFailed) {
			job.blobFailed = false;
			startBlob(job);
		}
		if (job.previewed === "reverted") {
			job.previewed = true;
			callHook(cfg.onPreview, [job.localUrl]);
		}
		var urlReady = job.url
			? Promise.resolve(job.url)
			: job.blobPromise.then(function (b) {
					// detachUpload: upload unattached; the save attaches it. A save that
					// runs meanwhile then cannot mistake it for a deleted photo.
					var upCfg = cfg.detachUpload ? Object.assign({}, cfg, { doctype: null, docname: null }) : cfg;
					return uploadBlobXhr(b, upCfg).then(function (url) {
						job.url = url;
						return url;
					});
				});
		return urlReady
			.then(function (url) {
				job.state = "saving";
				renderJob(job);
				if (typeof cfg.onUploaded !== "function") return null;
				// The job's own form save must not wait for the job (see installSaveGuard).
				if (cfg.frm) cfg.frm.__erp_photo_saving = true;
				// One toast only: success toasts raised while saving (form "Saved",
				// a caller's own "saved" alert) are dropped; ours follows below.
				var unmute = cfg.doneMessage === false ? function () {} : muteSuccessToasts();
				return Promise.resolve()
					.then(function () {
						return cfg.onUploaded(url);
					})
					.then(
						function (r) {
							unmute();
							if (cfg.frm) cfg.frm.__erp_photo_saving = false;
							return r;
						},
						function (err) {
							unmute();
							if (cfg.frm) cfg.frm.__erp_photo_saving = false;
							throw err;
						}
					);
			})
			.then(function () {
				if (job.state === "dropped") return;
				var url = job.url;
				finishJob(job, "done");
				if (cfg.doneMessage !== false && typeof frappe !== "undefined" && frappe.show_alert) {
					frappe.show_alert({ message: cfg.doneMessage || t("已保存"), indicator: "green" }, DONE_TOAST_SECONDS);
				}
				if (job.resolve) job.resolve(url);
			})
			.catch(function (err) {
				if (job.state === "dropped") return;
				if (!job.url) job.blobFailed = !job.previewed;
				job.state = "failed";
				job.error =
					(err && err.message && String(err.message).replace(/<[^>]*>/g, "").slice(0, 120)) ||
					t("上传失败，请检查网络");
				renderJob(job);
				if (job.previewed) {
					job.previewed = "reverted";
					callHook(cfg.onFailed, [job.localUrl, err]);
				}
			});
	}

	function pumpJobs() {
		if (bgRunning) return;
		var next = null;
		for (var i = 0; i < bgJobs.length; i++) {
			if (bgJobs[i].state === "queued") {
				next = bgJobs[i];
				break;
			}
		}
		if (!next) return;
		bgRunning = true;
		runJob(next).then(function () {
			bgRunning = false;
			pumpJobs();
		});
	}

	// A form save (button / Ctrl+S / submit) waits for this form's photos so the
	// local preview URL is never saved; any leftover blob: value is cleared.
	var saveGuardInstalled = false;
	function installSaveGuard() {
		if (saveGuardInstalled || typeof frappe === "undefined" || !frappe.ui || !frappe.ui.form || typeof frappe.ui.form.save !== "function") {
			return;
		}
		saveGuardInstalled = true;
		var origSave = frappe.ui.form.save;
		frappe.ui.form.save = function (frm, action, callback, btn) {
			var self = this;
			var args = arguments;
			var waiting = frm && !frm.__erp_photo_saving
				? bgJobs.filter(function (j) {
						return j.opts.frm === frm && j.state !== "failed";
					})
				: [];
			function go() {
				if (frm && frm.doc) stripBlobUrls(frm.doc);
				return origSave.apply(self, args);
			}
			if (!waiting.length) return go();
			frappe.show_alert({ message: t("照片还在上传，传完自动保存"), indicator: "blue" }, 3);
			return Promise.all(
				waiting.map(function (j) {
					return j.done.catch(function () {});
				})
			).then(go);
		};
	}

	function stripBlobUrls(doc) {
		var rows = [doc];
		Object.keys(doc).forEach(function (k) {
			if (Array.isArray(doc[k])) rows = rows.concat(doc[k]);
		});
		rows.forEach(function (row) {
			if (!row || typeof row !== "object") return;
			Object.keys(row).forEach(function (k) {
				if (typeof row[k] === "string" && row[k].indexOf("blob:") === 0) row[k] = "";
			});
		});
	}

	// getBlob: () => Promise<Blob>; thumb: small image URL for the tray until the blob is ready.
	function queueUpload(getBlob, cfg, thumb) {
		ensureUnloadGuard();
		if (cfg.frm) installSaveGuard();
		var job = { getBlob: getBlob, opts: cfg, thumb: thumb, state: "queued", url: null, localUrl: null, previewed: false };
		job.done = new Promise(function (resolve, reject) {
			job.resolve = resolve;
			job.reject = reject;
		});
		job.done.catch(function () {});
		bgJobs.push(job);
		startBlob(job);
		renderJob(job);
		pumpJobs();
		return job.done;
	}

	function canvasThumb(c) {
		try {
			var side = 96;
			var s = Math.min(1, side / Math.max(c.width, c.height));
			var tc = document.createElement("canvas");
			tc.width = Math.max(1, Math.round(c.width * s));
			tc.height = Math.max(1, Math.round(c.height * s));
			tc.getContext("2d").drawImage(c, 0, 0, tc.width, tc.height);
			var url = tc.toDataURL("image/jpeg", 0.7);
			tc.width = 0;
			tc.height = 0;
			return url;
		} catch (_e) {
			return "";
		}
	}

	// Write one photo field without saving the whole form: a small request saves
	// the field on the server (full validation runs there), then only that field
	// is refreshed here. New documents just set the value; rows that are not in
	// the database yet fall back to a normal form save.
	// frm.save() resolves even when the server refuses the save, and never
	// settles when a mandatory field is empty; report both as a failure so the
	// tray turns red (with retry) instead of showing 已保存.
	function saveWholeForm(frm) {
		if (frappe.ui && frappe.ui.form && typeof frappe.ui.form.check_mandatory === "function" && !frappe.ui.form.check_mandatory(frm)) {
			return Promise.reject(new Error(t("请先填好必填项再保存")));
		}
		return new Promise(function (resolve, reject) {
			frm.save(
				"Save",
				function (r) {
					if (r && r.exc) reject(new Error(t("保存失败，请重试")));
					else resolve(r);
				},
				null,
				function () {
					reject(new Error(t("保存失败，请重试")));
				}
			);
		});
	}

	// o: { app, fieldname, url, cdt?, cdn?, saveNew? (also save a new document) }
	function savePhotoField(frm, o) {
		o = o || {};
		var cdt = o.cdt || null;
		var cdn = o.cdn || null;
		var dt = cdn ? cdt : frm.doctype;
		var dn = cdn || frm.doc.name;
		if (frm.is_new && frm.is_new() && !o.saveNew) {
			return Promise.resolve(frappe.model.set_value(dt, dn, o.fieldname, o.url));
		}
		var row = cdn && root.locals && root.locals[cdt] ? root.locals[cdt][cdn] : null;
		var rowUnsaved = cdn && (!row || row.__islocal || String(cdn).indexOf("new-") === 0);
		if (rowUnsaved || !o.app || (frm.is_new && frm.is_new())) {
			return Promise.resolve(frappe.model.set_value(dt, dn, o.fieldname, o.url)).then(function () {
				return saveWholeForm(frm);
			});
		}
		return frappe
			.xcall(o.app + ".photo_store.set_photo_field", {
				doctype: frm.doctype,
				name: frm.doc.name,
				fieldname: o.fieldname,
				file_url: o.url,
				child_doctype: cdn ? cdt : null,
				child_name: cdn || null,
			})
			.then(function (r) {
				var target = cdn ? row : frm.doc;
				if (target) target[o.fieldname] = o.url;
				if (r && r.modified && frm.doc) frm.doc.modified = r.modified;
				frm.refresh_field(cdn && row ? row.parentfield : o.fieldname);
				return r;
			});
	}

	// Ready-made background options for a photo kept in one form field (parent
	// or child row): the local photo shows at once, the uploaded file replaces
	// it via savePhotoField, and a failure puts the old value back.
	// o: { app, fieldname, cdt?, cdn?, saveNew?, render?: () => void }
	function photoField(frm, o) {
		o = o || {};
		var dt = o.cdn ? o.cdt : frm.doctype;
		var previous = null;
		function target() {
			if (!o.cdn) return frm.doc;
			return root.locals && root.locals[o.cdt] ? root.locals[o.cdt][o.cdn] : null;
		}
		function paint(value) {
			var row = target();
			if (!row) return;
			row[o.fieldname] = value;
			frm.refresh_field(o.cdn ? row.parentfield : o.fieldname);
			if (typeof o.render === "function") o.render();
		}
		return {
			frm: frm,
			background: true,
			detachUpload: true,
			onPreview: function (localUrl) {
				var row = target();
				if (previous === null) previous = row ? row[o.fieldname] || "" : "";
				// Shown, not saved: the save guard keeps blob: URLs out of the database.
				paint(localUrl);
			},
			onUploaded: function (url) {
				return savePhotoField(frm, { app: o.app, fieldname: o.fieldname, url: url, cdt: o.cdt, cdn: o.cdn, saveNew: o.saveNew }).then(function () {
					paint(url);
				});
			},
			onFailed: function () {
				paint(previous || "");
			},
			onDropped: function () {
				paint(previous || "");
			},
			_doctype: dt,
		};
	}

	// ---- Photo gallery --------------------------------------------------------
	// openGallery(items, start, opts): one dialog for several photos (for example
	// every defect photo of a form), ‹ › buttons, arrow keys and swipe.
	// items: [{ url, title?, sub? }]; opts.actions: [{ label, cls?, onClick(item, index, dialog) }]
	var GALLERY_STYLE_ID = "erp-gallery-css";
	function injectGalleryStyle() {
		if (typeof document === "undefined" || document.getElementById(GALLERY_STYLE_ID)) return;
		var st = document.createElement("style");
		st.id = GALLERY_STYLE_ID;
		st.innerHTML = [
			".erp-gal { display: flex; flex-direction: column; gap: 10px; }",
			".erp-gal-stage { position: relative; background: #0f172a; border-radius: 10px; overflow: hidden; display: flex; align-items: center; justify-content: center; min-height: 240px; height: min(68vh, 720px); touch-action: pan-y; user-select: none; }",
			".erp-gal-stage img { max-width: 100%; max-height: 100%; object-fit: contain; display: block; -webkit-user-drag: none; }",
			".erp-gal-nav { position: absolute; top: 50%; transform: translateY(-50%); width: 48px; height: 64px; border: 0; border-radius: 12px; background: rgba(15, 23, 42, 0.55); color: #fff; font-size: 34px; line-height: 1; display: flex; align-items: center; justify-content: center; cursor: pointer; }",
			".erp-gal-nav:disabled { opacity: 0.2; cursor: default; }",
			".erp-gal-prev { left: 8px; }",
			".erp-gal-next { right: 8px; }",
			".erp-gal-count { position: absolute; top: 8px; right: 10px; background: rgba(15, 23, 42, 0.65); color: #fff; font-size: 13px; font-weight: 700; border-radius: 999px; padding: 2px 10px; }",
			".erp-gal-caption { font-size: 14px; font-weight: 700; color: #0f172a; line-height: 1.35; overflow-wrap: anywhere; }",
			".erp-gal-sub { font-size: 12.5px; font-weight: 500; color: #475569; margin-top: 2px; }",
			".erp-gal-dots { display: flex; gap: 6px; justify-content: center; flex-wrap: wrap; }",
			".erp-gal-dot { width: 8px; height: 8px; border-radius: 50%; background: #cbd5e1; border: 0; padding: 0; }",
			".erp-gal-dot.is-on { background: #2563eb; }",
			".erp-gal-actions { display: flex; gap: 8px; justify-content: flex-end; flex-wrap: wrap; }",
			".erp-gal-actions .btn { min-height: 40px; }",
		].join("\n");
		document.head.appendChild(st);
	}

	function esc(v) {
		return String(v == null ? "" : v).replace(/[&<>"']/g, function (c) {
			return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
		});
	}

	function openGallery(items, start, opts) {
		opts = opts || {};
		items = (items || []).filter(function (it) {
			return it && it.url;
		});
		if (!items.length || typeof frappe === "undefined") return null;
		injectGalleryStyle();
		var idx = Math.max(0, Math.min(items.length - 1, Number(start) || 0));
		var dialog = new frappe.ui.Dialog({
			title: opts.title || t("疵点照片 Defect Photo"),
			size: "large",
			fields: [{ fieldtype: "HTML", fieldname: "gal" }],
		});
		var $w = dialog.fields_dict.gal.$wrapper;
		var many = items.length > 1;
		$w.html(
			'<div class="erp-gal">' +
				'<div class="erp-gal-stage"><img alt="">' +
				(many
					? '<button type="button" class="erp-gal-nav erp-gal-prev" aria-label="' + esc(t("上一张")) + '">‹</button>' +
						'<button type="button" class="erp-gal-nav erp-gal-next" aria-label="' + esc(t("下一张")) + '">›</button>' +
						'<span class="erp-gal-count"></span>'
					: "") +
				"</div>" +
				'<div class="erp-gal-caption"></div>' +
				(many
					? '<div class="erp-gal-dots">' +
						items
							.map(function (_it, i) {
								return '<button type="button" class="erp-gal-dot" data-i="' + i + '" aria-label="' + (i + 1) + '"></button>';
							})
							.join("") +
						"</div>"
					: "") +
				(opts.actions && opts.actions.length ? '<div class="erp-gal-actions"></div>' : "") +
				"</div>"
		);
		var $actions = $w.find(".erp-gal-actions");
		(opts.actions || []).forEach(function (a) {
			$('<button type="button" class="btn ' + esc(a.cls || "btn-default") + '"></button>')
				.text(a.label)
				.on("click", function () {
					a.onClick(items[idx], idx, dialog);
				})
				.appendTo($actions);
		});
		function show(i) {
			idx = Math.max(0, Math.min(items.length - 1, i));
			var it = items[idx];
			$w.find(".erp-gal-stage img").attr("src", it.url);
			$w.find(".erp-gal-caption").html(esc(it.title || "") + (it.sub ? '<div class="erp-gal-sub">' + esc(it.sub) + "</div>" : ""));
			$w.find(".erp-gal-count").text(idx + 1 + " / " + items.length);
			$w.find(".erp-gal-prev").prop("disabled", idx === 0);
			$w.find(".erp-gal-next").prop("disabled", idx === items.length - 1);
			$w.find(".erp-gal-dot").removeClass("is-on").eq(idx).addClass("is-on");
			// Warm the neighbours so swiping feels instant.
			[idx - 1, idx + 1].forEach(function (j) {
				if (items[j]) new Image().src = items[j].url;
			});
		}
		$w.on("click", ".erp-gal-prev", function () {
			show(idx - 1);
		});
		$w.on("click", ".erp-gal-next", function () {
			show(idx + 1);
		});
		$w.on("click", ".erp-gal-dot", function () {
			show(Number($(this).attr("data-i")));
		});
		var stage = $w.find(".erp-gal-stage")[0];
		var x0 = null;
		var y0 = null;
		stage.addEventListener("touchstart", function (e) {
			if (e.touches.length !== 1) return;
			x0 = e.touches[0].clientX;
			y0 = e.touches[0].clientY;
		}, { passive: true });
		stage.addEventListener("touchend", function (e) {
			if (x0 === null) return;
			var dx = e.changedTouches[0].clientX - x0;
			var dy = e.changedTouches[0].clientY - y0;
			x0 = y0 = null;
			if (Math.abs(dx) > 40 && Math.abs(dx) > Math.abs(dy)) show(idx + (dx < 0 ? 1 : -1));
		}, { passive: true });
		var ns = "keydown.erpgal" + Date.now();
		$(document).on(ns, function (e) {
			if (e.key === "ArrowLeft") show(idx - 1);
			else if (e.key === "ArrowRight") show(idx + 1);
		});
		dialog.onhide = function () {
			$(document).off(ns);
			setTimeout(function () {
				if (dialog.$wrapper) dialog.$wrapper.remove();
			}, 400);
		};
		show(idx);
		dialog.show();
		return dialog;
	}

	function injectStyle() {
		if (typeof document === "undefined" || document.getElementById(STYLE_ID)) return;
		var s = document.createElement("style");
		s.id = STYLE_ID;
		s.innerHTML = [
			".erp-cam-wrap { display: flex; flex-direction: column; height: calc(88vh - 120px); min-height: 420px; }",
			".erp-cam-header { flex: 0 0 auto; margin-bottom: 8px; }",
			".erp-cam-tools { display: flex; align-items: center; justify-content: center; gap: 8px; flex-wrap: wrap; padding: 0 0 8px; flex: 0 0 auto; }",
			".erp-cam-tool-btns { display: flex; align-items: center; justify-content: center; gap: 8px; flex-wrap: wrap; }",
			".erp-cam-tool-btns .btn { min-height: 36px; font-size: 13px; font-weight: 600; padding: 4px 10px; }",
			".erp-cam-album-icon-btn { width: 42px; height: 42px; min-height: 42px; padding: 0; display: inline-flex; align-items: center; justify-content: center; border-radius: 10px; color: #334155; background: #f8fafc; border: 1px solid #cbd5e1; }",
			".erp-cam-album-icon-btn svg { display: block; width: 22px; height: 22px; }",
			".erp-cam-stage { position: relative; flex: 1 1 auto; display: flex; align-items: center; justify-content: center; background: #000; border-radius: 10px; overflow: hidden; min-height: 260px; }",
			".erp-cam-frame { position: relative; aspect-ratio: 3 / 4; width: 100%; max-width: 100%; max-height: 100%; overflow: hidden; background: #000; display: flex; align-items: center; justify-content: center; }",
			".erp-cam-frame video { width: 100%; height: 100%; object-fit: cover; display: block; }",
			".erp-cam-stage > img, .erp-cam-stage > canvas { width: 100%; height: 100%; object-fit: contain; display: block; }",
			"#erp-cam-progress { position: absolute; inset: 0; z-index: 10; display: none; align-items: center; justify-content: center; background: rgba(15, 23, 42, 0.72); backdrop-filter: blur(2px); padding: 16px; }",
			".erp-cam-progress-card { width: min(320px, 88%); background: rgba(255, 255, 255, 0.96); border-radius: 12px; padding: 18px 18px 16px; box-shadow: 0 10px 28px rgba(0, 0, 0, 0.35); text-align: center; }",
			".erp-cam-progress-pct { font-size: 24px; font-weight: 700; color: #1f2937; line-height: 1.1; margin-bottom: 10px; }",
			".erp-cam-progress-track { width: 100%; height: 10px; background: #e2e8f0; border-radius: 999px; overflow: hidden; margin-bottom: 10px; }",
			".erp-cam-progress-bar { width: 0%; height: 100%; background: linear-gradient(90deg, #2563eb 0%, #10b981 100%); border-radius: 999px; transition: width .15s ease; }",
			".erp-cam-progress-text { font-size: 13px; font-weight: 600; color: #475569; line-height: 1.4; }",
			".erp-cam-top-hint { position: absolute; z-index: 3; pointer-events: none; display: flex; align-items: center; justify-content: center; width: 36px; height: 36px; border-radius: 50%; background: rgba(0, 0, 0, 0.55); color: #fff; border: 1.5px solid rgba(255, 255, 255, 0.75); box-shadow: 0 2px 8px rgba(0, 0, 0, 0.4); }",
			'.erp-cam-top-hint[data-dir="up"] { top: 8px; left: 50%; transform: translateX(-50%); }',
			'.erp-cam-top-hint[data-dir="right"] { right: 8px; top: 50%; transform: translateY(-50%); }',
			".erp-cam-arrow { display: inline-block; font-size: 22px; font-weight: 700; line-height: 1; transition: transform 0.2s ease; }",
			'.erp-cam-top-hint[data-dir="right"] .erp-cam-arrow { transform: rotate(90deg); }',
			".erp-cam-actions { display: flex; gap: 14px; justify-content: center; align-items: center; flex-wrap: wrap; padding: 16px 0 6px; flex: 0 0 auto; }",
			".erp-cam-actions .btn { min-height: 64px; min-width: 150px; font-size: 18px; font-weight: 600; }",
			".erp-cam-icon-act { display: inline-flex; align-items: center; justify-content: center; padding: 0; min-width: 96px !important; border-radius: 999px; }",
			".erp-cam-icon-act svg { display: block; width: 30px; height: 30px; }",
			".erp-cam-skip-btn { min-height: 48px !important; min-width: 120px !important; font-size: 14px !important; border-radius: 999px; padding: 0 16px; }",
			"#erp-cam-fallback { padding: 26px 8px; text-align: center; }",
			".erp-cam-fallback-btns { display: flex; gap: 12px; justify-content: center; flex-wrap: wrap; }",
			".erp-cam-fallback-btns .btn { min-height: 48px; min-width: 132px; font-size: 16px; font-weight: 600; }",
			"#erp-cam-file, #erp-cam-album { display: none; }",
			".erp-photo-tray { position: fixed; left: 12px; bottom: 12px; z-index: 1065; display: flex; flex-direction: column; gap: 6px; max-width: min(360px, calc(100vw - 24px)); }",
			".erp-photo-tray-item { display: flex; align-items: center; gap: 8px; background: #fff; border: 1px solid #cbd5e1; border-radius: 10px; padding: 6px 8px; box-shadow: 0 6px 18px rgba(15, 23, 42, 0.18); font-size: 13px; color: #334155; }",
			".erp-photo-tray-item img { width: 44px; height: 44px; object-fit: cover; border-radius: 6px; background: #e2e8f0; flex: 0 0 auto; }",
			".erp-photo-tray-text { flex: 1 1 auto; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }",
			'.erp-photo-tray-item[data-state="failed"] { border-color: #fca5a5; background: #fef2f2; color: #b91c1c; }',
			".erp-photo-tray-item .btn { display: none; flex: 0 0 auto; min-height: 30px; }",
			'.erp-photo-tray-item[data-state="failed"] .btn { display: inline-block; }',
			'.erp-photo-tray-item:not([data-state="failed"]) img { animation: erp-photo-pulse 1.2s ease-in-out infinite; }',
			"@keyframes erp-photo-pulse { 50% { opacity: 0.55; } }",
			// A local preview that is still uploading (photoField puts a blob: URL in the field).
			".erp-photo-uploading { animation: erp-photo-pulse 1.2s ease-in-out infinite; outline: 2px dashed #2563eb !important; outline-offset: -2px; }",
			'img[src^="blob:"]:not(#erp-cam-shot) { animation: erp-photo-pulse 1.2s ease-in-out infinite; outline: 2px dashed #2563eb; outline-offset: -2px; }',
			'.erp-photo-tray-item[data-state="failed"] img { animation: none; outline: none; }',
		].join("\n");
		document.head.appendChild(s);
	}

	function open(opts) {
		opts = Object.assign({ landscape: true, maxBytes: MAX_PHOTO_BYTES, isPrivate: true }, opts || {});
		var maxBytes = Number(opts.maxBytes) > 0 ? Number(opts.maxBytes) : MAX_PHOTO_BYTES;
		injectStyle();

		return new Promise(function (resolve) {
			var settled = false;
			function finish(result) {
				if (settled) return;
				settled = true;
				resolve(result);
			}

			var dialog = new frappe.ui.Dialog({
				title: opts.title || t("拍照"),
				size: "extra-large",
				fields: [{ fieldtype: "HTML", fieldname: "cam" }],
			});
			var $w = dialog.fields_dict.cam.$wrapper;
			var stream = null;
			var blob = null;
			var pendingBlob = null;
			var rawPending = null;
			var previewCanvas = null;
			var snapSeq = 0;
			var rearCameras = [];
			var activeIndex = 0;
			var closed = false;
			var uploading = false;
			var inFallback = false;
			var activeXhr = null;
			var ns = "erp_cam_" + Date.now() + "_" + Math.floor(Math.random() * 10000);
			var albumAttrs = albumInputAttrs();

			$w.html(
				'<div class="erp-cam-wrap">' +
					(opts.headerHtml ? '<div class="erp-cam-header">' + opts.headerHtml + "</div>" : "") +
					'<div class="erp-cam-tools">' +
					'<div class="erp-cam-tool-btns">' +
					'<button type="button" class="btn btn-default btn-sm" id="erp-cam-switch" style="display:none">' + t("切换镜头") + "</button>" +
					'<button type="button" class="btn btn-default erp-cam-album-icon-btn" id="erp-cam-album-btn" title="' + t("从相册选择") + '" aria-label="' + t("从相册选择") + '">' +
					'<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="4" width="18" height="16" rx="2.5"></rect><circle cx="8.5" cy="9.5" r="1.5"></circle><path d="M21 15.5l-4.8-4.8a1.2 1.2 0 0 0-1.7 0L6 19.2"></path></svg>' +
					"</button>" +
					"</div>" +
					"</div>" +
					'<div class="erp-cam-stage">' +
					'<div class="erp-cam-frame">' +
					'<video id="erp-cam-video" autoplay playsinline webkit-playsinline muted></video>' +
					'<div class="erp-cam-top-hint" data-dir="' + (opts.landscape ? "right" : "up") + '" title="' + t("旋转后上方 TOP") + '">' +
					'<span class="erp-cam-arrow">\u2191</span>' +
					"</div>" +
					"</div>" +
					'<img id="erp-cam-shot" style="display:none">' +
					'<div id="erp-cam-progress" style="display:none">' +
					'<div class="erp-cam-progress-card">' +
					'<div class="erp-cam-progress-pct">0%</div>' +
					'<div class="erp-cam-progress-track"><div class="erp-cam-progress-bar"></div></div>' +
					'<div class="erp-cam-progress-text"></div>' +
					"</div>" +
					"</div>" +
					"</div>" +
					'<div id="erp-cam-fallback" style="display:none">' +
					'<p class="text-muted" style="margin-bottom:12px">' + t("当前环境未开启实时摄像头，可使用系统相机或从相册选择图片上传：") + "</p>" +
					'<div class="erp-cam-fallback-btns">' +
					'<button type="button" class="btn btn-primary erp-cam-fallback-native">' + t("系统相机") + "</button>" +
					'<button type="button" class="btn btn-default erp-cam-fallback-album">' + t("从相册选择") + "</button>" +
					"</div>" +
					'<input type="file" accept="image/*" capture="environment" id="erp-cam-file" style="display:none">' +
					'<input type="file" ' + albumAttrs + ' id="erp-cam-album" style="display:none">' +
					"</div>" +
					'<div class="erp-cam-actions">' +
					'<button type="button" class="btn btn-primary erp-cam-icon-act" id="erp-cam-snap" title="' + t("拍照") + '" aria-label="' + t("拍照") + '">\n' +
					'<svg viewBox="0 0 24 24" width="30" height="30" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 8h3l2-3h6l2 3h3a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V9a1 1 0 0 1 1-1z"></path><circle cx="12" cy="13.5" r="3.5"></circle></svg>' +
					"</button>" +
					'<button type="button" class="btn btn-default erp-cam-icon-act" id="erp-cam-retake" style="display:none" title="' + t("重拍") + '" aria-label="' + t("重拍") + '">\n' +
					'<svg viewBox="0 0 24 24" width="30" height="30" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 12a9 9 0 1 0 3-6.7"></path><path d="M3 4v5h5"></path></svg>' +
					"</button>" +
					'<button type="button" class="btn btn-success erp-cam-icon-act" id="erp-cam-done" style="display:none" title="' + t("完成") + '" aria-label="' + t("完成") + '">\n' +
					'<svg viewBox="0 0 24 24" width="30" height="30" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5"></path></svg>' +
					"</button>" +
					(opts.skipLabel
						? '<button type="button" class="btn btn-default erp-cam-skip-btn" id="erp-cam-skip">' +
							frappe.utils.escape_html(opts.skipLabel) +
							"</button>"
						: "") +
					"</div></div>"
			);

			var video = $w.find("#erp-cam-video")[0];
			var shot = $w.find("#erp-cam-shot")[0];
			var $hint = $w.find(".erp-cam-top-hint");

			function clearPreviewCanvas() {
				if (previewCanvas) {
					$(previewCanvas).remove();
					previewCanvas.width = 0;
					previewCanvas.height = 0;
					previewCanvas = null;
				}
			}

			function revokeShotUrl() {
				if (shot && shot.src && shot.src.indexOf("blob:") === 0) {
					try {
						URL.revokeObjectURL(shot.src);
					} catch (_e) {}
				}
			}

			function fitFrame() {
				var stageEl = $w.find(".erp-cam-stage")[0];
				var frameEl = $w.find(".erp-cam-frame")[0];
				if (!stageEl || !frameEl) return;
				var sw = stageEl.clientWidth;
				var sh = stageEl.clientHeight;
				if (!sw || !sh) return;
				var fw = Math.min(sw, Math.floor((sh * 3) / 4));
				var fh = Math.floor((fw * 4) / 3);
				frameEl.style.width = fw + "px";
				frameEl.style.height = fh + "px";
			}

			function updateTopHint() {
				$hint.attr("data-dir", opts.landscape ? "right" : "up");
			}
			dialog.update_top_hint = updateTopHint;
			updateTopHint();

			video.addEventListener("loadedmetadata", function () {
				fitFrame();
				updateTopHint();
			});
			$(window).on("resize." + ns + " orientationchange." + ns, function () {
				setTimeout(function () {
					fitFrame();
					updateTopHint();
				}, 250);
			});

			function updateLensUi() {
				var $sw = $w.find("#erp-cam-switch");
				if (rearCameras.length > 1) {
					$sw.text(t("切换镜头 ({0}/{1})", [activeIndex + 1, rearCameras.length])).show();
				} else {
					$sw.hide();
				}
			}

			function showProgress(pct, text) {
				var clamped = Math.max(0, Math.min(100, Math.round(pct || 0)));
				if (inFallback) {
					$w.find("#erp-cam-fallback").hide();
					$w.find(".erp-cam-stage").show();
				}
				$w.find("#erp-cam-progress").css("display", "flex");
				$w.find(".erp-cam-progress-bar").css("width", clamped + "%");
				$w.find(".erp-cam-progress-pct").text(clamped + "%");
				if (text) $w.find(".erp-cam-progress-text").text(text);
			}

			function hideProgress() {
				$w.find("#erp-cam-progress").hide();
				$w.find(".erp-cam-progress-bar").css("width", "0%");
				$w.find(".erp-cam-progress-pct").text("0%");
				$w.find(".erp-cam-progress-text").text("");
				if (inFallback) {
					$w.find(".erp-cam-stage").hide();
					$w.find("#erp-cam-fallback").show();
				} else if (!stream && !blob && !closed) {
					start();
				}
			}

			function fallback() {
				inFallback = true;
				stopStream(stream);
				stream = null;
				$hint.hide();
				$w.find(".erp-cam-frame").hide();
				$w.find(".erp-cam-stage").hide();
				$w.find("#erp-cam-snap, #erp-cam-switch").hide();
				$w.find("#erp-cam-fallback").show();
			}

			function attachStream(newStream) {
				inFallback = false;
				stream = newStream;
				$w.find(".erp-cam-frame").show();
				fitFrame();
				video.muted = true;
				video.playsInline = true;
				video.setAttribute("muted", "");
				video.setAttribute("playsinline", "");
				video.srcObject = newStream;
				var tryPlay = function () {
					try {
						var p = video.play();
						if (p && typeof p.catch === "function") p.catch(function () {});
					} catch (_e) {}
				};
				video.onloadedmetadata = function () {
					fitFrame();
					updateTopHint();
					if (video.paused && !closed) tryPlay();
				};
				tryPlay();
				setTimeout(function () {
					fitFrame();
					updateTopHint();
				}, 100);
				return Promise.resolve();
			}

			function start() {
				if (!root.navigator || !root.navigator.mediaDevices || !root.navigator.mediaDevices.getUserMedia) {
					fallback();
					return;
				}
				var savedPref = loadPreferredCamera(opts.legacyPrefKey);
				openPreferredStream(savedPref)
					.then(function (res) {
						if (closed) {
							stopStream(res.stream);
							return;
						}
						rearCameras = res.rearCameras || [];
						activeIndex = res.activeIndex || 0;
						updateLensUi();
						return attachStream(res.stream);
					})
					.catch(function () {
						if (!closed) fallback();
					});
			}

			function cleanup() {
				if (closed) return;
				closed = true;
				if (activeXhr) {
					try {
						activeXhr.abort();
					} catch (_e) {}
					activeXhr = null;
				}
				revokeShotUrl();
				clearPreviewCanvas();
				$(window).off("." + ns);
				stopStream(stream);
				stream = null;
				if (!settled) {
					if (typeof opts.onCancel === "function") {
						try {
							opts.onCancel();
						} catch (_e) {}
					}
					finish({ file_url: null, skipped: false, cancelled: true });
				}
			}

			function triggerFileInput(inputSelector, focusEvent) {
				var input = $w.find(inputSelector)[0];
				if (!input) return;
				stopStream(stream);
				stream = null;
				$(window)
					.off(focusEvent)
					.one(focusEvent, function () {
						setTimeout(function () {
							if (!closed && !uploading && !blob && !stream && $w.find(".erp-cam-stage").is(":visible")) {
								start();
							}
						}, 500);
					});
				input.value = "";
				input.click();
			}

			function upload(b) {
				if (!b || closed) return;
				uploading = true;
				$w.find("button").prop("disabled", true);
				uploadBlobXhr(
					b,
					opts,
					function (pct, text) {
						if (!closed) showProgress(pct, text);
					},
					function (xhr) {
						activeXhr = xhr;
					}
				)
					.then(function (url) {
						if (closed) return;
						if (typeof opts.onUploaded === "function") {
							return Promise.resolve(opts.onUploaded(url)).then(function () {
								return url;
							});
						}
						return url;
					})
					.then(function (url) {
						if (closed || !url) return;
						finish({ file_url: url, skipped: false });
						dialog.hide();
					})
					.catch(function (err) {
						if (closed || (err && err._aborted)) return;
						uploading = false;
						hideProgress();
						var msg =
							err && err._is_compress_error && err.message
								? err.message
								: (err && err.message) || t("上传失败，请检查网络或相机权限");
						frappe.msgprint(msg);
						$w.find("button").prop("disabled", false);
					});
			}

			$w.on("click", "#erp-cam-video", function () {
				if (stream) applyLensConstraints(stream);
			});

			$w.on("click", "#erp-cam-switch", function () {
				if (!rearCameras.length || !root.navigator || !root.navigator.mediaDevices || !root.navigator.mediaDevices.getUserMedia) return;
				$w.find("#erp-cam-switch").prop("disabled", true);
				stopStream(stream);
				stream = null;

				var trySwitchOffset = function (offset) {
					if (offset > rearCameras.length) {
						return Promise.reject(new Error("All lenses failed"));
					}
					var candIdx = (activeIndex + offset) % rearCameras.length;
					var cand = rearCameras[candIdx];
					if (!cand || !cand.deviceId) return trySwitchOffset(offset + 1);
					return openDeviceStream(cand.deviceId, offset === 1 ? 120 : 60)
						.then(function (s) {
							return applyLensConstraints(s).then(function () {
								return { stream: s, index: candIdx, cam: cand };
							});
						})
						.catch(function () {
							return trySwitchOffset(offset + 1);
						});
				};

				trySwitchOffset(1)
					.then(function (res) {
						if (closed) {
							stopStream(res.stream);
							return;
						}
						activeIndex = res.index;
						savePreferredCamera(res.cam, res.index, rearCameras.length);
						updateLensUi();
						return attachStream(res.stream);
					})
					.catch(function () {
						if (!closed) {
							frappe.show_alert({ message: t("切换镜头失败，正在尝试默认后置镜头"), indicator: "orange" });
							start();
						}
					})
					.finally(function () {
						$w.find("#erp-cam-switch").prop("disabled", false);
					});
			});

			$w.on("click", ".erp-cam-fallback-native", function () {
				triggerFileInput("#erp-cam-file", "focus." + ns + "_native");
			});

			$w.on("click", "#erp-cam-album-btn, .erp-cam-fallback-album", function () {
				triggerFileInput("#erp-cam-album", "focus." + ns + "_album");
			});

			$w.on("click", "#erp-cam-snap", function () {
				var vw = video.videoWidth || 960;
				var vh = video.videoHeight || 1280;
				var crop = calcPortraitCrop(vw, vh);
				var c = document.createElement("canvas");
				var g;
				if (opts.landscape) {
					c.width = crop.sh;
					c.height = crop.sw;
					g = c.getContext("2d");
					g.translate(c.width / 2, c.height / 2);
					g.rotate(-Math.PI / 2);
					g.drawImage(video, crop.sx, crop.sy, crop.sw, crop.sh, -crop.sw / 2, -crop.sh / 2, crop.sw, crop.sh);
				} else {
					c.width = crop.sw;
					c.height = crop.sh;
					g = c.getContext("2d");
					g.drawImage(video, crop.sx, crop.sy, crop.sw, crop.sh, 0, 0, crop.sw, crop.sh);
				}
				// Show the captured frame right away; compress in the background.
				clearPreviewCanvas();
				previewCanvas = c;
				$(c).addClass("erp-cam-shot-canvas");
				$w.find(".erp-cam-stage").prepend(c);
				$w.find(".erp-cam-frame").hide();
				$hint.hide();
				$(video).hide();
				$w.find("#erp-cam-snap, #erp-cam-switch").hide();
				$w.find("#erp-cam-retake, #erp-cam-done").show();
				blob = null;
				var mySeq = ++snapSeq;
				rawPending = compressSource(c, c.width, c.height, maxBytes);
				rawPending.catch(function () {});
				pendingBlob = rawPending.then(function (b) {
					if (closed || mySeq !== snapSeq) return null;
					blob = b;
					return b;
				});
				pendingBlob.catch(function (err) {
					if (closed || mySeq !== snapSeq || uploading) return;
					frappe.msgprint((err && err.message) || t("图片压缩失败，请重试"));
					$w.find("#erp-cam-retake").trigger("click");
				});
			});

			$w.on("click", "#erp-cam-retake", function () {
				snapSeq += 1;
				blob = null;
				pendingBlob = null;
				rawPending = null;
				clearPreviewCanvas();
				revokeShotUrl();
				shot.src = "";
				$(shot).hide();
				$w.find("#erp-cam-retake, #erp-cam-done").hide();
				if (stream) {
					$w.find(".erp-cam-frame").show();
					$hint.show();
					fitFrame();
					updateTopHint();
					$(video).show();
					$w.find("#erp-cam-snap").show();
					if (rearCameras.length > 1) $w.find("#erp-cam-switch").show();
				} else {
					$w.find("#erp-cam-fallback").show();
				}
			});

			// background: close now; compress / upload / save continue in the tray.
			function handOff(getBlob, thumb) {
				if (closed || uploading) return;
				uploading = true;
				var done = queueUpload(getBlob, opts, thumb);
				finish({ file_url: null, skipped: false, pending: true, done: done });
				dialog.hide();
			}

			$w.on("click", "#erp-cam-done", function () {
				if (opts.background && (blob || rawPending)) {
					var ready = blob ? Promise.resolve(blob) : rawPending;
					handOff(function () {
						return ready;
					}, previewCanvas ? canvasThumb(previewCanvas) : "");
					return;
				}
				if (blob) {
					upload(blob);
					return;
				}
				if (!pendingBlob) return;
				var mySeq = snapSeq;
				uploading = true;
				$w.find("button").prop("disabled", true);
				showProgress(30, t("正在压缩图片至 {0} KB 以内...", [Math.round(maxBytes / 1024)]));
				pendingBlob
					.then(function (b) {
						if (closed || mySeq !== snapSeq || !b) return;
						upload(b);
					})
					.catch(function (err) {
						if (closed || mySeq !== snapSeq) return;
						uploading = false;
						hideProgress();
						$w.find("button").prop("disabled", false);
						frappe.msgprint((err && err.message) || t("图片压缩失败，请重试"));
						$w.find("#erp-cam-retake").trigger("click");
					});
			});

			$w.on("click", "#erp-cam-skip", function () {
				if (uploading || closed) return;
				uploading = true;
				$w.find("button").prop("disabled", true);
				Promise.resolve(typeof opts.onSkip === "function" ? opts.onSkip() : null)
					.then(function () {
						if (closed) return;
						finish({ file_url: "", skipped: true });
						dialog.hide();
					})
					.catch(function (err) {
						if (closed) return;
						uploading = false;
						$w.find("button").prop("disabled", false);
						frappe.msgprint((err && err.message) || t("保存失败，请重试"));
					});
			});

			function handlePickedFile(f) {
				if (!f || closed) return;
				if (opts.background) {
					handOff(function () {
						return compressFile(f, maxBytes);
					}, "");
					return;
				}
				uploading = true;
				$(window).off("focus." + ns + "_native focus." + ns + "_album");
				stopStream(stream);
				stream = null;
				$w.find("button").prop("disabled", true);
				showProgress(10, t("正在读取图片..."));
				compressFile(f, maxBytes, showProgress)
					.then(upload)
					.catch(function (err) {
						if (closed) return;
						uploading = false;
						hideProgress();
						$w.find("button").prop("disabled", false);
						frappe.msgprint((err && err.message) || t("图片压缩失败，请重试"));
					});
			}

			$w.on("change", "#erp-cam-file", function (e) {
				var f = e.target.files && e.target.files[0];
				this.value = "";
				if (f) handlePickedFile(f);
			});

			$w.on("change", "#erp-cam-album", function (e) {
				var f = e.target.files && e.target.files[0];
				this.value = "";
				if (f) handlePickedFile(f);
			});

			dialog.onhide = cleanup;
			dialog.on_hide = cleanup;
			dialog.$wrapper.on("hidden.bs.modal", function () {
				cleanup();
				if (dialog.$wrapper) dialog.$wrapper.remove();
				if (typeof $ !== "undefined" && $(".modal.in, .modal.show").length) {
					$("body").addClass("modal-open");
				}
			});
			dialog.$wrapper.on("shown.bs.modal", fitFrame);

			start();
			dialog.show();
			setTimeout(fitFrame, 60);
			setTimeout(fitFrame, 260);
			dialog.$wrapper.find(".modal-dialog").css({ "max-width": "96vw", width: "96vw" });
		});
	}

	root.ErpCamera = {
		version: VERSION,
		MAX_PHOTO_BYTES: MAX_PHOTO_BYTES,
		PREF_KEY: PREF_KEY,
		open: open,
		uploadFile: uploadFile,
		photoField: photoField,
		openGallery: openGallery,
		savePhotoField: savePhotoField,
		// True for a local preview that is still uploading: renderers that use
		// background-image add class erp-photo-uploading for the same dashed mark.
		isLocalPreview: function (url) {
			return typeof url === "string" && url.indexOf("blob:") === 0;
		},
		// Wait until every background photo is uploaded or has failed.
		waitForUploads: function () {
			return Promise.all(
				pendingJobs()
					.filter(function (j) {
						return j.state !== "failed";
					})
					.map(function (j) {
						return j.done.catch(function () {});
					})
			);
		},
		pendingUploads: function () {
			return pendingJobs().length;
		},
		_normalizeLabel: normalizeLabel,
		_isFrontLabel: isFrontLabel,
		_scoreRearCamera: scoreRearCamera,
		_selectRearCandidates: selectRearCandidates,
		_stopStream: stopStream,
		_applyLensConstraints: applyLensConstraints,
		_loadPreferredCamera: loadPreferredCamera,
		_savePreferredCamera: savePreferredCamera,
		_findPreferredCamera: findPreferredCamera,
		_openDeviceStream: openDeviceStream,
		_openPreferredStream: openPreferredStream,
		_calcPortraitCrop: calcPortraitCrop,
		_albumInputAttrs: albumInputAttrs,
	};
})(typeof window !== "undefined" ? window : this);
