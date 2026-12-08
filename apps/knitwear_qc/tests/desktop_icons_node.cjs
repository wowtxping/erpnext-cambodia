const test = require("node:test");
const assert = require("node:assert/strict");
const { deskKey, duplicates, customLinks, render } = require("../knitwear_qc/public/js/knitwear_desktop.js");
const origin = "https://erp.example.com";

test("recognizes only exact local Desk destinations and preserves filters", () => {
	assert.equal(deskKey("/desk/stock/", origin), "/desk/stock");
	assert.equal(deskKey("/desk/stock?owned=1", origin), "/desk/stock?owned=1");
	for (const href of ["/desk", "/desk/desktop", "/desk/home", "#", "https://others.example/desk/stock", "javascript:alert(1)"]) {
		assert.equal(deskKey(href, origin), null);
	}
});

test("deduplicates exact destinations without collapsing folders, portals or filtered links", () => {
	const group = [
		{ single: true, href: "/desk/stock" },
		{ single: true, href: "/desk/stock/" },
		{ single: true, href: "/desk/stock?owned=1" },
		{ single: false, href: "/desk/stock" },
		{ single: true, href: "https://portal.example/desk/stock" },
		{ single: true, href: "/desk/qc/qc-forms" },
	];
	assert.deepEqual(duplicates(group, ["/desk/qc/qc-forms"], origin), [false, true, false, false, false, true]);
});

test("uses accessible workspace landing or an explicit fallback, never emits /desk root", () => {
	const desk = {
		utils: { sidebar_for_module: (module) => module === "QC" ? { name: "QC" } : null },
		app: { sidebar: { module_landing_route: () => "/desk/quality/qc-forms" } },
		router: { make_url: (parts) => "/desk/" + parts.join("/"), slug: (s) => s.toLowerCase().replace(/ /g, "-") },
	};
	assert.deepEqual(customLinks([
		{ module: "QC", kind: "Page", target: "qc-forms" },
		{ module: "Other", kind: "DocType", target: "Completion Order" },
	], desk, origin).map((x) => x.route), ["/desk/quality/qc-forms", "/desk/completion-order"]);
});

test("only a desktop with custom shortcuts opts into the stacked layout", () => {
	function element() {
		const classes = new Set();
		return {
			children: [],
			classList: { add: (c) => classes.add(c), remove: (c) => classes.delete(c), contains: (c) => classes.has(c) },
			append(...nodes) { this.children.push(...nodes); },
		};
	}
	const wrapper = element(), container = element(), grid = element();
	grid.parentElement = container;
	wrapper.children.push(container);
	wrapper.querySelector = (selector) => selector.endsWith(".icons") ? grid :
		wrapper.children.find((node) => node.className === selector.split(".").pop());
	wrapper.insertBefore = function (node, before) {
		node.remove = () => { this.children.splice(this.children.indexOf(node), 1); };
		this.children.splice(this.children.indexOf(before), 0, node);
	};
	const desk = { wrapper: [wrapper] };
	global.document = { createElement: () => element() };
	global.window = { location: { origin } };
	global.__ = (x) => x;
	global.frappe = {
		boot: { knitwear_desktop_apps: [{ module: "QC", kind: "Page", target: "qc-forms", glyph: "qc" }] },
		utils: {},
		router: { make_url: (parts) => "/desk/" + parts.join("/") },
	};
	try {
		render(desk);
		assert.equal(wrapper.classList.contains("cx-desktop-stacked"), true);
		assert.equal(wrapper.children[0].className, "cx-app-launcher");
		assert.equal(wrapper.children[1], container);
		render(desk);
		assert.equal(wrapper.children.length, 2);
		desk.edit_mode = true;
		render(desk);
		assert.equal(wrapper.classList.contains("cx-desktop-stacked"), false);
		assert.deepEqual(wrapper.children, [container]);
	} finally {
		for (const key of ["document", "window", "__", "frappe"]) delete global[key];
	}
});
