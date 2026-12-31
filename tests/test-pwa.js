// PWA site+app (31 dez 2026): manifest/SW/instalar/offline sem
// enfraquecer manutencao nem 2FA. Corre com: node tests/test-pwa.js
import assert from "node:assert";
import { existsSync, readFileSync } from "node:fs";
const read = (p) => readFileSync(new URL("../" + p, import.meta.url), "utf8");

// --- Site manifest: instalavel, icones existentes, id distinto da app
const site = JSON.parse(read("site/manifest.webmanifest"));
assert.equal(site.display, "standalone");
assert.equal(site.scope, "./");
assert.ok(site.start_url.includes("index.html"));
assert.ok(site.name && site.short_name && site.description);
const sizes = site.icons.map((i) => i.sizes);
assert.ok(sizes.includes("192x192") && sizes.includes("512x512"), "icones 192+512");
assert.ok(site.icons.some((i) => i.purpose === "maskable"), "maskable");
for (const icon of site.icons)
  assert.ok(existsSync(new URL("../site/" + icon.src, import.meta.url)), icon.src);

// --- App manifest: continua instalavel, id proprio, atalhos Shield
const app = JSON.parse(read("site/app/manifest.webmanifest"));
assert.equal(app.id, "./");
assert.notEqual(app.id, site.id, "site e app sao PWAs distintas");
assert.ok(app.icons.some((i) => i.sizes === "512x512" && i.purpose === "maskable"));
assert.ok(app.shortcuts.some((s) => s.url.includes("#shield")), "atalho Shield");

// --- Homepage liga manifest + botao instalar + pwa.js; flags intacto
const home = read("site/index.html");
assert.ok(home.includes('rel="manifest" href="manifest.webmanifest"'));
assert.ok(home.includes('id="pwa-install"') && home.includes('src="pwa.js"'));
assert.ok(home.indexOf('src="flags.js"') < home.indexOf("</head>"),
  "gate de manutencao continua no head");
const pwa = read("site/pwa.js");
assert.ok(pwa.includes("beforeinstallprompt") && pwa.includes("appinstalled"));
assert.ok(pwa.includes("Install this site as an app") &&
  pwa.includes("Instalar o site como app"), "PT/EN");
assert.ok(pwa.includes("Adicionar ao ecrã principal"), "dica iOS PT");

// --- SW do site: network-first, sensivel fora, cache so allowlist
const sw = read("site/sw.js");
assert.ok(sw.includes('"cao-site-v1"'));
assert.ok(sw.includes('request.mode === "navigate"'));
assert.ok(sw.includes("fetch(request).catch"), "navegacao network-first");
assert.ok(sw.includes("conta\\.html") && sw.includes("painel-dono"),
  "conta/admin/painel nunca cacheados");
assert.ok(sw.includes("url.origin !== self.location.origin"),
  "Firebase/cross-origin rede direta");
assert.ok(!sw.includes('"./flags.js"') && !sw.includes("firebase-config"),
  "flags/config nunca precacheados");
assert.ok(sw.includes('n.startsWith(CACHE_PREFIX)'),
  "site so apaga caches cao-site-*");

// --- SW da app: push/2FA intactos, isolamento de caches, v56
const appSw = read("site/app/sw.js");
assert.ok(appSw.includes('"cao-app-v56"'));
assert.ok(appSw.includes('name.startsWith("cao-app-")'),
  "app nao apaga a cache do site");
assert.ok(appSw.includes('addEventListener("push"') &&
  appSw.includes("notificationclick"), "push Shield intacto");
assert.ok(appSw.includes("getDocFromServer") === false); // SW nao decide flags

// --- Offline honesto PT/EN: conta/2FA/manutencao precisam de rede
const off = read("site/offline.html");
assert.ok(off.includes("Sem internet") && off.includes("You are offline"));
assert.ok(off.includes("2FA") && off.includes("manutenção"));

// --- Firebase Hosting: SW/manifest do site sem cache velha
const fb = JSON.parse(read("firebase.json"));
for (const target of fb.hosting) {
  const srcs = target.headers.map((h) => h.source);
  assert.ok(srcs.includes("/sw.js") && srcs.includes("/manifest.webmanifest"));
  assert.ok(srcs.includes("/app/sw.js"), "headers da app mantidos");
}
console.log("test-pwa OK");
