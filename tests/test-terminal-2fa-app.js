import assert from "node:assert";
import { readFileSync } from "node:fs";
import { pendingApprovals, decideApproval } from "../site/app/admin-zone.js";

const now = 1_800_000_000_000;
const entry = (over) => ({
  kind: "login", title: "Login — Terminal USB", summaryPt: "pen",
  contentHash: "a".repeat(64), status: "pending",
  createdAt: now - 1000, expiresAt: now + 600000, ...over,
});
const queue = {
  "usb-1": entry(),
  "usb-2": entry({ kind: "painel_dono", createdAt: now - 500 }),
  old: entry({ expiresAt: now - 1 }),
  done: entry({ status: "decided", decision: "approve", decidedAt: now }),
  own: entry(),
};
// Terminal pendente aparece; expirado/decidido/proprio nao.
const pending = pendingApprovals(queue, now, new Set(["own"]));
assert.deepEqual(pending.map((e) => e.id), ["usb-2", "usb-1"]);
assert.deepEqual(pendingApprovals(null, now), []);
// Decisao preserva campos congelados das regras RTDB.
const decided = decideApproval(pending[1], "approve", now + 2000);
assert.equal(decided.status, "decided");
assert.equal(decided.decision, "approve");
assert.equal(decided.contentHash, queue["usb-1"].contentHash);
assert.equal(decided.expiresAt, queue["usb-1"].expiresAt);
assert.equal(decided.id, undefined);
assert.equal(decideApproval(queue.old, "approve", now), null);
assert.equal(decideApproval(queue.done, "reject", now), null);
assert.equal(decideApproval(queue["usb-1"], "talvez", now), null);
// Ligacao app: deps RTDB completas + seccao na Zona ADMIN + SW.
const app = readFileSync(new URL("../site/app/app.js", import.meta.url), "utf8");
assert.ok(app.includes("set: rtdbSet, onValue"));
const zone = readFileSync(new URL("../site/app/admin-zone.js", import.meta.url), "utf8");
assert.ok(zone.includes('rt.onValue(rt.ref(rtdb, "ownerApprovals")'));
assert.ok(zone.includes("[s.approvals, loadApprovals]"));
const sw = readFileSync(new URL("../site/app/sw.js", import.meta.url), "utf8");
assert.ok(sw.includes("cao-app-v58"));
console.log("test-terminal-2fa-app OK");
