(function () {
	if (window.__ss_pwa_shortcut) return;
	window.__ss_pwa_shortcut = true;

	function addLink(rel, href) {
		if (document.querySelector('link[rel="' + rel + '"]')) return;
		var link = document.createElement("link");
		link.rel = rel;
		link.href = href;
		document.head.appendChild(link);
	}

	function addMeta(name, content) {
		if (document.querySelector('meta[name="' + name + '"]')) return;
		var meta = document.createElement("meta");
		meta.name = name;
		meta.content = content;
		document.head.appendChild(meta);
	}

	// Chrome re-reads the manifest when the link is added to the DOM.
	addLink("manifest", "/manifest.json");
	addLink("apple-touch-icon", "/pwa-icon-180.png?v=2");
	addMeta("application-name", "Knitwear ERP");
	addMeta("theme-color", "#0089FF");

	// Shortcut label fallback: the desk SPA titles the landing page "Desktop",
	// which is what ends up on the home screen. Only override the generic
	// values, so per-route titles inside the app keep working.
	var GENERIC = ["desktop", "desk", "frappe", "erpnext", ""];
	function fixTitle() {
		var title = (document.title || "").trim();
		if (GENERIC.indexOf(title.toLowerCase()) !== -1) {
			document.title = "Knitwear ERP";
		}
	}
	window.addEventListener("load", function () {
		setTimeout(fixTitle, 800);
	});
	window.addEventListener("pageshow", fixTitle);

	if ("serviceWorker" in navigator) {
		navigator.serviceWorker
			.getRegistrations()
			.then(function (registrations) {
				registrations.forEach(function (registration) {
					registration.unregister();
				});
			})
			.catch(function () {});
	}
})();
