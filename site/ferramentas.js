// C_A Ferramentas — 3 func novas (31 dez 2026)
// 1) Verificador SHA-256 local  2) Estado do ecossistema  3) Backup de perfil/preferências
// Lógica pura exportável para testes Node; UI só corre no browser.

export const SITES = [
  { id: "caos", nome: "C_A OS", url: "https://jeronymusanonymus.github.io/caoatrevido_os/" },
  { id: "app", nome: "App C_A", url: "https://jeronymusanonymus.github.io/caoatrevido_os/app/" },
  { id: "pixlet", nome: "Pixlet", url: "https://pixlet.netlify.app/" },
  { id: "pixpixelgram", nome: "Pixpixelgram", url: "https://pixpixelgram.netlify.app/" },
  { id: "pixelcloud", nome: "PixelCloud", url: "https://pixcloud.netlify.app/" },
  { id: "launcher", nome: "C_A Launcher", url: "https://jeronymusanonymus.github.io/C_A-Launcher/" },
  { id: "castudios", nome: "C_A Studios", url: "https://pixlet.netlify.app/ca-studios.html" },
];

export function normalizeHash(s) {
  return String(s || "").trim().toLowerCase().replace(/[^0-9a-f]/g, "");
}

export function hashVerdict(computed, expected) {
  const c = normalizeHash(computed), e = normalizeHash(expected);
  if (!c) return { estado: "sem-ficheiro" };
  if (!e) return { estado: "calculado", hash: c };
  if (e.length !== 64) return { estado: "esperado-invalido" };
  return c === e ? { estado: "integro", hash: c } : { estado: "nao-coincide", hash: c };
}

export async function sha256Hex(bytes) {
  const buf = bytes instanceof ArrayBuffer ? bytes : bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength);
  const digest = await globalThis.crypto.subtle.digest("SHA-256", buf);
  return [...new Uint8Array(digest)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

// Estado: fetch no-cors devolve resposta opaca — prova que responde, não o código HTTP.
export function classifyPing(ok, ms) {
  if (!ok) return "sem-resposta";
  if (ms < 800) return "rapido";
  if (ms < 2500) return "ok";
  return "lento";
}

export async function pingSite(site, fetchFn = fetch, now = () => performance.now()) {
  const t0 = now();
  try {
    await fetchFn(site.url, { mode: "no-cors", cache: "no-store" });
    const ms = Math.round(now() - t0);
    return { ...site, estado: classifyPing(true, ms), ms };
  } catch {
    return { ...site, estado: "sem-resposta", ms: Math.round(now() - t0) };
  }
}

// Backup de perfil: só preferências locais, nunca passwords/tokens.
export const BACKUP_KEYS = ["lang", "textoGrande", "altoContraste", "reduzirMovimento", "nomePerfil"];
export const BACKUP_VERSION = 1;

export function makeBackup(prefs, createdAt = new Date().toISOString()) {
  const limpo = {};
  for (const k of BACKUP_KEYS) if (prefs && k in prefs) limpo[k] = prefs[k];
  return { app: "C_A", tipo: "backup-perfil", versao: BACKUP_VERSION, criadoEm: createdAt, preferencias: limpo };
}

export function validateBackup(obj) {
  if (!obj || typeof obj !== "object") return { ok: false, erro: "nao-e-objeto" };
  if (obj.app !== "C_A" || obj.tipo !== "backup-perfil") return { ok: false, erro: "tipo-errado" };
  if (obj.versao !== BACKUP_VERSION) return { ok: false, erro: "versao-nao-suportada" };
  if (!obj.preferencias || typeof obj.preferencias !== "object") return { ok: false, erro: "sem-preferencias" };
  const limpo = {};
  for (const k of BACKUP_KEYS) {
    if (!(k in obj.preferencias)) continue;
    const v = obj.preferencias[k];
    if (k === "lang" && !["pt", "en"].includes(v)) return { ok: false, erro: "lang-invalida" };
    if (k === "nomePerfil" && (typeof v !== "string" || v.length > 40)) return { ok: false, erro: "nome-invalido" };
    if (["textoGrande", "altoContraste", "reduzirMovimento"].includes(k) && typeof v !== "boolean")
      return { ok: false, erro: "toggle-invalido" };
    limpo[k] = v;
  }
  return { ok: true, preferencias: limpo };
}

export async function backupChecksum(backup) {
  return sha256Hex(new TextEncoder().encode(JSON.stringify(backup)));
}
