import assert from "node:assert";
import { SITES, sha256Hex, hashVerdict, classifyPing, pingSite, makeBackup, validateBackup, backupChecksum } from "../site/ferramentas.js";

let n = 0; const t = (name, fn) => Promise.resolve().then(fn).then(() => { n++; console.log("ok", name); });

await t("sha256 known vector", async () => {
  assert.equal(await sha256Hex(new TextEncoder().encode("abc")),
    "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
});
await t("verdict integro com maiusculas/espacos", () => {
  const h = "a".repeat(64);
  assert.equal(hashVerdict(h, " " + h.toUpperCase() + " ").estado, "integro");
});
await t("verdict nao-coincide", () => assert.equal(hashVerdict("a".repeat(64), "b".repeat(64)).estado, "nao-coincide"));
await t("verdict esperado invalido", () => assert.equal(hashVerdict("a".repeat(64), "abc").estado, "esperado-invalido"));
await t("verdict sem esperado", () => assert.equal(hashVerdict("a".repeat(64), "").estado, "calculado"));
await t("classifyPing", () => {
  assert.equal(classifyPing(false, 10), "sem-resposta");
  assert.equal(classifyPing(true, 100), "rapido");
  assert.equal(classifyPing(true, 1500), "ok");
  assert.equal(classifyPing(true, 9000), "lento");
});
await t("pingSite ok fake", async () => {
  let clock = 0;
  const r = await pingSite(SITES[0], async () => { clock = 300; }, () => clock);
  assert.equal(r.estado, "rapido"); assert.equal(r.ms, 300);
});
await t("pingSite falha fake", async () => {
  const r = await pingSite(SITES[0], async () => { throw new Error("down"); }, () => 0);
  assert.equal(r.estado, "sem-resposta");
});
await t("sites lista completa https", () => {
  assert.ok(SITES.length >= 7);
  for (const s of SITES) assert.ok(s.url.startsWith("https://"), s.id);
});
await t("backup so chaves permitidas, sem segredos", () => {
  const b = makeBackup({ lang: "en", textoGrande: true, password: "x", token: "y" }, "2026-12-31T15:42:00Z");
  assert.deepEqual(Object.keys(b.preferencias).sort(), ["lang", "textoGrande"]);
  assert.ok(!JSON.stringify(b).includes("password"));
});
await t("validate backup bom", () => {
  const v = validateBackup(makeBackup({ lang: "pt", altoContraste: true, nomePerfil: "Miguel" }));
  assert.equal(v.ok, true); assert.equal(v.preferencias.nomePerfil, "Miguel");
});
await t("validate recusa tipo errado", () => assert.equal(validateBackup({ app: "X" }).ok, false));
await t("validate recusa lang invalida", () =>
  assert.equal(validateBackup(makeBackup({ lang: "fr" })).erro, "lang-invalida"));
await t("validate recusa toggle nao-bool", () =>
  assert.equal(validateBackup(makeBackup({ textoGrande: "sim" })).erro, "toggle-invalido"));
await t("checksum estavel e muda com conteudo", async () => {
  const a = makeBackup({ lang: "pt" }, "2026-12-31T00:00:00Z");
  const b = makeBackup({ lang: "en" }, "2026-12-31T00:00:00Z");
  assert.equal(await backupChecksum(a), await backupChecksum(a));
  assert.notEqual(await backupChecksum(a), await backupChecksum(b));
});
console.log(`\n${n}/${n} testes OK`);
