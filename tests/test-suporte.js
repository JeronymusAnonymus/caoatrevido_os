// 27.12.72: Suporte C_A por email (suporte.html PT/EN, ca-ai@muse.ai).
const fs = require("fs"); const assert = require("assert");
const h = fs.readFileSync("site/suporte.html", "utf8");
for (const x of ["flags.js", "cao-lang.js", "data-en", "ca-ai@muse.ai",
  "mailto:ca-ai@muse.ai", "Suporte C_A · C_A AI", "FAQ",
  "Nunca envies segredos", "Never send secrets", "24/7"])
  assert(h.includes(x), x);
// anti-segredos nas duas linguas + recuperacao so oficial
assert(h.includes("códigos 2FA") && h.includes("2FA codes"));
assert(h.includes("fluxos oficiais") && h.includes("official app/site flows"));
// nenhum email pessoal nem promessa de prazo
assert(!h.includes("migueloescritor") && !h.includes("outlook"));
assert(fs.readFileSync("site/index.html", "utf8").includes('href="suporte.html"'));
const lang = fs.readFileSync("site/lang.js", "utf8");
assert(lang.includes('nav_support: "Suporte"') && lang.includes('nav_support: "Support"'));
assert(fs.readFileSync("site/app/index.html", "utf8").includes("../suporte.html"));
const sw = fs.readFileSync("site/app/sw.js", "utf8");
assert(sw.includes("cao-app-v57") && sw.includes("../suporte.html"));
const u = JSON.parse(fs.readFileSync("site/updates.json", "utf8"));
assert.equal(u.atual.versao, "27.12.72"); assert.equal(u.atualizacoes[0].build, 141);
assert(u.atualizacoes[0].descricao.includes("ca-ai@muse.ai"));
assert(fs.readFileSync("site/atualizacoes.html", "utf8").includes('id="versao-27.12.72"'));
const v = JSON.parse(fs.readFileSync("os-image/VERSION.json", "utf8"));
assert.equal(v.version, "27.12.72"); assert.equal(v.build, 141);
const news = JSON.parse(fs.readFileSync("site/ecosystem-news.json", "utf8"));
assert.equal(news.items[0].id, "suporte-email-2027-01-01");
console.log("test-suporte OK");
