// C_A Shield website: account, devices, security status, linked
// accounts (USC / Pixlet) and Premium for C_A OS.
// Firebase Web SDK v10+ via the official CDN (Auth + Firestore only).
// The Firebase project config lives in ./firebase-config.js, which is
// committed: its values are public web-app identifiers already published
// in cao_atrevido_os/firebase_config.json (security is enforced by Auth
// + Firestore rules, not by hiding them), and Netlify needs the file in
// the repo to deploy the site.
// The USC and Pixlet configs live in ./usc-config.js and
// ./pixlet-config.js, copied from those sites' own served code: they
// are the same kind of public web identifiers, used only so the user
// can sign in to their USC / Pixlet account here and prove they own it.
// This site never shows, stores or logs passwords.
//
// The 15 App Store apps below are the packages published in the public
// ca-os-appstore repository. Their repository links are not written here:
// each apps grid in the pages carries the repository address in a
// data-repo attribute, and this script only appends the app id to it.
// The Mojang lookup address and the avatar address are not written
// here either: they live in data attributes on #linked-accounts in
// conta.html. That keeps every web address in this file on the
// Firebase CDN.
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
  addDoc,
  collection,
  collectionGroup,
  deleteDoc,
  doc,
  getDoc,
  getDocs,
  getFirestore,
  limit,
  onSnapshot,
  orderBy,
  query,
  serverTimestamp,
  setDoc,
  updateDoc,
} from "https://www.gstatic.com/firebasejs/10.12.0/firebase-firestore.js";
import firebaseConfig from "./firebase-config.js";
import uscConfig from "./usc-config.js";
import pixletConfig from "./pixlet-config.js";

const MIN_PASSWORD_LENGTH = 12;

// The admin account (Miguel) holds the highest elevation: Premium
// Plus. The UID is an identifier, not a secret — the Firestore rules
// name it openly too. It is used here only for display.
const ADMIN_UID = "MMfPDwIF21Y7ikGsvHZ43meDVOI2";

// Premium tiers, weakest to strongest. Linking is free and earned:
// 1 verified link gives Starter, 2 verified links give Premium;
// Premium Plus comes from an admin grant (or being the admin).
const TIER_RANK = { none: 0, starter: 1, premium: 2, plus: 3 };
const TIER_LABEL = {
  none: "Sem Premium",
  starter: "Premium Starter",
  premium: "Premium",
  plus: "Premium Plus",
};
const TIER_DETAIL = {
  none: "Liga a tua conta USC ou Pixlet em baixo para ganhares premium.",
  starter: "Premium Starter: selo Premium e acesso antecipado às novas aplicações da Loja.",
  premium: "Premium: tudo do Starter, mais aplicações só para Premium e temas extra no C_A OS quando existirem.",
  plus: "Premium Plus: tudo do Premium, mais acesso em primeiro lugar às novidades do C_A OS.",
};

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

// Secondary Firebase apps, one per linked account. Signing in to one
// proves the user owns that account; the session is closed again right
// after the link is read.
const uscApp = initializeApp(uscConfig, "usc");
const uscAuth = getAuth(uscApp);
const uscDb = getFirestore(uscApp);
const pixletApp = initializeApp(pixletConfig, "pixlet");
const pixletAuth = getAuth(pixletApp);
const pixletDb = getFirestore(pixletApp);

const $ = (id) => document.getElementById(id);
// This script runs on every page; most elements exist only on
// conta.html, so every lookup below is guarded before use.
const authSection = $("auth-section");
const appSection = $("app");
const statusEl = $("app-status");
const authErrorEl = $("auth-error");
const linkedSection = $("linked-accounts");

let currentUser = null;
let devices = [];
let deviceFilter = "";
let unsubscribeDevices = null;
let unsubscribeLoginApprovals = null;
let unsubscribeLinked = null;
let linkedAccounts = { usc: null, pixlet: null };
let premiumGrant = null;

function on(id, event, handler) {
  const element = $(id);
  if (element) element.addEventListener(event, handler);
}

function showError(element, message) {
  if (!element) return;
  element.textContent = message;
  element.hidden = false;
}

function clearError(element) {
  if (!element) return;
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
  const emailEl = $("account-email");
  if (!emailEl) return;
  emailEl.textContent = user.email || "—";
  $("account-uid").textContent = user.uid;
  $("account-created").textContent = formatDate(user.metadata.creationTime);
  $("account-last-signin").textContent = formatDate(user.metadata.lastSignInTime);
}

// ---------- Remote install ----------
// A signed-in user can queue an install on the site; the OS picks it
// up after login and during sync (users/{uid}/pendingInstalls/{appId}),
// installs the app through the existing App Store path, and deletes
// the request when it succeeds (or marks it failed). The buttons only
// exist while signed in — without a session the page just explains
// how to install from inside the OS.
let pendingInstalls = {};
let unsubscribePendingInstalls = null;

function renderAllAppGrids() {
  for (const grid of document.querySelectorAll(".apps-grid")) {
    renderApps(grid);
  }
}

function watchPendingInstalls(user) {
  if (unsubscribePendingInstalls) unsubscribePendingInstalls();
  unsubscribePendingInstalls = null;
  pendingInstalls = {};
  if (!user) {
    renderAllAppGrids();
    return;
  }
  unsubscribePendingInstalls = onSnapshot(
    collection(db, "users", user.uid, "pendingInstalls"),
    (snapshot) => {
      pendingInstalls = {};
      snapshot.forEach((docSnap) => {
        pendingInstalls[docSnap.id] = docSnap.data();
      });
      renderAllAppGrids();
    },
    () => {
      pendingInstalls = {};
      renderAllAppGrids();
    }
  );
}

async function requestRemoteInstall(appId, button) {
  if (!currentUser) return;
  if (button) button.disabled = true;
  try {
    await setDoc(doc(db, "users", currentUser.uid, "pendingInstalls", appId), {
      appId,
      requestedAt: serverTimestamp(),
      status: "pending",
    });
  } catch (error) {
    if (button) button.disabled = false;
    const statusEl = document.querySelector(
      `[data-remote-status="${appId}"]`
    );
    if (statusEl) {
      statusEl.textContent = "Não foi possível pedir a instalação. Tenta novamente.";
    }
  }
}

async function dismissPendingInstall(appId) {
  if (!currentUser) return;
  try {
    await deleteDoc(doc(db, "users", currentUser.uid, "pendingInstalls", appId));
  } catch (error) {
    // The snapshot keeps showing it; the user can try again.
  }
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

    if (currentUser) {
      const pending = pendingInstalls[appInfo.id];
      if (pending && pending.status === "pending") {
        const status = document.createElement("p");
        status.className = "app-remote-status";
        status.dataset.remoteStatus = appInfo.id;
        status.textContent =
          "A instalar no teu C_A OS… aparece quando o sistema arrancar ou sincronizar.";
        card.appendChild(status);
      } else if (pending && pending.status === "failed") {
        const status = document.createElement("p");
        status.className = "app-remote-status";
        status.dataset.remoteStatus = appInfo.id;
        status.textContent =
          "A instalação falhou" +
          (pending.error ? ": " + pending.error : ".");
        card.appendChild(status);
        const retry = document.createElement("button");
        retry.className = "button";
        retry.type = "button";
        retry.textContent = "Tentar novamente";
        retry.addEventListener("click", () =>
          void requestRemoteInstall(appInfo.id, retry)
        );
        card.appendChild(retry);
        const dismiss = document.createElement("button");
        dismiss.className = "button button-ghost";
        dismiss.type = "button";
        dismiss.textContent = "Descartar";
        dismiss.addEventListener("click", () =>
          void dismissPendingInstall(appInfo.id)
        );
        card.appendChild(dismiss);
      } else {
        const installButton = document.createElement("button");
        installButton.className = "button button-primary";
        installButton.type = "button";
        installButton.textContent = "Instalar no meu C_A OS";
        installButton.addEventListener("click", () =>
          void requestRemoteInstall(appInfo.id, installButton)
        );
        card.appendChild(installButton);
        const status = document.createElement("p");
        status.className = "app-remote-status";
        status.dataset.remoteStatus = appInfo.id;
        card.appendChild(status);
      }
    }

    container.appendChild(card);
  }
}

function renderDevices() {
  const list = $("devices-list");
  if (!list) return;
  list.innerHTML = "";
  const emptyEl = $("devices-empty");
  if (emptyEl) emptyEl.hidden = devices.length !== 0;
  const query = deviceFilter.trim().toLowerCase();
  const visible = devices.filter((device) => {
    if (!query) return true;
    return (
      (device.name || "").toLowerCase().includes(query) ||
      device.id.toLowerCase().includes(query)
    );
  });
  const noMatchEl = $("devices-no-match");
  if (noMatchEl) {
    noMatchEl.hidden = devices.length === 0 || visible.length !== 0;
  }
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
  const boundEl = $("shield-bound");
  if (!boundEl) return;
  const revoked = devices.filter((device) => device.revoked);
  boundEl.textContent = devices.length > 0 ? "sim" : "não";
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
  if (!checklist) return;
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

// ---------- Linked accounts (USC / Pixlet, verified sign-in) ----------

function setLinkBadge(statusEl, linked) {
  if (!statusEl) return;
  statusEl.innerHTML = "";
  const badge = document.createElement("span");
  badge.className = "badge" + (linked ? " badge-verified" : "");
  badge.textContent = linked ? "Ligado — verificado" : "Não ligado";
  statusEl.appendChild(badge);
}

// The Minecraft avatar is display only: it shows the name from the
// verified USC profile. It never proves the name belongs to the user.
async function enrichUscAvatar(minecraftName) {
  const avatarEl = $("usc-avatar");
  if (!avatarEl || !linkedSection || !minecraftName) return;
  try {
    const response = await fetch(
      `${linkedSection.dataset.mojangApi}${encodeURIComponent(minecraftName)}`,
    );
    if (!response.ok) return;
    const profile = await response.json();
    if (profile && profile.id) {
      avatarEl.src = `${linkedSection.dataset.avatarBase}${profile.id}`;
      avatarEl.hidden = false;
    }
  } catch (error) {
    // No avatar without network: the name itself is still shown.
  }
}

function renderLinkedAccounts() {
  if (!linkedSection) return;
  const usc = linkedAccounts.usc;
  setLinkBadge($("usc-status"), Boolean(usc));
  const uscDetails = $("usc-details");
  if (uscDetails) uscDetails.hidden = !usc;
  const uscForm = $("usc-link-form");
  if (uscForm) uscForm.hidden = Boolean(usc);
  const uscUnlink = $("usc-unlink-button");
  if (uscUnlink) uscUnlink.hidden = !usc;
  if (usc) {
    const nameEl = $("usc-minecraft-name");
    if (nameEl) nameEl.textContent = usc.minecraftName || "(sem nome Minecraft no perfil USC)";
    const metaEl = $("usc-meta");
    if (metaEl) {
      metaEl.textContent =
        `${usc.email} · ligado ${formatDate(toDate(usc.linkedAt))}`;
    }
    if (usc.minecraftName) void enrichUscAvatar(usc.minecraftName);
  } else {
    const avatarEl = $("usc-avatar");
    if (avatarEl) avatarEl.hidden = true;
  }

  const pixlet = linkedAccounts.pixlet;
  setLinkBadge($("pixlet-status"), Boolean(pixlet));
  const pixletDetails = $("pixlet-details");
  if (pixletDetails) pixletDetails.hidden = !pixlet;
  const pixletForm = $("pixlet-link-form");
  if (pixletForm) pixletForm.hidden = Boolean(pixlet);
  const pixletUnlink = $("pixlet-unlink-button");
  if (pixletUnlink) pixletUnlink.hidden = !pixlet;
  if (pixlet) {
    const emailEl = $("pixlet-email");
    if (emailEl) emailEl.textContent = pixlet.email || "—";
    const metaEl = $("pixlet-meta");
    if (metaEl) {
      const premiumText =
        pixlet.premiumUntil && pixlet.premiumUntil > Date.now()
          ? `Premium Pixlet ativo até ${formatDate(new Date(pixlet.premiumUntil))}`
          : "Sem premium Pixlet ativo";
      metaEl.textContent =
        `${pixlet.points ?? 0} pontos · ${premiumText} · ligado ${formatDate(toDate(pixlet.linkedAt))}`;
    }
  }
}

// Premium display only: the tier shown here is a badge. Enforced
// premium lives in the admin-only premium/{uid} records (see
// firestore.rules) — never in a field the user can write.
function currentPremiumTier() {
  if (currentUser && currentUser.uid === ADMIN_UID) return "plus";
  if (premiumGrant && premiumGrant.active && TIER_RANK[premiumGrant.level] !== undefined) {
    return premiumGrant.level;
  }
  let tier = "none";
  const verifiedCount = (linkedAccounts.usc ? 1 : 0) + (linkedAccounts.pixlet ? 1 : 0);
  if (verifiedCount === 1) tier = "starter";
  if (verifiedCount >= 2) tier = "premium";
  // An active Pixlet premium also counts toward C_A Premium.
  const pixlet = linkedAccounts.pixlet;
  if (pixlet && pixlet.premiumUntil && pixlet.premiumUntil > Date.now()) {
    if (TIER_RANK[tier] < TIER_RANK.premium) tier = "premium";
  }
  return tier;
}

function renderPremium() {
  const levelEl = $("premium-level");
  if (!levelEl) return;
  const tier = currentPremiumTier();
  levelEl.textContent =
    tier === "plus" && currentUser && currentUser.uid === ADMIN_UID
      ? "Premium Plus · Admin"
      : TIER_LABEL[tier];
  const detailEl = $("premium-detail");
  if (detailEl) {
    detailEl.textContent =
      tier === "plus" && currentUser && currentUser.uid === ADMIN_UID
        ? "Conta do Miguel (admin): Premium Plus, a elevação máxima."
        : TIER_DETAIL[tier];
  }
}

async function refreshPremiumGrant() {
  premiumGrant = null;
  if (!currentUser) {
    renderPremium();
    return;
  }
  try {
    const snapshot = await getDoc(doc(db, "premium", currentUser.uid));
    premiumGrant =
      snapshot.exists() && snapshot.data().active ? snapshot.data() : null;
  } catch (error) {
    premiumGrant = null;
  }
  renderPremium();
}

function watchLinkedAccounts(user) {
  if (unsubscribeLinked) unsubscribeLinked();
  const linkedRef = collection(db, "users", user.uid, "linkedAccounts");
  unsubscribeLinked = onSnapshot(
    linkedRef,
    (snapshot) => {
      linkedAccounts = { usc: null, pixlet: null };
      for (const docSnapshot of snapshot.docs) {
        if (docSnapshot.id === "usc" || docSnapshot.id === "pixlet") {
          linkedAccounts[docSnapshot.id] = {
            ...docSnapshot.data(),
          };
        }
      }
      renderLinkedAccounts();
      renderPremium();
    },
    () => {
      linkedAccounts = { usc: null, pixlet: null };
      renderLinkedAccounts();
      renderPremium();
    },
  );
}

// Sign in to the other project inside this page: a successful sign-in
// proves the user owns that account. The profile is read, the verified
// link is saved under the C_A account, and the other session is closed.
async function linkAccount(provider) {
  const errorEl = $(`${provider}-link-error`);
  clearError(errorEl);
  const email = $(`${provider}-link-email`).value.trim();
  const password = $(`${provider}-link-password`).value;
  try {
    if (provider === "usc") {
      const credential = await signInWithEmailAndPassword(uscAuth, email, password);
      let minecraftName = null;
      try {
        const profile = await getDoc(doc(uscDb, "profiles", credential.user.uid));
        if (profile.exists()) minecraftName = profile.data().minecraftName || null;
      } catch (error) {
        minecraftName = null;
      } finally {
        await signOut(uscAuth);
      }
      await setDoc(doc(db, "users", currentUser.uid, "linkedAccounts", "usc"), {
        uid: credential.user.uid,
        email: credential.user.email || email,
        minecraftName,
        verified: true,
        linkedAt: serverTimestamp(),
      });
    } else {
      const credential = await signInWithEmailAndPassword(pixletAuth, email, password);
      let points = 0;
      let premiumUntil = null;
      try {
        const profile = await getDoc(doc(pixletDb, "users", credential.user.uid));
        if (profile.exists()) {
          points = profile.data().points ?? 0;
          premiumUntil = profile.data().premiumUntil ?? null;
        }
      } catch (error) {
        points = 0;
        premiumUntil = null;
      } finally {
        await signOut(pixletAuth);
      }
      await setDoc(doc(db, "users", currentUser.uid, "linkedAccounts", "pixlet"), {
        uid: credential.user.uid,
        email: credential.user.email || email,
        points,
        premiumUntil,
        verified: true,
        linkedAt: serverTimestamp(),
      });
    }
    await refreshPremiumGrant();
  } catch (error) {
    showError(errorEl, `Não foi possível ligar a conta: ${error.message}`);
  }
}

async function unlinkAccount(provider) {
  if (!currentUser) return;
  const errorEl = $(`${provider}-link-error`);
  clearError(errorEl);
  try {
    await deleteDoc(doc(db, "users", currentUser.uid, "linkedAccounts", provider));
    await refreshPremiumGrant();
  } catch (error) {
    showError(errorEl, `Não foi possível desligar a conta: ${error.message}`);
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

on("devices-filter", "input", (event) => {
  deviceFilter = event.target.value;
  renderDevices();
});

on("signin-form", "submit", async (event) => {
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

on("signup-form", "submit", async (event) => {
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

on("password-form", "submit", async (event) => {
  event.preventDefault();
  const messageEl = $("password-message");
  if (!messageEl) return;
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

on("usc-link-form", "submit", (event) => {
  event.preventDefault();
  void linkAccount("usc");
});

on("pixlet-link-form", "submit", (event) => {
  event.preventDefault();
  void linkAccount("pixlet");
});

on("usc-unlink-button", "click", () => void unlinkAccount("usc"));
on("pixlet-unlink-button", "click", () => void unlinkAccount("pixlet"));

on("signout-button", "click", async () => {
  await signOut(auth);
});

for (const button of document.querySelectorAll(".tab-button")) {
  button.addEventListener("click", () => switchTab(button.dataset.tab));
}

// The admin terminal link in the navigation is only shown to the
// admin UID; everyone else never sees it. The terminal page itself
// also refuses non-admins, and the Firestore rules enforce it.
function updateAdminNav(user) {
  const link = $("nav-admin-terminal");
  if (link) link.hidden = !(user && user.uid === ADMIN_UID);
}

onAuthStateChanged(auth, (user) => {
  currentUser = user;
  updateAdminNav(user);
  if (authSection) authSection.hidden = Boolean(user);
  if (appSection) appSection.hidden = !user;
  if (!user) {
    if (unsubscribeDevices) unsubscribeDevices();
    unsubscribeDevices = null;
    if (unsubscribeLinked) unsubscribeLinked();
    unsubscribeLinked = null;
    devices = [];
    linkedAccounts = { usc: null, pixlet: null };
    premiumGrant = null;
    if (statusEl) statusEl.textContent = "";
    const adminReports = $("admin-reports");
    if (adminReports) adminReports.hidden = true;
    const adminWarnings = $("admin-warnings");
    if (adminWarnings) adminWarnings.hidden = true;
    const punishmentNotice = $("punishment-notice");
    if (punishmentNotice) punishmentNotice.hidden = true;
    const accessLogSection = $("access-log");
    if (accessLogSection) accessLogSection.hidden = true;
    if (unsubscribeLoginApprovals) unsubscribeLoginApprovals();
    unsubscribeLoginApprovals = null;
    const loginApprovalsSection = $("login-approvals");
    if (loginApprovalsSection) loginApprovalsSection.hidden = true;
    updateWikiReportForm();
    watchPendingInstalls(null);
    renderLinkedAccounts();
    renderPremium();
    return;
  }
  if (appSection) {
    renderAccount(user);
    watchDevices(user);
    watchLinkedAccounts(user);
    void refreshPremiumGrant();
    if (statusEl) statusEl.textContent = `Sessão iniciada como ${user.email}.`;
  }
  updateWikiReportForm();
  void loadAdminReports();
  void loadAdminWarnings();
  void loadAccessLog();
  void loadLoginApprovalSetting();
  void loadPunishmentNotice();
  watchLoginApprovals(user);
  watchPendingInstalls(user);
});

// ---------- Wiki ----------
// The wiki is shared with the C_A OS app: this page fetches the same
// wiki.json the OS downloads, so both show the same pages. Only the
// site owner (Miguel) can add or change wiki pages — the JSON lives in
// the repository, and there is no public wiki editor on this site.
let wikiPages = [];
let wikiCurrentId = null;

function wikiPageMatches(page, query) {
  const needle = query.trim().toLowerCase();
  if (!needle) return true;
  const haystack = [
    page.title,
    page.summary,
    page.body,
    (page.tags || []).join(" "),
  ]
    .join(" ")
    .toLowerCase();
  return haystack.includes(needle);
}

function renderWikiList(query) {
  const listEl = $("wiki-list");
  if (!listEl) return;
  listEl.innerHTML = "";
  const visible = wikiPages.filter((page) => wikiPageMatches(page, query));
  if (visible.length === 0) {
    const item = document.createElement("li");
    item.textContent = "Nenhuma página corresponde à procura.";
    listEl.append(item);
    return;
  }
  for (const page of visible) {
    const item = document.createElement("li");
    const link = document.createElement("a");
    link.href = `wiki.html?page=${encodeURIComponent(page.id)}`;
    link.textContent = page.title;
    link.addEventListener("click", (event) => {
      event.preventDefault();
      showWikiPage(page.id);
      window.history.replaceState(null, "", link.href);
    });
    const summary = document.createElement("p");
    summary.className = "wiki-summary";
    summary.textContent = page.summary;
    item.append(link, summary);
    if (page.tags && page.tags.length > 0) {
      const tags = document.createElement("p");
      tags.className = "wiki-tags";
      tags.textContent = page.tags.join(" · ");
      item.append(tags);
    }
    listEl.append(item);
  }
}

function showWikiPage(pageId) {
  const page = wikiPages.find((item) => item.id === pageId);
  const detailEl = $("wiki-detail");
  if (!detailEl) return;
  if (!page) {
    detailEl.hidden = true;
    wikiCurrentId = null;
    return;
  }
  wikiCurrentId = page.id;
  const titleEl = $("wiki-detail-title");
  const metaEl = $("wiki-detail-meta");
  const bodyEl = $("wiki-detail-body");
  if (titleEl) titleEl.textContent = page.title;
  if (metaEl) {
    metaEl.textContent = `Atualizada em ${page.updated} · ${
      page.kind === "erro" ? "Erro" : "Guia"
    }`;
  }
  if (bodyEl) bodyEl.textContent = page.body;
  detailEl.hidden = false;
  updateWikiReportForm();
}

function updateWikiReportForm() {
  const form = $("wiki-report-form");
  const signinNote = $("wiki-report-signin");
  if (!form || !signinNote) return;
  const signedIn = Boolean(currentUser);
  form.hidden = !signedIn;
  signinNote.hidden = signedIn;
}

async function loadWiki() {
  const listEl = $("wiki-list");
  if (!listEl) return;
  const errorEl = $("wiki-error");
  try {
    const response = await fetch("wiki.json");
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const payload = await response.json();
    if (!payload || !Array.isArray(payload.pages)) {
      throw new Error("formato inválido");
    }
    wikiPages = payload.pages.filter(
      (page) =>
        page &&
        typeof page.id === "string" &&
        typeof page.title === "string" &&
        typeof page.summary === "string" &&
        typeof page.body === "string"
    );
    if (wikiPages.length === 0) throw new Error("sem páginas");
    renderWikiList("");
    const requested = new URLSearchParams(window.location.search).get("page");
    if (requested) showWikiPage(requested);
  } catch (error) {
    showError(errorEl, "Não foi possível carregar a wiki. Tenta recarregar a página.");
  }
}

// Reports: a signed-in user reports a problem on the wiki page they
// are reading. The report is written under their own document area
// (users/{uid}/reports/{reportId}), so it fits the current own-document
// rules, and it is validated by the draft rules before it is stored.
async function submitWikiReport(event) {
  event.preventDefault();
  const messageEl = $("report-message");
  const statusEl = $("wiki-report-status");
  if (!messageEl || !statusEl) return;
  if (!currentUser) {
    statusEl.textContent = "Entra na tua conta para enviares o report.";
    return;
  }
  if (!wikiCurrentId) {
    statusEl.textContent = "Escolhe primeiro uma página da wiki.";
    return;
  }
  const message = messageEl.value.trim();
  if (message.length < 10 || message.length > 1000) {
    statusEl.textContent = "O report precisa de 10 a 1000 caracteres.";
    return;
  }
  statusEl.textContent = "A enviar…";
  try {
    await addDoc(collection(db, "users", currentUser.uid, "reports"), {
      pageId: wikiCurrentId,
      message,
      email: currentUser.email,
      createdAt: serverTimestamp(),
    });
    messageEl.value = "";
    statusEl.textContent = "Report enviado. Obrigado!";
  } catch (error) {
    statusEl.textContent = "Não foi possível enviar o report. Tenta novamente.";
  }
}

// Admin-only reports view (conta.html): the admin reads reports from
// every user through a collection-group query. The draft Firestore
// rules allow the admin to read users/{uid}/reports; until they are
// published, this list is not enforced. The query needs a
// collection-group index on "reports", created once in the Firebase
// Console — the first run's error message carries the link to create it.
async function loadAdminReports() {
  const section = $("admin-reports");
  if (!section || !currentUser || currentUser.uid !== ADMIN_UID) return;
  section.hidden = false;
  const listEl = $("admin-reports-list");
  const statusEl = $("admin-reports-status");
  if (!listEl || !statusEl) return;
  statusEl.textContent = "A carregar…";
  try {
    const snapshot = await getDocs(
      query(
        collectionGroup(db, "reports"),
        orderBy("createdAt", "desc"),
        limit(50)
      )
    );
    listEl.innerHTML = "";
    if (snapshot.empty) {
      statusEl.textContent = "Ainda não há reports.";
      return;
    }
    for (const reportDoc of snapshot.docs) {
      const report = reportDoc.data();
      const item = document.createElement("li");
      item.className = "report-item";
      const header = document.createElement("p");
      header.textContent = `${report.pageId || "—"} · ${report.email || "—"} · ${formatDate(toDate(report.createdAt))}`;
      const body = document.createElement("p");
      body.textContent = report.message || "";
      item.append(header, body);
      listEl.append(item);
    }
    statusEl.textContent = `${snapshot.size} report(s).`;
  } catch (error) {
    statusEl.textContent =
      "Não foi possível carregar os reports. Se o erro falar de um índice em falta, cria o índice de grupo de coleções «reports» no Console do Firebase.";
  }
}

// The signed-in user's own access log (conta.html, tab Conta): the
// OS writes one entry per successful sign-in to
// users/{uid}/accessLog, and the owner reads it back here, newest
// first. Only the owner (and the admin, via the admin terminal) can
// read a log; until the draft rules are published, the read may fail
// and the section says so honestly.
async function loadAccessLog() {
  const section = $("access-log");
  if (!section || !currentUser) return;
  section.hidden = false;
  const listEl = $("access-log-list");
  const statusEl = $("access-log-status");
  if (!listEl || !statusEl) return;
  statusEl.textContent = "A carregar…";
  try {
    const snapshot = await getDocs(
      query(
        collection(db, "users", currentUser.uid, "accessLog"),
        orderBy("createdAt", "desc"),
        limit(20)
      )
    );
    listEl.innerHTML = "";
    if (snapshot.empty) {
      statusEl.textContent = "Ainda não há inícios de sessão registados.";
      return;
    }
    for (const entryDoc of snapshot.docs) {
      const entry = entryDoc.data();
      const device = (entry.deviceId || "—").slice(0, 12);
      const item = document.createElement("li");
      item.textContent = `${formatDate(toDate(entry.createdAt))} · ${device} · ${entry.method || "—"} · ${entry.result || "—"}`;
      listEl.append(item);
    }
    statusEl.textContent = `${snapshot.size} início(s) de sessão registado(s).`;
  } catch (error) {
    statusEl.textContent =
      "Não foi possível carregar o registo de acessos. Se as regras Firestore ainda não foram publicadas, publica-as no Console do Firebase.";
  }
}

// Login approval (notification centre, conta.html): the per-user
// 2FA setting and the pending sign-in requests. The setting lives
// in users/{uid}/settings/security (loginApproval bool); the OS
// reads it after the password sign-in and, when it is on, waits
// for the user to approve the request here. Only the owner reads
// or writes their own setting and requests — not even the admin.
async function loadLoginApprovalSetting() {
  const section = $("login-approvals");
  if (!section || !currentUser) return;
  section.hidden = false;
  const toggle = $("login-approval-toggle");
  const statusEl = $("login-approval-status");
  if (!toggle || !statusEl) return;
  try {
    const snapshot = await getDoc(
      doc(db, "users", currentUser.uid, "settings", "security")
    );
    toggle.checked = Boolean(
      snapshot.exists() && snapshot.data().loginApproval === true
    );
    statusEl.textContent = toggle.checked
      ? "Aprovação ligada: cada início de sessão precisa da tua aprovação aqui."
      : "Aprovação desligada: o início de sessão funciona como antes.";
  } catch (error) {
    statusEl.textContent =
      "Não foi possível ler a definição de aprovação. Se as regras Firestore ainda não foram publicadas, publica-as no Console do Firebase.";
  }
}

async function setLoginApprovalSetting(enabled) {
  const statusEl = $("login-approval-status");
  if (!currentUser) return;
  try {
    await setDoc(doc(db, "users", currentUser.uid, "settings", "security"), {
      loginApproval: enabled,
      updatedAt: serverTimestamp(),
    });
    if (statusEl) {
      statusEl.textContent = enabled
        ? "Aprovação ligada: cada início de sessão precisa da tua aprovação aqui."
        : "Aprovação desligada: o início de sessão funciona como antes.";
    }
  } catch (error) {
    if (statusEl) {
      statusEl.textContent =
        "Não foi possível guardar a definição. Tenta novamente.";
    }
    const toggle = $("login-approval-toggle");
    if (toggle) toggle.checked = !enabled;
  }
}

function watchLoginApprovals(user) {
  if (unsubscribeLoginApprovals) unsubscribeLoginApprovals();
  const section = $("login-approvals");
  if (!section) return;
  section.hidden = false;
  const listEl = $("login-approvals-list");
  const historyEl = $("login-approvals-history");
  const statusEl = $("login-approvals-status");
  if (!listEl || !historyEl || !statusEl) return;
  unsubscribeLoginApprovals = onSnapshot(
    query(
      collection(db, "users", user.uid, "loginApprovals"),
      orderBy("createdAt", "desc"),
      limit(20)
    ),
    (snapshot) => {
      listEl.innerHTML = "";
      historyEl.innerHTML = "";
      const pending = [];
      const decided = [];
      for (const entryDoc of snapshot.docs) {
        const entry = { id: entryDoc.id, ...entryDoc.data() };
        if (entry.status === "pending") pending.push(entry);
        else decided.push(entry);
      }
      if (pending.length === 0) {
        statusEl.textContent = "Nenhum pedido pendente.";
      } else {
        statusEl.textContent = `${pending.length} pedido(s) pendente(s).`;
      }
      for (const entry of pending) {
        const item = document.createElement("li");
        const text = document.createElement("p");
        text.textContent = `${entry.deviceName || entry.deviceId || "—"} · ${formatDate(toDate(entry.createdAt))}`;
        const approve = document.createElement("button");
        approve.type = "button";
        approve.className = "button button-primary";
        approve.textContent = "Aprovar";
        approve.addEventListener("click", () => decideLoginApproval(entry.id, "approved"));
        const deny = document.createElement("button");
        deny.type = "button";
        deny.className = "button";
        deny.textContent = "Recusar";
        deny.addEventListener("click", () => decideLoginApproval(entry.id, "denied"));
        item.append(text, approve, deny);
        listEl.append(item);
      }
      for (const entry of decided) {
        const item = document.createElement("li");
        const label = entry.status === "approved" ? "Aprovado" : "Recusado";
        item.textContent = `${label} · ${entry.deviceName || entry.deviceId || "—"} · ${formatDate(toDate(entry.decidedAt || entry.createdAt))}`;
        historyEl.append(item);
      }
    },
    (error) => {
      statusEl.textContent =
        "Não foi possível carregar os pedidos. Se as regras Firestore ainda não foram publicadas, publica-as no Console do Firebase.";
    }
  );
}

async function decideLoginApproval(requestId, status) {
  const statusEl = $("login-approvals-status");
  if (!currentUser) return;
  try {
    await updateDoc(
      doc(db, "users", currentUser.uid, "loginApprovals", requestId),
      { status, decidedAt: serverTimestamp() }
    );
  } catch (error) {
    if (statusEl) {
      statusEl.textContent =
        "Não foi possível registar a decisão. Tenta novamente.";
    }
  }
}

on("login-approval-toggle", "change", (event) => {
  void setLoginApprovalSetting(event.target.checked);
});

// Hack warnings: a signed-in user sends a warning about their own
// account (or another account's UID) to the admin. The warning is
// written under the reporter's own document area
// (users/{uid}/hackWarnings/{warningId}), validated by the draft
// rules; the admin reads every user's warnings.
function isValidUid(value) {
  return (
    typeof value === "string" &&
    value.length >= 1 &&
    value.length <= 128 &&
    /^[A-Za-z0-9_-]+$/.test(value)
  );
}

async function submitHackWarning(event) {
  event.preventDefault();
  const messageEl = $("hack-warning-message");
  const targetEl = $("hack-warning-target-uid");
  const statusEl = $("hack-warning-status");
  if (!messageEl || !statusEl) return;
  if (!currentUser) {
    statusEl.textContent = "Entra na tua conta para enviares o aviso.";
    return;
  }
  const message = messageEl.value.trim();
  if (message.length < 10 || message.length > 1000) {
    statusEl.textContent = "O aviso precisa de 10 a 1000 caracteres.";
    return;
  }
  const targetUid = targetEl ? targetEl.value.trim() : "";
  if (targetUid && !isValidUid(targetUid)) {
    statusEl.textContent =
      "O UID da conta tem de ter 1 a 128 caracteres (letras, números, hífen ou sublinhado).";
    return;
  }
  statusEl.textContent = "A enviar…";
  try {
    await addDoc(collection(db, "users", currentUser.uid, "hackWarnings"), {
      targetUid,
      message,
      email: currentUser.email,
      createdAt: serverTimestamp(),
    });
    messageEl.value = "";
    if (targetEl) targetEl.value = "";
    statusEl.textContent = "Aviso enviado. Obrigado!";
  } catch (error) {
    statusEl.textContent = "Não foi possível enviar o aviso. Tenta novamente.";
  }
}

// Admin-only hack-warnings view (conta.html): the admin reads
// warnings from every user through a collection-group query. The
// query needs a collection-group index on "hackWarnings", created
// once in the Firebase Console — the first run's error message
// carries the link to create it.
async function loadAdminWarnings() {
  const section = $("admin-warnings");
  if (!section || !currentUser || currentUser.uid !== ADMIN_UID) return;
  section.hidden = false;
  const listEl = $("admin-warnings-list");
  const statusEl = $("admin-warnings-status");
  if (!listEl || !statusEl) return;
  statusEl.textContent = "A carregar…";
  try {
    const snapshot = await getDocs(
      query(
        collectionGroup(db, "hackWarnings"),
        orderBy("createdAt", "desc"),
        limit(50)
      )
    );
    listEl.innerHTML = "";
    if (snapshot.empty) {
      statusEl.textContent = "Ainda não há avisos de hack.";
      return;
    }
    for (const warningDoc of snapshot.docs) {
      const warning = warningDoc.data();
      const item = document.createElement("li");
      item.className = "report-item";
      const header = document.createElement("p");
      header.textContent = `${warning.targetUid || "a minha conta"} · ${warning.email || "—"} · ${formatDate(toDate(warning.createdAt))}`;
      const body = document.createElement("p");
      body.textContent = warning.message || "";
      item.append(header, body);
      listEl.append(item);
    }
    statusEl.textContent = `${snapshot.size} aviso(s).`;
  } catch (error) {
    statusEl.textContent =
      "Não foi possível carregar os avisos de hack. Se o erro falar de um índice em falta, cria o índice de grupo de coleções «hackWarnings» no Console do Firebase.";
  }
}

// Punishment notice (conta.html): the signed-in user sees their own
// active punishment, with the reason — punishments are never secret
// from the punished account. The site cannot block Firebase Auth
// sign-in itself: only the OS refuses a suspended account, at login
// and mid-session. A warning never blocks anything.
async function loadPunishmentNotice() {
  const section = $("punishment-notice");
  if (!section || !currentUser) return;
  const textEl = $("punishment-notice-text");
  if (!textEl) return;
  try {
    const snapshot = await getDoc(doc(db, "punishments", currentUser.uid));
    if (!snapshot.exists()) return;
    const record = snapshot.data();
    if (!record.active) return;
    const labels = { warn: "aviso", suspend: "suspensão", ban: "banimento" };
    const label = labels[record.type] || record.type;
    section.hidden = false;
    if (record.type === "warn") {
      textEl.textContent = `Tens um ${label} do administrador: ${record.reason || ""}`;
    } else if (record.type === "suspend") {
      textEl.textContent = `A tua conta está suspensa: ${record.reason || ""} Não podes entrar no C_A OS até o admin levantar a suspensão.`;
    } else {
      textEl.textContent = `A tua conta está banida: ${record.reason || ""} Não podes entrar no C_A OS, os teus dispositivos foram revogados e o premium foi removido.`;
    }
  } catch (error) {
    // No punishment notice when the record cannot be read; the OS
    // is the real gate for OS sign-in.
  }
}

on("hack-warning-form", "submit", submitHackWarning);

on("wiki-search", "input", (event) => renderWikiList(event.target.value));
on("wiki-report-form", "submit", submitWikiReport);
loadWiki();

// Download page: the button copies the install commands (sparse
// checkout of the OS folder only) to the clipboard. The commands are
// also shown on the page, so a failed copy still leaves them visible.
on("download-button", "click", async () => {
  const codeEl = $("download-commands");
  const statusEl = $("download-status");
  if (!codeEl) return;
  const commands = codeEl.textContent.trim();
  try {
    await navigator.clipboard.writeText(commands);
    if (statusEl) statusEl.textContent = "Comandos copiados. Cola-os no PowerShell (ou no terminal).";
  } catch (error) {
    if (statusEl) {
      statusEl.textContent = "Não foi possível copiar automaticamente — copia os comandos do bloco abaixo.";
    }
  }
});

// The public pages show the same App Store catalogue without sign-in.
renderAllAppGrids();
renderLinkedAccounts();
renderPremium();
