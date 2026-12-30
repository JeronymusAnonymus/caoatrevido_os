// Node test for cao-lang.js detection + manual choice.
// Run: node site/cao-lang.test.mjs
import assert from "node:assert";
import fs from "node:fs";
import vm from "node:vm";

const src = fs.readFileSync(new URL("./cao-lang.js", import.meta.url), "utf8");

function load({ languages, saved }) {
  const store = new Map(saved ? [["cao-app-language", saved]] : []);
  const listeners = {};
  const sandbox = {
    console,
    setTimeout,
    CustomEvent: class { constructor(type, init) { this.type = type; this.detail = init.detail; } },
    navigator: { languages, language: languages[0] || "" },
    localStorage: {
      getItem: (k) => (store.has(k) ? store.get(k) : null),
      setItem: (k, v) => store.set(k, v),
    },
    document: {
      currentScript: null,
      documentElement: { lang: "", dataset: {} },
      head: null,
      body: null,
      readyState: "loading",
      addEventListener: (type, fn) => { listeners[type] = fn; },
      dispatchEvent: () => true,
      getElementById: () => null,
      querySelector: () => null,
      querySelectorAll: () => [],
      createElement: () => ({ style: {}, dataset: {}, setAttribute() {}, appendChild() {} }),
    },
  };
  sandbox.window = sandbox;
  sandbox.module = { exports: {} };
  vm.createContext(sandbox);
  vm.runInContext(src, sandbox);
  return { sandbox, store };
}

// Browser locale: pt* -> PT, anything else -> EN.
assert.equal(load({ languages: ["pt-PT", "en"] }).sandbox.CAO_LANG, "pt");
assert.equal(load({ languages: ["pt-BR"] }).sandbox.CAO_LANG, "pt");
assert.equal(load({ languages: ["en-US", "pt"] }).sandbox.CAO_LANG, "en");
assert.equal(load({ languages: ["fr-FR"] }).sandbox.CAO_LANG, "en");
assert.equal(load({ languages: ["de"] }).sandbox.CAO_LANG, "en");
assert.equal(load({ languages: [] }).sandbox.CAO_LANG, "pt");
assert.equal(load({ languages: ["en"] }).sandbox.CAO_LANG_SOURCE, "locale");

// Manual saved choice beats locale, both ways.
const manualEn = load({ languages: ["pt-PT"], saved: "en" });
assert.equal(manualEn.sandbox.CAO_LANG, "en");
assert.equal(manualEn.sandbox.CAO_LANG_SOURCE, "saved");
assert.equal(load({ languages: ["en-US"], saved: "pt" }).sandbox.CAO_LANG, "pt");
// Invalid saved value is ignored.
assert.equal(load({ languages: ["en"], saved: "fr" }).sandbox.CAO_LANG, "en");

// caoSetLanguage persists the shared key; caoApplyLanguage does not
// (account preference must not become a manual choice).
const { sandbox, store } = load({ languages: ["en-US"] });
sandbox.caoApplyLanguage("pt");
assert.equal(sandbox.CAO_LANG, "pt");
assert.equal(store.has("cao-app-language"), false);
sandbox.caoSetLanguage("en");
assert.equal(store.get("cao-app-language"), "en");
assert.equal(sandbox.CAO_LANG_SOURCE, "saved");
sandbox.caoSetLanguage("xx");
assert.equal(sandbox.CAO_LANG, "en");

// Phrase dictionary + patterns actually translate.
const phrases = sandbox.module.exports.phrases();
assert.ok(Object.keys(phrases).length > 900, "phrase count");
assert.equal(phrases["Descarregar"], "Download");
sandbox.caoSetLanguage("en");
assert.equal(sandbox.caoTranslate("Instalar o C_A OS no Windows"), "Installing C_A OS on Windows");
assert.equal(sandbox.caoTranslate("Minecraft não arranca — Dell XPS 13"), "Minecraft does not start — Dell XPS 13");
assert.equal(sandbox.caoTranslate("Fase 52"), "Phase 52");
sandbox.caoSetLanguage("pt");
assert.equal(sandbox.caoTranslate("Descarregar"), "Descarregar");

console.log("cao-lang.test.mjs: all assertions passed");
