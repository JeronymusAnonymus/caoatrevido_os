// Regression: admin Wiki reports / Hack warnings errored because the
// RTDB rules had no ".indexOn": "createdAt" for the ordered query.
// Client must fall back to a plain admin read; rules must index both.
const fs = require("fs");
const path = require("path");
const root = path.join(__dirname, "..");
const app = fs.readFileSync(path.join(root, "site/app.js"), "utf8");
const term = fs.readFileSync(path.join(root, "site/admin-terminal.js"), "utf8");
const rules = JSON.parse(fs.readFileSync(path.join(root, "site/realtime-database.rules.json"), "utf8"));
for (const [name, src] of [["app.js", app], ["admin-terminal.js", term]]) {
  if (!src.includes("async function getAdminNode")) throw new Error(name + ": falta getAdminNode");
  if (!src.includes('getAdminNode("reports")')) throw new Error(name + ": reports sem fallback");
  if (!src.includes('getAdminNode("hackWarnings")')) throw new Error(name + ": hackWarnings sem fallback");
  if (!src.includes("return get(ref(rtdb, node))")) throw new Error(name + ": sem leitura simples");
}
for (const node of ["reports", "hackWarnings"]) {
  if (rules.rules[node][".indexOn"] !== "createdAt") throw new Error(node + ": falta .indexOn createdAt");
}
console.log("test-reports-index OK");
