// Fix manutencao+homepage (31 dez): flags cedo em todas as paginas
// publicas, overlay substitui conteudo, isentos sem gate, homepage
// atual, regras repo = 2102 coladas.
import assert from "node:assert";
import { readFileSync } from "node:fs";
const read = (p) => readFileSync(new URL("../" + p, import.meta.url), "utf8");

const publicas = ["index", "conta", "descarregar", "aplicacoes",
  "atualizacoes", "lite", "memorias", "videos", "vm", "wiki"];
for (const n of publicas) {
  const t = read(`site/${n}.html`);
  assert.equal(t.split('src="flags.js"').length - 1, 1, n);
  assert.ok(t.indexOf('src="flags.js"') < t.indexOf("</head>"), n + " flags no head");
}
for (const n of ["admin", "painel-dono"])
  assert.ok(!read(`site/${n}.html`).includes('src="flags.js"'), n + " isento");

const flags = read("site/flags.js");
assert.ok(flags.includes("replaceChildren"), "overlay substitui conteudo");
assert.ok(flags.includes("getDocFromServer"), "leitura fresca sem cache");
assert.ok(flags.includes("2500"), "gate com timeout, falha mostra site");
assert.ok(flags.includes('"/app/"') && flags.includes("painel-dono")
  && flags.includes('"admin"'), "app/painel/admin isentos");

const home = read("site/index.html");
assert.ok(home.includes("27.12.72 build 141"));
assert.ok(home.includes("C_A Launcher 3.1.8"));
assert.ok(home.includes("releases/tag/v3.1.8"));
assert.ok(home.includes("10 MB por ficheiro, 50 MB no total"));
assert.ok(home.includes("ISO 27.12.63 build 132"), "ISO real mantida");
assert.ok(!home.includes("27.12.55") && !home.includes("3.1.0"));

const rules = read("site/firestore.rules");
assert.equal(rules.split("\n").length - 1, 2102, "regras 2102 linhas");
const man = JSON.parse(read("site/regras-manifest.json"));
assert.equal(man.repo.firestore.lines, 2102);
assert.equal(man.published.firestore.lines, 2102);
assert.equal(man.repo.firestore.sha256, man.published.firestore.sha256);
console.log("test-manutencao-homepage OK");
