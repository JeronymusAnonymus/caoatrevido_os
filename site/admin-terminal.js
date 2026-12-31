// Remote admin terminal: the same command language as the OS
// `admin` commands, running in the browser with the admin's own
// Firebase session. This module is shared by admin.html (the
// site page, wired up at the bottom) and the installable app
// (site/app/app.js imports runAdminCommand and supplies its own
// db/rtdb/user/output), so both terminals run exactly the same
// commands. Only the admin UID may use it — everyone else
// sees a plain "not available" message. The Firestore rules refuse
// premium writes from anyone else, and the Realtime Database rules
// refuse reports and warnings reads from anyone else, so this page
// cannot do anything the signed-in admin could not already do in
// the Firebase Console. Passwords are never shown, stored or logged.
// This file follows the same rule as app.js: every web address here
// is the Firebase CDN (or a relative module import).
import {
  getApp,
  getApps,
  initializeApp,
} from "https://www.gstatic.com/firebasejs/10.12.0/firebase-app.js";
import {
  getAuth,
  onAuthStateChanged,
} from "https://www.gstatic.com/firebasejs/10.12.0/firebase-auth.js";
import {
  collection,
  deleteDoc,
  doc,
  getDoc,
  getDocs,
  getFirestore,
  limit,
  orderBy,
  query,
  serverTimestamp,
  setDoc,
} from "https://www.gstatic.com/firebasejs/10.12.0/firebase-firestore.js";
import {
  get,
  getDatabase,
  limitToLast,
  orderByChild,
  query as rtdbQuery,
  ref,
} from "https://www.gstatic.com/firebasejs/10.12.0/firebase-database.js";
import firebaseConfig from "./firebase-config.js";
import { isValidNick } from "./premium.js";

// The admin account (Miguel). A UID is an identifier, not a secret —
// the Firestore rules name it openly too (adminUid()). It is used
// here only to decide whether this terminal may run.
export const ADMIN_UID = "MMfPDwIF21Y7ikGsvHZ43meDVOI2";

const PREMIUM_LEVELS = ["starter", "premium", "plus"];
const PREMIUM_LABELS = {
  starter: "Premium Starter",
  premium: "Premium",
  plus: "Premium Plus",
};
const MAX_REPORTS = 20;
const MAX_ACCESS_LOG = 20;
const MAX_REPORT_MESSAGE_SHOWN = 200;

// app.js already initialises the default app on this page; reuse it
// instead of initialising twice.
const app = getApps().length ? getApp() : initializeApp(firebaseConfig);
const auth = getAuth(app);
// The command implementations read these three; runAdminCommand
// points them at the caller's session (the site page's own by
// default, the app's when imported there). One terminal runs
// per page, so there is never a second context to clash with.
let db = getFirestore(app);
let rtdb = getDatabase(app);

const $ = (id) => document.getElementById(id);
const logEl = $("admin-terminal-log");
const terminalEl = $("admin-terminal");
const unavailableEl = $("admin-terminal-unavailable");
const statusEl = $("admin-terminal-status");

let currentUser = null;
// Output sink for the running command: the site page's log by
// default, the app's terminal log when imported there. Always
// textContent — command output is never HTML.
let activePrintLine = null;
let activeClearLog = null;

function printLine(text) {
  // The admin UID is never printed — not in results, not in a
  // report's text, not even in the echo of a typed command.
  const safe = String(text)
    .split(ADMIN_UID)
    .join("a tua conta (admin)");
  if (activePrintLine) {
    activePrintLine(safe);
    return;
  }
  if (!logEl) return;
  const line = document.createElement("div");
  line.textContent = safe;
  logEl.append(line);
  logEl.scrollTop = logEl.scrollHeight;
}

// The admin UID itself is never printed: a command aimed at
// the admin's own account names it, not the identifier.
function displayUid(uid) {
  return uid === ADMIN_UID ? "a tua conta (admin)" : uid;
}

function toDate(value) {
  if (!value) return null;
  if (typeof value.toDate === "function") return value.toDate();
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? null : date;
}

function formatDate(value) {
  const date = toDate(value);
  return date ? date.toLocaleString() : "—";
}

function isValidUid(uid) {
  return (
    typeof uid === "string" &&
    uid.length >= 1 &&
    uid.length <= 128 &&
    /^[A-Za-z0-9_-]+$/.test(uid)
  );
}

function isAdmin(user) {
  return Boolean(user && user.uid === ADMIN_UID);
}

// People are found by @nick in this terminal too: anywhere a
// <uid> argument is taken, an @nick is resolved through the
// nicks registry first. A raw UID still works. Returns the UID,
// or null after printing the honest not-found message.
async function resolveUidArg(value) {
  if (!value.startsWith("@")) return value;
  const nick = value.slice(1).toLowerCase();
  if (!isValidNick(nick)) {
    printLine("Usa o @nick da pessoa (ex.: @maria) ou o UID Firebase da conta.");
    return null;
  }
  try {
    const snapshot = await getDoc(doc(db, "nicks", nick));
    if (snapshot.exists() && typeof snapshot.data().uid === "string") {
      return snapshot.data().uid;
    }
  } catch (error) {
    // Falls through to the not-found message.
  }
  printLine(`Não encontrei ninguém com o @nick @${nick}.`);
  return null;
}

export const HELP_TEXT = [
  "Comandos do terminal de administração:",
  "  help — mostra esta lista",
  "  whoami — mostra a conta com sessão iniciada",
  "  status — conta, admin e premium",
  "  premium grant <uid|@nick> <starter|premium|plus> — atribui premium a uma conta",
  "  premium revoke <uid|@nick> — remove o premium de uma conta",
  "  premium show <uid|@nick> — mostra o premium de uma conta",
  "  reports — lista os reports da wiki (os mais recentes primeiro)",
  "  accesslog <uid|@nick> — lista os inícios de sessão de uma conta (os mais recentes primeiro)",
  "  warnings — lista os avisos de hack (os mais recentes primeiro)",
  "  punish <uid|@nick> <warn|suspend|ban> <motivo> — pune uma conta",
  "  unpunish <uid|@nick> — levanta a punição de uma conta",
  "  punishments [uid|@nick] — lista as punições",
  "  clear — limpa o terminal",
].join("\n");

// Every command this terminal understands, in help order. The
// app terminal imports runAdminCommand from here, so parity is
// structural; the test still pins this list against HELP_TEXT.
export const ADMIN_COMMANDS = [
  "help",
  "whoami",
  "status",
  "premium grant",
  "premium revoke",
  "premium show",
  "reports",
  "accesslog",
  "warnings",
  "punish",
  "unpunish",
  "punishments",
  "clear",
];

async function showPremium(uid) {
  try {
    const snapshot = await getDoc(doc(db, "premium", uid));
    if (!snapshot.exists()) {
      printLine(`Sem registo premium para ${displayUid(uid)}.`);
      return;
    }
    const grant = snapshot.data();
    const state = grant.active ? "ativo" : "inativo";
    let line = `Premium de ${displayUid(uid)}: ${PREMIUM_LABELS[grant.level] || grant.level}, ${state}`;
    if (grant.grantedAt) line += `, concedido em ${formatDate(grant.grantedAt)}`;
    printLine(line + ".");
  } catch (error) {
    printLine("Não foi possível consultar o premium. Verifica a sessão e as regras Firestore.");
  }
}


// Ordered RTDB query needs ".indexOn": "createdAt" in the rules;
// published rules lacked it and Firebase refused ("Index not
// defined"). Fall back to a plain admin-only read + client sort.
async function getAdminNode(node) {
  try {
    return await get(
      rtdbQuery(ref(rtdb, node), orderByChild("createdAt"), limitToLast(MAX_REPORTS))
    );
  } catch (error) {
    return get(ref(rtdb, node));
  }
}

async function listReports() {
  printLine("A carregar os reports…");
  try {
    const snapshot = await getAdminNode("reports");
    const data = snapshot.val();
    if (!data) {
      printLine("Ainda não há reports.");
      return;
    }
    const reports = Object.values(data)
      .filter((report) => report && typeof report.message === "string")
      .sort((a, b) =>
        String(b.createdAt || "").localeCompare(String(a.createdAt || ""))
      )
      .slice(0, MAX_REPORTS);
    if (reports.length === 0) {
      printLine("Ainda não há reports.");
      return;
    }
    printLine(`Reports da wiki (${reports.length}):`);
    for (const report of reports) {
      let message = report.message || "";
      if (message.length > MAX_REPORT_MESSAGE_SHOWN) {
        message = message.slice(0, MAX_REPORT_MESSAGE_SHOWN) + "…";
      }
      printLine(`${report.pageId || "—"} · ${report.email || "—"} · ${formatDate(report.createdAt)}`);
      printLine(`  ${message}`);
    }
  } catch (error) {
    printLine(
      "Não foi possível carregar os reports. Verifica as regras da Realtime Database no Console do Firebase."
    );
  }
}

async function listAccessLog(uid) {
  printLine("A carregar o registo de acessos…");
  try {
    const snapshot = await getDocs(
      query(
        collection(db, "users", uid, "accessLog"),
        orderBy("createdAt", "desc"),
        limit(MAX_ACCESS_LOG)
      )
    );
    if (snapshot.empty) {
      printLine(`Ainda não há inícios de sessão registados para ${displayUid(uid)}.`);
      return;
    }
    printLine(`Registo de acessos de ${displayUid(uid)} (${snapshot.size}):`);
    for (const entryDoc of snapshot.docs) {
      const entry = entryDoc.data();
      const device = (entry.deviceId || "—").slice(0, 12);
      printLine(`${formatDate(entry.createdAt)} · ${device} · ${entry.method || "—"} · ${entry.result || "—"}`);
    }
  } catch (error) {
    printLine(
      "Não foi possível carregar o registo de acessos. Só o dono da conta e o admin o podem ler — " +
        "se as regras Firestore ainda não foram publicadas, a leitura de outra conta falha."
    );
  }
}

const PUNISHMENT_TYPES = ["warn", "suspend", "ban"];
const PUNISHMENT_LABELS = {
  warn: "aviso",
  suspend: "suspensão",
  ban: "banimento",
};

async function listWarnings() {
  printLine("A carregar os avisos de hack…");
  try {
    const snapshot = await getAdminNode("hackWarnings");
    const data = snapshot.val();
    if (!data) {
      printLine("Ainda não há avisos de hack.");
      return;
    }
    const warnings = Object.values(data)
      .filter((warning) => warning && typeof warning.message === "string")
      .sort((a, b) =>
        String(b.createdAt || "").localeCompare(String(a.createdAt || ""))
      )
      .slice(0, MAX_REPORTS);
    if (warnings.length === 0) {
      printLine("Ainda não há avisos de hack.");
      return;
    }
    printLine(`Avisos de hack (${warnings.length}):`);
    for (const warning of warnings) {
      let message = warning.message || "";
      if (message.length > MAX_REPORT_MESSAGE_SHOWN) {
        message = message.slice(0, MAX_REPORT_MESSAGE_SHOWN) + "…";
      }
      printLine(`${warning.targetUid || "a minha conta"} · ${warning.email || "—"} · ${formatDate(warning.createdAt)}`);
      printLine(`  ${message}`);
    }
  } catch (error) {
    printLine(
      "Não foi possível carregar os avisos de hack. Verifica as regras da Realtime Database no Console do Firebase."
    );
  }
}

function isValidPunishmentReason(reason) {
  return (
    typeof reason === "string" &&
    reason.trim().length >= 3 &&
    reason.trim().length <= 500
  );
}

async function punishAccount(uid, type, reason) {
  try {
    await setDoc(doc(db, "punishments", uid), {
      type,
      reason: reason.trim(),
      issuedBy: currentUser.uid,
      issuedAt: serverTimestamp(),
      active: true,
    });
  } catch (error) {
    printLine("Não foi possível registar a punição. Verifica a sessão e as regras Firestore.");
    return;
  }
  if (type === "warn") {
    printLine(`Aviso registado para ${displayUid(uid)}.`);
    return;
  }
  if (type === "suspend") {
    printLine(`Conta ${displayUid(uid)} suspensa.`);
    return;
  }
  // Ban: revoke every device of the account, then remove premium.
  let revoked = 0;
  try {
    const devices = await getDocs(collection(db, "users", uid, "devices"));
    for (const deviceDoc of devices.docs) {
      try {
        await setDoc(deviceDoc.ref, { revoked: true }, { merge: true });
        revoked += 1;
      } catch (error) {
        // One device failing does not stop the others.
      }
    }
  } catch (error) {
    printLine("Não foi possível listar os dispositivos.");
  }
  let premiumRemoved = false;
  try {
    const snapshot = await getDoc(doc(db, "premium", uid));
    if (snapshot.exists()) {
      await deleteDoc(doc(db, "premium", uid));
      premiumRemoved = true;
    }
  } catch (error) {
    printLine("Não foi possível remover o premium.");
  }
  printLine(
    `Conta ${displayUid(uid)} banida. Dispositivos revogados: ${revoked}. Premium: ${premiumRemoved ? "removido." : "não havia registo."}`
  );
}

async function unpunishAccount(uid) {
  try {
    const snapshot = await getDoc(doc(db, "punishments", uid));
    if (!snapshot.exists()) {
      printLine(`Não havia punição para ${displayUid(uid)}.`);
      return;
    }
    await deleteDoc(doc(db, "punishments", uid));
    printLine(`Punição de ${displayUid(uid)} levantada.`);
  } catch (error) {
    printLine("Não foi possível levantar a punição. Verifica a sessão e as regras Firestore.");
  }
}

async function listPunishments(uid) {
  printLine("A carregar as punições…");
  try {
    let records = [];
    if (uid) {
      const snapshot = await getDoc(doc(db, "punishments", uid));
      if (snapshot.exists()) records = [{ uid, ...snapshot.data() }];
    } else {
      const snapshot = await getDocs(collection(db, "punishments"));
      records = snapshot.docs.map((entryDoc) => ({
        uid: entryDoc.id,
        ...entryDoc.data(),
      }));
      records.sort((a, b) => {
        const timeA = toDate(a.issuedAt);
        const timeB = toDate(b.issuedAt);
        return (timeB ? timeB.getTime() : 0) - (timeA ? timeA.getTime() : 0);
      });
      records = records.slice(0, 20);
    }
    if (records.length === 0) {
      printLine(uid ? `Não há punição para ${displayUid(uid)}.` : "Ainda não há punições.");
      return;
    }
    printLine(`Punições (${records.length}):`);
    for (const record of records) {
      const label = PUNISHMENT_LABELS[record.type] || record.type;
      const state = record.active ? "ativa" : "inativa";
      printLine(`${displayUid(record.uid)} · ${label} (${state}) · ${formatDate(record.issuedAt)}`);
      let reason = record.reason || "";
      if (reason.length > MAX_REPORT_MESSAGE_SHOWN) {
        reason = reason.slice(0, MAX_REPORT_MESSAGE_SHOWN) + "…";
      }
      printLine(`  ${reason}`);
    }
  } catch (error) {
    printLine("Não foi possível carregar as punições. Verifica a sessão e as regras Firestore.");
  }
}

async function runCommand(raw) {
  const text = raw.trim();
  if (!text) return;
  printLine(`> ${text}`);
  if (!isAdmin(currentUser)) {
    printLine("Este terminal é só para o administrador do C_A OS.");
    return;
  }
  const parts = text.split(/\s+/);
  const command = parts[0].toLowerCase();
  if (command === "help") {
    printLine(HELP_TEXT);
    return;
  }
  if (command === "clear") {
    if (activeClearLog) activeClearLog();
    else if (logEl) logEl.textContent = "";
    return;
  }
  if (command === "whoami") {
    printLine(`Conta: ${currentUser.email}`);
    printLine("Admin: sim");
    return;
  }
  if (command === "status") {
    printLine(`Conta: ${currentUser.email}`);
    printLine("Admin: sim");
    try {
      const snapshot = await getDoc(doc(db, "premium", currentUser.uid));
      if (!snapshot.exists()) {
        printLine("Premium: sem registo");
      } else {
        const grant = snapshot.data();
        printLine(`Premium: ${PREMIUM_LABELS[grant.level] || grant.level} (${grant.active ? "ativo" : "inativo"})`);
      }
    } catch (error) {
      printLine("Premium: por confirmar (sem ligação ao Firestore)");
    }
    return;
  }
  if (command === "premium") {
    const action = (parts[1] || "").toLowerCase();
    if (action === "grant") {
      const uid = await resolveUidArg(parts[2] || "");
      if (uid === null) return;
      const level = (parts[3] || "").toLowerCase();
      if (!isValidUid(uid)) {
        printLine("Usa o @nick da pessoa (ex.: @maria) ou o UID Firebase da conta.");
        return;
      }
      if (!PREMIUM_LEVELS.includes(level)) {
        printLine("Nível inválido. Usa starter, premium ou plus.");
        return;
      }
      try {
        await setDoc(doc(db, "premium", uid), {
          level,
          active: true,
          grantedBy: currentUser.uid,
          grantedAt: serverTimestamp(),
        });
        printLine(`Premium ${PREMIUM_LABELS[level]} atribuído a ${displayUid(uid)}.`);
      } catch (error) {
        printLine("Não foi possível atribuir premium. Verifica a sessão e as regras Firestore.");
      }
      return;
    }
    if (action === "revoke" || action === "show") {
      const uid = await resolveUidArg(parts[2] || "");
      if (uid === null) return;
      if (!isValidUid(uid)) {
        printLine("Usa o @nick da pessoa (ex.: @maria) ou o UID Firebase da conta.");
        return;
      }
      if (action === "show") {
        await showPremium(uid);
        return;
      }
      try {
        const snapshot = await getDoc(doc(db, "premium", uid));
        if (!snapshot.exists()) {
          printLine(`Não havia registo premium para ${displayUid(uid)}.`);
          return;
        }
        await deleteDoc(doc(db, "premium", uid));
        printLine(`Premium removido de ${displayUid(uid)}.`);
      } catch (error) {
        printLine("Não foi possível remover o premium. Verifica a sessão e as regras Firestore.");
      }
      return;
    }
    printLine("Uso: premium <grant|revoke|show> <uid|@nick> [nível]");
    return;
  }
  if (command === "reports") {
    await listReports();
    return;
  }
  if (command === "accesslog") {
    const uid = await resolveUidArg(parts[1] || "");
    if (uid === null) return;
    if (!isValidUid(uid)) {
      printLine("Usa o @nick da pessoa (ex.: @maria) ou o UID Firebase da conta.");
      return;
    }
    await listAccessLog(uid);
    return;
  }
  if (command === "warnings") {
    await listWarnings();
    return;
  }
  if (command === "punish") {
    const uid = await resolveUidArg(parts[1] || "");
    if (uid === null) return;
    const type = (parts[2] || "").toLowerCase();
    const reason = parts.slice(3).join(" ");
    if (!isValidUid(uid)) {
      printLine("Usa o @nick da pessoa (ex.: @maria) ou o UID Firebase da conta.");
      return;
    }
    if (!PUNISHMENT_TYPES.includes(type)) {
      printLine("Tipo inválido. Usa warn, suspend ou ban.");
      return;
    }
    if (!isValidPunishmentReason(reason)) {
      printLine("O motivo precisa de 3 a 500 caracteres.");
      return;
    }
    await punishAccount(uid, type, reason);
    return;
  }
  if (command === "unpunish") {
    const uid = await resolveUidArg(parts[1] || "");
    if (uid === null) return;
    if (!isValidUid(uid)) {
      printLine("Usa o @nick da pessoa (ex.: @maria) ou o UID Firebase da conta.");
      return;
    }
    await unpunishAccount(uid);
    return;
  }
  if (command === "punishments") {
    const uid = parts[1] ? await resolveUidArg(parts[1]) : "";
    if (uid === null) return;
    if (uid && !isValidUid(uid)) {
      printLine("Usa o @nick da pessoa (ex.: @maria) ou o UID Firebase da conta.");
      return;
    }
    await listPunishments(uid || null);
    return;
  }
  printLine("Comando desconhecido. Escreve help para ver os comandos.");
}

// Run one command in a caller-supplied context (the app
// terminal): its Firestore/RTDB handles, its signed-in user and
// its output sink. The admin check inside runCommand and the
// Firestore/RTDB rules are the enforcement — hiding the tab in
// the app is only presentation.
export async function runAdminCommand(raw, context) {
  const previous = { db, rtdb, currentUser, activePrintLine, activeClearLog };
  db = context.db;
  rtdb = context.rtdb;
  currentUser = context.user;
  activePrintLine = context.printLine;
  activeClearLog = context.clearLog || null;
  try {
    await runCommand(raw);
  } finally {
    db = previous.db;
    rtdb = previous.rtdb;
    currentUser = previous.currentUser;
    activePrintLine = previous.activePrintLine;
    activeClearLog = previous.activeClearLog;
  }
}

// Site page wiring (admin.html only): when this module is
// imported by the app, none of these elements exist and
// nothing here runs.
if (terminalEl || unavailableEl) onAuthStateChanged(auth, (user) => {
  currentUser = user;
  const admin = isAdmin(user);
  if (terminalEl) terminalEl.hidden = !admin;
  if (unavailableEl) unavailableEl.hidden = admin;
  if (!admin) {
    if (logEl) logEl.textContent = "";
    if (statusEl) statusEl.textContent = "";
    const input = $("admin-terminal-input");
    if (input) input.value = "";
  }
  if (admin) {
    if (statusEl) statusEl.textContent = `Sessão iniciada como ${user.email}.`;
    printLine("Terminal de administração — escreve help para ver os comandos.");
  }
});

const form = $("admin-terminal-form");
if (form) {
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const input = $("admin-terminal-input");
    if (!input) return;
    const value = input.value;
    input.value = "";
    void runCommand(value);
  });
}
