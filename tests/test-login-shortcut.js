// Login site/app -> Shortcut RTDB (ownerApprovals kind login).
// Fake backend: create, approve, reject, wrong hash, replay.
import assert from "node:assert";
import {
  buildLoginOwnerApproval,
  createLoginOwnerApproval,
  loginContentHash,
  watchLoginOwnerApproval,
} from "../site/owner-approvals.js";

function fakeDeps() {
  const store = new Map();
  const watchers = new Map();
  return {
    store,
    deps: {
      pushEntry: async (payload) => {
        const id = `entry-${store.size + 1}`;
        store.set(id, { ...payload });
        return id;
      },
      watchEntry: (id, callback) => {
        watchers.set(id, callback);
        callback(store.get(id) || null);
        return () => watchers.delete(id);
      },
      removeEntry: async (id) => store.delete(id),
    },
    decide(id, decision, patch = {}) {
      const entry = { ...store.get(id), status: "decided", decision, decidedAt: Date.now(), ...patch };
      store.set(id, entry);
      watchers.get(id)?.(entry);
    },
  };
}

const hash = await loginContentHash("req-1", "dev-1");
assert.equal(hash.length, 64);
assert.notEqual(hash, await loginContentHash("req-2", "dev-1"));

const payload = buildLoginOwnerApproval({
  loginApprovalId: "req-1", deviceName: "Chrome · Windows",
  source: "site", contentHash: hash, now: 1000,
});
assert.equal(payload.kind, "login");
assert.equal(payload.status, "pending");
assert.equal(payload.expiresAt - payload.createdAt, 5 * 60 * 1000);
assert.ok(payload.title.length <= 80 && payload.summaryPt.length <= 240);
assert.ok(!("decision" in payload));

// Approve path, applied once even if watcher fires twice.
{
  const fake = fakeDeps();
  const id = await createLoginOwnerApproval(fake.deps, {
    loginApprovalId: "req-1", deviceId: "dev-1",
    deviceName: "Chrome · Windows", source: "site",
  });
  assert.ok(id);
  const decisions = [];
  watchLoginOwnerApproval(fake.deps, id, hash, (d) => decisions.push(d));
  fake.decide(id, "approve");
  fake.decide(id, "reject");
  assert.deepEqual(decisions, ["approve"]);
}

// Reject path + wrong hash ignored.
{
  const fake = fakeDeps();
  const id = await createLoginOwnerApproval(fake.deps, {
    loginApprovalId: "req-1", deviceId: "dev-1",
    deviceName: "App C_A OS", source: "unlock",
  });
  const decisions = [];
  watchLoginOwnerApproval(fake.deps, id, "wrong-hash", (d) => decisions.push(d));
  fake.decide(id, "approve");
  assert.deepEqual(decisions, []);
  const decisions2 = [];
  watchLoginOwnerApproval(fake.deps, id, hash, (d) => decisions2.push(d));
  assert.deepEqual(decisions2, ["approve"]);
}

// RTDB refusal -> null, login flow continues via app.
{
  const id = await createLoginOwnerApproval(
    { pushEntry: async () => { throw new Error("denied"); } },
    { loginApprovalId: "req-1", deviceId: "dev-1", deviceName: "X", source: "site" }
  );
  assert.equal(id, null);
}

console.log("test-login-shortcut OK");
