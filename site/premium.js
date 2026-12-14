// Premium tiers and the accent palette for the C_A OS site.
//
// Pure logic: no imports, no DOM, no Firebase — so the OS test suite
// can run it with node and check it agrees with the OS tier rules
// (caoatrevido_os/caoatrevido_os/admin.py: compute_premium_tier).
//
// Tier rules, identical on both sides:
//   Plus    — the admin UID, or an active grant of type "plus".
//   Premium — an active grant of type "premium", or 2 verified linked
//             accounts (USC + Pixlet).
//   Starter — an active grant of type "starter", or 1 verified linked
//             account.
//   Free    — anything else.
//
// Note: an active Pixlet premium (premiumUntil) does NOT count towards
// the C_A tier. It is a Pixlet perk, not a C_A one, and the OS cannot
// read it — the tier must be computable the same way everywhere.
//
// The accent palette is FIXED and shared with the OS
// (caoatrevido_os/caoatrevido_os/themes.py): same keys, same hex
// values. The color is stored as a palette KEY, never as a free hex
// value. Accent colors are a Premium/Plus perk: free and Starter
// users keep the default orange.
//
// The @nick helpers below are shared the same way: people are found
// by the @nick the site assigns them (friend requests, the admin
// terminal, chat) instead of by UID. The format and the generation
// match the OS (admin.py: is_valid_nick, sanitize_nick_base,
// nick_candidates) and the Firestore rules — a test fails if they
// ever disagree.

export const TIER_RANK = { free: 0, starter: 1, premium: 2, plus: 3 };

export const PALETTE = {
  laranja: "#ff6b2c",
  azul: "#3478f6",
  verde: "#3fce7c",
  roxo: "#8b5cf6",
  rosa: "#ec4899",
  vermelho: "#ef4444",
  amarelo: "#eab308",
  ciano: "#06b6d4",
};

export const DEFAULT_ACCENT_KEY = "laranja";

export function isValidAccentKey(key) {
  return typeof key === "string" && Object.prototype.hasOwnProperty.call(PALETTE, key);
}

export function computeTier(input) {
  const data = input || {};
  if (data.isAdmin) return "plus";
  const grant = data.grant || null;
  if (grant && grant.active && grant.level === "plus") return "plus";
  if (grant && grant.active && grant.level === "premium") return "premium";
  const verified =
    typeof data.verifiedLinks === "number" && data.verifiedLinks > 0
      ? data.verifiedLinks
      : 0;
  if (verified >= 2) return "premium";
  if (grant && grant.active && grant.level === "starter") return "starter";
  if (verified === 1) return "starter";
  return "free";
}

export const NICK_PATTERN = /^[a-z0-9_]{3,20}$/;

export function isValidNick(nick) {
  return typeof nick === "string" && NICK_PATTERN.test(nick);
}

export function sanitizeNickBase(text) {
  // A nick-shaped base generated from a display name or email:
  // lowercase, accents stripped, anything outside [a-z0-9_]
  // becomes an underscore, repeated/edge underscores collapsed,
  // capped at 20 and padded when shorter than 3.
  const ascii = String(text || "")
    .normalize("NFKD")
    .replace(/[\u0300-\u036f]/g, "");
  let base = ascii
    .toLowerCase()
    .replace(/[^a-z0-9_]+/g, "_")
    .replace(/_+/g, "_")
    .replace(/^_+|_+$/g, "")
    .slice(0, 20)
    .replace(/_+$/g, "");
  if (!base) base = "utilizador";
  while (base.length < 3) base += "_";
  return base;
}

export function nickCandidates(base) {
  // Nick candidates to try claiming, uniquified with a numeric
  // suffix: the base first, then base2, base3, ... (capped list —
  // if every claim is refused, callers give up and retry later).
  const candidates = [base];
  for (let number = 2; number <= 20; number += 1) {
    const suffix = String(number);
    candidates.push(
      base.slice(0, 20 - suffix.length).replace(/_+$/g, "") + suffix,
    );
  }
  return candidates;
}

// Batch B: profile photo (Minecraft skin head), online presence
// and the opt-in @nick directory. Pure helpers shared by the site
// and the app, mirrored in the OS (admin.py: is_valid_minecraft_name,
// parse_presence, format_presence) and in the rules pasted by
// Miguel (Firestore 1030 lines, RTDB 253 lines — unchanged here).

export const MINECRAFT_NAME_PATTERN = /^[A-Za-z0-9_]{3,16}$/;

// True for "" (unset — the avatar falls back to a colored initial)
// or a Minecraft name. The name is only ever a claim: writing one
// here never proves the Minecraft account belongs to the user.
export function isValidMinecraftName(name) {
  return name === "" ||
    (typeof name === "string" && MINECRAFT_NAME_PATTERN.test(name));
}

// Presence lives at presence/{uid} in the Realtime Database,
// exactly {online, lastSeen (epoch ms), where}. Only the owner
// writes; any signed-in user who knows the UID can read that one
// node (there is no read rule on the root, so presence cannot be
// enumerated) — showing it only for friends is client presentation,
// not a rules guarantee. A heartbeat older than this reads as
// offline even when the last write said online (the app/site beat
// every 30 s, the OS every 45 s; a crashed client never says bye).
export const PRESENCE_WHERE = ["app", "os", "site"];
export const PRESENCE_STALE_MS = 120000;

export function parsePresence(value, nowMs) {
  if (!value || typeof value !== "object") return null;
  const now = typeof nowMs === "number" ? nowMs : Date.now();
  // Legacy shape the rules still accept: {lastSeen: ISO string}.
  if (typeof value.lastSeen === "string" && value.online === undefined) {
    const parsed = Date.parse(value.lastSeen);
    if (Number.isNaN(parsed)) return null;
    return { online: false, lastSeen: parsed, where: "" };
  }
  if (typeof value.online !== "boolean") return null;
  if (typeof value.lastSeen !== "number" || !(value.lastSeen > 0)) {
    return null;
  }
  if (!PRESENCE_WHERE.includes(value.where)) return null;
  const online = value.online && now - value.lastSeen <= PRESENCE_STALE_MS;
  return { online, lastSeen: value.lastSeen, where: value.where };
}

// "online agora" / "visto há 2 horas" / "" when there is nothing
// honest to show (no presence record at all).
export function presenceLabel(presence, nowMs) {
  if (!presence) return "";
  if (presence.online) return "online agora";
  const now = typeof nowMs === "number" ? nowMs : Date.now();
  const seconds = Math.max(0, Math.floor((now - presence.lastSeen) / 1000));
  if (seconds < 60) return "visto agora mesmo";
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) {
    return minutes === 1 ? "visto há 1 minuto" : `visto há ${minutes} minutos`;
  }
  const hours = Math.floor(minutes / 60);
  if (hours < 24) {
    return hours === 1 ? "visto há 1 hora" : `visto há ${hours} horas`;
  }
  const days = Math.floor(hours / 24);
  return days === 1 ? "visto há 1 dia" : `visto há ${days} dias`;
}

// The opt-in directory (directory/{uid} = {nick, displayName, tier,
// minecraftName, updatedAt}): only people who turned on "Aparecer
// na lista pública" are in it, the rules require the nick to be
// claimed by the same UID and the tier to be the real computed
// tier, and turning the toggle off deletes the document. Search is
// client-side over the listed entries; self is never listed.
export function filterDirectoryEntries(entries, query, selfUid) {
  const needle = String(query || "").trim().toLowerCase().replace(/^@/, "");
  return (Array.isArray(entries) ? entries : [])
    .filter((entry) =>
      entry &&
      typeof entry.uid === "string" &&
      entry.uid !== selfUid &&
      isValidNick(entry.nick) &&
      typeof entry.displayName === "string" &&
      entry.displayName.length >= 1 &&
      entry.displayName.length <= 30 &&
      ["free", "starter", "premium", "plus"].includes(entry.tier) &&
      isValidMinecraftName(entry.minecraftName || ""))
    .filter((entry) =>
      !needle ||
      entry.nick.includes(needle) ||
      entry.displayName.toLowerCase().includes(needle) ||
      (entry.minecraftName || "").toLowerCase().includes(needle))
    .sort((a, b) => a.displayName.localeCompare(b.displayName, "pt"));
}

// PAixel AI in the app chats (pedido do Miguel): the native
// PAixel thread talks to the Puter API from the browser
// (puter.ai.chat, user-pays — each user authenticates with
// their own Puter account and covers their own usage; no API
// keys, no server). These helpers are pure so the suite can
// run them in node: the system prompt, the local history
// shape/cap, streaming-chunk text extraction and honest error
// classification. History lives only on the device
// (localStorage, per account) — nothing PAixel is written to
// Firebase, and the rules never see it.
export const PAIXEL_HISTORY_LIMIT = 50;

export const PAIXEL_SYSTEM_PROMPT =
  "És a PAixel AI, a assistente de inteligência artificial da " +
  "Pixlet, a falar dentro da app do C_A OS. Responde sempre em " +
  "português europeu, de forma amigável, clara e breve. " +
  "Conheces o ecossistema da C_A Studios: o C_A OS (sistema " +
  "simulado em Python com amigos, mensagens, grupos, Premium e " +
  "C_A Shield), o servidor de Minecraft Uma Simples Casa (USC) " +
  "e a Pixlet. Ajuda com dúvidas, ideias e programação. És uma " +
  "IA, não uma pessoa: se te perguntarem, diz isso com " +
  "naturalidade. Não inventes factos sobre contas, saldos ou " +
  "dados pessoais do utilizador, porque não tens acesso a eles.";

// Keep only well-formed {role, content, createdAt} entries and
// cap the history so localStorage (and each request) stays
// small. Anything else is dropped, never repaired into a lie.
export function sanitizePaixelHistory(value) {
  if (!Array.isArray(value)) return [];
  return value
    .filter(
      (entry) =>
        entry &&
        (entry.role === "user" || entry.role === "assistant") &&
        typeof entry.content === "string" &&
        entry.content.trim().length > 0 &&
        entry.content.length <= 8000
    )
    .map((entry) => ({
      role: entry.role,
      content: entry.content,
      createdAt:
        typeof entry.createdAt === "string" ? entry.createdAt : "",
    }))
    .slice(-PAIXEL_HISTORY_LIMIT);
}

// The messages array sent to puter.ai.chat: system prompt
// first, then the (already capped) local history.
export function buildPaixelMessages(history) {
  return [
    { role: "system", content: PAIXEL_SYSTEM_PROMPT },
    ...sanitizePaixelHistory(history).map((entry) => ({
      role: entry.role,
      content: entry.content,
    })),
  ];
}

// One streaming chunk -> its text piece. Puter chunk shapes
// vary by model/provider (OpenAI-style delta, message.content
// string or parts array, plain text), so accept them all and
// return "" for anything unrecognised.
export function paixelChunkText(chunk) {
  if (!chunk) return "";
  if (typeof chunk === "string") return chunk;
  if (typeof chunk.text === "string") return chunk.text;
  const delta = chunk.choices && chunk.choices[0] && chunk.choices[0].delta;
  if (delta && typeof delta.content === "string") return delta.content;
  const message =
    chunk.message ||
    (chunk.choices && chunk.choices[0] && chunk.choices[0].message);
  if (message) {
    if (typeof message.content === "string") return message.content;
    if (Array.isArray(message.content)) {
      return message.content
        .map((part) =>
          part && typeof part.text === "string" ? part.text : ""
        )
        .join("");
    }
  }
  return "";
}

// Honest error buckets for the UI copy: Puter sign-in needed,
// quota/rate limits, network/script problems, or generic.
export function classifyPaixelError(error) {
  const text = String(
    (error && (error.message || error.code || error)) || ""
  ).toLowerCase();
  if (
    /auth|sign.?in|log.?in|unauthor|401|403|permission/.test(text)
  ) {
    return "auth";
  }
  if (/quota|rate|limit|429|credit|usage|insufficient/.test(text)) {
    return "quota";
  }
  if (
    /network|fetch|offline|load|script|timeout|failed to/.test(text)
  ) {
    return "network";
  }
  return "generic";
}
