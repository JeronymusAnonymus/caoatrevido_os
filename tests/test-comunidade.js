// Comunidade C_A (27.12.57): helpers puros do módulo da app e do
// widget do site. Sem rede: prova a lógica de validação/tempo,
// não as regras Firebase (essas vivem nos .txt entregues ao Miguel).
import assert from "node:assert/strict";
import {
  BADGE_IDS,
  isIpLike,
  pollPercents,
  pomodoroRemainingMs,
  validWishText,
  wishDocId,
} from "../site/app/comunidade.js";
import { freshPlayers } from "../site/playing-now.js";

// Mural de desejos: 3-280 caracteres, id 1/dia por utilizador.
assert.equal(validWishText("ab"), false);
assert.equal(validWishText("  Um C_A OS ainda melhor em 2027!  "), true);
assert.equal(validWishText("x".repeat(281)), false);
assert.equal(wishDocId("uid123", "2026-12-31"), "uid123_2026-12-31");
assert.match(wishDocId("uid123", new Date(2027, 0, 5)),
  /^uid123_2027-01-05$/);

// A jogar agora: nome de servidor nunca é um IP.
assert.equal(isIpLike("192.168.1.10"), true);
assert.equal(isIpLike("192.168.1.10:25565"), true);
assert.equal(isIpLike("Hypixel"), false);
assert.equal(isIpLike("1.21.4"), false);

// Pomodoro: countdown a partir de endsAt; pausado usa remainingMs.
const now = 1_800_000_000_000;
assert.equal(pomodoroRemainingMs(
  { state: "focus", endsAt: now + 60000 }, now), 60000);
assert.equal(pomodoroRemainingMs(
  { state: "focus", endsAt: now - 5000 }, now), 0);
assert.equal(pomodoroRemainingMs(
  { state: "paused", remainingMs: 12345 }, now), 12345);

// Enquete: percentagens somam 100; sem votos, zeros.
assert.deepEqual(pollPercents([0, 0]), [0, 0]);
assert.equal(pollPercents([1, 1, 1]).reduce((a, b) => a + b, 0), 100);
assert.deepEqual(pollPercents([3, 1]), [75, 25]);

// Badges conhecidas (as regras só aceitam estas chaves).
assert.deepEqual([...BADGE_IDS].sort(), [
  "design-vote", "first-visit", "playing", "poll-vote",
  "pomodoro", "wish",
]);

// Widget do site: só entradas frescas (<90 s) com nick.
const players = freshPlayers({
  a: { nick: "@ana", version: "1.21.4", serverName: "Hypixel",
       updatedAt: now - 1000 },
  b: { nick: "@velho", version: "1.16.5", serverName: "X",
       updatedAt: now - 91000 },
  c: { version: "1.21.4", updatedAt: now },
}, now);
assert.equal(players.length, 1);
assert.equal(players[0].nick, "@ana");
assert.deepEqual(freshPlayers(null, now), []);

console.log("test-comunidade: OK");
