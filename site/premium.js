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
