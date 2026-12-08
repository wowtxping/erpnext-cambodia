// Shared photo compression for camera / album uploads.
// Canonical copy: scripts/shared_js/photo_compress.js. Each app that takes
// photos ships an identical copy in its public/js (apps are installed
// independently); run scripts/sync_shared_js.py after editing.
// tests/test_photo_compress.py fails if the copies drift.
//
// Algorithm (v2):
// 1. Draw the image once at <= 1280 px on the long side.
// 2. Encode a cheap 640 px probe at a fixed quality and predict the long side
//    that lands just under the byte budget (bytes grow ~ side^3 for knit
//    texture; smooth images grow slower, so the guess errs on the small side).
// 3. Encode once at that size. If it is still too big, correct the size with
//    the growth rate measured from the two encodes, then fall back to lowering
//    quality. Quality is kept while resizing so the budget is not wasted.
(function (root) {
	"use strict";
	var VERSION = 2;
	if (root.ErpPhotoCompress && root.ErpPhotoCompress.version >= VERSION) return;

	var MAX_BYTES = 100 * 1024;
	var MAX_SIDE = 1280;
	var PROBE_SIDE = 640;
	var MIN_SIDE = 480;
	var QUALITY = 0.76;
	var BUDGET_RATIO = 0.92;
	var GUESS_EXPONENT = 3;
	var FALLBACK_QUALITIES = [0.62, 0.5, 0.4, 0.3];
	var LAST_RESORT_SIDES = [360, 240];

	function t(msg, args) {
		return typeof root.__ === "function" ? root.__(msg, args) : formatMsg(msg, args);
	}
	function formatMsg(msg, args) {
		return String(msg).replace(/\{(\d+)\}/g, function (m, i) {
			return args && args[i] !== undefined ? args[i] : m;
		});
	}
	function tooBigError(targetBytes) {
		var err = new Error(t("图片压缩后仍超过 {0} KB，请重新拍摄或选择更小图片", [Math.round(targetBytes / 1024)]));
		err._is_compress_error = true;
		err._isCompressError = true;
		return err;
	}
	function now() {
		return root.performance && typeof root.performance.now === "function" ? root.performance.now() : Date.now();
	}

	function fitDims(w, h, maxSide) {
		var longSide = Math.max(w, h);
		var scale = longSide > maxSide ? maxSide / longSide : 1;
		return { w: Math.max(1, Math.round(w * scale)), h: Math.max(1, Math.round(h * scale)) };
	}

	function zeroCanvas(c) {
		if (c) {
			c.width = 0;
			c.height = 0;
		}
	}

	function drawToCanvas(source, w, h) {
		var c = document.createElement("canvas");
		c.width = w;
		c.height = h;
		var ctx = c.getContext("2d");
		if (!ctx) {
			zeroCanvas(c);
			throw new Error(t("浏览器不支持图片压缩"));
		}
		ctx.fillStyle = "#ffffff";
		ctx.fillRect(0, 0, w, h);
		ctx.imageSmoothingEnabled = true;
		ctx.imageSmoothingQuality = "medium";
		ctx.drawImage(source, 0, 0, w, h);
		return c;
	}

	function encodeJpeg(c, quality) {
		return new Promise(function (resolve, reject) {
			if (typeof c.toBlob !== "function") {
				reject(new Error(t("浏览器不支持图片压缩")));
				return;
			}
			c.toBlob(
				function (b) {
					if (!b) {
						reject(new Error(t("图片压缩失败，请重试")));
						return;
					}
					resolve(b);
				},
				"image/jpeg",
				quality
			);
		});
	}

	// Long side predicted to land at `budget` bytes, given `bytes` measured at `side`.
	function predictSide(side, bytes, budget, exponent) {
		return side * Math.pow(budget / bytes, 1 / exponent);
	}

	function compressSource(source, width, height, opts) {
		opts = opts || {};
		var targetBytes = Number(opts.maxBytes) > 0 ? Number(opts.maxBytes) : MAX_BYTES;
		var maxSide = Number(opts.maxSide) > 0 ? Number(opts.maxSide) : MAX_SIDE;
		var budget = targetBytes * BUDGET_RATIO;
		var onProgress = typeof opts.onProgress === "function" ? opts.onProgress : null;
		var progressMsg = t("正在压缩图片至 {0} KB 以内...", [Math.round(targetBytes / 1024)]);
		var stats = { encodes: 0, startedAt: now() };
		var sourceDone = false;
		var canvases = [];

		function releaseSource() {
			if (sourceDone) return;
			sourceDone = true;
			if (typeof opts.onSourceDone === "function") {
				try {
					opts.onSourceDone();
				} catch (_e) {
					// ignore
				}
			}
		}
		function cleanup() {
			releaseSource();
			for (var i = 0; i < canvases.length; i++) zeroCanvas(canvases[i]);
			canvases = [];
		}
		function progress(pct) {
			if (onProgress) onProgress(Math.min(52, pct), progressMsg);
		}
		function canvasAtSide(base, side) {
			var baseLong = Math.max(base.width, base.height);
			if (side >= baseLong) return base;
			var d = fitDims(base.width, base.height, side);
			var c = drawToCanvas(base, d.w, d.h);
			canvases.push(c);
			return c;
		}
		function encodeAt(base, side, quality) {
			var c = canvasAtSide(base, side);
			stats.encodes += 1;
			progress(18 + stats.encodes * 8);
			return encodeJpeg(c, quality).then(function (b) {
				if (c !== base) {
					zeroCanvas(c);
				}
				return { blob: b, side: Math.max(c.width, c.height) || side, quality: quality };
			});
		}
		function done(res) {
			stats.ms = Math.round(now() - stats.startedAt);
			stats.bytes = res.blob.size;
			stats.side = res.side;
			stats.quality = res.quality;
			root.ErpPhotoCompress.lastStats = stats;
			cleanup();
			return res.blob;
		}

		if (!source || !(width > 0) || !(height > 0)) {
			cleanup();
			return Promise.reject(new Error(t("无法读取图片尺寸")));
		}

		var base;
		try {
			var d0 = fitDims(width, height, maxSide);
			base = drawToCanvas(source, d0.w, d0.h);
			canvases.push(base);
		} catch (err) {
			cleanup();
			return Promise.reject(err);
		}
		releaseSource();
		var longSide = Math.max(base.width, base.height);
		var minSide = Math.min(MIN_SIDE, longSide);

		// Fallback: keep the size, lower quality; then shrink as a last resort.
		function qualityLadder(side, i) {
			if (i < FALLBACK_QUALITIES.length) {
				return encodeAt(base, side, FALLBACK_QUALITIES[i]).then(function (r) {
					return r.blob.size <= targetBytes ? done(r) : qualityLadder(side, i + 1);
				});
			}
			var j = i - FALLBACK_QUALITIES.length;
			if (j < LAST_RESORT_SIDES.length && LAST_RESORT_SIDES[j] < side) {
				return encodeAt(base, LAST_RESORT_SIDES[j], 0.5).then(function (r) {
					return r.blob.size <= targetBytes ? done(r) : qualityLadder(side, i + 1);
				});
			}
			return Promise.reject(tooBigError(targetBytes));
		}

		// Second size correction using the growth rate measured between two encodes.
		function correct(prev, cur) {
			var exponent = GUESS_EXPONENT;
			if (prev && prev.side !== cur.side && prev.blob.size > 0) {
				exponent = Math.log(cur.blob.size / prev.blob.size) / Math.log(cur.side / prev.side);
				if (!isFinite(exponent)) exponent = GUESS_EXPONENT;
				exponent = Math.max(1.2, Math.min(2.5, exponent));
			}
			var side = Math.max(minSide, Math.floor(predictSide(cur.side, cur.blob.size, budget * 0.95, exponent)));
			if (side >= cur.side * 0.97) return qualityLadder(cur.side, 0);
			return encodeAt(base, side, QUALITY).then(function (r) {
				return r.blob.size <= targetBytes ? done(r) : qualityLadder(r.side, 0);
			});
		}

		var chain;
		if (longSide <= PROBE_SIDE) {
			chain = encodeAt(base, longSide, QUALITY).then(function (r) {
				return r.blob.size <= targetBytes ? done(r) : correct(null, r);
			});
		} else {
			chain = encodeAt(base, PROBE_SIDE, QUALITY).then(function (probe) {
				var side = Math.floor(predictSide(probe.side, probe.blob.size, budget, GUESS_EXPONENT));
				side = Math.max(minSide, Math.min(longSide, side));
				if (side <= probe.side * 1.05 && probe.blob.size <= targetBytes) return done(probe);
				if (side >= longSide * 0.9) side = longSide;
				return encodeAt(base, side, QUALITY).then(function (r) {
					return r.blob.size <= targetBytes ? done(r) : correct(probe, r);
				});
			});
		}
		return chain.catch(function (err) {
			cleanup();
			throw err;
		});
	}

	function decodeFile(file, maxSide) {
		maxSide = maxSide || MAX_SIDE;
		return new Promise(function (resolve, reject) {
			if (!file) {
				reject(new Error(t("未选择图片文件")));
				return;
			}
			if (file.type && file.type.indexOf("image/") !== 0) {
				reject(new Error(t("请选择图片文件")));
				return;
			}
			function resolveImg(img, revokeFn) {
				if (revokeFn) revokeFn();
				resolve({
					source: img,
					width: img.naturalWidth || img.width,
					height: img.naturalHeight || img.height,
					close: function () {}
				});
			}
			function loadViaFileReader() {
				if (typeof FileReader === "undefined") {
					reject(new Error(t("无法读取图片文件")));
					return;
				}
				var reader = new FileReader();
				reader.onload = function () {
					var img = new Image();
					img.onload = function () {
						resolveImg(img);
					};
					img.onerror = function () {
						reject(new Error(t("无法解析图片文件")));
					};
					img.src = reader.result;
				};
				reader.onerror = function () {
					reject(new Error(t("无法读取图片文件")));
				};
				reader.readAsDataURL(file);
			}
			function loadViaImageUrl() {
				if (typeof URL !== "undefined" && typeof URL.createObjectURL === "function") {
					try {
						var url = URL.createObjectURL(file);
						var revoke = function () {
							try {
								URL.revokeObjectURL(url);
							} catch (_e) {
								// ignore
							}
						};
						var img = new Image();
						img.onload = function () {
							resolveImg(img, revoke);
						};
						img.onerror = function () {
							revoke();
							loadViaFileReader();
						};
						img.src = url;
						return;
					} catch (_e) {
						// fall through
					}
				}
				loadViaFileReader();
			}
			if (typeof createImageBitmap !== "function") {
				loadViaImageUrl();
				return;
			}
			// Large camera files: let the browser downscale while decoding.
			var bitmapPromise =
				typeof file.size === "number" && file.size > 512 * 1024
					? createImageBitmap(file, { resizeWidth: maxSide, resizeQuality: "medium" }).catch(function () {
							return createImageBitmap(file);
						})
					: createImageBitmap(file);
			bitmapPromise
				.then(function (bitmap) {
					if (!bitmap || !bitmap.width || !bitmap.height) {
						if (bitmap && typeof bitmap.close === "function") bitmap.close();
						loadViaImageUrl();
						return;
					}
					resolve({
						source: bitmap,
						width: bitmap.width,
						height: bitmap.height,
						close: function () {
							try {
								bitmap.close();
							} catch (_e) {
								// ignore
							}
						}
					});
				})
				.catch(function () {
					loadViaImageUrl();
				});
		});
	}

	function compressFile(file, opts) {
		opts = opts || {};
		var targetBytes = Number(opts.maxBytes) > 0 ? Number(opts.maxBytes) : MAX_BYTES;
		if (typeof opts.onProgress === "function") {
			opts.onProgress(15, t("正在压缩图片至 {0} KB 以内...", [Math.round(targetBytes / 1024)]));
		}
		return decodeFile(file, opts.maxSide || MAX_SIDE).then(function (decoded) {
			return compressSource(decoded.source, decoded.width, decoded.height, {
				maxBytes: targetBytes,
				maxSide: opts.maxSide,
				onProgress: opts.onProgress,
				onSourceDone: decoded.close
			});
		});
	}

	root.ErpPhotoCompress = {
		version: VERSION,
		MAX_BYTES: MAX_BYTES,
		MAX_SIDE: MAX_SIDE,
		lastStats: null,
		fitDims: fitDims,
		decodeFile: decodeFile,
		compressSource: compressSource,
		compressFile: compressFile
	};
})(typeof window !== "undefined" ? window : this);
