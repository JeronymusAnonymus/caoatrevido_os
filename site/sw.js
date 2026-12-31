// C_A OS *site* service worker (scope: site root ./).
// The app under app/ has its own worker with a more specific scope,
// so app pages (account, Shield, 2FA approvals) are never controlled
// or cached by this one. Cache names are prefixed cao-site- and this
// worker only ever deletes its own prefix (never cao-app-*).
//
// Maintenance/2FA safety: navigations and every script are
// NETWORK-FIRST. Online, the fresh HTML + flags.js (maintenance gate,
// fresh getDocFromServer) always win; the cache is only an offline
// fallback for the public home page shell. Sensitive pages
// (conta/admin/painel-dono/app) and all non-GET / cross-origin
// requests (Firebase/Auth/Firestore included) go straight to the
// network and are never cached. Account data is never stored here.
const CACHE_NAME = "cao-site-v1";
const CACHE_PREFIX = "cao-site-";
const SHELL_FILES = [
  "./index.html",
  "./offline.html",
  "./manifest.webmanifest",
  "./pwa.js",
  "./styles.css",
  "./playing-now.css",
  "./app/icons/icon-192.png",
  "./app/icons/icon-512.png",
  "./app/icons/icon-maskable-512.png",
  "./app/icons/icon.svg",
];
// Only these same-origin paths may be written to / read from cache.
const CACHEABLE = new Set(SHELL_FILES.map((f) => new URL(f, self.registration.scope).pathname));
const SENSITIVE = /(^|\/)app\/|conta\.html$|admin|painel-dono/;

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then((cache) => Promise.allSettled(
        SHELL_FILES.map((f) => cache.add(new Request(f, { cache: "reload" })))
      ))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((names) => Promise.all(
        names
          .filter((n) => n.startsWith(CACHE_PREFIX) && n !== CACHE_NAME)
          .map((n) => caches.delete(n))
      ))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const { request } = event;
  if (request.method !== "GET") return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return; // Firebase etc: network only
  if (SENSITIVE.test(url.pathname)) return; // conta/admin/app: network only

  if (request.mode === "navigate") {
    // Network-first: a maintenance overlay or a fresh page always
    // wins online. Offline: saved home page, else the offline page.
    event.respondWith(
      fetch(request).catch(async () => {
        const cached = await caches.match(request, { ignoreSearch: true });
        return cached ||
          (await caches.match("./index.html", { ignoreSearch: true })) ||
          caches.match("./offline.html", { ignoreSearch: true });
      })
    );
    return;
  }

  if (!CACHEABLE.has(url.pathname)) return; // scripts/data: network only
  // Allowlisted shell assets: network-first, cached fallback offline.
  event.respondWith(
    fetch(request)
      .then((response) => {
        if (response && response.ok) {
          const copy = response.clone();
          caches.open(CACHE_NAME).then((c) => c.put(request, copy));
        }
        return response;
      })
      .catch(() => caches.match(request, { ignoreSearch: true }))
  );
});
