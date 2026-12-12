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
