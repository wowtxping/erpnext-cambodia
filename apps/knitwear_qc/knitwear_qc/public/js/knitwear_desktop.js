(function () {
	"use strict";

	const shortcutOrder = new Map([
		"Quality",
		"Buying",
		"Manufacturing",
		"yarn_management",
		"accessories_management",
		"transit_warehouse",
		"knitwear_piece_rate",
		"garment_measurement",
		"completion",
	].map((name, index) => [name, index]));

	function deskKey(href, origin) {
		if (!href) return null;
		try {
			const url = new URL(href, origin);
			const path = url.pathname.replace(/\/$/, "");
			if (url.origin !== origin || !path.startsWith("/desk/") ||
				path === "/desk/desktop" || path === "/desk/home") return null;
			return path + url.search + url.hash;
		} catch {
			return null;
		}
	}

	function duplicates(entries, keys, origin) {
		const seen = new Set(keys);
		return entries.map((entry) => {
			const key = entry.single ? deskKey(entry.href, origin) : null;
			if (!key) return false;
			if (seen.has(key)) return true;
			seen.add(key);
			return false;
		});
	}

	function node(tag, className, label) {
		const el = document.createElement(tag);
		el.className = className;
		if (label) el.textContent = label;
		return el;
	}

	function customLinks(catalog, desk, origin) {
		const entries = [];
		const seen = new Set();
		for (const app of catalog) {
			const target = desk.router.make_url([app.kind === "Page" ? app.target : desk.router.slug(app.target)]);
			// The approval shortcut opens the approved DocType destination even if the module starts elsewhere.
			const sidebar = app.target !== "Style Piece Rate Approval" && desk.utils.sidebar_for_module?.(app.module);
			const native = sidebar && desk.app?.sidebar?.module_landing_route(sidebar.name);
			const route = deskKey(native, origin) ? native : target;
			const key = deskKey(route, origin);
			if (!key || seen.has(key)) continue;
			seen.add(key);
			entries.push({ ...app, route, key });
		}
		return entries;
	}

	function erpnextLinks(desk, origin) {
		const modules = ["Manufacturing", "Quality", "Stock", "Buying"];
		const variant = desk.boot?.desktop_icon_style?.toLowerCase() === "solid" ? "solid" : "subtle";
		return modules.flatMap((module) => {
			const sidebar = desk.utils.sidebar_for_module?.(module);
			if (!sidebar) return [];

			// Follow the same workspace-first route selection as a native Desktop Icon.
			const slug = desk.router.slug(module);
			const workspaceRoute = desk.workspaces?.[slug] && desk.ui?.sidebar_item?.get_route(
				{ type: "Link", link_type: "Workspace", link_to: module }, false, sidebar.name,
			);
			const route = workspaceRoute || desk.app?.sidebar?.module_landing_route(sidebar.name);
			const key = deskKey(route, origin);
			if (!key) return [];

			return [{
				module,
				title: module,
				route,
				key,
				image: `/assets/erpnext/icons/desktop_icons/${variant}/${slug}.svg`,
			}];
		});
	}

	function shortcutTile(entry) {
		const link = node("a", "cx-app-tile");
		link.href = entry.route;
		const image = node("img", "cx-app-glyph");
		image.src = entry.image || "/assets/knitwear_qc/images/desk_apps/" + encodeURIComponent(entry.glyph) + ".svg";
		image.alt = "";
		image.width = 54;
		image.height = 54;
		link.append(image, node("span", "cx-app-label", __(entry.title)));
		return link;
	}

	const editObservers = new WeakMap();

	function render(deskPage) {
		const wrapper = deskPage?.wrapper?.[0];
		if (!wrapper) return;
		editObservers.get(deskPage)?.disconnect();
		editObservers.delete(deskPage);
		wrapper.classList.remove("cx-desktop-stacked");
		wrapper.querySelector(":scope > .cx-app-launcher")?.remove();
		wrapper.querySelector(":scope > .cx-native-heading")?.remove();
		const grid = wrapper.querySelector(":scope > .icons-container > .icons");
		if (!grid) return;
		wrapper.querySelector(":scope > .icons-container > .icons > .cx-more-shortcut")?.remove();
		const origin = window.location.origin;
		const catalog = frappe.boot?.knitwear_desktop_apps || [];
		const native = [...grid.children].filter((tile) => tile.classList.contains("desktop-icon"));
		native.forEach((tile) => tile.classList.remove("cx-desktop-duplicate"));
		if (deskPage.edit_mode) return;
		const shortcuts = customLinks(catalog, frappe, origin);
		const qualityRecords = shortcuts.find((entry) => entry.app === "knitwear_qc");
		const entries = shortcuts.filter((entry) => entry !== qualityRecords);
		const keys = new Set(shortcuts.map((entry) => entry.key));
		for (const entry of erpnextLinks(frappe, origin)) {
			if (keys.has(entry.key)) continue;
			entries.push(entry);
			keys.add(entry.key);
		}
		const nativeLinks = native.map((tile) => ({
			href: (tile.matches("a") ? tile : tile.querySelector("a.icon-title"))?.getAttribute("href"),
			single: !tile.querySelector(".folder-icon, .icon-subtitle") &&
				!tile.classList.contains("add-new-icon"),
		}));
		const flags = duplicates(nativeLinks, keys, origin);
		native.forEach((tile, i) => tile.classList.toggle("cx-desktop-duplicate", flags[i]));

		if (!entries.length && !qualityRecords) return;
		const rank = (entry) => shortcutOrder.get(entry.app ?? entry.module) ?? shortcutOrder.size;
		entries.sort((left, right) => rank(left) - rank(right));
		wrapper.classList.add("cx-desktop-stacked");
		const block = node("section", "cx-app-launcher");
		const title = node("h2", "cx-desktop-heading", __("工厂应用"));
		const list = node("div", "cx-app-grid");
		block.append(title, list);
		for (const entry of entries) {
			list.append(shortcutTile(entry));
		}
		const container = grid.parentElement;
		const showNative = qualityRecords || native.some((_, i) => !flags[i]);
		if (entries.length) wrapper.insertBefore(block, container);
		if (showNative) {
			const heading = node("h2", "cx-desktop-heading cx-native-heading");
			const toggle = node("button", "cx-native-toggle", __("更多应用"));
			toggle.type = "button";
			container.id = "cx-more-apps";
			toggle.setAttribute("aria-controls", container.id);
			toggle.setAttribute("aria-expanded", "false");
			toggle.addEventListener("click", () => {
				toggle.setAttribute("aria-expanded", String(toggle.getAttribute("aria-expanded") !== "true"));
			});
			if (qualityRecords) {
				const replacement = shortcutTile(qualityRecords);
				replacement.classList.add("cx-more-shortcut");
				const buying = entries.find((entry) => entry.module === "Buying");
				const index = buying ? nativeLinks.findIndex((link) =>
					link.single && deskKey(link.href, origin) === buying.key
				) : -1;
				grid.insertBefore(replacement, native[index] ?? grid.firstChild);
				// Keep the extra shortcut out of Frappe's sortable desktop layout.
				const desktop = wrapper.closest(".desktop-wrapper");
				if (desktop) {
					const observer = new MutationObserver(() => {
						if (desktop.dataset.mode === "Edit") replacement.remove();
					});
					observer.observe(desktop, { attributeFilter: ["data-mode"] });
					editObservers.set(deskPage, observer);
				}
			}
			heading.append(toggle);
			wrapper.insertBefore(heading, container);
		}
	}

	if (typeof module === "object" && module.exports) {
		module.exports = { deskKey, duplicates, customLinks, render };
	} else {
		$(document).on("desktop_screen.knitwear_apps", (_event, { desktop } = {}) => render(desktop));
	}
})();
