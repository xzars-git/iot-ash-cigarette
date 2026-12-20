/**
 * Service worker: makes the app installable and lets it open with no network. It caches the app itself (the page,
 * scripts, fonts, 3D models, icons) and NEVER the server's data: /api and /ws always go to the network, so a robot
 * status, a job picture or a token can never come from a stale copy.
 *
 * What counts as "the page": only a navigation to "/". An address opened in a tab, like /api/jobs/3/photo.jpg or /docs,
 * is left to the browser: otherwise its reply would be stored as the app page and shown, even to someone else, when
 * the app opens offline.
 *
 * Strategy: the page is network first (a new build shows at once; the cached page is only the offline fallback, also when
 * the server answers 5xx while it restarts). Static files are stale-while-revalidate: instant, refreshed in the background.
 * Only a plain 200 that was not redirected is kept. Vite names scripts by content hash, so a cached script never
 * disagrees with the page that asks for it.
 *
 * Offline limits (by design, to stay small): you get the pages you opened before, because a page's script is cached
 * when it is first loaded; /models and /deck files are not hashed, so after an update one visit may show the old file;
 * old hashed scripts stay in the cache (a few MB a build) until VERSION changes.
 *
 * Browsers only run service workers on HTTPS or localhost. On a plain http://192.168.x.x link this file is ignored and the
 * app works as an ordinary web page (web/README.md, "On a phone").
 */
const VERSION = "v1"; // bump to drop every old cache. A tab opened before the bump can lose scripts it has not loaded yet: reload it
const PREFIX = "ash-app-";
const CACHE = `${PREFIX}${VERSION}`;
const STATIC = /^\/(assets|fonts|models|deck|icons)\/|^\/manifest\.webmanifest$/;

self.addEventListener("install", (event) => {
	event.waitUntil(caches.open(CACHE).then((cache) => cache.add("/")).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (event) => {
	// only this app's older caches: the origin may hold others
	event.waitUntil(
		caches.keys()
			.then((names) => Promise.all(names.filter((name) => name.startsWith(PREFIX) && name !== CACHE).map((name) => caches.delete(name))))
			.then(() => self.clients.claim()),
	);
});

self.addEventListener("fetch", (event) => {
	const { request } = event;
	const url = new URL(request.url);
	if (request.method !== "GET" || url.origin !== self.location.origin) return;
	if (request.mode === "navigate" && url.pathname === "/") event.respondWith(page(request));
	else if (STATIC.test(url.pathname)) event.respondWith(staticFile(event));
	// anything else, /api and /ws included, is not handled here: the browser goes straight to the network
});

/** A reply worth keeping: a plain 200 (not a 206 piece, a 404, a redirect). */
const keepable = (reply) => reply.status === 200 && !reply.redirected;

/** Stores a copy; a full disk or a refused write is never the page's problem. */
const remember = (key, reply) => caches.open(CACHE).then((cache) => cache.put(key, reply)).catch(() => undefined);

/** The page: from the network, remembered as "/" (a ?token= or #hash is the same page); the copy when offline or on a 5xx. */
async function page(request) {
	const kept = () => caches.open(CACHE).then((cache) => cache.match("/")).catch(() => undefined);
	try {
		const reply = await fetch(request);
		if (reply.status >= 500) return (await kept()) ?? reply;
		if (keepable(reply) && (reply.headers.get("content-type") ?? "").includes("text/html")) await remember("/", reply.clone());
		return reply;
	} catch {
		return (await kept()) ?? Response.error();
	}
}

/** A static file: the kept copy at once, and a fresh one fetched behind it (the worker stays alive until it is stored). */
async function staticFile(event) {
	const { request } = event;
	const cache = await caches.open(CACHE);
	const cached = await cache.match(request);
	const fresh = fetch(request).then(async (reply) => {
		if (keepable(reply)) await remember(request, reply.clone());
		return reply;
	});
	if (!cached) return fresh;
	event.waitUntil(fresh.catch(() => undefined)); // offline: the kept copy is the answer, the failed refresh is not an error
	return cached;
}
