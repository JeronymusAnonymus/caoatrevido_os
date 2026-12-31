const assert = require("assert");
const fs = require("fs");
const path = require("path");
const api = require("../site/app/ecosystem-news.js");

const news = JSON.parse(fs.readFileSync(
  path.join(__dirname, "../site/ecosystem-news.json"), "utf8"));
const items = api.normalizeEco(news);
assert(items.length >= 8, "seeded ecosystem news");
const products = new Set(api.PRODUCTS.map((p) => p[0]));
for (const item of items) {
  assert(products.has(item.product), "known product " + item.product);
  assert(item.title_pt && item.title_en, "PT/EN title " + item.id);
  assert(item.body_pt && item.body_en, "PT/EN body " + item.id);
  assert(/^\d{4}-\d{2}-\d{2}$/.test(item.date), "date " + item.id);
  assert(api.safeUrl(item.url), "allowed url " + item.id);
}
assert.strictEqual(new Set(items.map((i) => i.id)).size, items.length, "unique ids");

const os = api.normalizeOsUpdates({ atualizacoes: [
  { versao: "27.12.54", build: 123, titulo: "T", descricao: "D",
    titulo_en: "TE", descricao_en: "DE" },
  { versao: "27.12.53", build: 122, titulo: "T2", descricao: "D2" },
]});
assert.strictEqual(os[0].id, "os-27.12.54");
assert.strictEqual(os[0].product, "os");
assert.strictEqual(os[0].title_en, "TE");
assert.strictEqual(os[1].title_en, "T2", "EN falls back to PT");
assert(os[0].dateLabel_pt.includes("build 123"));

assert.strictEqual(api.safeUrl("javascript:alert(1)"), null);
assert.strictEqual(api.safeUrl("https://evil.example/x"), null);
assert.strictEqual(api.safeUrl("http://pixlet.netlify.app/"), null);
assert.strictEqual(api.safeUrl("../atualizacoes.html"), "../atualizacoes.html");
assert(api.safeUrl("https://pixlet.netlify.app/api/docs.html"));

console.log("ecosystem-news tests OK:", items.length, "seeded items");
