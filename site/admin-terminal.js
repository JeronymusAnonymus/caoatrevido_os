// Remote admin terminal: the same command language as the OS
// `admin` commands, running in the browser with the admin's own
// Firebase session. Only the admin UID may use it — everyone else
// sees a plain "not available" message. The Firestore rules refuse
// premium writes and reports reads from anyone else, so this page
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
  collectionGroup,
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
import firebaseConfig from "./firebase-config.js";

// The admin account (Miguel). A UID is an identifier, not a secret —
// the Firestore rules name it openly too (adminUid()). It is used
// here only to decide whether this terminal may run.
const ADMIN_UID = "MMfPDwIF21Y7ikGsvHZ43meDVOI2";

const PREMIUM_LEVELS = ["starter", "premium", "plus"];
const PREMIUM_LABELS = {
  starter: "Premium Starter",
  premium: "Premium",
  plus: "Premium Plus",
};
const MAX_REPORTS = 20;
const MAX_REPORT_MESSAGE_SHOWN = 200;

// app.js already initialises the default app on this page; reuse it
// instead of initialising twice.
const app = getApps().length ? getApp() : initializeApp(firebaseConfig);
const auth = getAuth(app);
const db = getFirestore(app);

const $ = (id) => document.getElementById(id);
const logEl = $("admin-terminal-log");
const terminalEl = $("admin-terminal");
const unavailableEl = $("admin-terminal-unavailable");
const statusEl = $("admin-terminal-status");

let currentUser = null;

function printLine(text) {
  if (!logEl) return;
  const line = document.createElement("div");
  line.textContent = text;
  logEl.append(line);
  logEl.scrollTop = logEl.scrollHeight;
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

const HELP_TEXT = [
  "Comandos do terminal de administração:",
  "  help — mostra esta lista",
  "  whoami — mostra a conta com sessão iniciada",
  "  status — conta, admin e premium",
  "  premium grant <uid> <starter|premium|plus> — atribui premium a uma conta",
  "  premium revoke <uid> — remove o premium de uma conta",
  "  premium show <uid> — mostra o premium de uma conta",
  "  reports — lista os reports da wiki (os mais recentes primeiro)",
  "  clear — limpa o terminal",
].join("\n");

async function showPremium(uid) {
  try {
    const snapshot = await getDoc(doc(db, "premium", uid));
    if (!snapshot.exists()) {
      printLine(`Sem registo premium para ${uid}.`);
      return;
    }
    const grant = snapshot.data();
    const state = grant.active ? "ativo" : "inativo";
    let line = `Premium de ${uid}: ${PREMIUM_LABELS[grant.level] || grant.level}, ${state}`;
    if (grant.grantedAt) line += `, concedido em ${formatDate(grant.grantedAt)}`;
    printLine(line + ".");
  } catch (error) {
    printLine("Não foi possível consultar o premium. Verifica a sessão e as regras Firestore.");
  }
}

async function listReports() {
  printLine("A carregar os reports…");
  try {
    const snapshot = await getDocs(
      query(
        collectionGroup(db, "reports"),
        orderBy("createdAt", "desc"),
        limit(MAX_REPORTS)
      )
    );
    if (snapshot.empty) {
      printLine("Ainda não há reports.");
      return;
    }
    printLine(`Reports da wiki (${snapshot.size}):`);
    for (const reportDoc of snapshot.docs) {
      const report = reportDoc.data();
      let message = report.message || "";
      if (message.length > MAX_REPORT_MESSAGE_SHOWN) {
        message = message.slice(0, MAX_REPORT_MESSAGE_SHOWN) + "…";
      }
      printLine(`${report.pageId || "—"} · ${report.email || "—"} · ${formatDate(report.createdAt)}`);
      printLine(`  ${message}`);
    }
  } catch (error) {
    printLine(
      "Não foi possível carregar os reports. Se o erro falar de um índice em falta, " +
        "cria o índice de grupo de coleções «reports» no Console do Firebase."
    );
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
    if (logEl) logEl.textContent = "";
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
      const uid = parts[2] || "";
      const level = (parts[3] || "").toLowerCase();
      if (!isValidUid(uid)) {
        printLine("UID inválido. Usa o UID Firebase da conta (1 a 128 caracteres, letras, números, hífen ou sublinhado).");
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
        printLine(`Premium ${PREMIUM_LABELS[level]} atribuído a ${uid}.`);
      } catch (error) {
        printLine("Não foi possível atribuir premium. Verifica a sessão e as regras Firestore.");
      }
      return;
    }
    if (action === "revoke" || action === "show") {
      const uid = parts[2] || "";
      if (!isValidUid(uid)) {
        printLine("UID inválido. Usa o UID Firebase da conta (1 a 128 caracteres, letras, números, hífen ou sublinhado).");
        return;
      }
      if (action === "show") {
        await showPremium(uid);
        return;
      }
      try {
        const snapshot = await getDoc(doc(db, "premium", uid));
        if (!snapshot.exists()) {
          printLine(`Não havia registo premium para ${uid}.`);
          return;
        }
        await deleteDoc(doc(db, "premium", uid));
        printLine(`Premium removido de ${uid}.`);
      } catch (error) {
        printLine("Não foi possível remover o premium. Verifica a sessão e as regras Firestore.");
      }
      return;
    }
    printLine("Uso: premium <grant|revoke|show> <uid> [nível]");
    return;
  }
  if (command === "reports") {
    await listReports();
    return;
  }
  printLine("Comando desconhecido. Escreve help para ver os comandos.");
}

onAuthStateChanged(auth, (user) => {
  currentUser = user;
  const admin = isAdmin(user);
  if (terminalEl) terminalEl.hidden = !admin;
  if (unavailableEl) unavailableEl.hidden = admin;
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
