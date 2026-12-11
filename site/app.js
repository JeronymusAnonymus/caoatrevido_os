// C_A Shield website: account, devices and security status for C_A OS.
// Firebase Web SDK v10+ via the official CDN (Auth + Firestore only).
// The Firebase project config lives in ./firebase-config.js, which is
// committed: its values are public web-app identifiers already published
// in firebase_config.json at the repo root (security is enforced by Auth
// + Firestore rules, not by hiding them), and Netlify needs the file in
// the repo to deploy the site.
// This site never shows, stores or logs passwords.
//
// The 15 App Store apps below are the packages published in the public
// ca-os-appstore repository. Their repository links are not written here:
// each apps grid in index.html carries the repository address in a
// data-repo attribute, and this script only appends the app id to it.
// That keeps every web address in this file on the Firebase CDN.
import { initializeApp } from "https://www.gstatic.com/firebasejs/10.12.0/firebase-app.js";
import {
  EmailAuthProvider,
  createUserWithEmailAndPassword,
  getAuth,
  onAuthStateChanged,
  reauthenticateWithCredential,
  signInWithEmailAndPassword,
  signOut,
  updatePassword,
} from "https://www.gstatic.com/firebasejs/10.12.0/firebase-auth.js";
import {
  collection,
  deleteDoc,
  doc,
  getFirestore,
  onSnapshot,
  updateDoc,
} from "https://www.gstatic.com/firebasejs/10.12.0/firebase-firestore.js";
import firebaseConfig from "./firebase-config.js";

const MIN_PASSWORD_LENGTH = 12;

// The 15 apps published in the C_A OS App Store. The descriptions match
// the catalog in the repository README.
const STORE_APPS = [
  { id: "codepode", name: "CodePode", description: "Editor de texto e código do espaço de trabalho C_A. Edita ficheiros, não executa código." },
  { id: "calculator", name: "Calculadora", description: "Calculadora com sintaxe aritmética restrita." },
  { id: "games", name: "Jogos", description: "Jogos offline incluídos no C_A OS." },
  { id: "calendar", name: "Calendário", description: "Calendário para veres os teus dias." },
  { id: "tasks", name: "Tarefas", description: "Lista de tarefas guardada localmente." },
  { id: "timer", name: "Temporizador", description: "Temporizador simples com contagem decrescente." },
  { id: "stopwatch", name: "Cronómetro", description: "Cronómetro para medires o tempo." },
  { id: "converter", name: "Conversor", description: "Conversor de unidades." },
  { id: "colors", name: "Cores", description: "Paleta de cores para explorares e copiares." },
  { id: "text_stats", name: "Estatísticas de texto", description: "Conta palavras, caracteres e linhas de um texto." },
  { id: "random", name: "Aleatório", description: "Gera números aleatórios." },
  { id: "system", name: "Sistema", description: "Informações sobre o sistema onde o C_A OS corre." },
  { id: "images", name: "Imagens", description: "Visualizador de imagens." },
  { id: "pomodoro", name: "Pomodoro", description: "Temporizador Pomodoro para sessões de foco." },
  { id: "paixel", name: "PAixel", description: "Assistente de chat PAixel AI, aberto no navegador." },
];

const app = initializeApp(firebaseConfig);
const auth = getAuth(app);
const db = getFirestore(app);

const $ = (id) => document.getElementById(id);
const landingSection = $("landing");
const authSection = $("auth-section");
const appSection = $("app");
const statusEl = $("app-status");
const authErrorEl = $("auth-error");
const enterButton = $("enter-button");

let currentUser = null;
let devices = [];
let deviceFilter = "";
let unsubscribeDevices = null;

function showError(element, message) {
  element.textContent = message;
  element.hidden = false;
}

function clearError(element) {
  element.textContent = "";
  element.hidden = true;
}

function formatDate(value) {
  if (!value) return "—";
  const date = value instanceof Date ? value : new Date(value);
  return Number.isNaN(date.getTime()) ? "—" : date.toLocaleString();
}

function toDate(value) {
  if (!value) return null;
  if (value instanceof Date) return value;
  if (typeof value.toDate === "function") return value.toDate();
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? null : date;
}

function deviceLastSeen(device) {
  return formatDate(toDate(device.lastSeen));
}

// Relative time in Portuguese, e.g. "há 2 horas" or "agora mesmo".
function formatRelativeTime(value) {
  const date = toDate(value);
  if (!date) return "—";
  const seconds = Math.max(0, Math.floor((Date.now() - date.getTime()) / 1000));
  if (seconds < 60) return "agora mesmo";
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) {
    return minutes === 1 ? "há 1 minuto" : `há ${minutes} minutos`;
  }
  const hours = Math.floor(minutes / 60);
  if (hours < 24) {
    return hours === 1 ? "há 1 hora" : `há ${hours} horas`;
  }
  const days = Math.floor(hours / 24);
  if (days < 30) {
    return days === 1 ? "há 1 dia" : `há ${days} dias`;
  }
  return formatDate(date);
}

function switchTab(name) {
  for (const button of document.querySelectorAll(".tab-button")) {
    button.classList.toggle("active", button.dataset.tab === name);
  }
  for (const section of document.querySelectorAll(".tab")) {
    section.hidden = section.id !== `tab-${name}`;
  }
}

function renderAccount(user) {
  $("account-email").textContent = user.email || "—";
  $("account-uid").textContent = user.uid;
  $("account-created").textContent = formatDate(user.metadata.creationTime);
  $("account-last-signin").textContent = formatDate(user.metadata.lastSignInTime);
}

function renderApps(container) {
  if (!container) return;
  container.innerHTML = "";
  const repoBase = container.dataset.repo || "";
  for (const appInfo of STORE_APPS) {
    const card = document.createElement("article");
    card.className = "app-card";

    const icon = document.createElement("span");
    icon.className = "app-icon";
    icon.setAttribute("aria-hidden", "true");
    icon.textContent = appInfo.name.slice(0, 2).toUpperCase();
    card.appendChild(icon);

    const title = document.createElement("h3");
    title.textContent = appInfo.name;
    card.appendChild(title);

    const description = document.createElement("p");
    description.textContent = appInfo.description;
    card.appendChild(description);

    const install = document.createElement("p");
    install.className = "app-install";
    const installCode = document.createElement("code");
    installCode.textContent = `appstore install ${appInfo.id}`;
    install.appendChild(installCode);
    card.appendChild(install);

    if (repoBase) {
      const link = document.createElement("a");
      link.href = `${repoBase}/${appInfo.id}`;
      link.textContent = "Ver no repositório";
      card.appendChild(link);
    }

    container.appendChild(card);
  }
}

function renderDevices() {
  const list = $("devices-list");
  list.innerHTML = "";
  $("devices-empty").hidden = devices.length !== 0;
  const query = deviceFilter.trim().toLowerCase();
  const visible = devices.filter((device) => {
    if (!query) return true;
    return (
      (device.name || "").toLowerCase().includes(query) ||
      device.id.toLowerCase().includes(query)
    );
  });
  $("devices-no-match").hidden =
    devices.length === 0 || visible.length !== 0;
  for (const device of visible) {
    const item = document.createElement("li");
    item.className = "device" + (device.revoked ? " revoked" : "");

    const header = document.createElement("div");
    header.className = "device-header";
    const name = document.createElement("strong");
    name.textContent = device.name || device.id;
    header.appendChild(name);
    if (device.revoked) {
      const badge = document.createElement("span");
      badge.className = "badge badge-revoked";
      badge.textContent = "Revogado";
      header.appendChild(badge);
    }
    item.appendChild(header);

    const details = document.createElement("p");
    details.textContent =
      `Última atividade: ${formatRelativeTime(device.lastSeen)} · ` +
      `Ativado: ${device.activated ? "sim" : "não"} · ` +
      `Versão do SO: ${device.osVersion || "—"}`;
    details.title = `Última atividade: ${deviceLastSeen(device)}`;
    item.appendChild(details);

    const renameInput = document.createElement("input");
    renameInput.type = "text";
    renameInput.value = device.name || "";
    renameInput.setAttribute("aria-label", "Nome do dispositivo");
    item.appendChild(renameInput);

    const renameButton = document.createElement("button");
    renameButton.type = "button";
    renameButton.textContent = "Renomear";
    renameButton.addEventListener("click", async () => {
      const newName = renameInput.value.trim();
      if (!newName) return;
      try {
        await updateDoc(device.ref, { name: newName });
      } catch (error) {
        showError($("devices-error"), `Não foi possível renomear: ${error.message}`);
      }
    });
    item.appendChild(renameButton);

    const revokeButton = document.createElement("button");
    revokeButton.type = "button";
    revokeButton.textContent = device.revoked ? "Des-revogar" : "Revogar";
    revokeButton.addEventListener("click", async () => {
      try {
        await updateDoc(device.ref, { revoked: !device.revoked });
      } catch (error) {
        showError($("devices-error"), `Não foi possível mudar a revogação: ${error.message}`);
      }
    });
    item.appendChild(revokeButton);

    const removeButton = document.createElement("button");
    removeButton.type = "button";
    removeButton.textContent = "Remover";
    removeButton.addEventListener("click", async () => {
      if (!window.confirm(`Remover o dispositivo "${device.name || device.id}"?`)) return;
      try {
        await deleteDoc(device.ref);
      } catch (error) {
        showError($("devices-error"), `Não foi possível remover: ${error.message}`);
      }
    });
    item.appendChild(removeButton);

    list.appendChild(item);
  }
  renderShield();
}

function renderShield() {
  const revoked = devices.filter((device) => device.revoked);
  $("shield-bound").textContent = devices.length > 0 ? "sim" : "não";
  $("shield-count").textContent = String(devices.length);
  $("shield-revoked").textContent = String(revoked.length);
  $("shield-summary").textContent =
    devices.length === 0
      ? "Nenhum dispositivo associado a esta conta. Entra no C_A OS para registar um."
      : revoked.length > 0
        ? `${revoked.length} dispositivo(s) revogado(s): não conseguem iniciar sessão no C_A OS até serem des-revogados.`
        : "Todos os dispositivos associados podem iniciar sessão.";
  const list = $("shield-revoked-list");
  list.innerHTML = "";
  for (const device of revoked) {
    const item = document.createElement("li");
    item.textContent = device.name || device.id;
    list.appendChild(item);
  }
  renderShieldChecklist(revoked.length);
}

function renderShieldChecklist(revokedCount) {
  const checklist = $("shield-checklist");
  checklist.innerHTML = "";
  const items = [
    {
      ok: true,
      text: "Palavra-passe com pelo menos 12 caracteres — o C_A OS e este site exigem-na ao criar a conta.",
    },
    {
      ok: devices.length > 0,
      text:
        devices.length === 0
          ? "Nenhum dispositivo associado ainda — entra no C_A OS para registar o primeiro."
          : `${devices.length} dispositivo(s) associado(s) a esta conta.`,
    },
    {
      ok: revokedCount === 0,
      text:
        revokedCount === 0
          ? "Nenhum dispositivo revogado."
          : `${revokedCount} dispositivo(s) revogado(s) — não conseguem iniciar sessão até serem des-revogados.`,
    },
    {
      ok: true,
      text: "Só tu geres os teus dispositivos: cada conta só vê os seus, e revogar nunca apaga a conta.",
    },
  ];
  for (const entry of items) {
    const item = document.createElement("li");
    item.className = entry.ok ? "check-ok" : "check-warn";
    const mark = document.createElement("span");
    mark.className = "check-mark";
    mark.setAttribute("aria-hidden", "true");
    mark.textContent = entry.ok ? "✓" : "!";
    item.appendChild(mark);
    const text = document.createElement("span");
    text.textContent = entry.text;
    item.appendChild(text);
    checklist.appendChild(item);
  }
}

function watchDevices(user) {
  if (unsubscribeDevices) unsubscribeDevices();
  const devicesRef = collection(db, "users", user.uid, "devices");
  unsubscribeDevices = onSnapshot(
    devicesRef,
    (snapshot) => {
      clearError($("devices-error"));
      devices = snapshot.docs.map((docSnapshot) => ({
        id: docSnapshot.id,
        ref: docSnapshot.ref,
        ...docSnapshot.data(),
      }));
      renderDevices();
    },
    (error) => {
      showError($("devices-error"), `Não foi possível ler os dispositivos: ${error.message}`);
    },
  );
}

function scrollToAuth() {
  authSection.scrollIntoView({ behavior: "smooth", block: "start" });
  $("signin-email").focus({ preventScroll: true });
}

if (enterButton) enterButton.addEventListener("click", scrollToAuth);
const heroEnterButton = $("hero-enter-button");
if (heroEnterButton) heroEnterButton.addEventListener("click", scrollToAuth);

$("devices-filter").addEventListener("input", (event) => {
  deviceFilter = event.target.value;
  renderDevices();
});

$("signin-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  clearError(authErrorEl);
  try {
    await signInWithEmailAndPassword(
      auth,
      $("signin-email").value.trim(),
      $("signin-password").value,
    );
  } catch (error) {
    showError(authErrorEl, `Início de sessão falhou: ${error.message}`);
  }
});

$("signup-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  clearError(authErrorEl);
  const password = $("signup-password").value;
  if (password.length < MIN_PASSWORD_LENGTH) {
    showError(authErrorEl, `A palavra-passe precisa de ter pelo menos ${MIN_PASSWORD_LENGTH} caracteres.`);
    return;
  }
  if (password !== $("signup-password-confirm").value) {
    showError(authErrorEl, "As palavras-passe não coincidem.");
    return;
  }
  try {
    await createUserWithEmailAndPassword(auth, $("signup-email").value.trim(), password);
  } catch (error) {
    showError(authErrorEl, `Criação de conta falhou: ${error.message}`);
  }
});

$("password-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const messageEl = $("password-message");
  const newPassword = $("password-new").value;
  if (newPassword.length < MIN_PASSWORD_LENGTH) {
    messageEl.textContent = `A nova palavra-passe precisa de ter pelo menos ${MIN_PASSWORD_LENGTH} caracteres.`;
    return;
  }
  if (newPassword !== $("password-new-confirm").value) {
    messageEl.textContent = "As palavras-passe não coincidem.";
    return;
  }
  try {
    const credential = EmailAuthProvider.credential(
      currentUser.email,
      $("password-current").value,
    );
    await reauthenticateWithCredential(currentUser, credential);
    await updatePassword(currentUser, newPassword);
    messageEl.textContent = "Palavra-passe alterada.";
    event.target.reset();
  } catch (error) {
    messageEl.textContent = `Não foi possível mudar a palavra-passe: ${error.message}`;
  }
});

$("signout-button").addEventListener("click", async () => {
  await signOut(auth);
});

for (const button of document.querySelectorAll(".tab-button")) {
  button.addEventListener("click", () => switchTab(button.dataset.tab));
}

onAuthStateChanged(auth, (user) => {
  currentUser = user;
  landingSection.hidden = Boolean(user);
  authSection.hidden = Boolean(user);
  appSection.hidden = !user;
  if (enterButton) enterButton.hidden = Boolean(user);
  if (!user) {
    if (unsubscribeDevices) unsubscribeDevices();
    unsubscribeDevices = null;
    devices = [];
    statusEl.textContent = "";
    return;
  }
  renderAccount(user);
  renderApps($("apps-list"));
  watchDevices(user);
  statusEl.textContent = `Sessão iniciada como ${user.email}.`;
});

// The public landing shows the same App Store catalogue without sign-in.
renderApps($("landing-apps-grid"));
