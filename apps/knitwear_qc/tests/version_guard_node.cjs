// Behaviour test for public/js/version_guard.js in a fake browser.
// Usage: node version_guard_node.cjs <path to version_guard.js>
const fs = require("fs");
const vm = require("vm");
const assert = require("assert");

const SRC = fs.readFileSync(process.argv[2], "utf8");

function makeStore(init) {
	const m = new Map(Object.entries(init || {}));
	return {
		getItem: (k) => (m.has(k) ? m.get(k) : null),
		setItem: (k, v) => m.set(k, String(v)),
		removeItem: (k) => m.delete(k),
		key: (i) => Array.from(m.keys())[i],
		get length() {
			return m.size;
		},
		_m: m,
	};
}

// opts: boot (version this page loaded), serverVersion, local / session (objects or shared stores),
// dirty, offline, fetchDelay
function makeEnv(opts) {
	const winL = {};
	const docL = {};
	const on = (store) => (t, f) => (store[t] = store[t] || []).push(f);
	const fire = (store, t, e) => (store[t] || []).forEach((f) => f(e || {}));
	const intervals = [];
	const env = {
		reloads: 0,
		requests: 0,
		unregistered: 0,
		deletedCaches: [],
		serverVersion: opts.serverVersion,
		offline: !!opts.offline,
		serverError: false,
		dirty: !!opts.dirty,
		modalOpen: false,
	};
	const localStorage = opts.local && opts.local._m ? opts.local : makeStore(opts.local);
	const sessionStorage = opts.session && opts.session._m ? opts.session : makeStore(opts.session);
	let bar = null;
	const body = { appendChild: (el) => (bar = el), removeChild: () => (bar = null) };
	const document = {
		readyState: "complete",
		visibilityState: opts.hidden ? "hidden" : "visible",
		body,
		activeElement: body,
		addEventListener: on(docL),
		querySelector: (sel) => (sel === ".modal.show" && env.modalOpen ? {} : null),
		getElementById: (id) => (id === "ss-version-bar" ? bar : null),
		createElement: () => ({ style: {}, setAttribute() {}, appendChild() {}, parentNode: body }),
	};
	const window = {
		document,
		localStorage,
		sessionStorage,
		location: { reload: () => env.reloads++ },
		addEventListener: on(winL),
		fetch: () => {
			env.requests++;
			return new Promise((resolve, reject) =>
				setTimeout(() => {
					if (env.offline) return reject(new TypeError("Failed to fetch"));
					if (env.serverError) return resolve({ ok: false, json: () => Promise.resolve({}) });
					resolve({ ok: true, json: () => Promise.resolve({ message: { version: env.serverVersion } }) });
				}, opts.fetchDelay == null ? 5 : opts.fetchDelay)
			);
		},
		caches: {
			keys: () => Promise.resolve(["old-cache"]),
			delete: (n) => (env.deletedCaches.push(n), Promise.resolve(true)),
		},
		cur_frm: { is_dirty: () => env.dirty },
		frappe: {
			boot: opts.boot === undefined ? {} : { ss_client_version: opts.boot },
			assets: { clear_local_storage: () => localStorage.removeItem("_last_load") },
		},
	};
	window.window = window;
	const navigator = {
		serviceWorker: {
			getRegistrations: () => Promise.resolve([{ unregister: () => (env.unregistered++, Promise.resolve(true)) }]),
		},
	};
	const ctx = Object.assign({}, window, {
		window,
		navigator,
		setTimeout,
		setInterval: (f) => intervals.push(f),
		Promise,
		JSON,
		Date,
		console,
	});
	ctx.caches = window.caches;
	ctx.cur_frm = window.cur_frm;
	ctx.frappe = window.frappe;
	vm.createContext(ctx);
	Object.assign(env, {
		localStorage,
		sessionStorage,
		window,
		getBar: () => bar,
		run: () => vm.runInContext(SRC, ctx),
		api: () => window.__ss_version_guard_api,
		tickIntervals: () => intervals.forEach((f) => f()),
		hide() {
			document.visibilityState = "hidden";
			fire(docL, "visibilitychange");
			fire(winL, "pagehide", { persisted: false });
		},
		// one return to the foreground fires several events at once
		show() {
			document.visibilityState = "visible";
			fire(docL, "resume");
			fire(docL, "visibilitychange");
			fire(winL, "pageshow", { persisted: true });
			fire(winL, "focus");
		},
		online() {
			env.offline = false;
			fire(winL, "online");
		},
		focus: () => fire(winL, "focus"),
	});
	return env;
}

const tick = (ms) => new Promise((r) => setTimeout(r, ms || 40));

(async () => {
	// 1. Cold start on the current version: one request, no reload, page cache kept.
	let env = makeEnv({ boot: "v1", serverVersion: "v1", local: { "_page:x": "{}" } });
	env.run();
	await tick();
	assert.strictEqual(env.requests, 1, "checks once on open");
	assert.strictEqual(env.reloads, 0, "same version: no reload");
	assert.strictEqual(env.localStorage.getItem("_page:x"), "{}");

	// 1b. Cold start of an old page (e.g. PWA restored from memory): clear caches, reload once.
	env = makeEnv({ boot: "v1", serverVersion: "v2", local: { "_page:transit-home": "{}", page_info: "{}", keep: "1" } });
	env.run();
	await tick();
	assert.strictEqual(env.reloads, 1, "reloads once");
	assert.strictEqual(env.localStorage.getItem("_page:transit-home"), null);
	assert.strictEqual(env.localStorage.getItem("page_info"), null);
	assert.strictEqual(env.localStorage.getItem("keep"), "1");
	assert.deepStrictEqual(env.deletedCaches, ["old-cache"]);
	assert.strictEqual(env.unregistered, 1);
	assert.strictEqual(env.localStorage.getItem("ss_client_version_cleared"), "v2");

	// 1c. After that reload the page really runs v2: confirmed, no second reload.
	const session = Object.fromEntries(env.sessionStorage._m);
	env = makeEnv({ boot: "v2", serverVersion: "v2", session });
	env.run();
	await tick();
	assert.strictEqual(env.reloads, 0);
	assert.strictEqual(env.api().status().reloadConfirmed, true, "loaded the target version");
	assert.strictEqual(env.sessionStorage.getItem("ss_client_version_reload"), null);

	// 2. Background for a few seconds (well under 30 s), back: exactly one request per return.
	env = makeEnv({ boot: "v1", serverVersion: "v1" });
	env.run();
	await tick();
	assert.strictEqual(env.requests, 1);
	env.hide();
	await tick(5);
	env.show(); // resume + visibilitychange + pageshow + focus
	await tick();
	assert.strictEqual(env.requests, 2, "one return = one request, not throttled by 30 s");
	env.focus(); // focus without having been hidden: no new request
	await tick();
	assert.strictEqual(env.requests, 2);
	env.hide();
	env.serverVersion = "v2"; // deploy while in the background
	env.show();
	await tick();
	assert.strictEqual(env.requests, 3, "second return checks again");
	assert.strictEqual(env.reloads, 1, "old page reloads on return");
	// no timer polling in the foreground
	env = makeEnv({ boot: "v1", serverVersion: "v1" });
	env.run();
	await tick();
	for (let i = 0; i < 5; i++) env.tickIntervals();
	await tick();
	assert.strictEqual(env.requests, 1, "intervals never call the server");

	// 3. Opened offline: page kept; back online while visible → checks at once.
	env = makeEnv({ boot: "v1", serverVersion: "v2", offline: true });
	env.run();
	await tick();
	assert.strictEqual(env.requests, 1);
	assert.strictEqual(env.reloads, 0, "offline: keep the page");
	assert.strictEqual(env.getBar(), null);
	env.online();
	await tick();
	assert.strictEqual(env.requests, 2, "re-checks when back online");
	assert.strictEqual(env.reloads, 1);
	// 3b. Network back while still in the background: wait for the foreground.
	env = makeEnv({ boot: "v1", serverVersion: "v2", offline: true });
	env.run();
	await tick();
	env.hide();
	env.online();
	await tick();
	assert.strictEqual(env.requests, 1, "hidden: no request on online");
	env.show();
	await tick();
	assert.strictEqual(env.requests, 2);
	assert.strictEqual(env.reloads, 1);
	// 3c. Server error: keep the page.
	env = makeEnv({ boot: "v1", serverVersion: "v2" });
	env.serverError = true;
	env.run();
	await tick();
	assert.strictEqual(env.reloads, 0);

	// 4. Two old tabs come back one after the other: each compares its own loaded version.
	const sharedLocal = makeStore({});
	const a = makeEnv({ boot: "v1", serverVersion: "v1", local: sharedLocal });
	const b = makeEnv({ boot: "v1", serverVersion: "v1", local: sharedLocal });
	a.run();
	b.run();
	await tick();
	a.hide();
	b.hide();
	a.serverVersion = b.serverVersion = "v2";
	a.show();
	await tick();
	assert.strictEqual(a.reloads, 1, "tab A updates");
	assert.deepStrictEqual(a.deletedCaches, ["old-cache"]);
	b.show();
	await tick();
	assert.strictEqual(b.requests, 2);
	assert.strictEqual(b.reloads, 1, "tab B updates too: A's update is not B's");
	assert.deepStrictEqual(b.deletedCaches, [], "caches already cleared for v2 by tab A");

	// 5. A page already on the new version never reloads (even with empty storage).
	env = makeEnv({ boot: "v2", serverVersion: "v2", local: {} });
	env.run();
	await tick();
	env.hide();
	env.show();
	await tick();
	assert.strictEqual(env.reloads, 0);

	// 6. Unsaved draft: no reload, bar shown; reloads by itself once saved (local retry, no request).
	env = makeEnv({ boot: "v1", serverVersion: "v2", dirty: true });
	env.run();
	await tick();
	assert.strictEqual(env.reloads, 0, "dirty form must not reload");
	assert.ok(env.getBar(), "update bar shown");
	assert.strictEqual(env.api().status().pending, "v2");
	env.tickIntervals();
	await tick();
	assert.strictEqual(env.reloads, 0, "still dirty");
	env.dirty = false; // saved
	const before = env.requests;
	env.tickIntervals();
	await tick();
	assert.strictEqual(env.reloads, 1, "reloads after save");
	assert.strictEqual(env.requests, before, "no extra request for the retry");
	// open dialog / focused input count as busy too
	env = makeEnv({ boot: "v1", serverVersion: "v2" });
	env.modalOpen = true;
	env.run();
	await tick();
	assert.strictEqual(env.reloads, 0);
	env.modalOpen = false;
	env.tickIntervals();
	await tick();
	assert.strictEqual(env.reloads, 1);

	// 7. Loop guard: we just reloaded for v2 but the page still loaded v1 → stop, show the bar.
	env = makeEnv({
		boot: "v1",
		serverVersion: "v2",
		session: { ss_client_version_reload: JSON.stringify({ v: "v2", t: Date.now() }) },
	});
	env.run();
	await tick();
	assert.strictEqual(env.reloads, 0, "no reload loop");
	assert.strictEqual(env.api().status().reloadConfirmed, false);
	assert.ok(env.getBar(), "manual refresh offered");

	// 8. Older server without the boot value: no reload on first open, still updates later.
	env = makeEnv({ boot: undefined, serverVersion: "v1" });
	env.run();
	await tick();
	assert.strictEqual(env.reloads, 0);
	env.hide();
	env.serverVersion = "v2";
	env.show();
	await tick();
	assert.strictEqual(env.reloads, 1);

	// 9. The v1.3.66 shared "last seen" key is gone and never trusted.
	env = makeEnv({ boot: "v1", serverVersion: "v2", local: { ss_client_version: "v2" } });
	env.run();
	await tick();
	assert.strictEqual(env.reloads, 1, "shared value is not proof that this page is updated");
	assert.strictEqual(env.localStorage.getItem("ss_client_version"), null);

	console.log("version_guard ok");
})().catch((e) => {
	console.error(e);
	process.exit(1);
});
