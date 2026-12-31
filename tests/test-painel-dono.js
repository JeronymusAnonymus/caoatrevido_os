import assert from "node:assert";
import { webcrypto } from "node:crypto";
import { applyAction, attemptsLeft, codeExpired, evaluateRequest,
  generateCode, normalizeCode, normalizeFlags, proofFor } from "../site/painel-dono-core.js";
const subtle = webcrypto.subtle, now = Date.UTC(2026, 11, 31, 12);
const code = generateCode((n) => new Uint8Array(n).fill(7));
assert.match(code, /^[A-Z2-9]{4}-[A-Z2-9]{4}-[A-Z2-9]{4}$/);
assert.equal(codeExpired(now, now + 3 * 864e5), true);
assert.equal(attemptsLeft({ dia: "2026-12-31", tentativas: 2 }, now), 0);
const req = { id: "abc123", acao: { tipo: "flag", chave: "downloads", valor: false },
  prova: await proofFor(code, "abc123", subtle) };
let ev = await evaluateRequest({ request: req, code, issuedAtMs: now, state: {}, nowMs: now, subtle });
assert.equal(ev.ok, true); // aguarda 2FA; sem aprovacao nada executa
ev = await evaluateRequest({ request: { ...req, prova: await proofFor("ERRADO", "abc123", subtle) },
  code, issuedAtMs: now, state: {}, nowMs: now, subtle });
assert.deepEqual([ev.ok, ev.motivo, ev.contaTentativa], [false, "codigo-errado", true]);
ev = await evaluateRequest({ request: req, code, issuedAtMs: now,
  state: { dia: "2026-12-31", tentativas: 2 }, nowMs: now, subtle });
assert.equal(ev.motivo, "bloqueado-hoje"); // 3a tentativa recusada
ev = await evaluateRequest({ request: req, code, issuedAtMs: now - 4 * 864e5,
  state: {}, nowMs: now, subtle });
assert.equal(ev.motivo, "codigo-expirado");
const em = applyAction(null, { tipo: "emergencia", valor: true, confirmacao: "EMERGENCIA" });
assert.equal(em.emergencia && !em.registos && !em.mensagens && !em.downloads, true);
assert.equal(normalizeFlags({ emergencia: true }).downloads, false);
console.log("test-painel-dono OK");

// Auto-decline 31 dez: codigo sem hifens/espacos tem a mesma prova.
assert.equal(normalizeCode(code.replaceAll("-", " ").toLowerCase()), normalizeCode(code));
assert.equal(await proofFor(code.replaceAll("-", ""), "abc123", subtle), req.prova);
ev = await evaluateRequest({ request: { ...req, criadoEmMs: now - 11 * 60e3 },
  code, issuedAtMs: now - 864e5, state: {}, nowMs: now, subtle });
assert.deepEqual([ev.ok, ev.motivo, !!ev.contaTentativa], [false, "pedido-expirado", false]);
ev = await evaluateRequest({ request: { ...req, prova: await proofFor("ANTIGO", "abc123", subtle),
  criadoEmMs: now - 60e3 }, code, issuedAtMs: now, state: {}, nowMs: now, subtle });
assert.deepEqual([ev.ok, ev.motivo, !!ev.contaTentativa], [false, "codigo-rodado", false]);
console.log("test-painel-dono auto-decline OK");
