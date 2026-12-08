// Runs scripts/shared_js/photo_compress.js against a fake canvas whose JPEG
// size follows a simple model, and prints one JSON line per scenario.
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const src = fs.readFileSync(path.join(__dirname, "..", "scripts", "shared_js", "photo_compress.js"), "utf8");

// bytes = k * side^exp * qualityFactor(q); side = long edge
function makeEnv(k, exp) {
	const encodes = [];
	function qualityFactor(q) {
		return Math.pow(q / 0.76, 1.6);
	}
	class FakeCanvas {
		constructor() {
			this.width = 0;
			this.height = 0;
		}
		getContext() {
			return { fillRect() {}, drawImage() {}, fillStyle: "", imageSmoothingEnabled: true, imageSmoothingQuality: "" };
		}
		toBlob(cb, type, q) {
			const side = Math.max(this.width, this.height);
			const size = Math.round(k * Math.pow(side, exp) * qualityFactor(q));
			encodes.push({ side, q, size });
			setTimeout(() => cb({ size, type }), 0);
		}
	}
	const window = {
		document: { createElement: () => new FakeCanvas() },
		performance: { now: () => Date.now() },
	};
	window.window = window;
	const ctx = vm.createContext({ window, document: window.document, Promise, Math, setTimeout, Date, isFinite, Number, String, Error });
	vm.runInContext(src.replace(/\(typeof window !== "undefined" \? window : this\)/, "(window)"), ctx);
	return { api: window.ErpPhotoCompress, encodes, FakeCanvas };
}

async function run(name, k, exp, w, h, maxBytes) {
	const env = makeEnv(k, exp);
	const source = new env.FakeCanvas();
	source.width = w;
	source.height = h;
	let sourceDone = 0;
	try {
		const blob = await env.api.compressSource(source, w, h, {
			maxBytes,
			onSourceDone: () => (sourceDone += 1),
		});
		return { name, ok: true, size: blob.size, encodes: env.encodes.length, side: env.api.lastStats.side, sourceDone };
	} catch (e) {
		return { name, ok: false, error: e.message, encodes: env.encodes.length, sourceDone };
	}
}

(async () => {
	const L = 1280;
	const cases = [
		// [name, bytes at 1280 q0.76, exponent, w, h]
		["knit_fine", 270 * 1024, 3.2, 960, 1280],
		["knit_mid", 230 * 1024, 2.7, 1280, 960],
		["smooth", 170 * 1024, 1.6, 960, 1280],
		["already_small", 60 * 1024, 2.0, 960, 1280],
		["tiny_source", 0, 2.0, 400, 300],
		["very_detailed", 2000 * 1024, 2.4, 960, 1280],
	];
	const out = [];
	for (const [name, at1280, exp, w, h] of cases) {
		const k = name === "tiny_source" ? (40 * 1024) / Math.pow(400, 2) : at1280 / Math.pow(L, exp);
		out.push(await run(name, k, exp, w, h, 100 * 1024));
	}
	out.push(await run("impossible", 1e9, 0.0001, 960, 1280, 100 * 1024));
	process.stdout.write(JSON.stringify(out));
})();
