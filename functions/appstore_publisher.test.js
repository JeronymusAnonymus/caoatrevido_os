"use strict";

const assert = require("node:assert/strict");
const test = require("node:test");
const {
  PackageValidationError,
  isAuthorizedAdmin,
  publishPackage,
  validatePackagePayload,
} = require("./appstore_publisher");

function makePayload(appId = "community_app") {
  const manifest = Buffer.from(
    JSON.stringify({
      id: appId,
      version: "1.2.0",
      entrypoint: "main.py",
      files: ["main.py"],
      dependencies: [],
    }),
  );
  return {
    appId,
    manifest: manifest.toString("base64"),
    files: [
      { path: "main.py", content: Buffer.from("print('hello')\n").toString("base64") },
    ],
  };
}

test("validates a new app package without a built-in catalog entry", () => {
  const appPackage = validatePackagePayload(makePayload());
  assert.equal(appPackage.appId, "community_app");
  assert.equal(appPackage.version, "1.2.0");
  assert.equal(appPackage.files.get("main.py").toString(), "print('hello')\n");
});

test("requires a verified Firebase token for the configured admin email", () => {
  assert.equal(
    isAuthorizedAdmin(
      { email: "ADMIN@example.com", email_verified: true },
      "admin@example.com",
    ),
    true,
  );
  assert.equal(
    isAuthorizedAdmin(
      { email: "admin@example.com", email_verified: false },
      "admin@example.com",
    ),
    false,
  );
  assert.equal(
    isAuthorizedAdmin(
      { email: "other@example.com", email_verified: true },
      "admin@example.com",
    ),
    false,
  );
});

test("rejects unsafe IDs and undeclared package paths", () => {
  assert.throws(
    () => validatePackagePayload(makePayload("../outside")),
    PackageValidationError,
  );
  assert.throws(
    () => validatePackagePayload(makePayload("con")),
    PackageValidationError,
  );
  const payload = makePayload();
  payload.files[0].path = "../outside.py";
  assert.throws(
    () => validatePackagePayload(payload),
    PackageValidationError,
  );
});

test("publishes files atomically and removes stale files for that app", async () => {
  const calls = [];
  const fakeFetch = async (url, options) => {
    calls.push({ url, options });
    const path = new URL(url).pathname;
    const method = options.method;
    let result = {};
    if (method === "GET" && path.endsWith("/git/ref/heads/main")) {
      result = { object: { sha: "a".repeat(40) } };
    } else if (method === "GET" && path.endsWith("/git/commits/" + "a".repeat(40))) {
      result = { tree: { sha: "b".repeat(40) } };
    } else if (method === "GET" && path.endsWith("/git/trees/" + "b".repeat(40))) {
      result = {
        truncated: false,
        tree: [
          {
            path: "apps/community_app/old.py",
            type: "blob",
            sha: "c".repeat(40),
          },
        ],
      };
    } else if (method === "POST" && path.endsWith("/git/blobs")) {
      result = { sha: "d".repeat(40) };
    } else if (method === "POST" && path.endsWith("/git/trees")) {
      result = { sha: "e".repeat(40) };
      const body = JSON.parse(options.body);
      assert.equal(
        body.tree.some((entry) => entry.path === "apps/community_app/old.py" && entry.sha === null),
        true,
      );
    } else if (method === "POST" && path.endsWith("/git/commits")) {
      result = { sha: "f".repeat(40) };
    }
    return {
      ok: true,
      status: 200,
      json: async () => result,
    };
  };

  const result = await publishPackage(
    validatePackagePayload(makePayload()),
    "test-only-token",
    fakeFetch,
  );

  assert.equal(result.appId, "community_app");
  assert.equal(result.commit, "f".repeat(40));
  assert.equal(calls.filter((call) => call.options.method === "POST").length, 4);
  assert.ok(calls.every((call) => call.options.headers.Authorization === "Bearer test-only-token"));
});
