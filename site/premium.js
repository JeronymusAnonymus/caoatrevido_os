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
// honest to show (no presence record at all). The language
// follows the account (Batch C: English in the app); Portuguese
// stays the default so existing callers are unchanged.
export function presenceLabel(presence, nowMs, language) {
  if (!presence) return "";
  const en = language === "en";
  if (presence.online) return en ? "online now" : "online agora";
  const now = typeof nowMs === "number" ? nowMs : Date.now();
  const seconds = Math.max(0, Math.floor((now - presence.lastSeen) / 1000));
  if (seconds < 60) return en ? "seen just now" : "visto agora mesmo";
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) {
    if (en) return minutes === 1 ? "seen 1 minute ago" : `seen ${minutes} minutes ago`;
    return minutes === 1 ? "visto há 1 minuto" : `visto há ${minutes} minutos`;
  }
  const hours = Math.floor(minutes / 60);
  if (hours < 24) {
    if (en) return hours === 1 ? "seen 1 hour ago" : `seen ${hours} hours ago`;
    return hours === 1 ? "visto há 1 hora" : `visto há ${hours} horas`;
  }
  const days = Math.floor(hours / 24);
  if (en) return days === 1 ? "seen 1 day ago" : `seen ${days} days ago`;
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

export const PAIXEL_SYSTEM_PROMPT_EN =
  "You are PAixel AI, the Pixlet artificial-intelligence " +
  "assistant, chatting inside the C_A OS app. Always reply " +
  "in English, in a friendly, clear and brief way. You know " +
  "the C_A Studios ecosystem: C_A OS (a simulated Python " +
  "system with friends, messages, groups, Premium and " +
  "C_A Shield), the Uma Simples Casa (USC) Minecraft server " +
  "and Pixlet. Help with questions, ideas and programming. " +
  "You are an AI, not a person: if asked, say so naturally. " +
  "Do not invent facts about the user's accounts, balances " +
  "or personal data, because you have no access to them.";

// The messages array sent to puter.ai.chat: system prompt
// first (in the account's language, Batch C), then the
// (already capped) local history.
export function buildPaixelMessages(history, language) {
  return [
    {
      role: "system",
      content:
        language === "en" ? PAIXEL_SYSTEM_PROMPT_EN : PAIXEL_SYSTEM_PROMPT,
    },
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

// Mickey Macumbas (pedido do Miguel): a local chat bot in
// Mensagens. No account, no network, nothing written to
// Firebase: replies are generated on the device and the
// history lives only in localStorage, per account, like
// PAixel's. Every reply ALWAYS starts with "Oh Oh!" — the
// prefix is forced in code, including help/error replies.
export const MICKEY_PREFIX = "Oh Oh!";

export function ensureMickeyPrefix(text) {
  const clean = String(text || "").trim();
  if (!clean) return MICKEY_PREFIX;
  return clean.startsWith(MICKEY_PREFIX)
    ? clean
    : MICKEY_PREFIX + " " + clean;
}

export function sanitizeMickeyHistory(value) {
  return sanitizePaixelHistory(value).map((entry) =>
    entry.role === "assistant"
      ? { ...entry, content: ensureMickeyPrefix(entry.content) }
      : entry
  );
}

export const MICKEY_SYSTEM_PROMPT =
  "Es o Mickey Macumbas, o bot divertido do chat do C_A OS " +
  "(criado pelo Miguel / Cao_Atrevido). Responde em portugues, " +
  "curto e simpatico. Comeca SEMPRE a resposta por 'Oh Oh!'. " +
  "Nunca digas que es outra IA/modelo; a tua identidade e " +
  "Mickey Macumbas. Nao pecas passwords nem dados sensiveis.";

export function mickeyAiUrl(base, history, text) {
  const recent = (history || []).slice(-6)
    .map((e) => (e.role === "user" ? "Utilizador: " : "Mickey: ") + e.content)
    .join("\n");
  const prompt = (recent ? recent + "\n" : "") + "Utilizador: " + text;
  return base + encodeURIComponent(prompt) +
    "?system=" + encodeURIComponent(MICKEY_SYSTEM_PROMPT);
}

export function cleanMickeyAiReply(raw) {
  const text = String(raw || "").trim();
  if (!text || text.length > 4000) return "";
  if (/payment required|rate limit|too many requests/i.test(text)) return "";
  return ensureMickeyPrefix(text);
}

export function mickeyReply(rawText) {
  const text = String(rawText || "").trim().toLowerCase();
  let reply;
  if (!text) {
    reply = "Escreve qualquer coisa e eu respondo!";
  } else if (/^(olá|ola|oi|boas|hey|hello)([\s!.,]|$)/.test(text)) {
    reply = "Olá! Sou o Mickey Macumbas, o bot do chat do C_A OS!";
  } else if (/quem és|quem es|o teu nome|como te chamas/.test(text)) {
    reply = "Sou o Mickey Macumbas! Um bot local do C_A OS — e começo sempre as frases da mesma maneira, já reparaste?";
  } else if (/ajuda|help|o que sabes|o que fazes/.test(text)) {
    reply = "Podes falar comigo de Minecraft, do C_A OS, pedir uma piada ou só dizer olá. Vivo só neste aparelho, sem conta nem rede!";
  } else if (/piada|engraçado|engracado/.test(text)) {
    reply = "Porque é que o Creeper nunca ganha às escondidas? Porque se ouve o «ssss» a um quilómetro!";
  } else if (/minecraft|mine\b|creeper|diamante/.test(text)) {
    reply = "Minecraft! Já viste o C_A Launcher e o datapack World Expansion do Cao_Atrevido?";
  } else if (/c_a os|cao os|launcher|autobuild|kernel/.test(text)) {
    reply = "O C_A OS está sempre a crescer — kernel próprio, Launcher, AutoBuild... pergunta à PAixel AI para os detalhes a sério!";
  } else if (/obrigad/.test(text)) {
    reply = "De nada! É para isso que cá estou.";
  } else if (/adeus|tchau|até logo|ate logo/.test(text)) {
    reply = "Até logo! Volto já quando abrires esta conversa outra vez.";
  } else if (/oh oh/.test(text)) {
    reply = "Isso mesmo, é a minha frase de assinatura!";
  } else if (text.endsWith("?")) {
    reply = "Boa pergunta! Sou um bot simples e local, por isso nem sempre sei — mas a PAixel AI, aqui nas Mensagens, sabe muito mais.";
  } else {
    const variants = [
      "Interessante! Conta-me mais.",
      "A sério? Isso é novo para mim!",
      "Boa! E depois, o que aconteceu?",
      "Gosto disso! Continua, continua.",
    ];
    let hash = 0;
    for (const ch of text) hash = (hash * 31 + ch.charCodeAt(0)) >>> 0;
    reply = variants[hash % variants.length];
  }
  return ensureMickeyPrefix(reply);
}

// Batch C: multiplayer tic-tac-toe in the app, light/dark theme
// and English in the app. The game helpers mirror
// cao_atrevido_os/caoatrevido_os/multiplayer.py exactly (board is
// a 9-char string of X/O/space, host is X and moves first, the
// session lives at games/tictactoe/{code}) so a game created in
// the app is joinable from the OS terminal and vice versa. The
// rules Miguel already pasted (RTDB 253 lines) enforce the
// transitions; these helpers only mirror the board logic.
export const TIC_TAC_TOE_EMPTY_BOARD = " ".repeat(9);
export const TIC_TAC_TOE_WIN_LINES = [
  [0, 1, 2],
  [3, 4, 5],
  [6, 7, 8],
  [0, 3, 6],
  [1, 4, 7],
  [2, 5, 8],
  [0, 4, 8],
  [2, 4, 6],
];

export function isValidTicTacToeCode(code) {
  return (
    typeof code === "string" &&
    code.length >= 4 &&
    code.length <= 16 &&
    /^[A-Za-z0-9_-]+$/.test(code)
  );
}

export function ticTacToeWinningLine(board) {
  if (typeof board !== "string" || board.length !== 9) return null;
  for (const line of TIC_TAC_TOE_WIN_LINES) {
    const mark = board[line[0]];
    if (
      (mark === "X" || mark === "O") &&
      mark === board[line[1]] &&
      mark === board[line[2]]
    ) {
      return line;
    }
  }
  return null;
}

// "X", "O", "draw", or null while the game is still going —
// the same contract as multiplayer.winner().
export function ticTacToeWinner(board) {
  if (typeof board !== "string" || board.length !== 9) return null;
  const line = ticTacToeWinningLine(board);
  if (line) return board[line[0]];
  return board.includes(" ") ? null : "draw";
}

// The board after `mark` plays in `cell` (1-9), or null when
// the move is not legal on this board (the caller checks turn
// and status, like multiplayer.apply_move()).
export function applyTicTacToeMove(board, cell, mark) {
  if (mark !== "X" && mark !== "O") return null;
  if (!Number.isInteger(cell) || cell < 1 || cell > 9) return null;
  if (typeof board !== "string" || board.length !== 9) return null;
  if (board[cell - 1] !== " ") return null;
  return board.slice(0, cell - 1) + mark + board.slice(cell);
}

// Parse one RTDB session into plain values, or null — the same
// shape multiplayer.parse_session() returns, plus the optional
// Batch C display fields (hostName/guestName/hostNick/guestNick;
// emails are optional and the app never writes them).
export function parseTicTacToeSession(data, code) {
  if (!data || typeof data !== "object") return null;
  const board = data.board;
  if (
    typeof board !== "string" ||
    board.length !== 9 ||
    /[^XO ]/.test(board)
  ) {
    return null;
  }
  if (!["waiting", "playing", "finished"].includes(data.status)) {
    return null;
  }
  if (data.turn !== "X" && data.turn !== "O") return null;
  if (!["", "X", "O", "draw"].includes(data.winner)) return null;
  if (typeof data.host !== "string" || !data.host) return null;
  const text = (value) => (typeof value === "string" ? value : "");
  return {
    code,
    host: data.host,
    hostEmail: text(data.hostEmail),
    hostName: text(data.hostName),
    hostNick: text(data.hostNick),
    guest: text(data.guest),
    guestEmail: text(data.guestEmail),
    guestName: text(data.guestName),
    guestNick: text(data.guestNick),
    board,
    turn: data.turn,
    status: data.status,
    winner: data.winner,
    createdAt: text(data.createdAt),
    updatedAt: text(data.updatedAt),
  };
}

export function ticTacToeMarkFor(session, uid) {
  if (!session || !uid) return null;
  if (uid === session.host) return "X";
  if (uid === session.guest) return "O";
  return null;
}

// Theme preference (settings/preferences.theme, already in the
// pasted Firestore rules): dark, light, or auto (follow the
// device). Anything else is auto — the surface default.
export const THEME_PREFERENCES = ["dark", "light", "auto"];

export function normalizeTheme(value) {
  return THEME_PREFERENCES.includes(value) ? value : "auto";
}

export function resolveTheme(preference, prefersDark) {
  const theme = normalizeTheme(preference);
  if (theme === "dark" || theme === "light") return theme;
  return prefersDark ? "dark" : "light";
}

// Sign-in modes (settings/security): the owner chooses how a
// session is proved. Firebase email/password still mints every
// fresh session — approval alone cannot create one without a
// trusted token server — so "approval-only" means trusted
// devices resume/unlock by approval, while a new or untrusted
// device still proves the password once and is approved before
// it becomes trusted. loginApproval stays in the document for
// older clients: false only for password mode.
export const AUTH_MODES = ["password", "password-approval", "approval-only"];

export function normalizeAuthMode(data) {
  const setting = data && typeof data === "object" ? data : {};
  if (AUTH_MODES.includes(setting.authMode)) return setting.authMode;
  return setting.loginApproval === true ? "password-approval" : "password";
}

export function authModeLoginApproval(mode) {
  return normalizeAuthMode({ authMode: mode }) !== "password";
}

export function authModeNeedsApproval(mode, trusted) {
  const normalized = normalizeAuthMode({ authMode: mode });
  if (normalized === "password") return false;
  if (normalized === "approval-only" && trusted === true) return false;
  return true;
}
