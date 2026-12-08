/* Reload the desk / installed PWA once after a deploy.
 *
 * A phone keeps the PWA window alive in the background, so the old form and
 * page scripts stay in memory (and Page scripts in localStorage `_page:*`) no
 * matter how often the user "closes" it. This asks the server for a code
 * fingerprint (knitwear_qc.client_version.get_client_version) and compares it
 * with the version THIS page actually loaded (frappe.boot.ss_client_version,
 * set by client_version.extend_bootinfo when the page was rendered).
 *
 * When it checks (one request each time, no timer polling in the foreground):
 * - right after the page opens;
 * - when the page comes back to the foreground (visibilitychange → visible,
 *   pageshow from bfcache, Page Lifecycle resume, focus). Several of these
 *   events fire for one return; they are merged into a single request. Not
 *   throttled: returning after 5 seconds checks again;
 * - when the network comes back while the page is visible (a page that is
 *   still hidden checks when it is next shown).
 * Offline / server errors keep the current page as it is.
 *
 * When the server has another version: clear the desk's localStorage code
 * cache, Cache Storage and any service worker, then reload once. Shared
 * localStorage only records which version's caches were already cleared, so
 * a second old tab doesn't clear twice; it never counts as "this tab is
 * updated" — every tab compares its own loaded version.
 *
 * Safety:
 * - a reload for the same target happens at most once per 10 minutes per tab;
 *   after the reload the page checks that it really loaded the target version,
 *   otherwise it stops and shows the 刷新 bar (no loops);
 * - an unsaved form, an open dialog or a focused input postpones the reload and
 *   shows a bar with a 刷新 button instead, so no typing is lost; it reloads
 *   by itself once the page is safe again (saved / dialog closed / route change).
 */
(function () {
	if (typeof window === "undefined" || window.__ss_version_guard) return;
	window.__ss_version_guard = true;

	var METHOD = "knitwear_qc.client_version.get_client_version";
	var CLEARED_KEY = "ss_client_version_cleared"; // localStorage: caches already cleared for this version
	var RELOAD_KEY = "ss_client_version_reload"; // sessionStorage (per tab): {v, t} of the last auto reload
	var RELOAD_WINDOW_MS = 10 * 60 * 1000;
	var SAFE_RETRY_MS = 3 * 1000; // local only: is the page safe to reload yet? (no request)

	var inflight = null; // the running request; events during it share it
	var armed = true; // a foreground event should check (page opened, or was hidden since the last check)
	var pendingVersion = null;
	var baseline = null; // fallback when the boot has no version (older server)
	var reloadConfirmed = null;

	function storageGet(store, key) {
		try {
			return store.getItem(key);
		} catch (_e) {
			return null;
		}
	}

	function storageSet(store, key, value) {
		try {
			store.setItem(key, value);
		} catch (_e) {
			/* private mode / quota: nothing to do */
		}
	}

	function fetchVersion() {
		if (!window.fetch) return Promise.resolve(null);
		return window
			.fetch("/api/method/" + METHOD + "?_=" + Date.now(), {
				method: "GET",
				credentials: "same-origin",
				cache: "no-store",
				headers: { Accept: "application/json" },
			})
			.then(function (r) {
				return r && r.ok ? r.json() : null;
			})
			.then(function (data) {
				var v = data && data.message && data.message.version;
				return typeof v === "string" && v ? v : null;
			})
			.catch(function () {
				return null;
			});
	}

	function clearCodeCaches() {
		try {
			if (window.frappe && frappe.assets && frappe.assets.clear_local_storage) {
				frappe.assets.clear_local_storage();
			}
		} catch (_e) {
			/* fall through to the manual sweep */
		}
		try {
			var drop = [];
			for (var i = 0; i < localStorage.length; i++) {
				var key = localStorage.key(i);
				if (
					key &&
					(key.indexOf("_page:") === 0 ||
						key.indexOf("_doctype:") === 0 ||
						key === "page_info" ||
						key === "_version_number" ||
						key === "metadata_version" ||
						key === "_last_load")
				) {
					drop.push(key);
				}
			}
			drop.forEach(function (key) {
				localStorage.removeItem(key);
			});
		} catch (_e) {
			/* no localStorage */
		}

		var jobs = [];
		try {
			if (window.caches && caches.keys) {
				jobs.push(
					caches.keys().then(function (names) {
						return Promise.all(
							names.map(function (name) {
								return caches.delete(name);
							})
						);
					})
				);
			}
		} catch (_e) {
			/* no Cache Storage */
		}
		try {
			if (navigator.serviceWorker && navigator.serviceWorker.getRegistrations) {
				jobs.push(
					navigator.serviceWorker.getRegistrations().then(function (regs) {
						return Promise.all(
							regs.map(function (reg) {
								return reg.unregister();
							})
						);
					})
				);
			}
		} catch (_e) {
			/* no service workers */
		}
		var all = Promise.all(
			jobs.map(function (job) {
				return job.catch(function () {});
			})
		);
		var timeout = new Promise(function (resolve) {
			setTimeout(resolve, 2000);
		});
		return Promise.race([all, timeout]);
	}

	function isBusy() {
		try {
			if (window.cur_frm && cur_frm.is_dirty && cur_frm.is_dirty()) return true;
		} catch (_e) {
			/* ignore */
		}
		try {
			if (document.querySelector(".modal.show")) return true;
			var el = document.activeElement;
			if (el && el !== document.body) {
				var tag = (el.tagName || "").toLowerCase();
				if (tag === "input" || tag === "textarea" || tag === "select" || el.isContentEditable) {
					return true;
				}
			}
		} catch (_e) {
			/* ignore */
		}
		return false;
	}

	function reloadRecord() {
		try {
			return JSON.parse(storageGet(sessionStorage, RELOAD_KEY) || "null");
		} catch (_e) {
			return null;
		}
	}

	function alreadyReloadedFor(version) {
		var r = reloadRecord();
		return !!(r && r.v === version && Date.now() - r.t < RELOAD_WINDOW_MS);
	}

	function loadedVersion() {
		try {
			var v = window.frappe && frappe.boot && frappe.boot.ss_client_version;
			if (typeof v === "string" && v) return v;
		} catch (_e) {
			/* no boot */
		}
		return baseline;
	}

	// After an automatic reload: did this page really load the version we reloaded for?
	function confirmReload() {
		var r = reloadRecord();
		var mine = loadedVersion();
		if (!r || !mine) return null;
		if (r.v === mine) {
			try {
				sessionStorage.removeItem(RELOAD_KEY);
			} catch (_e) {
				/* ignore */
			}
			return true;
		}
		return false;
	}

	function hideBar() {
		var bar = document.getElementById("ss-version-bar");
		if (bar && bar.parentNode) bar.parentNode.removeChild(bar);
	}

	function showBar(version) {
		if (document.getElementById("ss-version-bar") || !document.body) return;
		var bar = document.createElement("div");
		bar.id = "ss-version-bar";
		bar.setAttribute("role", "status");
		bar.style.cssText =
			"position:fixed;left:12px;right:12px;bottom:12px;z-index:2000;display:flex;align-items:center;" +
			"gap:10px;padding:10px 12px;border-radius:12px;background:#1f2937;color:#fff;font-size:14px;" +
			"box-shadow:0 6px 20px rgba(0,0,0,.25);max-width:560px;margin:0 auto;";
		var text = document.createElement("div");
		text.style.cssText = "flex:1;line-height:1.35;";
		text.innerHTML =
			"系统已更新，请先保存再刷新" +
			"<div style='opacity:.75;font-size:12px'>System updated. Save your work, then refresh.</div>";
		var btn = document.createElement("button");
		btn.type = "button";
		btn.textContent = "刷新 Refresh";
		btn.style.cssText =
			"border:0;border-radius:8px;padding:8px 12px;background:#0089FF;color:#fff;font-weight:600;white-space:nowrap;";
		btn.onclick = function () {
			apply(version, true);
		};
		bar.appendChild(text);
		bar.appendChild(btn);
		document.body.appendChild(bar);
	}

	function apply(version, force) {
		if (!force && isBusy()) {
			pendingVersion = version;
			showBar(version);
			return Promise.resolve(false);
		}
		if (!force && alreadyReloadedFor(version)) {
			// Reloaded for this version a moment ago and this page still isn't on it
			// (e.g. workers restarting one by one). Don't loop: let the user refresh.
			pendingVersion = null;
			showBar(version);
			return Promise.resolve(false);
		}
		pendingVersion = null;
		storageSet(sessionStorage, RELOAD_KEY, JSON.stringify({ v: version, t: Date.now() }));
		var clearing =
			storageGet(localStorage, CLEARED_KEY) === version
				? Promise.resolve()
				: clearCodeCaches().then(function () {
						storageSet(localStorage, CLEARED_KEY, version);
				  });
		return clearing.then(function () {
			window.location.reload();
			return true;
		});
	}

	function isVisible() {
		return document.visibilityState !== "hidden";
	}

	function check(reason) {
		armed = false;
		if (inflight) return inflight; // merge events of the same return into one request
		inflight = fetchVersion()
			.then(function (version) {
				inflight = null;
				if (!version) {
					// offline / server error: keep the page; try again on the next return or when back online
					armed = true;
					return false;
				}
				var mine = loadedVersion();
				if (!mine) {
					baseline = version; // older server without the boot value: this page is the first version seen
					mine = version;
				}
				if (version === mine) {
					pendingVersion = null;
					hideBar();
					return false;
				}
				return apply(version, false);
			})
			.catch(function () {
				inflight = null;
				armed = true;
				return false;
			});
		return inflight;
	}

	function onForeground(reason) {
		if (!isVisible()) return Promise.resolve(false);
		if (!armed) return inflight || Promise.resolve(false);
		return check(reason);
	}

	function onHidden() {
		armed = true;
	}

	function onOnline() {
		armed = true;
		if (isVisible()) check("online");
		// still in the background: the next foreground event checks
	}

	function retryPending() {
		if (pendingVersion && !isBusy()) apply(pendingVersion, false);
	}

	window.__ss_version_guard_api = {
		check: check,
		onForeground: onForeground,
		clearCodeCaches: clearCodeCaches,
		isBusy: isBusy,
		status: function () {
			return { loaded: loadedVersion(), pending: pendingVersion, reloadConfirmed: reloadConfirmed, armed: armed };
		},
	};

	document.addEventListener("visibilitychange", function () {
		if (document.visibilityState === "visible") onForeground("visible");
		else onHidden();
	});
	document.addEventListener("resume", function () {
		onForeground("resume");
	});
	document.addEventListener("freeze", onHidden);
	window.addEventListener("pagehide", onHidden);
	window.addEventListener("pageshow", function (e) {
		if (e && e.persisted) {
			armed = true; // restored from bfcache = a new return
			onForeground("pageshow");
		}
	});
	window.addEventListener("focus", function () {
		onForeground("focus");
	});
	window.addEventListener("online", onOnline);
	window.addEventListener("hashchange", retryPending);
	window.addEventListener("popstate", retryPending);
	// Local only (no request): reload a postponed update once the page is safe.
	setInterval(function () {
		if (pendingVersion) retryPending();
	}, SAFE_RETRY_MS);

	function start() {
		try {
			if (window.frappe && frappe.router && frappe.router.on) {
				frappe.router.on("change", retryPending);
			}
		} catch (_e) {
			/* router not ready */
		}
		reloadConfirmed = confirmReload();
		try {
			localStorage.removeItem("ss_client_version"); // v1.3.66 shared "last seen" value, no longer used
		} catch (_e) {
			/* ignore */
		}
		check("load");
	}

	if (document.readyState === "complete") start();
	else window.addEventListener("load", start);
})();
