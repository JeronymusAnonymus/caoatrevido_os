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
  collection,
  deleteDoc,
  doc,
  getDoc,
  getFirestore,
  onSnapshot,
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

onAuthStateChanged(auth, (user) => {
  currentUser = user;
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
});

// The public pages show the same App Store catalogue without sign-in.
for (const grid of document.querySelectorAll(".apps-grid")) {
  renderApps(grid);
}
renderLinkedAccounts();
renderPremium();
