// C_A OS app service worker — scoped to /app/ only (the scope is the
// folder this script lives in), so it never interferes with the
// caoos website around it.
//
// Update strategy: bump CACHE_NAME whenever the app shell changes
// (index.html, app.css, app.js, manifest, icons). On activation the
// old caches are deleted and the new worker takes control right away
// (skipWaiting + clients.claim), so the next open already runs the
// new shell. Navigations are network-first with a cached-shell
// fallback, so the app opens offline and still picks up fresh HTML
// when online. Same-origin files and the Firebase CDN modules are
// cache-first (they only change with a CACHE_NAME bump). Everything
// else — Firestore/Auth API calls included — goes straight to the
// network and is never cached: account data is never stored here.
const CACHE_NAME = "cao-app-v3";

const SHELL_FILES = [
  "./",
  "./index.html",
  "./app.css",
  "./app.js",
  "./manifest.webmanifest",
  "./icons/icon-192.png",
  "./icons/icon-512.png",
  "./icons/icon-maskable-512.png",
  // Imported by app.js from the site root: cached too, so the app
  // shell can boot offline. (The worker only intercepts requests
  // from pages it controls — the /app/ pages.)
  "../premium.js",
  "../firebase-config.js",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches
      .open(CACHE_NAME)
      // Cache file by file, tolerating failures: the PNG icons are
      // uploaded separately and may not exist on the server yet;
      // a missing icon must never block the worker installing.
      .then((cache) =>
        Promise.allSettled(SHELL_FILES.map((file) => cache.add(file)))
      )
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((names) =>
        Promise.all(
          names
            .filter((name) => name !== CACHE_NAME)
            .map((name) => caches.delete(name))
        )
      )
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const { request } = event;
  if (request.method !== "GET") return;
  const url = new URL(request.url);

  // Page loads: fresh HTML when online, cached shell when offline.
  if (request.mode === "navigate") {
    event.respondWith(
      fetch(request).catch(() =>
        caches.match("./index.html", { ignoreSearch: true })
      )
    );
    return;
  }

  const isSameOrigin = url.origin === self.location.origin;
  const isFirebaseCdn = url.href.startsWith(
    "https://www.gstatic.com/firebasejs/"
  );
  if (!isSameOrigin && !isFirebaseCdn) return;

  // Shell files and Firebase modules: cache-first, then network
  // (and remember the fresh copy for next time).
  event.respondWith(
    caches.match(request, { ignoreSearch: true }).then((cached) => {
      if (cached) return cached;
      return fetch(request).then((response) => {
        if (response && response.ok) {
          const copy = response.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(request, copy));
        }
        return response;
      });
    })
  );
});
