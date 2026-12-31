// Painel do Dono sem conta (27.12.60) — logica pura partilhada
// entre o painel publico, a app do Miguel e os testes.
//
// SEGURANCA HONESTA: nao ha servidor nosso nem segredo no cliente
// publico. O painel sem conta NAO escreve flags: cria um pedido
// com prova SHA-256(codigo + requestId). O codigo rotativo vive
// so no device emparelhado do Miguel (app com sessao admin); e a
// app que verifica a prova, conta tentativas (max 2/dia), pede a
// aprovacao 2FA dele e so entao escreve flags/auditoria como
// admin. Sem a app dele aprovar, nada muda. O codigo nunca vai
// em push, repo, chat nem em claro para a base de dados.
export const ROTATION_MS = 3 * 24 * 60 * 60 * 1000;
export const MAX_ATTEMPTS_PER_DAY = 2;
export const REQUEST_TTL_MS = 10 * 60 * 1000;
export const FLAG_KEYS = ["registos", "mensagens", "downloads", "comunidade", "loja"];
// Sites PROPRIOS do ecossistema C_A/Pixel (27.12.68): modo
// manutencao por site, so nestes. Nunca sites de terceiros:
// isto nao e ataque/DDoS, e o Miguel a fechar a propria porta
// com banner honesto e reversivel.
export const SITE_KEYS = ["caos", "pixlet", "pixpixelgram", "pixelcloud",
  "launcher", "ca-studios", "pixelcorp", "mirobots"];
export const SITE_NAMES = Object.freeze({
  caos: "C_A OS (site+app)", pixlet: "Pixlet", pixpixelgram: "Pixpixelgram",
  pixelcloud: "PixelCloud", launcher: "C_A Launcher (site)",
  "ca-studios": "C_A Studios", pixelcorp: "Pixel Corporation",
  mirobots: "MIROBOTS",
});
export const DEFAULT_FLAGS = Object.freeze({
  registos: true, mensagens: true, downloads: true,
  comunidade: true, loja: true, emergencia: false, manutencao: false,
  sites: Object.freeze(Object.fromEntries(SITE_KEYS.map((k) => [k, false]))),
  aviso: "", atualizadoEm: null,
});
export function normalizeFlags(data) {
  const out = { ...DEFAULT_FLAGS };
  if (!data || typeof data !== "object") return out;
  for (const k of FLAG_KEYS) if (typeof data[k] === "boolean") out[k] = data[k];
  out.emergencia = data.emergencia === true;
  out.manutencao = data.manutencao === true;
  out.sites = { ...DEFAULT_FLAGS.sites };
  if (data.sites && typeof data.sites === "object")
    for (const k of SITE_KEYS) if (typeof data.sites[k] === "boolean") out.sites[k] = data.sites[k];
  if (out.manutencao) for (const k of SITE_KEYS) out.sites[k] = true;
  out.aviso = typeof data.aviso === "string" ? data.aviso.slice(0, 280) : "";
  out.atualizadoEm = data.atualizadoEm || null;
  if (out.emergencia) { out.registos = false; out.mensagens = false; out.downloads = false; }
  return out;
}
export function codeExpired(issuedAtMs, nowMs) {
  return !Number.isFinite(issuedAtMs) || nowMs - issuedAtMs >= ROTATION_MS;
}
export function dayKey(nowMs) { return new Date(nowMs).toISOString().slice(0, 10); }
export function attemptsLeft(state, nowMs) {
  if (!state || state.dia !== dayKey(nowMs)) return MAX_ATTEMPTS_PER_DAY;
  return Math.max(0, MAX_ATTEMPTS_PER_DAY - (state.tentativas || 0));
}
export function validAction(a) {
  if (!a || typeof a !== "object") return false;
  if (a.tipo === "flag") return FLAG_KEYS.includes(a.chave) && typeof a.valor === "boolean";
  if (a.tipo === "emergencia") return typeof a.valor === "boolean"
    && typeof a.confirmacao === "string" && a.confirmacao === "EMERGENCIA";
  if (a.tipo === "manutencao") return SITE_KEYS.includes(a.site)
    && typeof a.valor === "boolean" && a.confirmacao === "EMERGENCIA";
  if (a.tipo === "manutencao-todos") return typeof a.valor === "boolean"
    && a.confirmacao === "EMERGENCIA";
  return false;
}
export function normalizeCode(code) {
  return String(code || "").toUpperCase().replace(/[^A-Z0-9]/g, "");
}
export async function proofFor(code, requestId, subtle) {
  const enc = new TextEncoder().encode(normalizeCode(code) + ":" + requestId);
  const buf = await subtle.digest("SHA-256", enc);
  return [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");
}
export function generateCode(randomBytes) {
  const alphabet = "ABCDEFGHJKMNPQRSTUVWXYZ23456789";
  const bytes = randomBytes(12);
  return [...bytes].map((b) => alphabet[b % alphabet.length]).join("")
    .replace(/(.{4})(.{4})(.{4})/, "$1-$2-$3");
}
// Avaliacao feita na app do Miguel (fake-backend nos testes).
export async function evaluateRequest({ request, code, issuedAtMs, state, nowMs, subtle }) {
  if (!validAction(request && request.acao)) return { ok: false, motivo: "acao-invalida" };
  const createdMs = Number(request && request.criadoEmMs);
  if (Number.isFinite(createdMs) && createdMs > 0 && nowMs - createdMs > REQUEST_TTL_MS)
    return { ok: false, motivo: "pedido-expirado" };
  if (codeExpired(issuedAtMs, nowMs)) return { ok: false, motivo: "codigo-expirado" };
  if (attemptsLeft(state, nowMs) <= 0) return { ok: false, motivo: "bloqueado-hoje" };
  const expected = await proofFor(code, request.id, subtle);
  if (expected !== request.prova) {
    // Pedido criado antes da rotacao atual: nao e tentativa errada
    // do Miguel, e codigo antigo. Nao conta para o limite diario.
    if (Number.isFinite(createdMs) && createdMs > 0 && createdMs < issuedAtMs)
      return { ok: false, motivo: "codigo-rodado" };
    return { ok: false, motivo: "codigo-errado", contaTentativa: true };
  }
  return { ok: true, motivo: "aguarda-2fa" };
}
export function applyAction(flags, acao) {
  const next = normalizeFlags(flags);
  if (acao.tipo === "flag") next[acao.chave] = acao.valor;
  if (acao.tipo === "emergencia") {
    next.emergencia = acao.valor;
    next.aviso = acao.valor
      ? "Modo de emergencia ativo: registos, mensagens e downloads congelados por seguranca."
      : "";
    if (acao.valor) { next.registos = false; next.mensagens = false; next.downloads = false; }
  }
  if (acao.tipo === "manutencao" && SITE_KEYS.includes(acao.site)) {
    next.sites = { ...next.sites, [acao.site]: acao.valor === true };
    if (!acao.valor) next.manutencao = false;
  }
  if (acao.tipo === "manutencao-todos") {
    next.manutencao = acao.valor === true;
    next.sites = Object.fromEntries(SITE_KEYS.map((k) => [k, acao.valor === true]));
    next.aviso = acao.valor
      ? "Modo de manutencao ativo nos sites C_A. Voltamos ja."
      : (next.emergencia ? next.aviso : "");
  }
  return next;
}
