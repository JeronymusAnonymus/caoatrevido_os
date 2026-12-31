// Modo manutencao sites proprios (27.12.68): puro, sem Firebase.
import assert from "node:assert";
import { SITE_KEYS, applyAction, normalizeFlags, validAction }
  from "../site/painel-dono-core.js";

assert.ok(SITE_KEYS.includes("caos") && SITE_KEYS.includes("pixlet"));
assert.ok(!SITE_KEYS.some((k) => k.includes("."))); // nunca dominios terceiros
let f = normalizeFlags(null);
assert.equal(f.manutencao, false);
assert.ok(SITE_KEYS.every((k) => f.sites[k] === false));
// site individual exige EMERGENCIA
assert.equal(validAction({ tipo: "manutencao", site: "pixlet", valor: true }), false);
assert.equal(validAction({ tipo: "manutencao", site: "google.com", valor: true,
  confirmacao: "EMERGENCIA" }), false);
assert.equal(validAction({ tipo: "manutencao", site: "pixlet", valor: true,
  confirmacao: "EMERGENCIA" }), true);
f = applyAction(f, { tipo: "manutencao", site: "pixlet", valor: true,
  confirmacao: "EMERGENCIA" });
assert.equal(f.sites.pixlet, true); assert.equal(f.sites.caos, false);
// todos on/off reversivel
f = applyAction(f, { tipo: "manutencao-todos", valor: true, confirmacao: "EMERGENCIA" });
assert.equal(f.manutencao, true);
assert.ok(SITE_KEYS.every((k) => f.sites[k] === true));
assert.match(f.aviso, /manutencao/);
f = applyAction(f, { tipo: "manutencao-todos", valor: false, confirmacao: "EMERGENCIA" });
assert.equal(f.manutencao, false);
assert.ok(SITE_KEYS.every((k) => f.sites[k] === false));
// normalize: manutencao global forca sites; lixo ignorado
f = normalizeFlags({ manutencao: true, sites: { caos: "sim", evil: true } });
assert.ok(SITE_KEYS.every((k) => f.sites[k] === true));
assert.equal("evil" in f.sites, false);
console.log("test-manutencao OK");
