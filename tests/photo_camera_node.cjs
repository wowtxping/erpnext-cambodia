// Runs scripts/shared_js/photo_camera.js in a lightweight VM to test Huawei lens
// persistence across deviceId rotations, HAL retry/skip behavior, album input
// attributes, orientation handling, and strict 100 KB upload enforcement.
"use strict";

const assert = require("assert");
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const src = fs.readFileSync(path.join(__dirname, "..", "scripts", "shared_js", "photo_camera.js"), "utf8");

function makeMemoryStorage(initial) {
	const map = Object.assign({}, initial || {});
	return {
		getItem(k) {
			return Object.prototype.hasOwnProperty.call(map, k) ? map[k] : null;
		},
		setItem(k, v) {
			map[k] = String(v);
		},
		removeItem(k) {
			delete map[k];
		},
		dump() {
			return Object.assign({}, map);
		},
	};
}

function makeFakeElement(tag) {
	const el = {
		tagName: String(tag || "div").toUpperCase(),
		id: "",
		className: "",
		style: {},
		attrs: {},
		children: [],
		listeners: {},
		clientWidth: 360,
		clientHeight: 480,
		videoWidth: 960,
		videoHeight: 1280,
		width: 0,
		height: 0,
		src: "",
		value: "",
		paused: false,
		parentNode: null,
		innerHTML: "",
		textContent: "",
		setAttribute(k, v) {
			this.attrs[k] = String(v);
		},
		getAttribute(k) {
			return this.attrs[k];
		},
		appendChild(child) {
			child.parentNode = this;
			this.children.push(child);
			return child;
		},
		removeChild(child) {
			const idx = this.children.indexOf(child);
			if (idx >= 0) this.children.splice(idx, 1);
			child.parentNode = null;
		},
		addEventListener(ev, fn) {
			this.listeners[ev] = this.listeners[ev] || [];
			this.listeners[ev].push(fn);
		},
		play() {
			return Promise.resolve();
		},
		getContext() {
			return {
				ops: [],
				translate(x, y) {
					this.ops.push(["translate", x, y]);
				},
				rotate(rad) {
					this.ops.push(["rotate", rad]);
				},
				drawImage(...args) {
					this.ops.push(["drawImage", ...args]);
				},
				fillRect() {},
			};
		},
	};
	return el;
}

function makeEnv(opts) {
	opts = opts || {};
	const storage = makeMemoryStorage(opts.initialStorage);
	const ua = opts.userAgent || "Mozilla/5.0 (Linux; Android 13; HUAWEI) AppleWebKit/537.36 Chrome/120.0 Mobile Safari/537.36";
	const document = {
		head: makeFakeElement("head"),
		body: makeFakeElement("body"),
		documentElement: makeFakeElement("html"),
		getElementById() {
			return null;
		},
		createElement(tag) {
			return makeFakeElement(tag);
		},
	};
	const windowObj = {
		localStorage: storage,
		navigator: {
			userAgent: ua,
			mediaDevices: opts.mediaDevices || null,
		},
		document,
		__ : (m, args) => String(m).replace(/\{(\d+)\}/g, (x, i) => (args && args[i] !== undefined ? args[i] : x)),
		ErpPhotoCompress: opts.ErpPhotoCompress || {
			compressFile: async () => ({ size: 40 * 1024, type: "image/jpeg" }),
			compressSource: async () => ({ size: 40 * 1024, type: "image/jpeg" }),
		},
	};
	windowObj.window = windowObj;

	const ctx = vm.createContext({
		window: windowObj,
		document,
		navigator: windowObj.navigator,
		localStorage: storage,
		__: windowObj.__,
		FormData: class FakeFormData {
			constructor() {
				this.entries = [];
			}
			append(k, v, n) {
				this.entries.push([k, v, n]);
			}
		},
		XMLHttpRequest: opts.XMLHttpRequest || class FakeXhr {
			open() {}
			setRequestHeader() {}
			send() {
				this.status = 200;
				this.responseText = JSON.stringify({ message: { file_url: "/files/ok.jpg" } });
				if (this.onload) this.onload();
			}
		},
		frappe: {
			csrf_token: "tok",
			msgprint() {},
			show_alert() {},
			utils: { escape_html: (s) => String(s || "") },
		},
		Promise,
		Math,
		Date,
		Number,
		String,
		Error,
		Array,
		Object,
		JSON,
		setTimeout,
		clearTimeout,
	});
	vm.runInContext(src.replace(/\(typeof window !== "undefined" \? window : this\)/, "(window)"), ctx);
	return { api: windowObj.ErpCamera, storage, window: windowObj };
}

(async () => {
	// 1. Huawei deviceId rotation: saved label still matches new deviceId & refreshes storage
	{
		const huaweiDevicesOld = [
			{ kind: "videoinput", deviceId: "old-main-id", label: "camera2 0, facing back", groupId: "g0" },
			{ kind: "videoinput", deviceId: "old-wide-id", label: "camera2 2, facing back", groupId: "g2" },
			{ kind: "videoinput", deviceId: "old-front-id", label: "camera2 1, facing front", groupId: "g1" },
		];
		const huaweiDevicesRotated = [
			{ kind: "videoinput", deviceId: "new-main-id", label: "camera2 0, facing back", groupId: "g0" },
			{ kind: "videoinput", deviceId: "new-wide-id", label: "Camera2 2,  Facing Back", groupId: "g2" },
			{ kind: "videoinput", deviceId: "new-front-id", label: "camera2 1, facing front", groupId: "g1" },
		];

		const env1 = makeEnv();
		const sortedOld = env1.api._selectRearCandidates(huaweiDevicesOld);
		assert.strictEqual(sortedOld[0].deviceId, "old-main-id");
		const wideIdx = sortedOld.findIndex((d) => d.deviceId === "old-wide-id");
		env1.api._savePreferredCamera(sortedOld[wideIdx], wideIdx, sortedOld.length);
		const savedRaw = env1.storage.getItem(env1.api.PREF_KEY);
		assert.ok(savedRaw);

		const openedIds = [];
		const env2 = makeEnv({
			initialStorage: { [env1.api.PREF_KEY]: savedRaw },
			mediaDevices: {
				enumerateDevices: async () => huaweiDevicesRotated,
				getUserMedia: async (c) => {
					const id = c.video && c.video.deviceId && c.video.deviceId.exact;
					openedIds.push(id);
					return { getVideoTracks: () => [{ label: "Camera2 2, Facing Back", getSettings: () => ({ deviceId: id }) }], getTracks: () => [] };
				},
			},
		});
		const pref = env2.api._loadPreferredCamera();
		const res = await env2.api._openPreferredStream(pref);
		assert.strictEqual(openedIds[0], "new-wide-id", "Should match rotated Huawei wide camera by label");
		assert.strictEqual(res.rearCameras[res.activeIndex].deviceId, "new-wide-id");
		const refreshed = JSON.parse(env2.storage.getItem(env2.api.PREF_KEY));
		assert.strictEqual(refreshed.deviceId, "new-wide-id", "Should refresh rotated deviceId in localStorage");
	}

	// 2. Blank labels fallback by groupId / index + legacy key migration
	{
		const env = makeEnv({
			initialStorage: { legacy_key: "cam-b" },
		});
		const legacyPref = env.api._loadPreferredCamera("legacy_key");
		assert.strictEqual(legacyPref.deviceId, "cam-b");

		const blankCams = [
			{ kind: "videoinput", deviceId: "rot-a", label: "", groupId: "ga" },
			{ kind: "videoinput", deviceId: "rot-b", label: "", groupId: "gb" },
		];
		env.api._savePreferredCamera({ deviceId: "old-b", label: "", groupId: "gb" }, 1, 2);
		const loaded = env.api._loadPreferredCamera();
		const matched = env.api._findPreferredCamera(blankCams, loaded);
		assert.strictEqual(matched.deviceId, "rot-b");

		// Index fallback when groupId also rotated and labels are blank
		const rotatedAll = [
			{ kind: "videoinput", deviceId: "x0", label: "", groupId: "gx0" },
			{ kind: "videoinput", deviceId: "x1", label: "", groupId: "gx1" },
		];
		const matchedByIdx = env.api._findPreferredCamera(rotatedAll, loaded);
		assert.strictEqual(matchedByIdx.deviceId, "x1");
	}

	// 3. Probe stream (hasLabels === false) switches to saved lens even when labels match/differ
	{
		const camsAfterGrant = [
			{ kind: "videoinput", deviceId: "main-0", label: "camera2 0, facing back", groupId: "g0" },
			{ kind: "videoinput", deviceId: "aux-2", label: "camera2 2, facing back", groupId: "g2" },
		];
		let calls = 0;
		const opened = [];
		const env = makeEnv({
			mediaDevices: {
				enumerateDevices: async () => (calls === 0 ? [{ kind: "videoinput", deviceId: "", label: "" }] : camsAfterGrant),
				getUserMedia: async (c) => {
					calls += 1;
					const id = (c.video && c.video.deviceId && c.video.deviceId.exact) || "main-0";
					opened.push(id);
					return {
						getVideoTracks: () => [{ label: id === "aux-2" ? "camera2 2, facing back" : "camera2 0, facing back", getSettings: () => ({ deviceId: id }) }],
						getTracks: () => [{ stop() {} }],
					};
				},
			},
		});
		env.api._savePreferredCamera({ deviceId: "old-aux", label: "camera2 2, facing back", groupId: "g2" }, 1, 2);
		const res = await env.api._openPreferredStream(env.api._loadPreferredCamera());
		assert.deepStrictEqual(opened, ["main-0", "aux-2"]);
		assert.strictEqual(res.rearCameras[res.activeIndex].deviceId, "aux-2");
	}

	// 4. openDeviceStream retries relaxed constraints after transient HAL error
	{
		let attempts = 0;
		const env = makeEnv({
			mediaDevices: {
				getUserMedia: async (c) => {
					attempts += 1;
					if (attempts === 1) throw new Error("NotReadableError");
					assert.strictEqual(JSON.stringify(c.video), JSON.stringify({ deviceId: { exact: "cam-2" } }));
					return { getVideoTracks: () => [], getTracks: () => [] };
				},
			},
		});
		const stream = await env.api._openDeviceStream("cam-2", 1);
		assert.ok(stream);
		assert.strictEqual(attempts, 2);
	}

	// 5. Album input attributes: Android browser uses multiple (no capture), WebView & desktop use single (no capture)
	{
		const env = makeEnv();
		const androidChrome = env.api._albumInputAttrs(
			"Mozilla/5.0 (Linux; Android 13; ELS-AN00) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"
		);
		const androidWebView = env.api._albumInputAttrs(
			"Mozilla/5.0 (Linux; Android 13; ELS-AN00; wv) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/120.0.0.0 Mobile Safari/537.36"
		);
		const desktop = env.api._albumInputAttrs("Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0");
		assert.strictEqual(androidChrome, 'accept="image/*" multiple');
		assert.strictEqual(androidWebView, 'accept="image/*"');
		assert.strictEqual(desktop, 'accept="image/*"');
		assert.ok(!androidChrome.includes("capture"));
	}

	// 6. Strict 100 KB enforcement: never uploads uncompressed file when compression fails or exceeds limit
	{
		let uploadCalled = false;
		const envFail = makeEnv({
			ErpPhotoCompress: {
				compressFile: async () => {
					throw new Error("Compression failed");
				},
			},
			XMLHttpRequest: class {
				open() {
					uploadCalled = true;
				}
			},
		});
		await assert.rejects(
			envFail.api.uploadFile({ size: 500 * 1024, type: "image/jpeg" }),
			/Compression failed/
		);
		assert.strictEqual(uploadCalled, false, "Must never upload when compression fails");

		const envTooBig = makeEnv({
			ErpPhotoCompress: {
				compressFile: async () => ({ size: 150 * 1024, type: "image/jpeg" }),
			},
			XMLHttpRequest: class {
				open() {
					uploadCalled = true;
				}
			},
		});
		await assert.rejects(
			envTooBig.api.uploadFile({ size: 500 * 1024, type: "image/jpeg" }),
			/100 KB/
		);
		assert.strictEqual(uploadCalled, false, "Must never upload when compressed blob exceeds 100 KB");
	}

	process.stdout.write(JSON.stringify({ ok: true, tests: 6 }));
})().catch((err) => {
	console.error(err);
	process.exit(1);
});
