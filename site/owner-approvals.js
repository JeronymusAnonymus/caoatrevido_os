// Login 2FA via Shortcut RTDB (Miguel, 31 dez 2026).
//
// When Miguel (@cao_atrevido, password+approval) signs in on an
// untrusted browser, the site gate already creates a Firestore
// loginApprovals request and waits. This module mirrors that
// request into the RTDB ownerApprovals queue (kind "login") so
// his iPhone Shortcut can approve/refuse it too. The Shortcut
// decision is applied by the waiting gate itself, once:
// RTDB rules only allow pending -> decided a single time,
// before expiry, with kind/title/summaryPt/contentHash frozen;
// contentHash binds the queue entry to the exact Firestore
// loginApproval id + device. No bypass: the password was
// already proven, approval still comes from Miguel's own
// authenticated session (Shortcut login or app), Designer and
// other accounts cannot read or write ownerApprovals (rules
// are admin-UID only), and a decision already made in the app
// wins — the gate checks Firestore status before applying.
//
// Pure module with injected RTDB functions so tests can run it
// with a fake backend. Callers pass { pushEntry, setEntry,
// watchEntry, removeEntry } bound to their RTDB instance.

export const LOGIN_OWNER_APPROVAL_TTL_MS = 5 * 60 * 1000;

export async function loginContentHash(loginApprovalId, deviceId) {
  const text = `login:${loginApprovalId}:${deviceId || ""}`;
  const subtle =
    typeof crypto !== "undefined" && crypto.subtle ? crypto.subtle : null;
  if (!subtle) {
    // Very old browser without WebCrypto: deterministic FNV-1a
    // fallback, still binds the entry to the request id. The
    // rules only require 8-128 chars; uniqueness comes from
    // the loginApproval id inside the hashed text.
    let hash = 0x811c9dc5;
    for (let i = 0; i < text.length; i += 1) {
      hash ^= text.charCodeAt(i);
      hash = Math.imul(hash, 0x01000193) >>> 0;
    }
    return `fnv1a-${hash.toString(16).padStart(8, "0")}-${loginApprovalId}`;
  }
  const digest = await subtle.digest(
    "SHA-256",
    new TextEncoder().encode(text)
  );
  return [...new Uint8Array(digest)]
    .map((byte) => byte.toString(16).padStart(2, "0"))
    .join("");
}

export function buildLoginOwnerApproval({
  loginApprovalId,
  deviceName,
  source,
  contentHash,
  now,
}) {
  const where =
    source === "unlock"
      ? "desbloquear a sessão da app"
      : "entrar no site";
  const device = String(deviceName || "Dispositivo").slice(0, 60);
  return {
    kind: "login",
    title: "Pedido de login — C_A Shield".slice(0, 80),
    summaryPt:
      `${device} quer ${where}. Aprova no Shortcut ou na app. ` +
      `Pedido ${loginApprovalId}.`.slice(0, 240),
    contentHash,
    status: "pending",
    createdAt: now,
    expiresAt: now + LOGIN_OWNER_APPROVAL_TTL_MS,
  };
}

// Creates the queue entry. Returns its id, or null when RTDB
// refuses (rules not pasted/offline): the Firestore request
// and app approval keep working exactly as before.
export async function createLoginOwnerApproval(deps, request) {
  try {
    const contentHash = await loginContentHash(
      request.loginApprovalId,
      request.deviceId
    );
    const payload = buildLoginOwnerApproval({
      ...request,
      contentHash,
      now: Date.now(),
    });
    const id = await deps.pushEntry(payload);
    return id || null;
  } catch (error) {
    return null;
  }
}

// Watches one entry; calls onDecision("approve"|"reject")
// at most once, only for a decided, unexpired entry whose
// contentHash still matches this login request. Returns an
// unsubscribe function.
export function watchLoginOwnerApproval(deps, id, expectedHash, onDecision) {
  let done = false;
  const unsubscribe = deps.watchEntry(id, (entry) => {
    if (done || !entry || entry.status !== "decided") return;
    if (entry.kind !== "login") return;
    if (expectedHash && entry.contentHash !== expectedHash) return;
    if (entry.decision !== "approve" && entry.decision !== "reject") return;
    done = true;
    onDecision(entry.decision);
  });
  return () => {
    done = true;
    if (typeof unsubscribe === "function") unsubscribe();
  };
}

export async function removeLoginOwnerApproval(deps, id) {
  if (!id) return;
  try {
    await deps.removeEntry(id);
  } catch (error) {
    // Decided/expired entries are deletable by rules; a
    // leftover pending entry simply expires undecided.
  }
}
