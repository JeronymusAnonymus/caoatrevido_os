import { expect, test } from "bun:test";
import { writeFileSync, mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { checkWriteSafety, sha256File, expectedDigest, DUAL_BOOT_GUIDE } from "../src/core.ts";
const pen = { id: "/dev/sdz", label: "Pen", sizeBytes: 8e9, removable: true, system: false };
test("pen ok com APAGAR", () => expect(checkWriteSafety(pen, 1.5e9, "APAGAR")).toEqual([]));
test("recusa disco sistema", () => expect(checkWriteSafety({ ...pen, system: true }, 1, "APAGAR").length).toBeGreaterThan(0));
test("recusa nao removivel", () => expect(checkWriteSafety({ ...pen, removable: false }, 1, "APAGAR").length).toBeGreaterThan(0));
test("recusa sem confirmacao", () => expect(checkWriteSafety(pen, 1, "sim").length).toBeGreaterThan(0));
test("recusa pen pequena e disco gigante", () => {
  expect(checkWriteSafety(pen, 9e9, "APAGAR").length).toBeGreaterThan(0);
  expect(checkWriteSafety({ ...pen, sizeBytes: 2e12 }, 1, "APAGAR").length).toBeGreaterThan(0);
});
test("sha256 conhecido", async () => {
  const p = join(mkdtempSync(join(tmpdir(), "cao-")), "a.bin");
  writeFileSync(p, "abc");
  expect(await sha256File(p)).toBe("ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
});
test("digest da API", async () => {
  const fake = async () => Response.json({ assets: [{ name: "cao-os-0.1-amd64.iso", digest: "sha256:ABCD" }] });
  expect(await expectedDigest(fake as any)).toBe("abcd");
});
test("guia dual boot honesto", () => {
  expect(DUAL_BOOT_GUIDE).toContain("BitLocker");
  expect(DUAL_BOOT_GUIDE).toContain("Apple Silicon");
});
