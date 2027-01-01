import assert from "node:assert";
import { readFileSync } from "node:fs";
import {
  ADMIN_COMMANDS, adminAccess, investigateScore, normalizeNick, riskLevel,
} from "../site/app/admin-zone.js";

const ADMIN = "admin-uid";
// So o Miguel entra; Designer/outros nao.
assert.equal(adminAccess({ uid: ADMIN }, ADMIN), true);
assert.equal(adminAccess({ uid: "designer-uid" }, ADMIN), false);
assert.equal(adminAccess(null, ADMIN), false);
assert.equal(normalizeNick("@Tattzyaurego"), "tattzyaurego");
assert.equal(normalizeNick("ab"), "");
assert.equal(normalizeNick("nick mau!"), "");
assert.equal(riskLevel(100), "alto");
assert.equal(riskLevel(30), "medio");
assert.equal(riskLevel(0), "baixo");
assert.ok(ADMIN_COMMANDS.some((c) => c.includes("profile investigate")));

// Perfil cheio de anomalias (como @anomalia_teste): 100/100.
const bad = investigateScore({
  devices: Array.from({ length: 11 }, (_, i) => ({ revoked: i < 7 })),
  accessLog: Array.from({ length: 30 }, (_, i) =>
    ({ method: ["password", "approval", "usb", "pin"][i % 4] })),
  punishment: { type: "suspend" },
  profile: null,
  role: null,
});
assert.equal(bad.points, 100);
assert.ok(bad.evidence.length >= 5);
// Perfil limpo: baixo, sem evidencias de risco.
const clean = investigateScore({
  devices: [{ revoked: false }],
  accessLog: [{ method: "password" }],
  punishment: null,
  profile: { displayName: "Teste" },
  role: { role: "designer-advisor" },
});
assert.equal(clean.points, 0);
assert.ok(clean.evidence.some((e) => e.includes("designer-advisor")));

// Ligacao na app: ecra, separador escondido, guarda e SW.
const index = readFileSync(new URL("../site/app/index.html", import.meta.url), "utf8");
assert.ok(index.includes('id="screen-admin"'));
assert.ok(index.includes('id="tab-admin-button"'));
assert.ok(index.includes("admin-zone.css"));
const app = readFileSync(new URL("../site/app/app.js", import.meta.url), "utf8");
assert.ok(app.includes("initAdminZone"));
assert.ok(app.includes('name === "admin" && !isAdminUser(currentUser)'));
assert.ok(app.includes("adminZone.setUser(user)"));
assert.ok(app.includes("adminZone.setUser(null)"));
const sw = readFileSync(new URL("../site/app/sw.js", import.meta.url), "utf8");
assert.ok(sw.includes('"./admin-zone.js"'));
assert.ok(sw.includes("cao-app-v57"));
// Sem Kapês nem segredos no modulo.
const zone = readFileSync(new URL("../site/app/admin-zone.js", import.meta.url), "utf8");
assert.ok(zone.includes("ownerPanelAudit"));
assert.ok(!zone.includes("PUTER_AUTH_TOKEN"));
console.log("test-admin-zone OK");
