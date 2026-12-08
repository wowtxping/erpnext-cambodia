/* Knitwear ERP — service worker kill switch.
 *
 * This file exists for one reason: devices that registered the experimental
 * worker on 2026-11-22/23 must be able to get rid of it. A worker that hangs a
 * navigation can never be unregistered by page JavaScript, because the page it
 * would run in never loads; the only path out is the browser's own update
 * check, which fetches this URL and installs whatever it finds.
 *
 * It therefore:
 *   - claims nothing, caches nothing, and has NO fetch listener at all, so
 *     even before it unregisters it cannot hold a request open;
 *   - unregisters its own registration on activate;
 *   - reloads any open window so a stuck tab recovers immediately.
 *
 * Keep this URL serving 200. If it 404s, Chrome keeps the old worker forever.
 * Once the fleet has cycled through it, the file can be removed.
 */
self.addEventListener("install", function () {
	self.skipWaiting();
});

self.addEventListener("activate", function (event) {
	event.waitUntil(
		(async function () {
			try {
				await self.registration.unregister();
			} catch (_err) {
				/* already gone */
			}
			try {
				var windows = await self.clients.matchAll({
					type: "window",
					includeUncontrolled: true,
				});
				windows.forEach(function (client) {
					try {
						client.navigate(client.url);
					} catch (_err) {
						/* tab is gone */
					}
				});
			} catch (_err) {
				/* no clients API, nothing to reload */
			}
		})()
	);
});
