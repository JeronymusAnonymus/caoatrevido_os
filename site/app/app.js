// C_A OS app (PWA): conta, amigos, aplicações, perfil e C_A Shield
// numa app instalável, separada do site caoos.
// Firebase Web SDK v10+ via the official CDN (Auth + Firestore only).
// The Firebase project config is imported from ../firebase-config.js
// (the same committed public web identifiers the site uses; security
// is enforced by Auth + Firestore rules, not by hiding them) and the
// premium tier logic from ../premium.js, so the tier is computed
// exactly like the site, the OS and the rules. No config values are
// copied into this file, and every web address here stays on the
// Firebase CDN, like site/app.js. This app never shows, stores or
// logs passwords, and user data is only ever written with textContent.
import { initializeApp } from "https://www.gstatic.com/firebasejs/10.12.0/firebase-app.js";
import {
  getAuth,
  onAuthStateChanged,
  signInWithEmailAndPassword,
  signOut,
} from "https://www.gstatic.com/firebasejs/10.12.0/firebase-auth.js";
import {
  collection,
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
  where,
} from "https://www.gstatic.com/firebasejs/10.12.0/firebase-firestore.js";
import firebaseConfig from "../firebase-config.js";
import {
  computeTier,
  PALETTE,
  DEFAULT_ACCENT_KEY,
  isValidAccentKey,
  isValidNick,
  nickCandidates,
  sanitizeNickBase,
} from "../premium.js";

// The admin account (Miguel) holds the highest elevation: Premium
// Plus. The UID is an identifier, not a secret — the Firestore rules
// name it openly too. It is used here only for display and for the
// tier written to the profile, exactly like site/app.js.
const ADMIN_UID = "MMfPDwIF21Y7ikGsvHZ43meDVOI2";

const TIER_LABEL = {
  free: "Sem Premium",
  starter: "Premium Starter",
  premium: "Premium",
  plus: "Premium Plus",
};
const TIER_DETAIL = {
  free: "Liga as tuas contas USC e Pixlet no site: uma conta ligada dá Premium Starter (perfil com nome e bio), as duas dão Premium (cor de destaque, nome colorido com selo Premium e o jogo pedra-papel-tesoura no terminal).",
  starter: "Premium Starter: perfil com nome e bio. Liga também a outra conta no site para Premium: cor de destaque, nome colorido com selo Premium e o jogo pedra-papel-tesoura.",
  premium: "Premium: tudo do Starter, mais cor de destaque à tua escolha, nome colorido com selo Premium e o jogo pedra-papel-tesoura no terminal.",
  plus: "Premium Plus: tudo do Premium — cor de destaque à tua escolha, nome colorido com selo Premium e o jogo pedra-papel-tesoura no terminal.",
};

// The 19 apps published in the C_A OS App Store — the same catalogue
// as STORE_APPS in site/app.js (a test fails if the ids diverge).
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
  { id: "memory", name: "Jogo da memória", description: "Encontra os pares de cartas iguais." },
  { id: "passwords", name: "Palavras-passe", description: "Gera palavras-passe fortes e mede a força delas." },
  { id: "morse", name: "Código Morse", description: "Traduz texto para código Morse e vice-versa." },
  { id: "snake", name: "Cobra", description: "O clássico jogo da cobra no ambiente de trabalho." },
];

const app = initializeApp(firebaseConfig);
const auth = getAuth(app);
const db = getFirestore(app);

const $ = (id) => document.getElementById(id);

let currentUser = null;
let devices = [];
let friendships = [];
let linkedAccounts = { usc: null, pixlet: null };
let premiumGrant = null;
let userProfile = null;
let selectedAccentKey = DEFAULT_ACCENT_KEY;
let pendingInstalls = {};
let installedApps = {};
let unsubscribers = [];
// Friends' profiles, cached by UID (profile doc or null), like the site.
const friendProfiles = new Map();
// Login-approval / security-alert arrivals: the first snapshot
// only seeds the seen ids (requests already waiting when the app
// opens are shown by the badge, not announced again); a pending
// request or alert whose id was not seen is a new arrival and
// gets the banner, the badge pulse and — when push is not
// active — a local notification.
let seenApprovalIds = null;
let seenAlertIds = null;
let pendingApprovalCount = 0;
let securityAlertCount = 0;
// True once this phone has a live push subscription saved in
// settings/push: arrivals then ring through the push event, so
// the local-notification fallback stays quiet (no doubles).
let pushNotificationsActive = false;
let alertBannerTimer = null;

// ---------- Small helpers (mirroring site/app.js) ----------

function toDate(value) {
  if (!value) return null;
  if (value instanceof Date) return value;
  if (typeof value.toDate === "function") return value.toDate();
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? null : date;
}

function formatDate(value) {
  const date = toDate(value);
  return date ? date.toLocaleString() : "—";
}

// Relative time in Portuguese, e.g. "há 2 horas" or "agora mesmo".
function formatRelativeTime(value) {
  const date = toDate(value);
  if (!date) return "—";
  const seconds = Math.max(0, Math.floor((Date.now() - date.getTime()) / 1000));
  if (seconds < 60) return "agora mesmo";
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return minutes === 1 ? "há 1 minuto" : `há ${minutes} minutos`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return hours === 1 ? "há 1 hora" : `há ${hours} horas`;
  const days = Math.floor(hours / 24);
  if (days < 30) return days === 1 ? "há 1 dia" : `há ${days} dias`;
  return formatDate(date);
}

function isValidUid(value) {
  return (
    typeof value === "string" &&
    value.length >= 1 &&
    value.length <= 128 &&
    /^[A-Za-z0-9_-]+$/.test(value)
  );
}

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function button(label, className, onClick) {
  const node = el("button", className, label);
  node.type = "button";
  node.addEventListener("click", onClick);
  return node;
}

// ---------- Premium tier / profile ----------

function currentPremiumTier() {
  return computeTier({
    isAdmin: Boolean(currentUser && currentUser.uid === ADMIN_UID),
    grant: premiumGrant,
    // Only verified links count, exactly like computedTier() in the
    // Firestore rules (isVerifiedLink checks verified == true).
    verifiedLinks:
      (linkedAccounts.usc && linkedAccounts.usc.verified === true ? 1 : 0) +
      (linkedAccounts.pixlet && linkedAccounts.pixlet.verified === true ? 1 : 0),
  });
}

function profileBadgeText(tier) {
  if (tier === "plus") return "★ Premium Plus";
  if (tier === "premium") return "★ Premium";
  return "";
}

function profileAccentHex(profile) {
  if (!profile) return null;
  if (profile.tier !== "premium" && profile.tier !== "plus") return null;
  return isValidAccentKey(profile.accentColor)
    ? PALETTE[profile.accentColor]
    : null;
}

function applyAccent() {
  // The accent color is a Premium/Plus perk: paint the app with the
  // profile color, or fall back to the C_A orange.
  const hex = profileAccentHex(userProfile);
  if (hex) {
    document.documentElement.style.setProperty("--accent", hex);
  } else {
    document.documentElement.style.removeProperty("--accent");
  }
}

function displayName() {
  if (userProfile && userProfile.displayName) return userProfile.displayName;
  return (currentUser && currentUser.email || "").split("@")[0] || "utilizador";
}

// The profile document is users/{uid}/profile/main: the old
// users/{uid}/profile path has an odd number of segments, never
// named a document, and profile saves always failed. The @nick is
// given by the site (and by this app, the same way): generated
// from the display name or email, uniquified with a suffix,
// claimed in the nicks/{nick} registry and saved on the profile.
async function loadProfile() {
  userProfile = null;
  selectedAccentKey = DEFAULT_ACCENT_KEY;
  if (!currentUser) return;
  try {
    const snapshot = await getDoc(
      doc(db, "users", currentUser.uid, "profile", "main")
    );
    if (snapshot.exists()) {
      const data = snapshot.data();
      if (
        typeof data.displayName === "string" &&
        data.displayName.length >= 1 &&
        data.displayName.length <= 30 &&
        typeof data.bio === "string" &&
        data.bio.length <= 200 &&
        isValidAccentKey(data.accentColor) &&
        ["free", "starter", "premium", "plus"].includes(data.tier) &&
        (data.nick === undefined ||
          data.nick === "" ||
          isValidNick(data.nick))
      ) {
        userProfile = { nick: "", ...data };
        selectedAccentKey = data.accentColor;
      }
    }
  } catch (error) {
    userProfile = null;
  }
  void ensureOwnNick();
}

// Claim one exact @nick. True when the claim landed (or the nick
// is already ours); false when somebody else has it. Claiming is
// create-only in the registry — the rules refuse an update, and
// creating over an existing document counts as an update — so a
// taken nick can never be stolen.
async function claimNick(nick) {
  const existing = await getDoc(doc(db, "nicks", nick));
  if (existing.exists()) {
    return existing.data().uid === currentUser.uid;
  }
  try {
    await setDoc(doc(db, "nicks", nick), {
      uid: currentUser.uid,
      createdAt: serverTimestamp(),
    });
    return true;
  } catch (error) {
    return false;
  }
}

// Resolve an @nick to its owner's UID, or null when nobody has it.
async function resolveNick(nick) {
  try {
    const snapshot = await getDoc(doc(db, "nicks", nick));
    if (snapshot.exists() && typeof snapshot.data().uid === "string") {
      return snapshot.data().uid;
    }
  } catch (error) {
    return null;
  }
  return null;
}

async function ensureOwnNick() {
  if (!currentUser) return;
  if (userProfile && isValidNick(userProfile.nick)) return;
  const name = displayName();
  const bio = (userProfile && userProfile.bio) || "";
  const accentColor =
    (userProfile && userProfile.accentColor) || DEFAULT_ACCENT_KEY;
  const tier = currentPremiumTier();
  try {
    for (const candidate of nickCandidates(sanitizeNickBase(name))) {
      if (!(await claimNick(candidate))) continue;
      await setDoc(doc(db, "users", currentUser.uid, "profile", "main"), {
        displayName: name.slice(0, 30),
        bio,
        accentColor,
        tier,
        nick: candidate,
      });
      userProfile = {
        displayName: name.slice(0, 30),
        bio,
        accentColor,
        tier,
        nick: candidate,
      };
      selectedAccentKey = accentColor;
      renderProfile();
      applyAccent();
      return;
    }
  } catch (error) {
    // Best effort: the next visit tries again (e.g. after the
    // Firestore rules are republished).
  }
}

async function refreshPremiumGrant() {
  premiumGrant = null;
  if (!currentUser) return;
  try {
    const snapshot = await getDoc(doc(db, "premium", currentUser.uid));
    premiumGrant =
      snapshot.exists() && snapshot.data().active ? snapshot.data() : null;
  } catch (error) {
    premiumGrant = null;
  }
}

// ---------- Navigation ----------

function switchTab(name) {
  for (const tabButton of document.querySelectorAll(".tab-button")) {
    tabButton.classList.toggle("active", tabButton.dataset.tab === name);
  }
  for (const screen of document.querySelectorAll(".screen")) {
    screen.hidden = screen.id !== `screen-${name}`;
  }
  $("app-main").scrollTop = 0;
  if (name === "shield") {
    // Opening the Shield tab answers the pulse.
    $("tab-shield-badge").classList.remove("pulse");
  }
  try {
    // Keep the hash in step (#shield is where a tapped
    // notification lands) without piling up history entries.
    history.replaceState(null, "", "#" + name);
  } catch (error) {
    // A hash that cannot be written never blocks navigation.
  }
}

for (const tabButton of document.querySelectorAll(".tab-button")) {
  tabButton.addEventListener("click", () => switchTab(tabButton.dataset.tab));
}
for (const action of document.querySelectorAll("[data-goto]")) {
  action.addEventListener("click", () => switchTab(action.dataset.goto));
}

function setTabBadge(id, count) {
  const badge = $(id);
  badge.hidden = count === 0;
  badge.textContent = count > 9 ? "9+" : String(count);
}

// ---------- Início ----------

function renderHome() {
  if (!currentUser) return;
  const tier = currentPremiumTier();
  const name = displayName();
  $("home-greeting").textContent = `Olá, ${name}!`;
  $("home-avatar").textContent = name.slice(0, 1).toUpperCase();
  $("home-name").textContent = name;
  $("home-tier").textContent =
    tier === "plus" && currentUser.uid === ADMIN_UID
      ? "Premium Plus · Admin"
      : TIER_LABEL[tier];
  const badge = profileBadgeText(tier);
  $("home-badge").textContent = badge;
  $("home-badge").hidden = !badge;
  $("header-tier").textContent = TIER_LABEL[tier];
  const bio = userProfile && userProfile.bio ? userProfile.bio : "";
  $("home-bio").textContent = bio;
  $("home-bio").hidden = !bio;
  const ownNick =
    userProfile && isValidNick(userProfile.nick)
      ? "@" + userProfile.nick
      : "—";
  $("own-nick").textContent = ownNick;

  const revoked = devices.filter((device) => device.revoked).length;
  $("home-devices-count").textContent = String(devices.length);
  $("home-devices-detail").textContent =
    devices.length === 0
      ? "Entra no C_A OS para registar um."
      : revoked > 0
        ? `${revoked} revogado(s)`
        : "Todos podem iniciar sessão.";

  const me = currentUser.uid;
  const accepted = friendships.filter((item) => item.status === "accepted").length;
  const incoming = friendships.filter(
    (item) => item.status === "pending" && item.userB === me
  ).length;
  $("home-friends-count").textContent = String(accepted);
  $("home-friends-detail").textContent =
    incoming > 0
      ? `${incoming} pedido(s) por responder`
      : accepted === 0
        ? "Adiciona o primeiro amigo."
        : "Sem pedidos pendentes.";
  setTabBadge("tab-amigos-badge", incoming);
}

// ---------- Amigos ----------

function friendshipOther(item, me) {
  return item.userA === me ? item.userB : item.userA;
}

function friendshipOtherEmail(item, me) {
  return item.userA === me ? item.emailB : item.emailA;
}

// Fill a friends row with the friend's profile name, badge and
// accent color (best effort, cached), like the site.
async function enrichFriendRow(element, item, me, suffix) {
  const other = friendshipOther(item, me);
  if (!other) return;
  let profile = friendProfiles.get(other);
  if (profile === undefined) {
    profile = null;
    try {
      const snapshot = await getDoc(
        doc(db, "users", other, "profile", "main")
      );
      if (snapshot.exists()) {
        const data = snapshot.data();
        if (typeof data.displayName === "string" && data.displayName) {
          profile = data;
        }
      }
    } catch (error) {
      profile = null;
    }
    friendProfiles.set(other, profile);
  }
  if (!profile) return;
  const badge = profileBadgeText(profile.tier);
  const nickText = isValidNick(profile.nick)
    ? " (@" + profile.nick + ")"
    : "";
  element.textContent =
    profile.displayName +
    nickText +
    (badge ? " " + badge : "") +
    (suffix || "");
  const hex = profileAccentHex(profile);
  if (hex) element.style.color = hex;
}

function renderFriendships() {
  const requestsList = $("friends-requests-list");
  const friendsList = $("friends-list");
  requestsList.innerHTML = "";
  friendsList.innerHTML = "";
  if (!currentUser) return;
  const me = currentUser.uid;
  const incoming = friendships.filter(
    (item) => item.status === "pending" && item.userB === me
  );
  const accepted = friendships.filter((item) => item.status === "accepted");
  const outgoing = friendships.filter(
    (item) => item.status === "pending" && item.userA === me
  );

  $("friends-requests-status").textContent =
    incoming.length === 0 ? "Sem pedidos recebidos." : "";
  for (const item of incoming) {
    const li = el("li");
    const who = el(
      "p",
      "row-name",
      `${friendshipOtherEmail(item, me) || friendshipOther(item, me)} · pedido pendente`
    );
    void enrichFriendRow(who, item, me, " · pedido pendente");
    const actions = el("div", "row-actions");
    actions.append(
      button("Aceitar", "button button-primary", () =>
        void decideFriendRequest(item.id, true)
      ),
      button("Recusar", "button", () => void decideFriendRequest(item.id, false))
    );
    li.append(who, actions);
    requestsList.append(li);
  }

  $("friends-status").textContent =
    accepted.length === 0 && outgoing.length === 0
      ? "Ainda não tens amigos aqui. Pede amizade com o UID de um amigo."
      : "";
  for (const item of accepted) {
    const li = el("li");
    const who = el(
      "p",
      "row-name",
      friendshipOtherEmail(item, me) || friendshipOther(item, me)
    );
    void enrichFriendRow(who, item, me);
    const actions = el("div", "row-actions");
    actions.append(
      button("Remover", "button", () => void removeFriendship(item.id))
    );
    li.append(who, actions);
    friendsList.append(li);
  }
  for (const item of outgoing) {
    const li = el("li");
    const who = el(
      "p",
      "row-name",
      `${friendshipOther(item, me)} · pedido enviado`
    );
    void enrichFriendRow(who, item, me, " · pedido enviado");
    const actions = el("div", "row-actions");
    actions.append(
      button("Cancelar pedido", "button", () => void removeFriendship(item.id))
    );
    li.append(who, actions);
    friendsList.append(li);
  }
  renderHome();
}

function mergeFriendships(docs) {
  const byId = new Map(friendships.map((item) => [item.id, item]));
  for (const docSnapshot of docs) {
    byId.set(docSnapshot.id, { id: docSnapshot.id, ...docSnapshot.data() });
  }
  friendships = [...byId.values()].sort((a, b) => {
    const dateA = toDate(a.createdAt);
    const dateB = toDate(b.createdAt);
    return (dateB ? dateB.getTime() : 0) - (dateA ? dateA.getTime() : 0);
  });
  renderFriendships();
}

async function submitFriendRequest(event) {
  event.preventDefault();
  const uidEl = $("friend-request-uid");
  const statusEl = $("friend-request-status");
  if (!currentUser) return;
  const typed = uidEl.value.trim();
  statusEl.textContent = "A enviar pedido…";
  // People are found by @nick; a raw UID still works.
  let targetUid = typed;
  if (typed.startsWith("@")) {
    const nick = typed.slice(1).toLowerCase();
    if (!isValidNick(nick)) {
      statusEl.textContent =
        "Usa o @nick da pessoa (ex.: @maria) ou o UID Firebase da conta.";
      return;
    }
    targetUid = await resolveNick(nick);
    if (!targetUid) {
      statusEl.textContent = `Não encontrei ninguém com o @nick @${nick}.`;
      return;
    }
  } else if (!isValidUid(targetUid)) {
    statusEl.textContent =
      "Usa o @nick da pessoa (ex.: @maria) ou o UID Firebase da conta.";
    return;
  }
  if (targetUid === currentUser.uid) {
    statusEl.textContent = "Esse és tu próprio.";
    return;
  }
  try {
    for (const id of [`${currentUser.uid}_${targetUid}`, `${targetUid}_${currentUser.uid}`]) {
      // With the current rules a get on a missing friendship
      // simply reports "does not exist" (the get rule allows
      // resource == null). The rules published before 14 Dec
      // 2026 denied that get by dereferencing resource.data —
      // that denial broke adding friends — so a refused check
      // reads as "no record" here.
      let existing = null;
      try {
        existing = await getDoc(doc(db, "friendships", id));
      } catch (error) {
        existing = null;
      }
      if (existing && existing.exists()) {
        statusEl.textContent = "Já existe uma amizade ou um pedido com essa conta.";
        return;
      }
    }
    await setDoc(doc(db, "friendships", `${currentUser.uid}_${targetUid}`), {
      userA: currentUser.uid,
      userB: targetUid,
      emailA: currentUser.email || "",
      emailB: "",
      status: "pending",
      createdAt: serverTimestamp(),
    });
    uidEl.value = "";
    statusEl.textContent = "Pedido enviado.";
  } catch (error) {
    statusEl.textContent = "Não foi possível enviar o pedido. Tenta novamente.";
  }
}

async function decideFriendRequest(friendshipId, accept) {
  if (!currentUser) return;
  const statusEl = $("friend-request-status");
  try {
    if (accept) {
      await updateDoc(doc(db, "friendships", friendshipId), {
        status: "accepted",
        emailB: currentUser.email || "",
        decidedAt: serverTimestamp(),
      });
      statusEl.textContent = "Pedido aceite. Já são amigos!";
    } else {
      await deleteDoc(doc(db, "friendships", friendshipId));
      statusEl.textContent = "Pedido recusado.";
    }
  } catch (error) {
    statusEl.textContent = "Não foi possível responder ao pedido. Tenta novamente.";
  }
}

async function removeFriendship(friendshipId) {
  const statusEl = $("friend-request-status");
  try {
    await deleteDoc(doc(db, "friendships", friendshipId));
    statusEl.textContent = "Amizade removida.";
  } catch (error) {
    statusEl.textContent = "Não foi possível remover. Tenta novamente.";
  }
}

$("friend-request-form").addEventListener("submit", submitFriendRequest);
$("copy-nick").addEventListener("click", async () => {
  if (!currentUser || !userProfile || !isValidNick(userProfile.nick)) {
    $("friend-request-status").textContent =
      "Ainda não tens @nick. Abre o Perfil e guarda-o para o site te atribuir um.";
    return;
  }
  try {
    await navigator.clipboard.writeText("@" + userProfile.nick);
    $("friend-request-status").textContent = "@nick copiado.";
  } catch (error) {
    $("friend-request-status").textContent =
      "Não foi possível copiar — seleciona o @nick e copia manualmente.";
  }
});

// ---------- Apps ----------

function deviceDisplayName(deviceId, fallbackName) {
  const known = devices.find((device) => device.id === deviceId);
  if (known) return known.name || known.id;
  return fallbackName || deviceId;
}

async function requestRemoteInstall(appId, installButton, targetDeviceId) {
  if (!currentUser) return;
  if (installButton) installButton.disabled = true;
  try {
    const fields = {
      appId,
      requestedAt: serverTimestamp(),
      status: "pending",
    };
    // Only a chosen device is written: an empty target means any
    // device may pick the request up, exactly like the site.
    if (targetDeviceId) fields.targetDeviceId = targetDeviceId;
    await setDoc(doc(db, "users", currentUser.uid, "pendingInstalls", appId), fields);
  } catch (error) {
    if (installButton) installButton.disabled = false;
    const statusEl = document.querySelector(`[data-remote-status="${appId}"]`);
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

function renderApps() {
  const container = $("apps-list");
  container.innerHTML = "";
  for (const appInfo of STORE_APPS) {
    const card = el("article", "card app-row");
    const icon = el("span", "app-icon", appInfo.name.slice(0, 2).toUpperCase());
    icon.setAttribute("aria-hidden", "true");
    const body = el("div", "app-row-body");
    body.append(
      el("p", "app-row-name", appInfo.name),
      el("p", "app-row-desc", appInfo.description)
    );

    const pending = pendingInstalls[appInfo.id];
    if (pending && pending.status === "pending") {
      body.append(
        el(
          "p",
          "app-row-status",
          "A instalar no teu C_A OS… aparece quando o sistema arrancar ou sincronizar."
        )
      );
    } else if (pending && pending.status === "failed") {
      body.append(
        el(
          "p",
          "app-row-status",
          "A instalação falhou" + (pending.error ? ": " + pending.error : ".")
        )
      );
      const actions = el("div", "row-actions");
      const retry = button("Tentar novamente", "button button-primary", () =>
        void requestRemoteInstall(appInfo.id, retry, pending.targetDeviceId || "")
      );
      actions.append(
        retry,
        button("Descartar", "button", () => void dismissPendingInstall(appInfo.id))
      );
      body.append(actions);
    } else {
      const installed = installedApps[appInfo.id] || [];
      const installedIds = new Set(installed.map((record) => record.deviceId));
      const devicesWithoutApp = devices.filter(
        (device) => !installedIds.has(device.id)
      );
      if (installed.length > 0) {
        const names = installed.map((record) =>
          deviceDisplayName(record.deviceId, record.deviceName)
        );
        body.append(
          el(
            "p",
            "app-row-status",
            names.length === 1
              ? `Já adicionada em: ${names[0]}.`
              : `Já adicionada em: ${names.join(", ")}.`
          )
        );
      }
      // Installed on every known device: no install option. With no
      // devices known yet, or devices still missing the app, offer it.
      if (devices.length === 0 || devicesWithoutApp.length > 0) {
        let targetSelect = null;
        if (devices.length > 1) {
          const label = el("label", "app-device-picker", "Instalar em:");
          targetSelect = document.createElement("select");
          for (const device of devicesWithoutApp) {
            const option = document.createElement("option");
            option.value = device.id;
            option.textContent = device.name || device.id;
            targetSelect.appendChild(option);
          }
          const anyOption = document.createElement("option");
          anyOption.value = "";
          anyOption.textContent = "Qualquer dispositivo";
          targetSelect.appendChild(anyOption);
          label.appendChild(targetSelect);
          body.append(label);
        }
        const actions = el("div", "row-actions");
        const installButton = button(
          "Instalar no meu C_A OS",
          "button button-primary",
          () =>
            void requestRemoteInstall(
              appInfo.id,
              installButton,
              targetSelect ? targetSelect.value : ""
            )
        );
        actions.append(installButton);
        body.append(actions);
      }
      const status = el("p", "app-row-status");
      status.dataset.remoteStatus = appInfo.id;
      body.append(status);
    }

    card.append(icon, body);
    container.append(card);
  }
}

// ---------- Perfil ----------

function renderProfile() {
  if (!currentUser) return;
  const tier = currentPremiumTier();
  $("profile-email").textContent = currentUser.email || "—";
  $("profile-tier").textContent =
    tier === "plus" && currentUser.uid === ADMIN_UID
      ? "Premium Plus · Admin"
      : TIER_LABEL[tier];
  const badge = profileBadgeText(tier);
  $("profile-badge").textContent = badge;
  $("profile-badge").hidden = !badge;
  $("profile-tier-detail").textContent =
    tier === "plus" && currentUser.uid === ADMIN_UID
      ? "Conta do Miguel (admin): Premium Plus, a elevação máxima."
      : TIER_DETAIL[tier];
  const linkedNames = [];
  if (linkedAccounts.usc) linkedNames.push("USC");
  if (linkedAccounts.pixlet) linkedNames.push("Pixlet");
  $("profile-linked").textContent =
    linkedNames.length > 0
      ? `Contas ligadas: ${linkedNames.join(" e ")}.`
      : "Sem contas ligadas. Liga a USC e a Pixlet no site para ganhares Premium.";

  const nameEl = $("profile-name");
  if (document.activeElement !== nameEl) {
    nameEl.value =
      (userProfile && userProfile.displayName) ||
      (currentUser.email || "").split("@")[0] ||
      "";
  }
  const bioEl = $("profile-bio");
  if (document.activeElement !== bioEl) {
    bioEl.value = (userProfile && userProfile.bio) || "";
  }
  const nick = (userProfile && userProfile.nick) || "";
  $("profile-nick-display").textContent = isValidNick(nick)
    ? `O teu @nick é @${nick} — é assim que as pessoas te encontram.`
    : "Ainda não tens @nick. Guarda o perfil e o site atribui-te um.";
  const nickEl = $("profile-nick");
  if (document.activeElement !== nickEl) {
    nickEl.value = isValidNick(nick) ? "@" + nick : "";
  }
  // The color picker is only shown when the tier qualifies for
  // color (Premium and Plus); the rest see the note instead.
  const qualifies = tier === "premium" || tier === "plus";
  $("profile-colors-wrap").hidden = !qualifies;
  $("profile-colors-note").hidden = qualifies;
  const colorsEl = $("profile-colors");
  colorsEl.innerHTML = "";
  if (qualifies) {
    for (const [key, hex] of Object.entries(PALETTE)) {
      const swatch = button("", "profile-color" + (key === selectedAccentKey ? " selected" : ""), () => {
        selectedAccentKey = key;
        renderProfile();
      });
      swatch.style.background = hex;
      swatch.title = key;
      swatch.setAttribute("aria-label", key);
      colorsEl.append(swatch);
    }
  }
  renderHome();
}

async function saveProfile() {
  const statusEl = $("profile-status");
  if (!currentUser) return;
  const name = $("profile-name").value.trim();
  const bio = $("profile-bio").value.trim();
  if (name.length < 1 || name.length > 30) {
    statusEl.textContent = "O nome precisa de 1 a 30 caracteres.";
    return;
  }
  if (bio.length > 200) {
    statusEl.textContent = "A bio pode ter no máximo 200 caracteres.";
    return;
  }
  const oldNick = (userProfile && userProfile.nick) || "";
  let nick = oldNick;
  const wanted = $("profile-nick").value.trim().replace(/^@/, "").toLowerCase();
  if (wanted && wanted !== oldNick) {
    if (!isValidNick(wanted)) {
      statusEl.textContent =
        "Nick inválido. Usa 3 a 20 caracteres: letras minúsculas, números ou sublinhado.";
      return;
    }
    nick = wanted;
  }
  // The tier written is always the computed tier — the Firestore
  // rules refuse a profile whose tier is not the writer's real tier.
  const tier = currentPremiumTier();
  try {
    if (nick && nick !== oldNick) {
      // Claim the new nick first (create-only, so a taken nick is
      // refused), then save the profile, then free the old nick.
      if (!(await claimNick(nick))) {
        statusEl.textContent = "Esse @nick já está ocupado. Escolhe outro.";
        return;
      }
    }
    await setDoc(doc(db, "users", currentUser.uid, "profile", "main"), {
      displayName: name,
      bio,
      accentColor: selectedAccentKey,
      tier,
      nick,
    });
    if (oldNick && nick !== oldNick) {
      try {
        await deleteDoc(doc(db, "nicks", oldNick));
      } catch (error) {
        // The old nick stays claimed; harmless.
      }
    }
    userProfile = {
      displayName: name,
      bio,
      accentColor: selectedAccentKey,
      tier,
      nick,
    };
    statusEl.textContent = "Perfil guardado.";
  } catch (error) {
    statusEl.textContent = "Não foi possível guardar o perfil. Tenta novamente.";
    return;
  }
  renderProfile();
  applyAccent();
  if (!isValidNick(nick)) void ensureOwnNick();
}

$("profile-save").addEventListener("click", () => void saveProfile());

// ---------- Shield: dispositivos, acessos, aprovações ----------

function renderDevices() {
  const list = $("devices-list");
  list.innerHTML = "";
  $("devices-empty").hidden = devices.length !== 0;
  const revoked = devices.filter((device) => device.revoked).length;
  $("shield-summary").textContent =
    devices.length === 0
      ? "Nenhum dispositivo associado a esta conta. Entra no C_A OS para registar um."
      : revoked > 0
        ? `${revoked} dispositivo(s) revogado(s): não conseguem iniciar sessão no C_A OS até serem des-revogados.`
        : "Todos os dispositivos associados podem iniciar sessão.";

  for (const device of devices) {
    const item = el("li");
    const head = el("div", "row-head");
    head.append(el("span", "row-name", device.name || device.id));
    if (device.revoked) head.append(el("span", "badge badge-revoked", "Revogado"));
    item.append(head);
    item.append(
      el(
        "p",
        "muted small",
        `Última atividade: ${formatRelativeTime(device.lastSeen)} · ` +
          `Ativado: ${device.activated ? "sim" : "não"} · ` +
          `Versão do SO: ${device.osVersion || "—"}`
      )
    );

    const renameInput = document.createElement("input");
    renameInput.type = "text";
    renameInput.value = device.name || "";
    renameInput.setAttribute("aria-label", "Nome do dispositivo");
    const actions = el("div", "row-actions");
    actions.append(
      button("Renomear", "button", async () => {
        const newName = renameInput.value.trim();
        if (!newName) return;
        try {
          await updateDoc(device.ref, { name: newName });
        } catch (error) {
          showDevicesError(`Não foi possível renomear: ${error.message}`);
        }
      }),
      button(device.revoked ? "Des-revogar" : "Revogar", "button", async () => {
        try {
          await updateDoc(device.ref, { revoked: !device.revoked });
        } catch (error) {
          showDevicesError(`Não foi possível mudar a revogação: ${error.message}`);
        }
      }),
      button("Remover", "button", async () => {
        if (!window.confirm(`Remover o dispositivo "${device.name || device.id}"?`)) return;
        try {
          await deleteDoc(device.ref);
        } catch (error) {
          showDevicesError(`Não foi possível remover: ${error.message}`);
        }
      })
    );
    item.append(renameInput, actions);
    list.append(item);
  }
  renderHome();
  renderApps();
}

function showDevicesError(message) {
  const errorEl = $("devices-error");
  errorEl.textContent = message;
  errorEl.hidden = false;
}

async function loadAccessLog() {
  if (!currentUser) return;
  const listEl = $("access-log-list");
  const statusEl = $("access-log-status");
  statusEl.textContent = "A carregar o registo de acessos…";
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
      statusEl.textContent = "Ainda não há acessos registados.";
      return;
    }
    for (const entryDoc of snapshot.docs) {
      const entry = entryDoc.data();
      const device = (entry.deviceId || "—").slice(0, 12);
      listEl.append(
        el(
          "li",
          "",
          `${formatDate(entry.createdAt)} · ${device} · ${entry.method || "—"} · ${entry.result || "—"}`
        )
      );
    }
    statusEl.textContent = `${snapshot.size} acesso(s) recentes.`;
  } catch (error) {
    statusEl.textContent = "Não foi possível carregar o registo de acessos.";
  }
}

async function loadLoginApprovalSetting() {
  if (!currentUser) return;
  const toggle = $("login-approval-toggle");
  const statusEl = $("login-approval-status");
  try {
    const snapshot = await getDoc(
      doc(db, "users", currentUser.uid, "settings", "security")
    );
    toggle.checked = Boolean(
      snapshot.exists() && snapshot.data().loginApproval === true
    );
    statusEl.textContent = toggle.checked
      ? "Ativa: o C_A OS pede a tua aprovação aqui antes de entrar."
      : "Desativada: o C_A OS entra só com a palavra-passe.";
  } catch (error) {
    statusEl.textContent = "Não foi possível ler esta definição.";
  }
}

$("login-approval-toggle").addEventListener("change", async (event) => {
  if (!currentUser) return;
  const enabled = event.target.checked;
  const statusEl = $("login-approval-status");
  try {
    await setDoc(doc(db, "users", currentUser.uid, "settings", "security"), {
      loginApproval: enabled,
      updatedAt: serverTimestamp(),
    });
    statusEl.textContent = enabled
      ? "Ativa: o C_A OS pede a tua aprovação aqui antes de entrar."
      : "Desativada: o C_A OS entra só com a palavra-passe.";
  } catch (error) {
    statusEl.textContent = "Não foi possível guardar esta definição.";
    event.target.checked = !enabled;
  }
});

function renderLoginApprovals(snapshot) {
  const listEl = $("login-approvals-list");
  const historyEl = $("login-approvals-history");
  const statusEl = $("login-approvals-status");
  listEl.innerHTML = "";
  historyEl.innerHTML = "";
  const pending = [];
  const decided = [];
  for (const entryDoc of snapshot.docs) {
    const entry = { id: entryDoc.id, ...entryDoc.data() };
    if (entry.status === "pending") pending.push(entry);
    else decided.push(entry);
  }
  statusEl.textContent =
    pending.length === 0
      ? "Sem pedidos de aprovação pendentes."
      : `${pending.length} pedido(s) à espera da tua decisão.`;
  pendingApprovalCount = pending.length;
  updateShieldBadge();
  // Announce only arrivals after the first snapshot: a request
  // that was already waiting when the app opened is the badge's
  // job, not a new ring.
  if (seenApprovalIds === null) {
    seenApprovalIds = new Set(snapshot.docs.map((entryDoc) => entryDoc.id));
  } else {
    for (const entry of pending) {
      if (!seenApprovalIds.has(entry.id)) {
        announceArrival(
          "Pedido de login — C_A Shield",
          `${entry.deviceName || entry.deviceId || "Um dispositivo"} quer entrar no C_A OS.`,
          "login-approval-" + entry.id
        );
      }
    }
    for (const entryDoc of snapshot.docs) seenApprovalIds.add(entryDoc.id);
  }
  for (const entry of pending) {
    const item = el("li");
    item.append(
      el(
        "p",
        "row-name",
        `${entry.deviceName || entry.deviceId || "—"} · ${formatDate(entry.createdAt)}`
      )
    );
    const actions = el("div", "row-actions");
    actions.append(
      button("Aprovar", "button button-primary", () =>
        void decideLoginApproval(entry.id, "approved")
      ),
      button("Recusar", "button", () => void decideLoginApproval(entry.id, "denied"))
    );
    item.append(actions);
    listEl.append(item);
  }
  for (const entry of decided) {
    const label = entry.status === "approved" ? "Aprovado" : "Recusado";
    historyEl.append(
      el(
        "li",
        "",
        `${label} · ${entry.deviceName || entry.deviceId || "—"} · ${formatDate(entry.decidedAt || entry.createdAt)}`
      )
    );
  }
}

async function decideLoginApproval(requestId, status) {
  if (!currentUser) return;
  try {
    await updateDoc(doc(db, "users", currentUser.uid, "loginApprovals", requestId), {
      status,
      decidedAt: serverTimestamp(),
    });
  } catch (error) {
    $("login-approvals-status").textContent =
      "Não foi possível registar a decisão. Tenta novamente.";
  }
}

// ---------- Notificações push + alertas de segurança ----------
//
// Miguel pediu que o pedido de aprovação apareça na central de
// notificações do telemóvel, mesmo com a app fechada. Sem
// servidor de push (nada de Blaze/Functions/serviços pagos), o
// desenho é: esta app gera um par de chaves VAPID próprio de
// cada utilizador no browser, subscreve com o PushManager e
// guarda a subscrição + chaves em users/{uid}/settings/push
// (só o dono lê/escreve, ver validPushSettings nas regras). O
// C_A OS, com sessão do mesmo utilizador, lê esse documento e
// envia o Web Push ele próprio (webpush.py). A chave privada
// vive na área do próprio dono e só consegue enviar pushes para
// a subscrição desse utilizador — não há nenhuma chave VAPID
// partilhada no repositório. Tocar na notificação abre o Shield
// aqui; aprovar continua a ser aqui dentro (o service worker
// não tem sessão Firebase, por isso nunca escreve nada).
//
// Limites honestos: no iPhone isto só funciona com a app
// instalada no ecrã principal (iOS 16.4+); no Android, com a app
// instalada. Sem push, os pedidos e alertas continuam a
// aparecer aqui (banner + selo) quando a app está aberta.

const NOTIFICATIONS_PREF_KEY = "cao-2fa-notifications";

function notificationsLocallyEnabled() {
  try {
    return localStorage.getItem(NOTIFICATIONS_PREF_KEY) !== "off";
  } catch (error) {
    return true;
  }
}

function setNotificationsLocallyEnabled(enabled) {
  try {
    localStorage.setItem(NOTIFICATIONS_PREF_KEY, enabled ? "on" : "off");
  } catch (error) {
    // The browser permission + Firestore doc are the real state;
    // this preference only gates the local fallback.
  }
}

function pushSupported() {
  return (
    "Notification" in window &&
    "serviceWorker" in navigator &&
    "PushManager" in window
  );
}

function updateShieldBadge() {
  setTabBadge(
    "tab-shield-badge",
    pendingApprovalCount + securityAlertCount
  );
}

function hideAlertBanner() {
  $("alert-banner").hidden = true;
  if (alertBannerTimer !== null) {
    clearTimeout(alertBannerTimer);
    alertBannerTimer = null;
  }
}

function showAlertBanner(title, body) {
  $("alert-banner-title").textContent = title;
  $("alert-banner-body").textContent = body;
  $("alert-banner").hidden = false;
  if (alertBannerTimer !== null) clearTimeout(alertBannerTimer);
  alertBannerTimer = setTimeout(hideAlertBanner, 20000);
}

$("alert-banner-open").addEventListener("click", () => {
  hideAlertBanner();
  switchTab("shield");
});
$("alert-banner-dismiss").addEventListener("click", hideAlertBanner);

// Local notification fallback: only when push is NOT active (a
// live subscription already rings through the service worker's
// push event, and two notifications for one request would be
// noise), permission is granted and the user has not turned
// notifications off here.
async function showLocalNotification(title, body, tag) {
  if (pushNotificationsActive) return;
  if (!notificationsLocallyEnabled()) return;
  if (!("Notification" in window) || Notification.permission !== "granted") {
    return;
  }
  const options = {
    body,
    tag,
    icon: "icons/icon-192.png",
    badge: "icons/icon-192.png",
    requireInteraction: true,
    vibrate: [200, 100, 200],
    data: { url: "./#shield" },
  };
  try {
    const registration = await swRegistrationPromise;
    if (registration && registration.showNotification) {
      await registration.showNotification(title, options);
      return;
    }
    throw new Error("sem service worker");
  } catch (error) {
    try {
      const notification = new Notification(title, options);
      notification.onclick = () => {
        window.focus();
        switchTab("shield");
        notification.close();
      };
    } catch (ignored) {
      // The banner + badge already announced it in the app.
    }
  }
}

// One arrival, every surface: banner in the app, pulsing Shield
// badge, and the local notification when push is not doing it.
function announceArrival(title, body, tag) {
  showAlertBanner(title, body);
  $("tab-shield-badge").classList.add("pulse");
  void showLocalNotification(title, body, tag);
}

const SECURITY_ALERT_LABEL = {
  revoked_device_login: "Tentativa de entrada em dispositivo revogado",
  revoked_device_session_ended: "Sessão terminada — dispositivo revogado",
};

function renderSecurityAlerts(snapshot) {
  const listEl = $("security-alerts-list");
  const statusEl = $("security-alerts-status");
  listEl.innerHTML = "";
  const alerts = snapshot.docs.map((entryDoc) => ({
    id: entryDoc.id,
    ...entryDoc.data(),
  }));
  securityAlertCount = alerts.length;
  updateShieldBadge();
  statusEl.textContent =
    alerts.length === 0
      ? "Sem alertas. Se um dispositivo revogado tentar entrar, o aviso aparece aqui."
      : `${alerts.length} alerta(s) por ver.`;
  if (seenAlertIds === null) {
    seenAlertIds = new Set(alerts.map((entry) => entry.id));
  } else {
    for (const entry of alerts) {
      if (!seenAlertIds.has(entry.id)) {
        announceArrival(
          SECURITY_ALERT_LABEL[entry.type] || "Alerta de segurança",
          `${entry.deviceName || entry.deviceId || "Um dispositivo"} · ${formatDate(entry.createdAt)}`,
          "revoked-device-" + (entry.deviceId || entry.id)
        );
      }
    }
    for (const entry of alerts) seenAlertIds.add(entry.id);
  }
  for (const entry of alerts) {
    const item = el("li");
    item.append(
      el(
        "p",
        "row-name",
        SECURITY_ALERT_LABEL[entry.type] || "Alerta de segurança"
      ),
      el(
        "p",
        "muted small",
        `${entry.deviceName || entry.deviceId || "—"} · ${formatDate(entry.createdAt)}`
      )
    );
    const actions = el("div", "row-actions");
    actions.append(
      button("Dispensar", "button", () => void dismissSecurityAlert(entry.id))
    );
    item.append(actions);
    listEl.append(item);
  }
}

async function dismissSecurityAlert(alertId) {
  if (!currentUser) return;
  try {
    await deleteDoc(
      doc(db, "users", currentUser.uid, "securityAlerts", alertId)
    );
  } catch (error) {
    $("security-alerts-status").textContent =
      "Não foi possível dispensar o alerta. Tenta novamente.";
  }
}

// ---------- Ativar/desativar notificações push ----------

function arrayBufferToBase64Url(buffer) {
  const bytes = new Uint8Array(buffer);
  let binary = "";
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return btoa(binary)
    .replace(/\+/g, "-")
    .replace(/\//g, "_")
    .replace(/=+$/, "");
}

function base64UrlToUint8Array(text) {
  const padded = text + "=".repeat((4 - (text.length % 4)) % 4);
  const binary = atob(padded.replace(/-/g, "+").replace(/_/g, "/"));
  const bytes = new Uint8Array(binary.length);
  for (let index = 0; index < binary.length; index += 1) {
    bytes[index] = binary.charCodeAt(index);
  }
  return bytes;
}

// The card's honest states: unsupported browser, iPhone without
// the home-screen install (push cannot work there), permission
// blocked, active on this phone, or ready to enable.
async function refreshNotificationsCard() {
  const statusEl = $("notifications-status");
  const enableButton = $("notifications-enable");
  const disableButton = $("notifications-disable");
  enableButton.hidden = true;
  disableButton.hidden = true;
  if (!pushSupported()) {
    pushNotificationsActive = false;
    statusEl.textContent = isIos && !isStandalone
      ? "No iPhone, instala primeiro a app no ecrã principal (Partilhar → «Adicionar ao ecrã principal») e abre-a de lá para ativares as notificações."
      : "Este navegador não suporta notificações push. Os pedidos continuam a aparecer aqui no Shield quando abrires a app.";
    return;
  }
  if (Notification.permission === "denied") {
    pushNotificationsActive = false;
    statusEl.textContent =
      "As notificações estão bloqueadas para esta app. Ativa-as nas definições do telemóvel ou do navegador e volta aqui.";
    return;
  }
  let subscription = null;
  try {
    const registration = await swRegistrationPromise;
    if (registration) {
      subscription = await registration.pushManager.getSubscription();
    }
  } catch (error) {
    subscription = null;
  }
  let saved = null;
  if (currentUser) {
    try {
      const snapshot = await getDoc(
        doc(db, "users", currentUser.uid, "settings", "push")
      );
      if (snapshot.exists()) saved = snapshot.data();
    } catch (error) {
      saved = null;
    }
  }
  const active = Boolean(
    subscription &&
      saved &&
      saved.enabled === true &&
      saved.endpoint === subscription.endpoint &&
      Notification.permission === "granted"
  );
  pushNotificationsActive = active;
  if (active) {
    statusEl.textContent =
      "Ativas neste telemóvel. Vais receber os pedidos de aprovação e os alertas na central de notificações, mesmo com a app fechada.";
    disableButton.hidden = false;
  } else {
    statusEl.textContent =
      "Ainda não estão ativas neste telemóvel. Ativa para receberes os pedidos na central de notificações, mesmo com a app fechada.";
    enableButton.hidden = false;
  }
}

async function enableNotifications() {
  const statusEl = $("notifications-status");
  if (!currentUser || !pushSupported()) return;
  $("notifications-enable").disabled = true;
  statusEl.textContent = "A ativar…";
  try {
    const permission = await Notification.requestPermission();
    if (permission !== "granted") {
      statusEl.textContent =
        "Sem permissão não há notificações. Os pedidos continuam a aparecer aqui no Shield.";
      return;
    }
    const registration = await swRegistrationPromise;
    if (!registration) throw new Error("sem service worker");
    // Per-user VAPID keypair, generated here in the browser.
    // Only this account can read it back (owner-only document),
    // and it can only push to this user's own subscription.
    const keyPair = await crypto.subtle.generateKey(
      { name: "ECDSA", namedCurve: "P-256" },
      true,
      ["sign", "verify"]
    );
    const publicRaw = await crypto.subtle.exportKey("raw", keyPair.publicKey);
    const privateJwk = await crypto.subtle.exportKey("jwk", keyPair.privateKey);
    const vapidPublicKey = arrayBufferToBase64Url(publicRaw);
    // A previous subscription belongs to the old keypair: drop
    // it before subscribing with the new one.
    const existing = await registration.pushManager.getSubscription();
    if (existing) await existing.unsubscribe();
    const subscription = await registration.pushManager.subscribe({
      userVisibleOnly: true,
      applicationServerKey: base64UrlToUint8Array(vapidPublicKey),
    });
    const subscriptionJson = subscription.toJSON();
    await setDoc(doc(db, "users", currentUser.uid, "settings", "push"), {
      endpoint: subscription.endpoint,
      p256dh: subscriptionJson.keys.p256dh,
      auth: subscriptionJson.keys.auth,
      vapidPublicKey,
      vapidPrivateKey: privateJwk.d,
      enabled: true,
      updatedAt: serverTimestamp(),
    });
    setNotificationsLocallyEnabled(true);
    statusEl.textContent =
      "Ativas neste telemóvel. Vais receber os pedidos de aprovação e os alertas na central de notificações, mesmo com a app fechada.";
  } catch (error) {
    statusEl.textContent =
      "Não foi possível ativar as notificações. Tenta novamente — se as regras novas do Firebase ainda não foram publicadas, é preciso publicá-las primeiro.";
  } finally {
    $("notifications-enable").disabled = false;
    void refreshNotificationsCard();
  }
}

async function disableNotifications() {
  const statusEl = $("notifications-status");
  if (!currentUser) return;
  $("notifications-disable").disabled = true;
  try {
    const registration = await swRegistrationPromise;
    if (registration) {
      const subscription =
        await registration.pushManager.getSubscription();
      if (subscription) await subscription.unsubscribe();
    }
    await deleteDoc(doc(db, "users", currentUser.uid, "settings", "push"));
    setNotificationsLocallyEnabled(false);
    pushNotificationsActive = false;
    statusEl.textContent =
      "Notificações desativadas neste telemóvel. Os pedidos continuam a aparecer aqui no Shield.";
  } catch (error) {
    statusEl.textContent =
      "Não foi possível desativar. Tenta novamente.";
  } finally {
    $("notifications-disable").disabled = false;
    void refreshNotificationsCard();
  }
}

$("notifications-enable").addEventListener("click", () =>
  void enableNotifications()
);
$("notifications-disable").addEventListener("click", () =>
  void disableNotifications()
);

// ---------- Watchers (same paths/shapes as the site) ----------

function stopWatchers() {
  for (const unsubscribe of unsubscribers) unsubscribe();
  unsubscribers = [];
}

function startWatchers(user) {
  stopWatchers();
  unsubscribers.push(
    onSnapshot(
      collection(db, "users", user.uid, "devices"),
      (snapshot) => {
        $("devices-error").hidden = true;
        devices = snapshot.docs.map((docSnapshot) => ({
          id: docSnapshot.id,
          ref: docSnapshot.ref,
          ...docSnapshot.data(),
        }));
        renderDevices();
      },
      (error) => showDevicesError(`Não foi possível ler os dispositivos: ${error.message}`)
    ),
    onSnapshot(
      query(collection(db, "friendships"), where("userA", "==", user.uid)),
      (snapshot) => mergeFriendships(snapshot.docs),
      () => {}
    ),
    onSnapshot(
      query(collection(db, "friendships"), where("userB", "==", user.uid)),
      (snapshot) => mergeFriendships(snapshot.docs),
      () => {}
    ),
    onSnapshot(
      collection(db, "users", user.uid, "linkedAccounts"),
      (snapshot) => {
        linkedAccounts = { usc: null, pixlet: null };
        for (const docSnapshot of snapshot.docs) {
          if (docSnapshot.id === "usc" || docSnapshot.id === "pixlet") {
            linkedAccounts[docSnapshot.id] = { ...docSnapshot.data() };
          }
        }
        renderProfile();
      },
      () => {
        linkedAccounts = { usc: null, pixlet: null };
        renderProfile();
      }
    ),
    onSnapshot(
      collection(db, "users", user.uid, "pendingInstalls"),
      (snapshot) => {
        pendingInstalls = {};
        snapshot.forEach((docSnapshot) => {
          pendingInstalls[docSnapshot.id] = docSnapshot.data();
        });
        renderApps();
      },
      () => {
        pendingInstalls = {};
        renderApps();
      }
    ),
    onSnapshot(
      collection(db, "users", user.uid, "installedApps"),
      (snapshot) => {
        installedApps = {};
        snapshot.forEach((docSnapshot) => {
          const data = docSnapshot.data() || {};
          const appId = data.appId || docSnapshot.id.split("_")[0];
          if (!installedApps[appId]) installedApps[appId] = [];
          installedApps[appId].push({
            deviceId: data.deviceId || "",
            deviceName: data.deviceName || "",
          });
        });
        renderApps();
      },
      () => {
        installedApps = {};
        renderApps();
      }
    ),
    onSnapshot(
      query(
        collection(db, "users", user.uid, "loginApprovals"),
        orderBy("createdAt", "desc"),
        limit(20)
      ),
      renderLoginApprovals,
      () => {
        $("login-approvals-status").textContent =
          "Não foi possível carregar os pedidos de aprovação.";
      }
    ),
    onSnapshot(
      query(
        collection(db, "users", user.uid, "securityAlerts"),
        orderBy("createdAt", "desc"),
        limit(20)
      ),
      renderSecurityAlerts,
      () => {
        $("security-alerts-status").textContent =
          "Não foi possível carregar os alertas de segurança.";
      }
    )
  );
}

// ---------- Auth ----------

function authErrorMessage(error) {
  const code = error && error.code ? error.code : "";
  if (
    code === "auth/invalid-credential" ||
    code === "auth/wrong-password" ||
    code === "auth/user-not-found"
  ) {
    return "Email ou palavra-passe incorretos.";
  }
  if (code === "auth/invalid-email") return "Esse email não parece válido.";
  if (code === "auth/too-many-requests") {
    return "Demasiadas tentativas. Espera um pouco e tenta outra vez.";
  }
  if (code === "auth/network-request-failed") {
    return "Sem ligação. Verifica a internet e tenta outra vez.";
  }
  return "O início de sessão falhou. Tenta novamente.";
}

$("signin-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const errorEl = $("auth-error");
  errorEl.hidden = true;
  const signinButton = $("signin-button");
  signinButton.disabled = true;
  signinButton.textContent = "A entrar…";
  try {
    await signInWithEmailAndPassword(
      auth,
      $("signin-email").value.trim(),
      $("signin-password").value
    );
    $("signin-password").value = "";
  } catch (error) {
    errorEl.textContent = authErrorMessage(error);
    errorEl.hidden = false;
  } finally {
    signinButton.disabled = false;
    signinButton.textContent = "Entrar";
  }
});

$("signout-button").addEventListener("click", () => void signOut(auth));

onAuthStateChanged(auth, async (user) => {
  currentUser = user;
  $("auth-screen").hidden = Boolean(user);
  $("app-shell").hidden = !user;
  if (!user) {
    stopWatchers();
    devices = [];
    friendships = [];
    linkedAccounts = { usc: null, pixlet: null };
    premiumGrant = null;
    userProfile = null;
    pendingInstalls = {};
    installedApps = {};
    friendProfiles.clear();
    seenApprovalIds = null;
    seenAlertIds = null;
    pendingApprovalCount = 0;
    securityAlertCount = 0;
    pushNotificationsActive = false;
    hideAlertBanner();
    updateShieldBadge();
    applyAccent();
    return;
  }
  // A tapped notification lands on #shield; anything else
  // starts at Início as before.
  switchTab(location.hash === "#shield" ? "shield" : "inicio");
  renderApps();
  startWatchers(user);
  await Promise.all([loadProfile(), refreshPremiumGrant()]);
  renderProfile();
  applyAccent();
  void loadAccessLog();
  void loadLoginApprovalSetting();
  void refreshNotificationsCard();
});

// ---------- Install prompt + service worker ----------

let deferredInstallPrompt = null;
window.addEventListener("beforeinstallprompt", (event) => {
  event.preventDefault();
  deferredInstallPrompt = event;
  $("install-card").hidden = false;
  $("install-button").hidden = false;
});

$("install-button").addEventListener("click", async () => {
  if (!deferredInstallPrompt) return;
  deferredInstallPrompt.prompt();
  await deferredInstallPrompt.userChoice;
  deferredInstallPrompt = null;
  $("install-card").hidden = true;
});

// iOS Safari has no install prompt: show the manual hint when the
// app is not already running standalone.
const isStandalone =
  window.matchMedia("(display-mode: standalone)").matches ||
  window.navigator.standalone === true;
const isIos = /iphone|ipad|ipod/i.test(window.navigator.userAgent);
if (!isStandalone && isIos) {
  $("install-card").hidden = false;
  $("install-ios-hint").hidden = false;
}

// Scoped to /app/ by the script's own location: it only controls
// this app, never the caoos website around it. The registration
// is also how notifications are shown/subscribed, so keep the
// promise around; without a service worker the app still works
// online (just without push or local notifications).
const swRegistrationPromise =
  "serviceWorker" in navigator
    ? navigator.serviceWorker.register("./sw.js").catch(() => null)
    : Promise.resolve(null);

if ("serviceWorker" in navigator) {
  // Tapping a notification focuses this window and asks for the
  // Shield tab (see notificationclick in sw.js).
  navigator.serviceWorker.addEventListener("message", (event) => {
    if (event.data && event.data.type === "open-shield") {
      hideAlertBanner();
      switchTab("shield");
    }
  });
}

window.addEventListener("hashchange", () => {
  if (currentUser && location.hash === "#shield") {
    switchTab("shield");
  }
});
