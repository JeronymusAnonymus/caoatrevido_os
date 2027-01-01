// C_A OS app service worker — scoped to /app/ only (the scope is the
// folder this script lives in), so it never interferes with the
// caoos website around it.
//
// Update strategy: bump CACHE_NAME whenever the app shell changes
// (index.html, app.css, app.js, manifest, icons). On activation the
// old caches are deleted and the new worker takes control right away
// (skipWaiting + clients.claim), so the next open already runs the
// new shell. Navigations AND same-origin shell files are
// network-first with a cached fallback: cache-first shell files
// once mixed fresh HTML with the previous app.js (the new screen
// rendered but its buttons had no listeners — the tic-tac-toe
// screen looked dead right after publishing), so the shell must
// never be older than the HTML that loads it. Offline still opens
// from cache. Firebase CDN modules stay cache-first (versioned
// URLs, immutable). Everything else — Firestore/Auth API calls
// included — goes straight to the network and is never cached:
// account data is never stored here.
//
// Push (2026-12-14, pedido do Miguel): login-approval requests,
// revoked-device alerts, friend requests and friend messages
// must appear in the phone's notification centre even with the
// app closed. There is no push server (no Blaze/Functions/paid
// sender): the app generates a per-user VAPID keypair, stores
// the subscription in the owner's Firestore area, and the
// recipient's own C_A OS sends the Web Push itself — at login
// approval / revocation time, and by polling the owner's
// notification inbox for friend/message entries senders left
// there. The push event below is what lands in the
// notification centre. Tapping the notification only opens
// the app at the right tab — there are deliberately no action
// buttons, because this worker has no Firebase session and
// must never write anything.
const CACHE_NAME = "cao-app-v57";

const SHELL_FILES = [
  "./",
  "./index.html",
  "./app.css",
  "./app.js",
  "./app-lang.js",
  "./fake-os.js",
  "./fake-os.css",
  "./designer.js",
  "./designer.css",
  "./jogos.js",
  "./jogos.css",
  "./ecosystem-news.js",
  "./ecosystem-news.css",
  "./comunidade.js",
  "./comunidade.css",
  "./admin-zone.js",
  "./admin-zone.css",
  "../painel-dono-core.js",
  "./manifest.webmanifest",
  "./icons/icon-192.png",
  "./icons/icon-512.png",
  "./icons/icon-maskable-512.png",
  // Imported by app.js from the site root: cached too, so the app
  // shell can boot offline. (The worker only intercepts requests
  // from pages it controls — the /app/ pages.)
  "../premium.js",
  "../firebase-config.js",
  "../admin-terminal.js",
  "../webpush.js",
  "../conta-gestao.js",
  "../cao-lang.js",
  "../ecosystem-news.json",
  "../updates.json",
  "../memorias.html",
  "../ferramentas.html",
  "../ferramentas.js",
  "../suporte.html",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches
      .open(CACHE_NAME)
      // Cache file by file, tolerating failures: the PNG icons are
      // uploaded separately and may not exist on the server yet;
      // a missing icon must never block the worker installing.
      .then((cache) =>
        // cache: "reload" bypasses the HTTP cache (GitHub Pages
        // serves ~10 min of it): precaching a stale app.js into
        // the new cache would pin the mixed shell until the next
        // CACHE_NAME bump.
        Promise.allSettled(
          SHELL_FILES.map((file) =>
            cache.add(new Request(file, { cache: "reload" }))
          )
        )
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
            // Only our own prefix: the site worker (cao-site-*) has
            // its own cache on this origin and must survive updates.
            .filter((name) => name.startsWith("cao-app-") && name !== CACHE_NAME)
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

  // PAixel AI talks to Puter (script + API): network only,
  // never precached and never cached — the checks below only
  // ever cache same-origin shell files and Firebase modules.
  const isSameOrigin = url.origin === self.location.origin;
  const isFirebaseCdn = url.href.startsWith(
    "https://www.gstatic.com/firebasejs/"
  );
  if (!isSameOrigin && !isFirebaseCdn) return;

  if (isSameOrigin) {
    // Shell files: network-first, cached fallback (see the
    // update-strategy note at the top — a shell older than the
    // HTML leaves new screens with dead buttons).
    event.respondWith(
      fetch(request)
        .then((response) => {
          if (response && response.ok) {
            const copy = response.clone();
            caches
              .open(CACHE_NAME)
              .then((cache) => cache.put(request, copy));
          }
          return response;
        })
        .catch(() => caches.match(request, { ignoreSearch: true }))
    );
    return;
  }

  // Firebase CDN modules: versioned URLs, cache-first.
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

// A push from the OS (login approval, revoked-device alert,
// friend request or friend message): show it in the phone's
// notification centre. The payload is
// small JSON ({title, body, tag, url}); anything unreadable
// still shows a generic alert rather than nothing, because a
// silent push can get the subscription revoked by the browser.
self.addEventListener("push", (event) => {
  let payload = {};
  try {
    payload = event.data ? event.data.json() : {};
  } catch (error) {
    payload = {};
  }
  const title = payload.title || "C_A Shield";
  const options = {
    body:
      payload.body ||
      "Há uma notificação à tua espera na app do C_A OS.",
    tag: payload.tag || "cao-shield",
    icon: "./icons/icon-192.png",
    badge: "./icons/icon-192.png",
    requireInteraction: true,
    vibrate: [200, 100, 200],
    data: { url: payload.url || "./#shield" },
  };
  event.waitUntil(self.registration.showNotification(title, options));
});

// Tapping the notification focuses an open app window (and asks
// it for the notification's tab — Amigos for friend requests,
// Mensagens for friend messages, Shield for approvals and
// alerts) or opens the app
// at that tab. Click-to-open only: deciding happens in the
// app, with a real session — never from here.
self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  const targetUrl = new URL(
    (event.notification.data && event.notification.data.url) ||
      "./#shield",
    self.registration.scope
  );
  const tab =
    targetUrl.hash === "#amigos"
      ? "amigos"
      : targetUrl.hash === "#mensagens"
        ? "mensagens"
        : "shield";
  event.waitUntil(
    self.clients
      .matchAll({ type: "window", includeUncontrolled: true })
      .then((windowClients) => {
        for (const client of windowClients) {
          if (client.url.startsWith(self.registration.scope)) {
            client.postMessage({ type: "open-tab", tab });
            return client.focus();
          }
        }
        return self.clients.openWindow(targetUrl.href);
      })
  );
});
