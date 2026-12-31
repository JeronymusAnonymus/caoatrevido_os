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
  computeTier,
  PALETTE,
  DEFAULT_ACCENT_KEY,
  isValidAccentKey,
  isValidMinecraftName,
  isValidNick,
  nickCandidates,
  parsePresence,
  presenceLabel,
  sanitizeNickBase,
  normalizeTheme,
  resolveTheme,
  normalizeAuthMode,
  authModeLoginApproval,
  authModeNeedsApproval,
} from "./premium.js";
import {
  EmailAuthProvider,
  createUserWithEmailAndPassword,
  deleteUser,
  getAuth,
  onAuthStateChanged,
  reauthenticateWithCredential,
  sendEmailVerification,
  signInWithEmailAndPassword,
  signOut,
  updatePassword,
} from "https://www.gstatic.com/firebasejs/10.12.0/firebase-auth.js";
import {
  addDoc,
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
import {
  get,
  getDatabase,
  limitToLast,
  onDisconnect,
  onValue,
  orderByChild,
  push,
  query as rtdbQuery,
  ref,
  remove as rtdbRemove,
  serverTimestamp as rtdbServerTimestamp,
  set as rtdbSet,
} from "https://www.gstatic.com/firebasejs/10.12.0/firebase-database.js";
import firebaseConfig from "./firebase-config.js";
import uscConfig from "./usc-config.js";
import pixletConfig from "./pixlet-config.js";
import { applyLanguage, normalizeLanguage, t as tSite } from "./lang.js";
// Browser-side Web Push sender (WebCrypto port of the OS
// webpush.py): the site sends entry warnings and site-approval
// requests to the owner's own phone subscription. Relative
// import only — every web address here stays on the Firebase CDN.
import { sendPushViaRelay, sendWebPush } from "./webpush.js";
// Gestão de conta partilhada com a app (resumo, ecossistema ao
// vivo, segurança, privacidade, exportar/apagar conta).
import { initContaGestao } from "./conta-gestao.js";
import {
  createLoginOwnerApproval,
  loginContentHash,
  removeLoginOwnerApproval,
  watchLoginOwnerApproval,
} from "./owner-approvals.js";

const MIN_PASSWORD_LENGTH = 12;

// The admin account (Miguel) holds the highest elevation: Premium
// Plus. The UID is an identifier, not a secret — the Firestore rules
// name it openly too. It is used here only for display.
const ADMIN_UID = "MMfPDwIF21Y7ikGsvHZ43meDVOI2";

// Premium tiers, weakest to strongest, from ./premium.js — the same
// rules the OS and the Firestore rules use (see computeTier there):
// the admin UID or an active "plus" grant gives Plus; an active
// "premium" grant or 2 verified links give Premium; an active
// "starter" grant or 1 verified link gives Starter; the rest is free.
// An active Pixlet premium (premiumUntil) does NOT count towards the
// C_A tier: it is a Pixlet perk, and the OS cannot read it.
// Premium labels/details live in lang.js (premium_tier_* /
// premium_detail_*) so the banner follows the PT/EN choice like
// the rest of the account page — they used to be PT-only here.
function tierLabel(tier) {
  return tSite("premium_tier_" + tier, currentLanguage);
}
function tierDetail(tier) {
  return tSite(
    tier === "free" ? "premium_detail_none" : "premium_detail_" + tier,
    currentLanguage
  );
}

// The 89 apps published in the C_A OS App Store. The descriptions match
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
  { id: "memory", name: "Jogo da memória", description: "Encontra os pares de cartas iguais." },
  { id: "passwords", name: "Palavras-passe", description: "Gera palavras-passe fortes e mede a força delas." },
  { id: "morse", name: "Código Morse", description: "Traduz texto para código Morse e vice-versa." },
  { id: "snake", name: "Cobra", description: "O clássico jogo da cobra no ambiente de trabalho." },  { id: "notas_rapidas", name: "Notas rápidas", description: "Notas curtas guardadas localmente." },
  { id: "lista_compras", name: "Lista de compras", description: "Lista de compras guardada localmente." },
  { id: "habitos", name: "Hábitos", description: "Regista hábitos diários e sequências." },
  { id: "diario", name: "Diário", description: "Diário pessoal guardado localmente." },
  { id: "despesas", name: "Despesas", description: "Regista despesas e vê o total." },
  { id: "orcamento", name: "Orçamento mensal", description: "Planeia o orçamento do mês." },
  { id: "moedas", name: "Conversor de moedas", description: "Converte moedas com taxas offline indicativas." },
  { id: "bases", name: "Bases numéricas", description: "Converte entre binário, octal, decimal e hexadecimal." },
  { id: "binario", name: "Texto binário", description: "Texto para binário e vice-versa." },
  { id: "romano", name: "Números romanos", description: "Converte números romanos e árabes." },
  { id: "percentagens", name: "Percentagens", description: "Cálculos rápidos de percentagens." },
  { id: "regra_tres", name: "Regra de três", description: "Resolve regras de três simples." },
  { id: "imc", name: "IMC", description: "Calcula o índice de massa corporal." },
  { id: "idade", name: "Idade exata", description: "Idade exata em anos, meses e dias." },
  { id: "datas", name: "Diferença de datas", description: "Dias entre duas datas." },
  { id: "fuso", name: "Fusos horários", description: "Hora em várias cidades (offsets fixos)." },
  { id: "uuid", name: "Gerador UUID", description: "Gera identificadores UUID v4." },
  { id: "nomes", name: "Gerador de nomes", description: "Nomes aleatórios para personagens e projetos." },
  { id: "dados", name: "Dados", description: "Lança dados de vários tamanhos." },
  { id: "cara_coroa", name: "Cara ou coroa", description: "Lança uma moeda." },
  { id: "roleta", name: "Roleta de escolhas", description: "Escolhe uma opção da tua lista." },
  { id: "frase_passe", name: "Frase-passe", description: "Gera frases-passe fáceis de memorizar." },
  { id: "json_format", name: "JSON formatador", description: "Formata e valida JSON." },
  { id: "regex", name: "Regex tester", description: "Testa expressões regulares em texto." },
  { id: "markdown", name: "Markdown", description: "Pré-visualização simples de Markdown." },
  { id: "maiusculas", name: "Maiúsculas e minúsculas", description: "Transforma o caso do texto." },
  { id: "inverter", name: "Inverter texto", description: "Inverte texto e palavras." },
  { id: "lorem", name: "Lorem ipsum", description: "Texto de exemplo em português." },
  { id: "hash_texto", name: "Hash de texto", description: "MD5, SHA-1 e SHA-256 de um texto." },
  { id: "base64", name: "Base64", description: "Codifica e descodifica Base64." },
  { id: "codigo_barras", name: "Código de barras", description: "Gera códigos de barras Code 39." },
  { id: "ip_local", name: "IP local", description: "Endereço IP e nome da máquina na rede local." },
  { id: "disco", name: "Espaço em disco", description: "Espaço livre e usado no disco." },
  { id: "agua", name: "Água por dia", description: "Quantidade de água recomendada por dia." },
  { id: "tabuada", name: "Tabuada", description: "Pratica a tabuada." },
  { id: "flashcards", name: "Flashcards", description: "Cartões de estudo guardados localmente." },
  { id: "quiz_mat", name: "Quiz de matemática", description: "Perguntas rápidas de matemática." },
  { id: "capitais", name: "Capitais do mundo", description: "Quiz de capitais de países." },
  { id: "forca", name: "Jogo da forca", description: "Adivinha a palavra letra a letra." },
  { id: "adivinha", name: "Adivinha o número", description: "Adivinha o número secreto." },
  { id: "reacao", name: "Teste de reação", description: "Mede o teu tempo de reação." },
  { id: "campo_minado", name: "Campo minado", description: "Evita as minas e limpa o campo." },
  { id: "grelha2048", name: "2048", description: "Junta números iguais até ao 2048." },
  { id: "sudoku", name: "Sudoku", description: "Sudoku gerado com verificação." },
  { id: "desenho", name: "Desenho", description: "Tela de desenho livre." },
  { id: "piano", name: "Piano", description: "Piano de uma oitava com som." },
  { id: "metronomo", name: "Metrónomo", description: "Metrónomo com BPM ajustável." },
  { id: "nether_coords", name: "Coordenadas Nether", description: "Converte coordenadas Overworld e Nether." },
  { id: "encantamentos", name: "Encantamentos Minecraft", description: "Guia offline de encantamentos." },
  { id: "receitas_mc", name: "Receitas Minecraft", description: "Guia offline de receitas de crafting." },
  { id: "gorjeta", name: "Gorjeta e divisão", description: "Calcula gorjeta e divide a conta por pessoas." },
  { id: "desconto", name: "Desconto", description: "Preço final depois de um desconto." },
  { id: "combustivel", name: "Combustível", description: "Custo e consumo de uma viagem de carro." },
  { id: "velocidade", name: "Velocidade e ritmo", description: "Converte km/h, m/s e ritmo por km." },
  { id: "temperatura", name: "Temperatura", description: "Converte Celsius, Fahrenheit e Kelvin." },
  { id: "geometria", name: "Geometria", description: "Área e perímetro de retângulo e círculo." },
  { id: "pitagoras", name: "Pitágoras", description: "Hipotenusa e catetos de um triângulo retângulo." },
  { id: "equacao2", name: "Equação quadrática", description: "Raízes de ax²+bx+c=0." },
  { id: "media_notas", name: "Média de notas", description: "Média simples e ponderada de notas." },
  { id: "primos", name: "Números primos", description: "Testa primalidade e encontra o primo seguinte." },
  { id: "fatorial", name: "Fatorial", description: "Fatorial e combinações de um número." },
  { id: "mdc_mmc", name: "MDC e MMC", description: "Máximo divisor comum e mínimo múltiplo comum." },
  { id: "fracoes", name: "Frações", description: "Simplifica frações e mostra o decimal." },
  { id: "tempo_viagem", name: "Tempo de viagem", description: "Tempo estimado por distância e velocidade." },
  { id: "calorias", name: "Calorias diárias", description: "Estimativa de calorias diárias (indicativa)." },
  { id: "sono", name: "Ciclos de sono", description: "Horas de deitar para acordar em ciclos de 90 min." },
  { id: "bateria", name: "Tempo de carga", description: "Estimativa do tempo para carregar uma bateria." },
  { id: "conversor_tempo", name: "Conversor de tempo", description: "Segundos, minutos, horas e dias." },
  { id: "silabas", name: "Contador de sílabas", description: "Estimativa de sílabas de uma palavra ou frase." },
  { id: "quiz_bandeiras", name: "Quiz de bandeiras", description: "Adivinha o país pelas cores da bandeira." },
];

// Store categories (27.12.51), Microsoft Store style: every app in
// STORE_APPS belongs to exactly one category. The labels live in
// lang.js (store_cat_<id>); an app missing here would fall back to
// "utilitarios" instead of disappearing.
const STORE_CATEGORIES = [
  {
    id: "todas",
    apps: [],
  },
  {
    id: "produtividade",
    apps: [
      "calendar", "tasks", "pomodoro", "paixel", "notas_rapidas",
      "lista_compras", "diario",
    ],
  },
  {
    id: "jogos",
    apps: [
      "games", "memory", "snake", "dados", "cara_coroa", "roleta",
      "forca", "adivinha", "reacao", "campo_minado", "grelha2048",
      "sudoku",
    ],
  },
  {
    id: "educacao",
    apps: [
      "morse", "tabuada", "flashcards", "quiz_mat", "capitais",
      "media_notas", "silabas", "quiz_bandeiras",
    ],
  },
  {
    id: "matematica",
    apps: [
      "calculator", "romano", "percentagens", "regra_tres",
      "geometria", "pitagoras", "equacao2", "primos", "fatorial",
      "mdc_mmc", "fracoes",
    ],
  },
  {
    id: "financas",
    apps: [
      "despesas", "orcamento", "moedas", "gorjeta", "desconto",
      "combustivel",
    ],
  },
  {
    id: "criatividade",
    apps: [
      "colors", "images", "nomes", "lorem", "desenho", "piano",
      "metronomo",
    ],
  },
  {
    id: "programacao",
    apps: [
      "codepode", "bases", "binario", "uuid", "json_format",
      "regex", "markdown", "hash_texto", "base64",
    ],
  },
  {
    id: "utilitarios",
    apps: [
      "timer", "stopwatch", "converter", "text_stats", "random",
      "system", "passwords", "idade", "datas", "fuso",
      "frase_passe", "maiusculas", "inverter", "codigo_barras",
      "ip_local", "disco", "velocidade", "temperatura",
      "tempo_viagem", "bateria", "conversor_tempo",
    ],
  },
  {
    id: "minecraft",
    apps: ["nether_coords", "encantamentos", "receitas_mc"],
  },
  {
    id: "saude",
    apps: ["habitos", "imc", "agua", "calorias", "sono"],
  },
];
const APP_CATEGORY = {};
for (const category of STORE_CATEGORIES) {
  for (const appId of category.apps) APP_CATEGORY[appId] = category.id;
}

function appCategoryId(appInfo) {
  return APP_CATEGORY[appInfo.id] || "utilitarios";
}

function storeCategoryLabel(categoryId) {
  return tSite(`store_cat_${categoryId}`, currentLanguage);
}

// Accent-insensitive search: "orcamento" finds "Orçamento".
function normalizeStoreText(value) {
  return String(value || "")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase();
}

let storeSearch = "";
let storeCategory = "todas";
let storeSort = "relevancia";

function visibleStoreApps() {
  const words = normalizeStoreText(storeSearch)
    .split(/\s+/)
    .filter(Boolean);
  const scored = [];
  STORE_APPS.forEach((appInfo, index) => {
    const categoryId = appCategoryId(appInfo);
    if (storeCategory !== "todas" && categoryId !== storeCategory) {
      return;
    }
    const name = normalizeStoreText(appInfo.name);
    const haystack = normalizeStoreText(
      `${appInfo.name} ${appInfo.description} ${appInfo.id} ` +
        storeCategoryLabel(categoryId)
    );
    if (!words.every((word) => haystack.includes(word))) return;
    let score = 0;
    for (const word of words) {
      if (name.startsWith(word)) score += 3;
      else if (name.includes(word)) score += 2;
      else score += 1;
    }
    scored.push({ appInfo, index, score });
  });
  if (storeSort === "az" || storeSort === "za") {
    const direction = storeSort === "az" ? 1 : -1;
    scored.sort(
      (a, b) =>
        direction *
        a.appInfo.name.localeCompare(b.appInfo.name, "pt", {
          sensitivity: "base",
        })
    );
  } else {
    // Relevance: best score first, catalogue order as tie-break.
    scored.sort((a, b) => b.score - a.score || a.index - b.index);
  }
  return scored.map((entry) => entry.appInfo);
}

function clearStoreFilters() {
  storeSearch = "";
  storeCategory = "todas";
  const searchEl = $("apps-search");
  if (searchEl) searchEl.value = "";
  renderStoreChips();
  renderAllAppGrids();
}

// Category chips on aplicacoes.html (the landing grid has no
// controls and always shows the whole catalogue).
function renderStoreChips() {
  const wrap = $("apps-categories");
  if (!wrap) return;
  wrap.innerHTML = "";
  for (const category of STORE_CATEGORIES) {
    const chip = document.createElement("button");
    chip.type = "button";
    chip.className =
      "wiki-chip" + (storeCategory === category.id ? " is-active" : "");
    chip.setAttribute(
      "aria-pressed",
      storeCategory === category.id ? "true" : "false"
    );
    const count =
      category.id === "todas"
        ? STORE_APPS.length
        : STORE_APPS.filter(
            (appInfo) => appCategoryId(appInfo) === category.id
          ).length;
    chip.textContent = `${storeCategoryLabel(category.id)} (${count})`;
    chip.addEventListener("click", () => {
      storeCategory = category.id;
      renderStoreChips();
      renderAllAppGrids();
    });
    wrap.appendChild(chip);
  }
}

const app = initializeApp(firebaseConfig);
const auth = getAuth(app);
const db = getFirestore(app);
const rtdb = getDatabase(app);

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
let unsubscribeSecurityAlerts = null;
let unsubscribeNotifications = null;
let unsubscribeWebDevices = null;
let webDevices = [];
let unsubscribeLinked = null;
let friendships = [];
let unsubscribeFriendshipsA = null;
let unsubscribeFriendshipsB = null;
let linkedAccounts = { usc: null, pixlet: null };
let premiumGrant = null;
let userProfile = null;
let selectedAccentKey = DEFAULT_ACCENT_KEY;
// Friends' profiles, cached by UID: the profile document, or null
// when the friend has none (or it could not be read).
const friendProfiles = new Map();
// Batch B: presence/{uid} in the RTDB (where: 'site' from here),
// watched per accepted friend; Minecraft skin-head avatars; the
// opt-in directory/{uid} mirror of the profile while listed.
let presenceByUid = new Map();
let presenceListeners = new Map();
let presenceHeartbeat = null;
let directorySyncSignature = "";
const avatarUuidCache = new Map();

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

// Gestão de conta (conta.html): o contentor só existe nessa
// página; nas outras, initContaGestao nem é chamado.
const contaGestaoHost = $("conta-gestao");
const contaGestao = contaGestaoHost
  ? initContaGestao(contaGestaoHost, {
      mode: "site",
      auth,
      db,
      fs: { doc, collection, getDoc, getDocs, setDoc, updateDoc,
            deleteDoc, query, limit },
      authFns: { EmailAuthProvider, reauthenticateWithCredential,
                 updatePassword, deleteUser, sendEmailVerification,
                 signOut },
      computeTier,
      adminUid: ADMIN_UID,
      avatarBase:
        ($("linked-accounts") || {}).dataset?.avatarBase || "",
      // Endereços do ecossistema: vivem em data-* no conta.html
      // (política de URLs deste ficheiro: só CDN Firebase).
      urls: {
        pixpixelgram: contaGestaoHost.dataset.pixpixelgram || "",
        pixlet: contaGestaoHost.dataset.pixlet || "",
        usc: contaGestaoHost.dataset.usc || "",
        cloud: contaGestaoHost.dataset.cloud || "",
      },
      getLanguage: () => currentLanguage,
      onOpenShield: () => switchTab("shield"),
    })
  : null;

// ---------- Remote install ----------
// A signed-in user can queue an install on the site; the OS picks it
// up after login and during sync (users/{uid}/pendingInstalls/{appId}),
// installs the app through the existing App Store path, and deletes
// the request when it succeeds (or marks it failed). The buttons only
// exist while signed in — without a session the page just explains
// how to install from inside the OS.
//
// The OS also records every installed app under
// users/{uid}/installedApps/{appId}_{deviceId} (one record per app
// per device), so the cards below can say "Já adicionada" with the
// device names — and still offer installing on the devices that do
// not have the app yet. Until the draft rules are published, the
// reads fail and the page degrades to the install button, as today.
let pendingInstalls = {};
let unsubscribePendingInstalls = null;
let installedApps = {};
let unsubscribeInstalledApps = null;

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

function watchInstalledApps(user) {
  if (unsubscribeInstalledApps) unsubscribeInstalledApps();
  unsubscribeInstalledApps = null;
  installedApps = {};
  if (!user) {
    renderAllAppGrids();
    return;
  }
  unsubscribeInstalledApps = onSnapshot(
    collection(db, "users", user.uid, "installedApps"),
    (snapshot) => {
      installedApps = {};
      snapshot.forEach((docSnap) => {
        const data = docSnap.data() || {};
        const appId = data.appId || docSnap.id.split("_")[0];
        if (!installedApps[appId]) installedApps[appId] = [];
        installedApps[appId].push({
          deviceId: data.deviceId || "",
          deviceName: data.deviceName || "",
        });
      });
      renderAllAppGrids();
    },
    () => {
      // The draft rules are not published yet (or the read was
      // refused): show the install button as today, never crash.
      installedApps = {};
      renderAllAppGrids();
    }
  );
}

function deviceDisplayName(deviceId, fallbackName) {
  const known = devices.find((device) => device.id === deviceId);
  if (known) return known.name || known.id;
  return fallbackName || deviceId;
}

async function requestRemoteInstall(appId, button, targetDeviceId) {
  if (!currentUser) return;
  if (button) button.disabled = true;
  try {
    const fields = {
      appId,
      requestedAt: serverTimestamp(),
      status: "pending",
    };
    // Only a chosen device is written: an empty target means any
    // device may pick the request up, as before, so the field is
    // simply left out.
    if (targetDeviceId) fields.targetDeviceId = targetDeviceId;
    await setDoc(
      doc(db, "users", currentUser.uid, "pendingInstalls", appId),
      fields
    );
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
  // Only the store page (aplicacoes.html) has search/category
  // controls; other grids (the landing page) show everything.
  const isStorePage = Boolean($("apps-search"));
  const visible = isStorePage ? visibleStoreApps() : STORE_APPS;
  if (isStorePage) {
    const countEl = $("apps-count");
    if (countEl) {
      countEl.textContent = tSite(
        visible.length === 1 ? "store_count_one" : "store_count",
        currentLanguage,
        { count: visible.length, total: STORE_APPS.length }
      );
    }
  }
  if (visible.length === 0) {
    const empty = document.createElement("div");
    empty.className = "apps-empty";
    const message = document.createElement("p");
    message.textContent = tSite("store_empty", currentLanguage);
    empty.appendChild(message);
    const clear = document.createElement("button");
    clear.type = "button";
    clear.className = "button";
    clear.textContent = tSite("store_clear", currentLanguage);
    clear.addEventListener("click", clearStoreFilters);
    empty.appendChild(clear);
    container.appendChild(empty);
    return;
  }
  for (const appInfo of visible) {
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

    const meta = document.createElement("p");
    meta.className = "app-meta";
    const categoryLabel = document.createElement("span");
    categoryLabel.className = "app-category";
    categoryLabel.textContent = storeCategoryLabel(
      appCategoryId(appInfo)
    );
    meta.appendChild(categoryLabel);
    const freeBadge = document.createElement("span");
    freeBadge.className = "badge badge-free";
    freeBadge.textContent = tSite("store_free", currentLanguage);
    meta.appendChild(freeBadge);
    card.appendChild(meta);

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
          void requestRemoteInstall(
            appInfo.id,
            retry,
            pending.targetDeviceId || ""
          )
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
        const installed = installedApps[appInfo.id] || [];
        const installedIds = new Set(
          installed.map((record) => record.deviceId)
        );
        const devicesWithoutApp = devices.filter(
          (device) => !installedIds.has(device.id)
        );
        if (installed.length > 0) {
          const names = installed.map((record) =>
            deviceDisplayName(record.deviceId, record.deviceName)
          );
          const status = document.createElement("p");
          status.className = "app-remote-status";
          status.dataset.remoteStatus = appInfo.id;
          status.textContent =
            names.length === 1
              ? `Já adicionada em: ${names[0]}.`
              : `Já adicionada em: ${names.join(", ")}.`;
          card.appendChild(status);
        }
        // Installed on every known device: no install option.
        // With no devices known yet (never opened the OS), or
        // with devices still missing the app, offer installing.
        if (devices.length === 0 || devicesWithoutApp.length > 0) {
          let targetSelect = null;
          if (devices.length > 1) {
            const label = document.createElement("label");
            label.className = "app-device-picker";
            label.textContent = "Instalar em: ";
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
            card.appendChild(label);
          }
          const installButton = document.createElement("button");
          installButton.className = "button button-primary";
          installButton.type = "button";
          installButton.textContent = "Instalar no meu C_A OS";
          installButton.addEventListener("click", () =>
            void requestRemoteInstall(
              appInfo.id,
              installButton,
              targetSelect ? targetSelect.value : ""
            )
          );
          card.appendChild(installButton);
        }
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
    if (device.trusted && !device.revoked) {
      const badge = document.createElement("span");
      badge.className = "badge";
      badge.textContent = "De confiança";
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
        await updateDoc(device.ref, {
          revoked: !device.revoked,
          // Revoking removes approval-only trust immediately.
          ...(device.revoked ? {} : { trusted: false }),
        });
      } catch (error) {
        showError($("devices-error"), `Não foi possível mudar a revogação: ${error.message}`);
      }
    });
    item.appendChild(revokeButton);

    const trustButton = document.createElement("button");
    trustButton.type = "button";
    trustButton.textContent = device.trusted
      ? "Deixar de confiar"
      : "Confiar";
    trustButton.addEventListener("click", async () => {
      try {
        await updateDoc(device.ref, { trusted: !device.trusted });
      } catch (error) {
        showError($("devices-error"), `Não foi possível mudar a confiança: ${error.message}`);
      }
    });
    item.appendChild(trustButton);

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
  badge.textContent = linked
    ? tSite("link_status_linked", currentLanguage)
    : tSite("link_status_not_linked", currentLanguage);
  statusEl.appendChild(badge);
}

// The Minecraft avatar is display only: it shows the name from the
// verified USC profile. It never proves the name belongs to the user.
function enrichUscAvatar(minecraftName) {
  const avatarEl = $("usc-avatar");
  if (!avatarEl || !linkedSection || !minecraftName) return;
  avatarEl.addEventListener("error", () => { avatarEl.hidden = true; }, { once: true });
  avatarEl.src = `${linkedSection.dataset.avatarBase}${encodeURIComponent(minecraftName)}/96.png`;
  avatarEl.hidden = false;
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
    if (nameEl) nameEl.textContent = usc.minecraftName ||
        tSite("link_no_minecraft", currentLanguage);
    const metaEl = $("usc-meta");
    if (metaEl) {
      metaEl.textContent = tSite("link_meta_linked", currentLanguage, {
        email: usc.email || "—",
        date: formatDate(toDate(usc.linkedAt)),
      });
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
          ? tSite("link_pixlet_premium_until", currentLanguage, {
              date: formatDate(new Date(pixlet.premiumUntil)),
            })
          : tSite("link_pixlet_no_premium", currentLanguage);
      metaEl.textContent = tSite("link_pixlet_meta", currentLanguage, {
        points: pixlet.points ?? 0,
        premium: premiumText,
        date: formatDate(toDate(pixlet.linkedAt)),
      });
    }
  }
}

// The tier drives the real perks (profile, accent color, badge;
// the OS adds the ppt game). Grants live in the admin-only
// premium/{uid} records (see firestore.rules) — never in a field
// the user can write as a grant. The tier itself is computed by
// computeTier (./premium.js), the same function the OS uses, from
// the admin UID, the grant and the verified links; the Firestore
// rules recompute it the same way (computedTier()) and refuse a
// profile whose tier does not match.
function currentPremiumTier() {
  return computeTier({
    isAdmin: Boolean(currentUser && currentUser.uid === ADMIN_UID),
    grant: premiumGrant,
    verifiedLinks:
      (linkedAccounts.usc ? 1 : 0) + (linkedAccounts.pixlet ? 1 : 0),
  });
}

function renderPremium() {
  const levelEl = $("premium-level");
  if (!levelEl) return;
  const tier = currentPremiumTier();
  levelEl.textContent =
    tier === "plus" && currentUser && currentUser.uid === ADMIN_UID
      ? "Premium Plus · Admin"
      : tierLabel(tier);
  const detailEl = $("premium-detail");
  if (detailEl) {
    detailEl.textContent =
      tier === "plus" && currentUser && currentUser.uid === ADMIN_UID
        ? tSite("premium_detail_admin", currentLanguage)
        : tierDetail(tier);
  }
  // The profile section shows the same tier (with the badge and
  // the color picker), and the site accent follows the profile.
  renderProfile();
  applySiteAccent();
}

// Profile (users/{uid}/profile/main): the display name, bio,
// accent color, tier and @nick. The tier is always the computed
// tier — the Firestore rules refuse a write whose tier does not
// match the writer's real tier, so a fake premium tier never
// lands. The document lives at profile/main: the old
// users/{uid}/profile path has an odd number of segments, never
// named a document, and profile saves always failed.
//
// The @nick is given by the site: when a signed-in user has none,
// one is generated from the display name (or email), uniquified
// with a numeric suffix, claimed in the nicks/{nick} registry and
// saved on the profile. People are then found by @nick — friend
// requests, the admin terminal and chat resolve it through the
// registry instead of asking for a UID.
function profileBadgeText(tier) {
  if (tier === "plus") return "★ Premium Plus";
  if (tier === "premium") return "★ Premium";
  return "";
}

function profileAccentHex(profile) {
  if (!profile) return null;
  if (profile.tier !== "premium" && profile.tier !== "plus") return null;
  if (isValidAccentKey(profile.accentColor)) {
    return PALETTE[profile.accentColor];
  }
  return null;
}

function applySiteAccent() {
  // The accent color is a Premium/Plus perk: paint the site with
  // the profile color, or fall back to the theme default (the CSS
  // --accent) when the tier does not qualify or there is no color.
  const hex = profileAccentHex(userProfile);
  if (hex) {
    document.documentElement.style.setProperty("--accent", hex);
  } else {
    document.documentElement.style.removeProperty("--accent");
  }
}

async function loadProfile() {
  userProfile = null;
  selectedAccentKey = DEFAULT_ACCENT_KEY;
  if (!currentUser) {
    renderProfile();
    applySiteAccent();
    return;
  }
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
          isValidNick(data.nick)) &&
        (data.minecraftName === undefined ||
          data.minecraftName === "" ||
          /^[A-Za-z0-9_]{3,16}$/.test(data.minecraftName)) &&
        (data.listed === undefined || typeof data.listed === "boolean")
      ) {
        userProfile = { nick: "", minecraftName: "", listed: false, ...data };
        selectedAccentKey = data.accentColor;
      }
    }
  } catch (error) {
    userProfile = null;
  }
  renderProfile();
  applySiteAccent();
  // The site gives the @nick: assign one when the account has
  // none yet (best effort — a refusal just retries next visit).
  void ensureOwnNick();
}

// Claim one exact @nick for the signed-in user. True when the
// claim landed (or the nick is already ours); false when somebody
// else has it. Claiming is create-only in the registry — the
// rules refuse an update, and creating over an existing document
// counts as an update — so a taken nick can never be stolen.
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
    // Lost a claim race, or the rules are not republished yet.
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
  const name =
    (userProfile && userProfile.displayName) ||
    (currentUser.email || "").split("@")[0] ||
    "Utilizador";
  const bio = (userProfile && userProfile.bio) || "";
  const accentColor =
    (userProfile && userProfile.accentColor) || DEFAULT_ACCENT_KEY;
  const tier = currentPremiumTier();
  const minecraftName = (userProfile && userProfile.minecraftName) || "";
  const listed = Boolean(userProfile && userProfile.listed);
  try {
    for (const candidate of nickCandidates(sanitizeNickBase(name))) {
      if (!(await claimNick(candidate))) continue;
      await setDoc(doc(db, "users", currentUser.uid, "profile", "main"), {
        displayName: name.slice(0, 30),
        bio,
        accentColor,
        tier,
        nick: candidate,
        minecraftName,
        listed,
      });
      userProfile = {
        displayName: name.slice(0, 30),
        bio,
        accentColor,
        tier,
        nick: candidate,
        minecraftName,
        listed,
      };
      selectedAccentKey = accentColor;
      renderProfile();
      applySiteAccent();
      directorySyncSignature = "";
      void syncDirectory();
      return;
    }
  } catch (error) {
    // Best effort: the profile section still works, and the next
    // visit tries again (e.g. after the rules are republished).
  }
}

function renderProfile() {
  const section = $("profile-section");
  if (!section || !currentUser) return;
  const tier = currentPremiumTier();
  const tierEl = $("profile-tier");
  if (tierEl) tierEl.textContent = tierLabel(tier);
  const badgeEl = $("profile-badge");
  if (badgeEl) {
    const badge = profileBadgeText(tier);
    badgeEl.textContent = badge;
    badgeEl.hidden = !badge;
  }
  const nameEl = $("profile-name");
  if (nameEl && document.activeElement !== nameEl) {
    nameEl.value =
      (userProfile && userProfile.displayName) ||
      (currentUser.email || "").split("@")[0] ||
      "";
  }
  const bioEl = $("profile-bio");
  if (bioEl && document.activeElement !== bioEl) {
    bioEl.value = (userProfile && userProfile.bio) || "";
  }
  const nick = (userProfile && userProfile.nick) || "";
  const nickDisplayEl = $("profile-nick-display");
  if (nickDisplayEl) {
    nickDisplayEl.textContent = isValidNick(nick)
      ? tSite("profile_nick_text", currentLanguage, { nick })
      : tSite("profile_nick_none", currentLanguage);
  }
  const nickEl = $("profile-nick");
  if (nickEl && document.activeElement !== nickEl) {
    nickEl.value = isValidNick(nick) ? "@" + nick : "";
  }
  const minecraftEl = $("profile-minecraft");
  if (minecraftEl && document.activeElement !== minecraftEl) {
    minecraftEl.value = (userProfile && userProfile.minecraftName) || "";
  }
  fillAvatar(
    $("profile-avatar"),
    userProfile,
    (userProfile && userProfile.displayName) ||
      (currentUser.email || "").split("@")[0],
  );
  const listedEl = $("profile-listed");
  if (listedEl) listedEl.checked = Boolean(userProfile && userProfile.listed);
  const presenceEl = $("presence-toggle");
  if (presenceEl) presenceEl.checked = !presenceOptedOut();
  void refreshFriendPushToggle();
  // The color picker is only shown when the tier qualifies for
  // color (Premium and Plus); the rest see the note instead.
  const qualifies = tier === "premium" || tier === "plus";
  const colorsWrap = $("profile-colors-wrap");
  if (colorsWrap) colorsWrap.hidden = !qualifies;
  const colorsNote = $("profile-colors-note");
  if (colorsNote) colorsNote.hidden = qualifies;
  const colorsEl = $("profile-colors");
  if (colorsEl) {
    colorsEl.innerHTML = "";
    if (qualifies) {
      for (const [key, hex] of Object.entries(PALETTE)) {
        const button = document.createElement("button");
        button.type = "button";
        button.className =
          "profile-color" + (key === selectedAccentKey ? " selected" : "");
        button.style.background = hex;
        button.title = key;
        button.setAttribute("aria-label", key);
        button.addEventListener("click", () => {
          selectedAccentKey = key;
          renderProfile();
        });
        colorsEl.append(button);
      }
    }
  }
}

async function saveProfile() {
  const statusEl = $("profile-status");
  const nameEl = $("profile-name");
  const bioEl = $("profile-bio");
  const nickEl = $("profile-nick");
  if (!currentUser || !nameEl || !bioEl) return;
  const name = nameEl.value.trim();
  const bio = bioEl.value.trim();
  if (name.length < 1 || name.length > 30) {
    if (statusEl) {
      statusEl.textContent = tSite("profile_name_required", currentLanguage);
    }
    return;
  }
  if (bio.length > 200) {
    if (statusEl) {
      statusEl.textContent = tSite("profile_save_failed", currentLanguage);
    }
    return;
  }
  const minecraftEl = $("profile-minecraft");
  const minecraftName = minecraftEl ? minecraftEl.value.trim() : "";
  if (!isValidMinecraftName(minecraftName)) {
    if (statusEl) {
      statusEl.textContent = tSite(
        "profile_minecraft_invalid",
        currentLanguage,
      );
    }
    return;
  }
  const listedEl = $("profile-listed");
  const listed = Boolean(listedEl && listedEl.checked);
  const oldNick = (userProfile && userProfile.nick) || "";
  let nick = oldNick;
  if (nickEl) {
    const wanted = nickEl.value.trim().replace(/^@/, "").toLowerCase();
    if (wanted && wanted !== oldNick) {
      if (!isValidNick(wanted)) {
        if (statusEl) {
          statusEl.textContent = tSite(
            "profile_nick_invalid",
            currentLanguage,
          );
        }
        return;
      }
      nick = wanted;
    }
  }
  const tier = currentPremiumTier();
  try {
    if (nick && nick !== oldNick) {
      // Claim the new nick first (create-only, so a taken nick is
      // refused), then save the profile, then free the old nick.
      // If the profile save fails after the claim, the user
      // briefly owns both nicks and the next save fixes it.
      if (!(await claimNick(nick))) {
        if (statusEl) {
          statusEl.textContent = tSite(
            "profile_nick_taken",
            currentLanguage,
          );
        }
        return;
      }
    }
    await setDoc(doc(db, "users", currentUser.uid, "profile", "main"), {
      displayName: name,
      bio,
      accentColor: selectedAccentKey,
      tier,
      nick,
      minecraftName,
      listed,
    });
    if (oldNick && nick !== oldNick) {
      try {
        await deleteDoc(doc(db, "nicks", oldNick));
      } catch (error) {
        // The old nick stays claimed; harmless, and a later save
        // can free it.
      }
    }
    userProfile = {
      displayName: name,
      bio,
      accentColor: selectedAccentKey,
      tier,
      nick,
      minecraftName,
      listed,
    };
    directorySyncSignature = "";
    await syncDirectory();
    if (statusEl) {
      statusEl.textContent = tSite("profile_saved", currentLanguage);
    }
  } catch (error) {
    if (statusEl) {
      statusEl.textContent = tSite("profile_save_failed", currentLanguage);
    }
    return;
  }
  renderProfile();
  applySiteAccent();
  if (!isValidNick(nick)) void ensureOwnNick();
}

on("profile-save", "click", () => void saveProfile());

on("presence-toggle", "change", (event) => {
  const show = Boolean(event.target.checked);
  try {
    if (show) {
      window.localStorage.removeItem(PRESENCE_OPT_OUT_KEY);
    } else {
      window.localStorage.setItem(PRESENCE_OPT_OUT_KEY, "1");
    }
  } catch (error) {
    // Private mode: applies this session only.
  }
  if (show) startPresence();
  else stopPresence(true);
});

// Direct friend push toggle (profile): writes friendPush on
// settings/push. Absent means on. Without notifications active
// in the app there is no document to toggle yet.
async function refreshFriendPushToggle() {
  const toggle = $("friend-push-toggle");
  if (!toggle || !currentUser) return;
  let saved = null;
  try {
    const snapshot = await getDoc(
      doc(db, "users", currentUser.uid, "settings", "push")
    );
    if (snapshot.exists()) saved = snapshot.data();
  } catch (error) {
    saved = null;
  }
  const hasPush = Boolean(saved && saved.enabled === true);
  toggle.checked = hasPush && saved.friendPush !== false;
  toggle.disabled = !hasPush;
}

on("friend-push-toggle", "change", async (event) => {
  const toggle = event.target;
  if (!currentUser) return;
  const on = Boolean(toggle.checked);
  const statusEl = $("profile-status");
  toggle.disabled = true;
  try {
    await updateDoc(
      doc(db, "users", currentUser.uid, "settings", "push"),
      { friendPush: on, updatedAt: serverTimestamp() }
    );
    if (statusEl) {
      statusEl.textContent = tSite(
        on ? "profile_friend_push_on" : "profile_friend_push_off",
        currentLanguage,
      );
    }
  } catch (error) {
    toggle.checked = !on;
    if (statusEl) {
      statusEl.textContent = tSite(
        "profile_friend_push_failed",
        currentLanguage,
      );
    }
  } finally {
    toggle.disabled = false;
    void refreshFriendPushToggle();
  }
});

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
      // Optional fields are only written when they hold a value
      // the Firestore rules accept (validLinkedAccount): a null
      // minecraftName / premiumUntil is refused, so an account
      // without one simply omits the field instead of failing
      // the whole link.
      const uscFields = {
        uid: credential.user.uid,
        verified: true,
        linkedAt: serverTimestamp(),
      };
      const uscEmail = credential.user.email || email;
      if (typeof uscEmail === "string" && uscEmail) {
        uscFields.email = uscEmail;
      }
      if (isValidMinecraftName(minecraftName) && minecraftName) {
        uscFields.minecraftName = minecraftName;
      }
      await setDoc(
        doc(db, "users", currentUser.uid, "linkedAccounts", "usc"),
        uscFields
      );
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
      // Same rule as the USC link above: optional fields are
      // omitted when empty, and numbers are written as integers
      // (the rules refuse null and non-integer values).
      const pixletFields = {
        uid: credential.user.uid,
        verified: true,
        linkedAt: serverTimestamp(),
      };
      const pixletEmail = credential.user.email || email;
      if (typeof pixletEmail === "string" && pixletEmail) {
        pixletFields.email = pixletEmail;
      }
      if (typeof points === "number" && Number.isFinite(points)) {
        pixletFields.points = Math.trunc(points);
      }
      const premiumMs =
        typeof premiumUntil === "number"
          ? premiumUntil
          : premiumUntil && typeof premiumUntil.toMillis === "function"
            ? premiumUntil.toMillis()
            : null;
      if (typeof premiumMs === "number" && Number.isFinite(premiumMs)) {
        pixletFields.premiumUntil = Math.trunc(premiumMs);
      }
      await setDoc(
        doc(db, "users", currentUser.uid, "linkedAccounts", "pixlet"),
        pixletFields
      );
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
  stopPresence(true);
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

// ---------- Web devices + site sign-in gate (2FA no site) ----------
//
// Every browser gets a persistent device id (localStorage) and
// a friendly name from the user agent, registered in
// users/{uid}/webDevices/{deviceId} at sign-in — the browser
// counterpart of OS devices, listed and revocable in the
// Shield/devices UI here and in the app. A revoked browser is
// refused immediately; a new browser always raises an entry
// warning (securityAlerts + best-effort push to the owner's
// phone), even with approval off. With login approval ON, an
// untrusted browser waits on the approval screen: a
// loginApprovals request (source "site") is created and the
// account stays hidden until the owner approves in the app or
// another trusted session (5-minute timeout, like the OS).
// Approving marks this browser trusted. Honest limit: this is
// an interface gate — the Firebase session exists behind it,
// the account UI and data stay blocked until approval, and
// the Firestore rules remain owner-only. No IP address is
// stored or checked anywhere: revocation is per browser.
const WEB_DEVICE_ID_KEY = "cao-web-device-id";
const GATE_TIMEOUT_MS = 5 * 60 * 1000;
let gatePassedUid = null;
let gateUnsubscribe = null;
let gateTimer = null;

function webDeviceId() {
  try {
    let id = window.localStorage.getItem(WEB_DEVICE_ID_KEY);
    if (!id) {
      id =
        window.crypto && typeof window.crypto.randomUUID === "function"
          ? window.crypto.randomUUID()
          : "web-" + Date.now().toString(36) + "-" +
            Math.random().toString(36).slice(2, 10);
      window.localStorage.setItem(WEB_DEVICE_ID_KEY, id);
    }
    return id;
  } catch (error) {
    return "web-ephemeral";
  }
}

function webDeviceName() {
  const ua = navigator.userAgent || "";
  const browser = /Edg\//.test(ua)
    ? "Edge"
    : /OPR\//.test(ua)
      ? "Opera"
      : /Firefox\//.test(ua)
        ? "Firefox"
        : /Chrome\//.test(ua)
          ? "Chrome"
          : /Safari\//.test(ua)
            ? "Safari"
            : "Navegador";
  const system = /Windows/.test(ua)
    ? "Windows"
    : /iPhone/.test(ua)
      ? "iPhone"
      : /iPad/.test(ua)
        ? "iPad"
        : /Android/.test(ua)
          ? "Android"
          : /Macintosh|Mac OS/.test(ua)
            ? "Mac"
            : /C_A OS/.test(ua)
                ? "C_A OS"
                : /Linux/.test(ua)
                  ? "Linux"
              : "";
  return system ? `${browser} · ${system}` : browser;
}

function showAuthMessage(key) {
  if (!authErrorEl) return;
  authErrorEl.textContent = tSite(key, currentLanguage);
  authErrorEl.hidden = false;
}

// Best-effort push to the owner's own phone subscription
// (settings/push, owner-only). Relay first (Puter Worker,
// server-side — the direct browser POST is refused by CORS at
// Apple, confirmed live), direct browser send as fallback;
// the alert/request document is the reliable record, the app
// announces it live, and the running OS is the last fallback
// sender. The relay URL lives in conta.html's data-push-relay
// attribute (URL policy), never as a literal here. Never
// blocks the sign-in flow.
async function sendOwnPush(payload) {
  try {
    if (!currentUser) return;
    const relayUrl = document.body
      ? document.body.dataset.pushRelay || ""
      : "";
    if (relayUrl) {
      const relay = await sendPushViaRelay(
        relayUrl,
        currentUser,
        currentUser.uid,
        payload
      );
      if (relay.state === "accepted") return;
    }
    const snapshot = await getDoc(
      doc(db, "users", currentUser.uid, "settings", "push")
    );
    if (!snapshot.exists()) return;
    await sendWebPush(snapshot.data(), payload);
  } catch (error) {
    // Best-effort only.
  }
}

async function writeEntryAlert(user, type, deviceId, deviceName, title) {
  let alertId = "";
  try {
    const ref = await addDoc(
      collection(db, "users", user.uid, "securityAlerts"),
      {
        type,
        deviceId,
        deviceName,
        createdAt: serverTimestamp(),
      }
    );
    alertId = ref.id;
  } catch (error) {
    // Rules unpublished/offline: the warning is best-effort.
  }
  void sendOwnPush({
    title,
    body: deviceName,
    tag: alertId ? `alert-${alertId}` : `alert-${type}-${deviceId}`,
    url: "./#shield",
  });
}

function cleanupGate() {
  if (gateOwnerUnsubscribe) gateOwnerUnsubscribe();
  gateOwnerUnsubscribe = null;
  if (gateUnsubscribe) gateUnsubscribe();
  gateUnsubscribe = null;
  if (gateTimer) window.clearTimeout(gateTimer);
  gateTimer = null;
  const gate = $("approval-gate");
  if (gate) gate.hidden = true;
}

let gateOwnerUnsubscribe = null;
let gateOwnerApprovalId = null;

function ownerApprovalDeps() {
  return {
    pushEntry: async (payload) => {
      const entryRef = push(ref(rtdb, "ownerApprovals"), payload);
      await entryRef;
      return entryRef.key;
    },
    watchEntry: (id, callback) =>
      onValue(ref(rtdb, `ownerApprovals/${id}`), (snapshot) =>
        callback(snapshot.exists() ? snapshot.val() : null)
      ),
    removeEntry: (id) => rtdbRemove(ref(rtdb, `ownerApprovals/${id}`)),
  };
}

function ensureGateElement() {
  let gate = $("approval-gate");
  if (gate) return gate;
  // Pages other than conta.html have no gate markup; build the
  // same waiting screen so the account stays blocked anywhere.
  gate = document.createElement("section");
  gate.id = "approval-gate";
  gate.className = "auth-panel";
  const title = document.createElement("h2");
  title.textContent = tSite("gate_title", currentLanguage);
  const text = document.createElement("p");
  text.textContent = tSite("gate_text", currentLanguage);
  const honest = document.createElement("p");
  honest.className = "honest-note";
  honest.textContent = tSite("gate_honest", currentLanguage);
  const cancel = document.createElement("button");
  cancel.type = "button";
  cancel.className = "button";
  cancel.textContent = tSite("gate_cancel", currentLanguage);
  cancel.addEventListener("click", () => void signOut(auth));
  gate.append(title, text, honest, cancel);
  document.querySelector("main")?.append(gate);
  return gate;
}

async function runSiteGate(user, openAccount) {
  if (gatePassedUid === user.uid) {
    openAccount(user);
    return;
  }
  if (authSection) authSection.hidden = true;
  if (appSection) appSection.hidden = true;
  const deviceId = webDeviceId();
  const deviceRef = doc(db, "users", user.uid, "webDevices", deviceId);
  try {
    const snapshot = await getDoc(deviceRef);
    let device;
    if (snapshot.exists()) {
      device = snapshot.data();
      if (device.revoked === true) {
        await writeEntryAlert(
          user,
          "revoked_web_device_login",
          deviceId,
          device.name || webDeviceName(),
          "Navegador revogado tentou entrar — C_A Shield"
        );
        showAuthMessage("gate_revoked");
        await signOut(auth);
        return;
      }
      updateDoc(deviceRef, { lastSeenAt: serverTimestamp() }).catch(
        () => {}
      );
    } else {
      device = { name: webDeviceName(), revoked: false, trusted: false };
      await setDoc(deviceRef, {
        name: device.name,
        createdAt: serverTimestamp(),
        lastSeenAt: serverTimestamp(),
        revoked: false,
        trusted: false,
      });
      // Entry warning for a new browser: always on, even with
      // approval off, so a sign-in somewhere new is never silent.
      await writeEntryAlert(
        user,
        "site_login_new_device",
        deviceId,
        device.name,
        "Novo dispositivo web — C_A Shield"
      );
    }
    let authMode = "password";
    try {
      const setting = await getDoc(
        doc(db, "users", user.uid, "settings", "security")
      );
      authMode = normalizeAuthMode(
        setting.exists() ? setting.data() : {}
      );
    } catch (error) {
      authMode = "password";
    }
    if (!authModeNeedsApproval(authMode, device.trusted === true)) {
      gatePassedUid = user.uid;
      openAccount(user);
      return;
    }
    // Untrusted browser + approval on: wait for the owner.
    const gate = ensureGateElement();
    gate.hidden = false;
    const sessionKey = `cao-gate-request-${user.uid}`;
    let requestRef = null;
    try {
      const existingId = window.sessionStorage.getItem(sessionKey);
      if (existingId) {
        const existing = await getDoc(
          doc(db, "users", user.uid, "loginApprovals", existingId)
        );
        if (existing.exists() && existing.data().status === "pending") {
          requestRef = existing.ref;
        }
      }
    } catch (error) {
      requestRef = null;
    }
    if (!requestRef) {
      requestRef = await addDoc(
        collection(db, "users", user.uid, "loginApprovals"),
        {
          deviceId,
          deviceName: device.name || webDeviceName(),
          source: "site",
          createdAt: serverTimestamp(),
          status: "pending",
        }
      );
      try {
        window.sessionStorage.setItem(sessionKey, requestRef.id);
      } catch (error) {
        // Session storage unavailable: a fresh request per page.
      }
      void sendOwnPush({
        title: "Pedido de login — C_A Shield",
        body: `${device.name || webDeviceName()} quer entrar no site. Aprova na app.`,
        tag: `approval-${requestRef.id}`,
        url: "./#shield",
      });
    }
    // Shortcut RTDB (so Miguel): mirror this login request
    // into ownerApprovals kind "login" and apply the Shortcut
    // decision here, once. App approval still works; whichever
    // decision lands first in Firestore wins.
    if (user.uid === ADMIN_UID) {
      const ownerKey = `cao-gate-owner-${user.uid}`;
      let ownerId = null;
      try { ownerId = window.sessionStorage.getItem(ownerKey); } catch (error) {}
      const expectedHash = await loginContentHash(requestRef.id, deviceId);
      if (!ownerId) {
        ownerId = await createLoginOwnerApproval(ownerApprovalDeps(), {
          loginApprovalId: requestRef.id,
          deviceId,
          deviceName: device.name || webDeviceName(),
          source: "site",
        });
        if (ownerId) {
          try { window.sessionStorage.setItem(ownerKey, ownerId); } catch (error) {}
        }
      }
      gateOwnerApprovalId = ownerId;
      if (ownerId) {
        gateOwnerUnsubscribe = watchLoginOwnerApproval(
          ownerApprovalDeps(), ownerId, expectedHash, async (decision) => {
            try {
              const current = await getDoc(requestRef);
              if (!current.exists() || current.data().status !== "pending") return;
              await updateDoc(requestRef, {
                status: decision === "approve" ? "approved" : "denied",
                decidedAt: serverTimestamp(),
              });
            } catch (error) {}
            void removeLoginOwnerApproval(ownerApprovalDeps(), ownerId);
            try { window.sessionStorage.removeItem(ownerKey); } catch (error) {}
          }
        );
      }
    }
    gateTimer = window.setTimeout(async () => {
      cleanupGate();
      showAuthMessage("gate_timeout");
      await signOut(auth);
    }, GATE_TIMEOUT_MS);
    gateUnsubscribe = onSnapshot(requestRef, async (decision) => {
      if (!decision.exists()) return;
      const status = decision.data().status;
      if (status === "approved") {
        if (gateOwnerApprovalId) void removeLoginOwnerApproval(ownerApprovalDeps(), gateOwnerApprovalId);
        cleanupGate();
        try {
          window.sessionStorage.removeItem(sessionKey);
        } catch (error) {}
        updateDoc(deviceRef, {
          trusted: true,
          lastSeenAt: serverTimestamp(),
        }).catch(() => {});
        gatePassedUid = user.uid;
        openAccount(user);
      } else if (status === "denied") {
        if (gateOwnerApprovalId) void removeLoginOwnerApproval(ownerApprovalDeps(), gateOwnerApprovalId);
        cleanupGate();
        try {
          window.sessionStorage.removeItem(sessionKey);
        } catch (error) {}
        showAuthMessage("gate_denied");
        await signOut(auth);
      }
    });
  } catch (error) {
    // Rules unpublished or offline: the gate cannot run, so
    // sign-in proceeds as before (fail-open, like the OS when
    // the approval setting is unreadable) rather than locking
    // the owner out of their own account.
    cleanupGate();
    gatePassedUid = user.uid;
    openAccount(user);
  }
}

on("approval-gate-cancel", "click", () => void signOut(auth));

// Web devices list (devices tab): browsers alongside OS
// devices, clearly labelled, with revoke/un-revoke, trust,
// rename and remove. Revoking the browser you are using ends
// this session too.
function watchWebDevices(user) {
  if (unsubscribeWebDevices) unsubscribeWebDevices();
  const section = $("web-devices");
  if (!section) return;
  section.hidden = false;
  const listEl = $("web-devices-list");
  const statusEl = $("web-devices-status");
  if (!listEl || !statusEl) return;
  unsubscribeWebDevices = onSnapshot(
    query(
      collection(db, "users", user.uid, "webDevices"),
      orderBy("lastSeenAt", "desc"),
      limit(20)
    ),
    (snapshot) => {
      webDevices = snapshot.docs.map((entryDoc) => ({
        id: entryDoc.id,
        ...entryDoc.data(),
      }));
      const own = webDevices.find((entry) => entry.id === webDeviceId());
      if (own && own.revoked === true && gatePassedUid === user.uid) {
        showAuthMessage("gate_revoked");
        void signOut(auth);
        return;
      }
      listEl.innerHTML = "";
      statusEl.textContent = webDevices.length
        ? tSite("webdevices_count", currentLanguage, {
            count: webDevices.length,
          })
        : tSite("webdevices_none", currentLanguage);
      for (const entry of webDevices) {
        const item = document.createElement("li");
        const text = document.createElement("p");
        const marks = [];
        if (entry.id === webDeviceId()) {
          marks.push(tSite("webdevices_this", currentLanguage));
        }
        if (entry.trusted) {
          marks.push(tSite("webdevices_trusted", currentLanguage));
        }
        if (entry.revoked) {
          marks.push(tSite("webdevices_revoked", currentLanguage));
        }
        text.textContent =
          `${entry.name || "Navegador"}` +
          (marks.length ? ` (${marks.join(", ")})` : "") +
          ` · ${tSite("webdevices_last_seen", currentLanguage)} ` +
          formatDate(toDate(entry.lastSeenAt));
        item.append(text);
        const actions = [
          [
            entry.revoked ? "webdevices_unrevoke" : "webdevices_revoke",
            entry.revoked
              ? { revoked: false }
              : { revoked: true, trusted: false },
          ],
          [
            entry.trusted ? "webdevices_untrust" : "webdevices_trust",
            { trusted: !entry.trusted },
          ],
        ];
        for (const [key, patch] of actions) {
          const button = document.createElement("button");
          button.type = "button";
          button.className = "button";
          button.textContent = tSite(key, currentLanguage);
          button.addEventListener("click", () =>
            void updateWebDevice(entry.id, patch)
          );
          item.append(button);
        }
        const rename = document.createElement("button");
        rename.type = "button";
        rename.className = "button";
        rename.textContent = tSite("webdevices_rename", currentLanguage);
        rename.addEventListener("click", () => {
          const name = window.prompt(
            tSite("webdevices_name_prompt", currentLanguage),
            entry.name || ""
          );
          if (name && name.trim()) {
            void updateWebDevice(entry.id, {
              name: name.trim().slice(0, 60),
            });
          }
        });
        const remove = document.createElement("button");
        remove.type = "button";
        remove.className = "button";
        remove.textContent = tSite("webdevices_remove", currentLanguage);
        remove.addEventListener("click", () =>
          void removeWebDevice(entry.id)
        );
        item.append(rename, remove);
        listEl.append(item);
      }
    },
    (error) => {
      statusEl.textContent = tSite("webdevices_error", currentLanguage);
    }
  );
}

async function updateWebDevice(deviceId, patch) {
  const statusEl = $("web-devices-status");
  if (!currentUser) return;
  try {
    await updateDoc(
      doc(db, "users", currentUser.uid, "webDevices", deviceId),
      patch
    );
  } catch (error) {
    if (statusEl) {
      statusEl.textContent = tSite(
        "webdevices_action_error",
        currentLanguage
      );
    }
  }
}

async function removeWebDevice(deviceId) {
  const statusEl = $("web-devices-status");
  if (!currentUser) return;
  try {
    await deleteDoc(
      doc(db, "users", currentUser.uid, "webDevices", deviceId)
    );
  } catch (error) {
    if (statusEl) {
      statusEl.textContent = tSite(
        "webdevices_action_error",
        currentLanguage
      );
    }
  }
}

onAuthStateChanged(auth, (user) => {
  currentUser = user;
  updateAdminNav(user);
  if (!user) {
    if (authSection) authSection.hidden = false;
    if (appSection) appSection.hidden = true;
    cleanupGate();
    gatePassedUid = null;
  }
  if (!user) {
    if (unsubscribeDevices) unsubscribeDevices();
    unsubscribeDevices = null;
    if (unsubscribeLinked) unsubscribeLinked();
    unsubscribeLinked = null;
    devices = [];
    linkedAccounts = { usc: null, pixlet: null };
    premiumGrant = null;
    userProfile = null;
    selectedAccentKey = DEFAULT_ACCENT_KEY;
    friendProfiles.clear();
    stopPresence(false);
    stopPresenceListeners();
    directorySyncSignature = "";
    if (statusEl) statusEl.textContent = "";
    const adminReports = $("admin-reports");
    if (adminReports) adminReports.hidden = true;
    const adminWarnings = $("admin-warnings");
    if (adminWarnings) adminWarnings.hidden = true;
    for (const id of ["admin-reports-list", "admin-warnings-list"]) {
      const list = $(id);
      if (list) list.textContent = "";
    }
    for (const id of ["admin-reports-status", "admin-warnings-status",
                      "punishment-notice-text"]) {
      const el = $(id);
      if (el) el.textContent = "";
    }
    const punishmentNotice = $("punishment-notice");
    if (punishmentNotice) punishmentNotice.hidden = true;
    const accessLogSection = $("access-log");
    if (accessLogSection) accessLogSection.hidden = true;
    if (unsubscribeLoginApprovals) unsubscribeLoginApprovals();
    unsubscribeLoginApprovals = null;
    const loginApprovalsSection = $("login-approvals");
    if (loginApprovalsSection) loginApprovalsSection.hidden = true;
    if (unsubscribeSecurityAlerts) unsubscribeSecurityAlerts();
    unsubscribeSecurityAlerts = null;
    const securityAlertsSection = $("security-alerts");
    if (securityAlertsSection) securityAlertsSection.hidden = true;
    if (unsubscribeNotifications) unsubscribeNotifications();
    unsubscribeNotifications = null;
    if (unsubscribeWebDevices) unsubscribeWebDevices();
    unsubscribeWebDevices = null;
    webDevices = [];
    const webDevicesSection = $("web-devices");
    if (webDevicesSection) webDevicesSection.hidden = true;
    const notificationsSection = $("friend-notifications");
    if (notificationsSection) notificationsSection.hidden = true;
    if (unsubscribeFriendshipsA) unsubscribeFriendshipsA();
    unsubscribeFriendshipsA = null;
    if (unsubscribeFriendshipsB) unsubscribeFriendshipsB();
    unsubscribeFriendshipsB = null;
    friendships = [];
    renderFriendships();
    updateWikiReportForm();
    watchPendingInstalls(null);
    watchInstalledApps(null);
    renderLinkedAccounts();
    renderPremium();
    if (contaGestao) contaGestao.setUser(null);
    // Sign-out keeps the visitor language (manual choice or
    // browser locale, decided by cao-lang.js) — never force PT.
    setSiteLanguage(window.CAO_LANG || "pt");
    return;
  }
  void runSiteGate(user, openAccount);
});

let accountHashScrolled = false;
function openAccount(user) {
  if (authSection) authSection.hidden = true;
  if (appSection) appSection.hidden = false;
  if (appSection && !accountHashScrolled) {
    const targetId = window.location.hash.slice(1);
    if (["link-pixlet", "link-usc", "ecosystem", "profile-section",
         "conta-gestao"].includes(targetId)) {
      accountHashScrolled = true;
      window.requestAnimationFrame(() => {
        const target = $(targetId);
        if (target) target.scrollIntoView({ block: "start" });
      });
    }
  }
  if (appSection) {
    renderAccount(user);
    if (contaGestao) contaGestao.setUser(user);
    watchLinkedAccounts(user);
    void refreshPremiumGrant();
    void loadProfile();
    if (statusEl) statusEl.textContent = tSite("session_signed_in", currentLanguage, { email: user.email });
  }
  // Devices are watched on every page, not just the account
  // page: the apps page needs them for the "Já adicionada" state
  // and the device picker. renderDevices guards the missing list.
  watchDevices(user);
  updateWikiReportForm();
  void loadAdminReports();
  void loadAdminWarnings();
  void loadAccessLog();
  void loadLanguagePreference();
  void loadLoginApprovalSetting();
  void loadPunishmentNotice();
  watchLoginApprovals(user);
  watchSecurityAlerts(user);
  watchNotifications(user);
  watchPendingInstalls(user);
  watchInstalledApps(user);
  watchFriendships(user);
  watchWebDevices(user);
  startPresence();
}

// ---------- Language ----------
// Precedence (30 Dec 2026): manual PT/EN choice (nav selector, no
// account needed, localStorage "cao-app-language" shared with the
// app) > account preference (Firestore
// users/{uid}/settings/preferences "language", written from the
// selector on the account page) > browser locale (pt* -> PT,
// anything else -> EN). cao-lang.js decides before first paint and
// exposes window.CAO_LANG / window.CAO_LANG_SOURCE ("saved" when a
// manual choice exists); the account preference is applied only
// when there is no manual choice, so it never overrides one.
let currentLanguage = "pt";
let currentTheme = "auto";

function setSiteLanguage(code) {
  currentLanguage = applyLanguage(code);
  const select = $("language-select");
  if (select) select.value = currentLanguage;
  if (contaGestao) contaGestao.refresh();
  // Dynamic account text (Premium banner, linked-account meta)
  // follows the language too; both renderers guard missing nodes.
  renderLinkedAccounts();
  renderPremium();
  // Dynamic store labels (chips, category, "Grátis", count).
  renderStoreChips();
  renderAllAppGrids();
}

// Account theme (Batch C): dark/light/auto in the same
// preferences document. The inline head script applied the
// cached value before paint on every page; this reconciles
// with the account and keeps the cache + selector in step.
const siteDarkScheme = window.matchMedia("(prefers-color-scheme: dark)");

function applySiteTheme(preference) {
  currentTheme = normalizeTheme(preference);
  document.documentElement.dataset.theme = resolveTheme(
    currentTheme,
    siteDarkScheme.matches
  );
  document.documentElement.dataset.themePreference = currentTheme;
  const select = $("theme-select");
  if (select) select.value = currentTheme;
  try {
    localStorage.setItem("cao-site-theme", currentTheme);
    localStorage.setItem("cao-app-theme", currentTheme);
  } catch (error) {
    // Cache is best-effort; the account preference still saves.
  }
}

siteDarkScheme.addEventListener("change", () => {
  if (currentTheme === "auto") applySiteTheme("auto");
});

async function loadLanguagePreference() {
  if (!currentUser) return;
  try {
    const snapshot = await getDoc(
      doc(db, "users", currentUser.uid, "settings", "preferences")
    );
    if (snapshot.exists()) {
      const data = snapshot.data();
      if (
        typeof data.language === "string" &&
        window.CAO_LANG_SOURCE !== "saved"
      ) {
        // Soft-apply: phrase pass + selector follow the account
        // language without writing the manual-choice key.
        if (typeof window.caoApplyLanguage === "function") {
          window.caoApplyLanguage(data.language);
        } else {
          setSiteLanguage(data.language);
        }
      }
      applySiteTheme(data.theme);
    }
  } catch (error) {
    // Unpublished rules / offline: keep the detected language.
  }
}

async function setLanguagePreference(code) {
  const statusEl = $("language-status");
  const language = normalizeLanguage(code);
  if (!currentUser) return;
  try {
    await setDoc(
      doc(db, "users", currentUser.uid, "settings", "preferences"),
      { language, theme: currentTheme, updatedAt: serverTimestamp() }
    );
    // Account selector = also the manual choice on this browser:
    // persist the shared key and run the phrase pass.
    if (typeof window.caoSetLanguage === "function") {
      window.caoSetLanguage(language);
    } else {
      setSiteLanguage(language);
    }
    if (statusEl) {
      statusEl.textContent = tSite("language_saved", currentLanguage);
    }
  } catch (error) {
    if (statusEl) {
      statusEl.textContent = tSite("language_not_saved", currentLanguage);
    }
    const select = $("language-select");
    if (select) select.value = currentLanguage;
  }
}

on("language-select", "change", (event) => {
  void setLanguagePreference(event.target.value);
});

async function setThemePreference(code) {
  const statusEl = $("theme-status");
  const theme = normalizeTheme(code);
  applySiteTheme(theme);
  if (!currentUser) return;
  try {
    await setDoc(
      doc(db, "users", currentUser.uid, "settings", "preferences"),
      {
        language: currentLanguage,
        theme,
        updatedAt: serverTimestamp(),
      }
    );
    if (statusEl) {
      statusEl.textContent = tSite("theme_saved", currentLanguage);
    }
  } catch (error) {
    if (statusEl) {
      statusEl.textContent = tSite("theme_not_saved", currentLanguage);
    }
  }
}

on("theme-select", "change", (event) => {
  void setThemePreference(event.target.value);
});

// The page starts in the language cao-lang.js detected before
// paint (manual choice, else browser locale); a signed-in session
// then applies the account preference only if there is no manual
// choice. The nav PT/EN selector (cao-lang.js) switches live.
// The theme starts from the cache the inline script applied.
setSiteLanguage(window.CAO_LANG || "pt");
document.addEventListener("cao-language", (event) => {
  const lang = event.detail && event.detail.lang;
  if (lang && lang !== currentLanguage) setSiteLanguage(lang);
  if (wikiPages.length) {
    renderWikiList(($("wiki-search") || {}).value || "");
    if (wikiCurrentId) showWikiPage(wikiCurrentId);
  }
});
try {
  applySiteTheme(
    localStorage.getItem("cao-site-theme") ||
      localStorage.getItem("cao-app-theme")
  );
} catch (error) {
  applySiteTheme("auto");
}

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
    page.title_en || "",
    page.summary_en || "",
    page.body_en || "",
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
    item.textContent =
      currentLanguage === "en"
        ? "No page matches your search."
        : "Nenhuma página corresponde à procura.";
    listEl.append(item);
    return;
  }
  for (const page of visible) {
    const item = document.createElement("li");
    const link = document.createElement("a");
    link.href = `wiki.html?page=${encodeURIComponent(page.id)}`;
    link.textContent =
      currentLanguage === "en" && page.title_en ? page.title_en : page.title;
    link.addEventListener("click", (event) => {
      event.preventDefault();
      showWikiPage(page.id);
      window.history.replaceState(null, "", link.href);
    });
    const summary = document.createElement("p");
    summary.className = "wiki-summary";
    summary.textContent =
      currentLanguage === "en" && page.summary_en
        ? page.summary_en
        : page.summary;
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
  if (titleEl)
    titleEl.textContent =
      currentLanguage === "en" && page.title_en ? page.title_en : page.title;
  if (metaEl) {
    metaEl.textContent =
      currentLanguage === "en"
        ? `Updated on ${page.updated} · ${page.kind === "erro" ? "Error" : "Guide"}`
        : `Atualizada em ${page.updated} · ${
            page.kind === "erro" ? "Erro" : "Guia"
          }`;
  }
  if (bodyEl)
    bodyEl.textContent =
      currentLanguage === "en" && page.body_en ? page.body_en : page.body;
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
    showError(
      errorEl,
      currentLanguage === "en"
        ? "Could not load the wiki. Try reloading the page."
        : "Não foi possível carregar a wiki. Tenta recarregar a página."
    );
  }
}

// Live GitHub statistics (index.html): numbers read right now
// from the public repository API — total commits, latest commit,
// open issues, forks and contributors. The API address lives in
// a data attribute on #github-stats in index.html, never in this
// file, so the audit's Firebase-CDN-only rule still holds. The
// public API needs no sign-in (60 requests per hour per address,
// shared by the three reads below); a failed read leaves the
// static numbers in place and says so. No user, download or
// uptime figures exist here — only what the public API returns.
function lastPageFromLink(header) {
  if (typeof header !== "string") return null;
  const match = header.match(/<[^>]*[?&]page=(\d+)[^>]*>;\s*rel="last"/);
  if (!match) return null;
  const page = Number.parseInt(match[1], 10);
  return Number.isFinite(page) && page > 0 ? page : null;
}

async function fetchGithubJson(url) {
  const response = await fetch(url, {
    headers: { Accept: "application/vnd.github+json" },
  });
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return {
    data: await response.json(),
    link: response.headers.get("Link"),
  };
}

async function loadGithubStats() {
  const block = $("github-stats");
  if (!block) return;
  const api = block.dataset.githubApi;
  const statusEl = $("stats-status");
  if (!api) return;
  const set = (id, value) => {
    const el = $(id);
    if (el) el.textContent = value;
  };
  if (statusEl) statusEl.textContent = tSite("stats_loading", currentLanguage);
  try {
    const [repo, commits, contributors] = await Promise.all([
      fetchGithubJson(api),
      fetchGithubJson(`${api}/commits?per_page=1`),
      fetchGithubJson(`${api}/contributors?per_page=1`),
    ]);
    const totalCommits = lastPageFromLink(commits.link);
    if (totalCommits !== null) set("stats-commits", String(totalCommits));
    const latest = Array.isArray(commits.data) ? commits.data[0] : null;
    if (latest && typeof latest.sha === "string") {
      const date = latest.commit && latest.commit.author
        ? formatDate(latest.commit.author.date)
        : "";
      set(
        "stats-latest",
        `${latest.sha.slice(0, 7)}${date && date !== "—" ? ` · ${date}` : ""}`
      );
    }
    if (repo.data && typeof repo.data.open_issues_count === "number") {
      set("stats-issues", String(repo.data.open_issues_count));
    }
    if (repo.data && typeof repo.data.forks_count === "number") {
      set("stats-forks", String(repo.data.forks_count));
    }
    const totalContributors = lastPageFromLink(contributors.link);
    if (totalContributors !== null) {
      set("stats-contributors", String(totalContributors));
    }
    if (statusEl) statusEl.textContent = "";
  } catch (error) {
    if (statusEl) statusEl.textContent = tSite("stats_failed", currentLanguage);
  }
}


async function loadPcStats() {
  const block = $("pc-stats"); if (!block) return;
  const url = block.dataset.statsUrl; const el = $("stats-pcs"); const note = $("stats-pcs-note");
  if (!url || !el) return;
  try {
    const r = await fetch(url); if (!r.ok) throw new Error("http");
    const data = await r.json();
    const n = data && typeof data === "object" ? Object.keys(data).length : 0;
    el.textContent = String(n);
    if (n === 0 && note) note.textContent += " Ainda sem registos — a contagem está a começar.";
  } catch (e) { el.textContent = "—"; if (note) note.textContent += " Leitura indisponível agora; nenhum número inventado."; }
}

// Reports: a signed-in user reports a problem on the wiki page they
// are reading. The report is pushed to the Realtime Database
// (reports/{pushId}: uid, pageId, message, email, createdAt as an
// ISO string), validated by the RTDB rules before it is stored.
// Reports written before the migration still live in Firestore
// (users/{uid}/reports/{reportId}) and are NOT shown here.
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
    await push(ref(rtdb, "reports"), {
      uid: currentUser.uid,
      pageId: wikiCurrentId,
      message,
      email: currentUser.email,
      createdAt: new Date().toISOString(),
    });
    messageEl.value = "";
    statusEl.textContent = "Report enviado. Obrigado!";
  } catch (error) {
    statusEl.textContent = "Não foi possível enviar o report. Tenta novamente.";
  }
}

// Admin-only reports view (conta.html): the admin reads reports from
// the Realtime Database (reports/{pushId}), newest first. The RTDB
// rules let only the admin read them; the database needs its
// databaseURL in firebase-config.js and the RTDB rules published.
// Reports written before the migration still live in Firestore
// (users/{uid}/reports/{reportId}) and are NOT shown here.

// Admin RTDB reads (reports/hackWarnings): ordered query needs
// ".indexOn": "createdAt" in the RTDB rules; published rules lacked
// it, so Firebase refused the query ("Index not defined") and both
// admin lists errored. Try ordered first, fall back to a plain read
// (admin-only in rules) and sort/limit in the client, so the lists
// work before and after the indexed rules are pasted.
async function getAdminNode(node) {
  try {
    return await get(
      rtdbQuery(ref(rtdb, node), orderByChild("createdAt"), limitToLast(50))
    );
  } catch (error) {
    return get(ref(rtdb, node));
  }
}

async function loadAdminReports() {
  const section = $("admin-reports");
  if (!section || !currentUser || currentUser.uid !== ADMIN_UID) return;
  section.hidden = false;
  const listEl = $("admin-reports-list");
  const statusEl = $("admin-reports-status");
  if (!listEl || !statusEl) return;
  statusEl.textContent = "A carregar…";
  try {
    const snapshot = await getAdminNode("reports");
    const data = snapshot.val();
    listEl.innerHTML = "";
    if (!data) {
      statusEl.textContent = "Ainda não há reports.";
      return;
    }
    const reports = Object.values(data)
      .filter((report) => report && typeof report.message === "string")
      .sort((a, b) =>
        String(b.createdAt || "").localeCompare(String(a.createdAt || ""))
      )
      .slice(0, 50);
    if (reports.length === 0) {
      statusEl.textContent = "Ainda não há reports.";
      return;
    }
    for (const report of reports) {
      const item = document.createElement("li");
      item.className = "report-item";
      const header = document.createElement("p");
      header.textContent = `${report.pageId || "—"} · ${report.email || "—"} · ${formatDate(toDate(report.createdAt))}`;
      const body = document.createElement("p");
      body.textContent = report.message || "";
      item.append(header, body);
      listEl.append(item);
    }
    statusEl.textContent = `${reports.length} report(s).`;
  } catch (error) {
    statusEl.textContent =
      "Não foi possível carregar os reports. Verifica as regras da Realtime Database no Console do Firebase.";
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
  statusEl.textContent = tSite("accesslog_loading", currentLanguage);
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
      statusEl.textContent = tSite("accesslog_empty", currentLanguage);
      return;
    }
    for (const entryDoc of snapshot.docs) {
      const entry = entryDoc.data();
      const device = (entry.deviceId || "—").slice(0, 12);
      const item = document.createElement("li");
      item.textContent = `${formatDate(toDate(entry.createdAt))} · ${device} · ${entry.method || "—"} · ${entry.result || "—"}`;
      listEl.append(item);
    }
    statusEl.textContent = tSite("accesslog_count", currentLanguage, { count: snapshot.size });
  } catch (error) {
    statusEl.textContent = tSite("accesslog_error", currentLanguage);
  }
}

// Login approval (notification centre, conta.html): the per-user
// 2FA setting and the pending sign-in requests. The setting lives
// in users/{uid}/settings/security (loginApproval bool); the OS
// reads it after the password sign-in and, when it is on, waits
// for the user to approve the request here. Only the owner reads
// or writes their own setting and requests — not even the admin.
function authModeStatusKey(mode) {
  return mode === "approval-only"
    ? "auth_mode_approval_only_status"
    : mode === "password-approval"
      ? "auth_mode_password_approval_status"
      : "auth_mode_password_status";
}

async function loadLoginApprovalSetting() {
  const section = $("login-approvals");
  if (!section || !currentUser) return;
  section.hidden = false;
  const select = $("auth-mode-select");
  const statusEl = $("login-approval-status");
  if (!select || !statusEl) return;
  try {
    const snapshot = await getDoc(
      doc(db, "users", currentUser.uid, "settings", "security")
    );
    const mode = normalizeAuthMode(
      snapshot.exists() ? snapshot.data() : {}
    );
    select.value = mode;
    select.dataset.mode = mode;
    statusEl.textContent = tSite(authModeStatusKey(mode), currentLanguage);
  } catch (error) {
    statusEl.textContent = tSite("approvals_load_error", currentLanguage);
  }
}

async function setAuthModeSetting(mode) {
  const statusEl = $("login-approval-status");
  const select = $("auth-mode-select");
  if (!currentUser) return;
  const normalized = normalizeAuthMode({ authMode: mode });
  const previous = select ? select.dataset.mode || "password" : "password";
  try {
    await setDoc(doc(db, "users", currentUser.uid, "settings", "security"), {
      authMode: normalized,
      // Kept in agreement for older clients: approval is on in
      // both approval modes, off only in password mode.
      loginApproval: authModeLoginApproval(normalized),
      updatedAt: serverTimestamp(),
    });
    if (select) select.dataset.mode = normalized;
    if (statusEl) {
      statusEl.textContent = tSite(
        authModeStatusKey(normalized),
        currentLanguage
      );
    }
  } catch (error) {
    if (statusEl) {
      statusEl.textContent = tSite("approvals_save_error", currentLanguage);
    }
    if (select) select.value = previous;
  }
}


// Trusted-device one-tap approval (Miguel, 2026-12-18): a
// signed-in trusted session sees a big one-tap banner for a
// pending 2FA request. NOT a bypass: nothing auto-approves,
// same-network alone approves nothing, and only the owner
// session can decide (Firestore rules). One tap = one decision.
const oneTapDismissed = new Set();
function showOneTapApproval(entry) {
  if (!entry || oneTapDismissed.has(entry.id)) return;
  if (document.getElementById("one-tap-approval")) return;
  const box = document.createElement("div");
  box.id = "one-tap-approval";
  box.setAttribute("role", "alertdialog");
  box.style.cssText = "position:fixed;left:12px;right:12px;bottom:96px;z-index:9999;background:var(--surface,#1c1c1e);color:var(--text,#fff);border:2px solid #f97316;border-radius:18px;padding:16px;box-shadow:0 12px 40px rgba(0,0,0,.45)";
  const title = document.createElement("p");
  title.style.cssText = "font-weight:700;font-size:17px;margin:0 0 6px";
  title.textContent = "🔐 Pedido de entrada";
  const body = document.createElement("p");
  body.style.margin = "0 0 12px";
  body.textContent = `${entry.deviceName || entry.deviceId || "Um dispositivo"} quer entrar ${entry.source === "site" ? "no site" : entry.source === "unlock" ? "(desbloquear sessão)" : "no C_A OS"}. Foste tu?`;
  const row = document.createElement("div");
  row.style.cssText = "display:flex;gap:10px";
  const ok = document.createElement("button");
  ok.textContent = "✓ Aprovar (1 toque)";
  ok.className = "button button-primary";
  ok.style.cssText = "flex:1;padding:14px;font-size:16px";
  ok.addEventListener("click", () => { oneTapDismissed.add(entry.id); box.remove(); decideLoginApproval(entry, "approved"); });
  const no = document.createElement("button");
  no.textContent = "Recusar";
  no.className = "button";
  no.style.cssText = "flex:1;padding:14px;font-size:16px";
  no.addEventListener("click", () => { oneTapDismissed.add(entry.id); box.remove(); decideLoginApproval(entry, "denied"); });
  row.append(ok, no); box.append(title, body, row);
  document.body.append(box);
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
        statusEl.textContent = tSite("approvals_none", currentLanguage);
      } else {
        statusEl.textContent = tSite("approvals_pending_count", currentLanguage, { count: pending.length });
      }
      if (pending.length) showOneTapApproval(pending[0]);
      for (const entry of pending) {
        const item = document.createElement("li");
        const text = document.createElement("p");
        const source = tSite(
          entry.source === "site"
            ? "approvals_source_site"
            : entry.source === "unlock"
              ? "approvals_source_unlock"
              : "approvals_source_os",
          currentLanguage
        );
        text.textContent = `${source} · ${entry.deviceName || entry.deviceId || "—"} · ${formatDate(toDate(entry.createdAt))}`;
        const approve = document.createElement("button");
        approve.type = "button";
        approve.className = "button button-primary";
        approve.textContent = tSite("approvals_approve", currentLanguage);
        approve.addEventListener("click", () =>
          decideLoginApproval(entry, "approved")
        );
        const deny = document.createElement("button");
        deny.type = "button";
        deny.className = "button";
        deny.textContent = tSite("approvals_deny", currentLanguage);
        deny.addEventListener("click", () =>
          decideLoginApproval(entry, "denied")
        );
        item.append(text, approve, deny);
        listEl.append(item);
      }
      for (const entry of decided) {
        const item = document.createElement("li");
        const label = entry.status === "approved"
          ? tSite("approvals_approved", currentLanguage)
          : tSite("approvals_denied", currentLanguage);
        const source = tSite(
          entry.source === "site"
            ? "approvals_source_site"
            : entry.source === "unlock"
              ? "approvals_source_unlock"
              : "approvals_source_os",
          currentLanguage
        );
        item.textContent = `${label} · ${source} · ${entry.deviceName || entry.deviceId || "—"} · ${formatDate(toDate(entry.decidedAt || entry.createdAt))}`;
        historyEl.append(item);
      }
    },
    (error) => {
      statusEl.textContent = tSite("approvals_requests_error", currentLanguage);
    }
  );
}

async function decideLoginApproval(entry, status) {
  const statusEl = $("login-approvals-status");
  if (!currentUser) return;
  const requestId = typeof entry === "string" ? entry : entry.id;
  try {
    await updateDoc(
      doc(db, "users", currentUser.uid, "loginApprovals", requestId),
      { status, decidedAt: serverTimestamp() }
    );
    // Approving an OS sign-in/unlock makes that OS device
    // trusted for approval-only resume. Best-effort: the
    // decision itself is already recorded.
    if (
      status === "approved" &&
      entry &&
      typeof entry === "object" &&
      entry.source !== "site" &&
      entry.deviceId
    ) {
      updateDoc(
        doc(db, "users", currentUser.uid, "devices", entry.deviceId),
        { trusted: true }
      ).catch(() => {});
    }
  } catch (error) {
    if (statusEl) {
      statusEl.textContent = tSite("approvals_decision_error", currentLanguage);
    }
  }
}

on("auth-mode-select", "change", (event) => {
  void setAuthModeSetting(event.target.value);
});

// Security alerts (Shield tab): the OS records one alert in
// users/{uid}/securityAlerts when a revoked device tries to
// sign in or a running session is ended by a revocation, and
// pushes it to the phone (settings/push). The owner reads and
// dismisses (deletes) their own here, same as in the app.
function watchSecurityAlerts(user) {
  if (unsubscribeSecurityAlerts) unsubscribeSecurityAlerts();
  const section = $("security-alerts");
  if (!section) return;
  section.hidden = false;
  const listEl = $("security-alerts-list");
  const statusEl = $("security-alerts-status");
  if (!listEl || !statusEl) return;
  unsubscribeSecurityAlerts = onSnapshot(
    query(
      collection(db, "users", user.uid, "securityAlerts"),
      orderBy("createdAt", "desc"),
      limit(20)
    ),
    (snapshot) => {
      listEl.innerHTML = "";
      if (snapshot.empty) {
        statusEl.textContent = tSite("alerts_none", currentLanguage);
        return;
      }
      statusEl.textContent = tSite("alerts_count", currentLanguage, {
        count: snapshot.size,
      });
      for (const entryDoc of snapshot.docs) {
        const entry = { id: entryDoc.id, ...entryDoc.data() };
        const label = tSite(
          entry.type === "revoked_device_session_ended"
            ? "alerts_revoked_session"
            : entry.type === "site_login_new_device"
              ? "alerts_new_web_device"
              : entry.type === "revoked_web_device_login"
                ? "alerts_revoked_web_login"
                : "alerts_revoked_login",
          currentLanguage
        );
        const item = document.createElement("li");
        const text = document.createElement("p");
        text.textContent = `${label} · ${entry.deviceName || entry.deviceId || "—"} · ${formatDate(toDate(entry.createdAt))}`;
        const dismiss = document.createElement("button");
        dismiss.type = "button";
        dismiss.className = "button";
        dismiss.textContent = tSite("alerts_dismiss", currentLanguage);
        dismiss.addEventListener("click", () =>
          void dismissSecurityAlert(entry.id)
        );
        item.append(text, dismiss);
        listEl.append(item);
      }
    },
    (error) => {
      statusEl.textContent = tSite("alerts_error", currentLanguage);
    }
  );
}

async function dismissSecurityAlert(alertId) {
  const statusEl = $("security-alerts-status");
  if (!currentUser) return;
  try {
    await deleteDoc(
      doc(db, "users", currentUser.uid, "securityAlerts", alertId)
    );
  } catch (error) {
    if (statusEl) {
      statusEl.textContent = tSite("alerts_dismiss_error", currentLanguage);
    }
  }
}

// Friend/message notifications (notification centre): sending
// a friend request leaves one deterministic entry in the
// recipient's inbox (users/{uid}/notifications/
// friend_request_{myUid}) and the recipient's own app/OS
// delivers it — no direct push, because the requester is not
// an accepted friend yet and cannot read settings/push.
// Best-effort: the request itself has already been sent, so a
// refused inbox write never turns it into an error. The site
// has no direct-message UI, so message entries are written by
// the app/OS (with direct friend push); they are shown and
// dismissed here all the same.
async function leaveFriendRequestNotification(targetUid) {
  if (!currentUser || !targetUid || targetUid === currentUser.uid) {
    return;
  }
  try {
    await setDoc(
      doc(
        db,
        "users",
        targetUid,
        "notifications",
        "friend_request_" + currentUser.uid,
      ),
      {
        type: "friend_request",
        fromUid: currentUser.uid,
        fromNick:
          userProfile && isValidNick(userProfile.nick)
            ? userProfile.nick
            : "",
        preview: "",
        createdAt: serverTimestamp(),
      },
    );
  } catch (error) {
    // Rules not republished yet / offline: the friend request
    // still stands; only the notification is missing.
  }
}

function watchNotifications(user) {
  if (unsubscribeNotifications) unsubscribeNotifications();
  const section = $("friend-notifications");
  if (!section) return;
  section.hidden = false;
  const listEl = $("friend-notifications-list");
  const statusEl = $("friend-notifications-status");
  if (!listEl || !statusEl) return;
  unsubscribeNotifications = onSnapshot(
    query(
      collection(db, "users", user.uid, "notifications"),
      orderBy("createdAt", "desc"),
      limit(20),
    ),
    (snapshot) => {
      listEl.innerHTML = "";
      if (snapshot.empty) {
        statusEl.textContent = tSite(
          "notifications_none",
          currentLanguage,
        );
        return;
      }
      statusEl.textContent = tSite(
        "notifications_count",
        currentLanguage,
        { count: snapshot.size },
      );
      for (const entryDoc of snapshot.docs) {
        const entry = { id: entryDoc.id, ...entryDoc.data() };
        const who = isValidNick(entry.fromNick)
          ? "@" + entry.fromNick
          : tSite("notifications_someone", currentLanguage);
        const label =
          entry.type === "group_message"
            ? tSite("notifications_group_message", currentLanguage, {
                who,
                group: entry.groupName || "grupo",
              })
            : entry.type === "message"
              ? tSite("notifications_message", currentLanguage, { who })
              : tSite("notifications_friend_request", currentLanguage, {
                  who,
                });
        const item = document.createElement("li");
        const text = document.createElement("p");
        text.textContent =
          label +
          (entry.preview ? " · " + entry.preview : "") +
          " · " +
          formatDate(toDate(entry.createdAt));
        const dismiss = document.createElement("button");
        dismiss.type = "button";
        dismiss.className = "button";
        dismiss.textContent = tSite(
          "notifications_dismiss",
          currentLanguage,
        );
        dismiss.addEventListener("click", () =>
          void dismissNotification(entry.id),
        );
        item.append(text, dismiss);
        listEl.append(item);
      }
    },
    (error) => {
      statusEl.textContent = tSite(
        "notifications_error",
        currentLanguage,
      );
    },
  );
}

async function dismissNotification(notificationId) {
  const statusEl = $("friend-notifications-status");
  if (!currentUser) return;
  try {
    await deleteDoc(
      doc(db, "users", currentUser.uid, "notifications", notificationId),
    );
  } catch (error) {
    if (statusEl) {
      statusEl.textContent = tSite(
        "notifications_dismiss_error",
        currentLanguage,
      );
    }
  }
}

// Hack warnings: a signed-in user sends a warning about their own
// account (or another account's UID) to the admin. The warning is
// pushed to the Realtime Database (hackWarnings/{pushId}: uid,
// targetUid, message, email, createdAt as an ISO string), validated
// by the RTDB rules; the admin reads every user's warnings.
// Warnings written before the migration still live in Firestore
// (users/{uid}/hackWarnings/{warningId}) and are NOT shown here.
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
    await push(ref(rtdb, "hackWarnings"), {
      uid: currentUser.uid,
      targetUid,
      message,
      email: currentUser.email,
      createdAt: new Date().toISOString(),
    });
    messageEl.value = "";
    if (targetEl) targetEl.value = "";
    statusEl.textContent = "Aviso enviado. Obrigado!";
  } catch (error) {
    statusEl.textContent = "Não foi possível enviar o aviso. Tenta novamente.";
  }
}

// Admin-only hack-warnings view (conta.html): the admin reads
// warnings from the Realtime Database (hackWarnings/{pushId}),
// newest first. The RTDB rules let only the admin read them.
// Warnings written before the migration still live in Firestore
// (users/{uid}/hackWarnings/{warningId}) and are NOT shown here.
async function loadAdminWarnings() {
  const section = $("admin-warnings");
  if (!section || !currentUser || currentUser.uid !== ADMIN_UID) return;
  section.hidden = false;
  const listEl = $("admin-warnings-list");
  const statusEl = $("admin-warnings-status");
  if (!listEl || !statusEl) return;
  statusEl.textContent = "A carregar…";
  try {
    const snapshot = await getAdminNode("hackWarnings");
    const data = snapshot.val();
    listEl.innerHTML = "";
    if (!data) {
      statusEl.textContent = "Ainda não há avisos de hack.";
      return;
    }
    const warnings = Object.values(data)
      .filter((warning) => warning && typeof warning.message === "string")
      .sort((a, b) =>
        String(b.createdAt || "").localeCompare(String(a.createdAt || ""))
      )
      .slice(0, 50);
    if (warnings.length === 0) {
      statusEl.textContent = "Ainda não há avisos de hack.";
      return;
    }
    for (const warning of warnings) {
      const item = document.createElement("li");
      item.className = "report-item";
      const header = document.createElement("p");
      header.textContent = `${warning.targetUid || "a minha conta"} · ${warning.email || "—"} · ${formatDate(toDate(warning.createdAt))}`;
      const body = document.createElement("p");
      body.textContent = warning.message || "";
      item.append(header, body);
      listEl.append(item);
    }
    statusEl.textContent = `${warnings.length} aviso(s).`;
  } catch (error) {
    statusEl.textContent =
      "Não foi possível carregar os avisos de hack. Verifica as regras da Realtime Database no Console do Firebase.";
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

// Friends (conta.html): one document per friendship in the
// top-level "friendships" collection, shared by both sides.
// userA is the requester, userB the target; the document id is
// userA + "_" + userB, so a request can never be duplicated.
// Two live queries (userA == me, userB == me) merge into one
// list; the rules only let the two users in a record read or
// write it, and only the target may accept a request. People are
// added by @nick (resolved through the nicks registry); a raw UID
// still works.
function friendshipOther(friendship, uid) {
  if (uid === friendship.userA) return friendship.userB || "";
  if (uid === friendship.userB) return friendship.userA || "";
  return "";
}

function friendshipOtherEmail(friendship, uid) {
  if (uid === friendship.userA) return friendship.emailB || "";
  if (uid === friendship.userB) return friendship.emailA || "";
  return "";
}

// ---------- Avatars, presença e diretório (Batch B) ----------
//
// Avatar: with a Minecraft name on the profile, the skin head
// (name -> UUID via Mojang, then the avatar image — the same
// data-attribute convention as the USC linked account above);
// without a name, or when the render fails, a colored initial.
// A name is only a claim, never proof of ownership.
//
// Presence: presence/{uid} = exactly {online, lastSeen,
// where: 'site'} while signed in and visible, 30 s heartbeat,
// onDisconnect marks offline. One node per account shared by
// app/site/OS — last writer wins, heartbeats re-assert. The
// toggle in the profile is local to this browser (the rules
// model has no visibility field). Honest limit: any signed-in
// user who knows the UID can read the node; showing it only
// for friends is client filtering, not a rules guarantee.

function avatarInitialColor(seed) {
  const keys = Object.keys(PALETTE);
  let hash = 0;
  for (const char of String(seed || "?")) {
    hash = (hash * 31 + char.charCodeAt(0)) >>> 0;
  }
  return PALETTE[keys[hash % keys.length]];
}

function minecraftAvatarUrl(minecraftName) {
  // Mojang API has no CORS headers, so browser fetch fails; minotar
  // renders the head directly by name (image load needs no CORS).
  if (!minecraftName || !isValidMinecraftName(minecraftName)) return "";
  if (!linkedSection) return "";
  const avatarBase = linkedSection.dataset.avatarBase;
  if (!avatarBase) return "";
  return `${avatarBase}${encodeURIComponent(minecraftName)}/96.png`;
}

function fillAvatar(avatarEl, profile, fallbackName) {
  if (!avatarEl) return;
  const name = (profile && profile.displayName) || fallbackName || "?";
  avatarEl.textContent = name.slice(0, 1).toUpperCase();
  avatarEl.style.background =
    profileAccentHex(profile) || avatarInitialColor(name);
  avatarEl.style.color = "#fff";
  const minecraftName = profile ? profile.minecraftName || "" : "";
  if (!minecraftName) return;
  void Promise.resolve(minecraftAvatarUrl(minecraftName)).then((url) => {
    if (!url || !avatarEl.isConnected) return;
    const img = document.createElement("img");
    img.alt = "";
    img.loading = "lazy";
    img.addEventListener("error", () => img.remove());
    img.src = url;
    avatarEl.append(img);
  });
}

function personAvatar(profile, fallbackName) {
  const avatar = document.createElement("span");
  avatar.className = "person-avatar";
  avatar.setAttribute("aria-hidden", "true");
  fillAvatar(avatar, profile, fallbackName);
  return avatar;
}

function personAvatarWithPresence(uid, profile, fallbackName) {
  const wrap = document.createElement("span");
  wrap.className = "avatar-wrap";
  wrap.append(personAvatar(profile, fallbackName));
  const presence = presenceByUid.get(uid);
  const dot = document.createElement("span");
  dot.className =
    "presence-dot" + (presence && presence.online ? " online" : "");
  dot.setAttribute("aria-hidden", "true");
  wrap.append(dot);
  return wrap;
}

function presenceLine(uid) {
  const presence = presenceByUid.get(uid);
  const line = document.createElement("p");
  line.className =
    "person-presence" + (presence && presence.online ? " online" : "");
  line.textContent = presenceLabel(presence || null, Date.now(), currentLanguage);
  line.hidden = !line.textContent;
  return line;
}

const PRESENCE_OPT_OUT_KEY = "cao-presence-opt-out";

function presenceOptedOut() {
  try {
    return window.localStorage.getItem(PRESENCE_OPT_OUT_KEY) === "1";
  } catch (error) {
    return false;
  }
}

function writePresence(online) {
  if (!currentUser || presenceOptedOut()) return Promise.resolve();
  const presenceRef = ref(rtdb, "presence/" + currentUser.uid);
  if (online) {
    try {
      void onDisconnect(presenceRef).set({
        online: false,
        lastSeen: rtdbServerTimestamp(),
        where: "site",
      });
    } catch (error) {
      // Heartbeat staleness covers a missing hook.
    }
  }
  return rtdbSet(presenceRef, {
    online,
    lastSeen: Date.now(),
    where: "site",
  }).catch(() => {});
}

function startPresence() {
  stopPresence(false);
  if (!currentUser || presenceOptedOut()) return;
  void writePresence(document.visibilityState !== "hidden");
  presenceHeartbeat = window.setInterval(() => {
    if (document.visibilityState !== "hidden") {
      void writePresence(true);
    }
  }, 30000);
}

function stopPresence(writeOffline) {
  if (presenceHeartbeat) window.clearInterval(presenceHeartbeat);
  presenceHeartbeat = null;
  if (writeOffline && currentUser) {
    const presenceRef = ref(rtdb, "presence/" + currentUser.uid);
    try {
      void onDisconnect(presenceRef).cancel();
    } catch (error) {
      // Nothing to cancel is fine.
    }
    if (presenceOptedOut()) {
      void rtdbRemove(presenceRef).catch(() => {});
    } else {
      void writePresence(false);
    }
  }
}

document.addEventListener("visibilitychange", () => {
  if (!currentUser || presenceOptedOut()) return;
  void writePresence(document.visibilityState !== "hidden");
});
window.addEventListener("beforeunload", () => {
  void writePresence(false);
});

function syncPresenceListeners() {
  if (!currentUser) return;
  const wanted = new Set(
    friendships
      .filter((item) => item.status === "accepted")
      .map((item) => friendshipOther(item, currentUser.uid))
      .filter(Boolean),
  );
  for (const [uid, unsubscribe] of presenceListeners) {
    if (!wanted.has(uid)) {
      unsubscribe();
      presenceListeners.delete(uid);
      presenceByUid.delete(uid);
    }
  }
  for (const uid of wanted) {
    if (presenceListeners.has(uid)) continue;
    const unsubscribe = onValue(
      ref(rtdb, "presence/" + uid),
      (snapshot) => {
        const parsed = parsePresence(snapshot.val());
        if (parsed) presenceByUid.set(uid, parsed);
        else presenceByUid.delete(uid);
        renderFriendships();
      },
      () => {
        presenceByUid.delete(uid);
      },
    );
    presenceListeners.set(uid, unsubscribe);
  }
}

function stopPresenceListeners() {
  for (const unsubscribe of presenceListeners.values()) unsubscribe();
  presenceListeners.clear();
  presenceByUid.clear();
}

// The public directory mirrors the profile while listed is on
// (rules: nick claimed by this UID, tier == computed tier);
// turning it off deletes the entry immediately. Signature-guarded
// so profile/premium re-renders do not rewrite it every time.
async function syncDirectory() {
  if (!currentUser || !userProfile) return;
  const listed = Boolean(userProfile.listed);
  const nick = userProfile.nick || "";
  const signature = [
    listed,
    nick,
    userProfile.displayName,
    currentPremiumTier(),
    userProfile.minecraftName || "",
  ].join("|");
  if (signature === directorySyncSignature) return;
  directorySyncSignature = signature;
  try {
    if (listed && isValidNick(nick)) {
      await setDoc(doc(db, "directory", currentUser.uid), {
        nick,
        displayName: userProfile.displayName,
        tier: currentPremiumTier(),
        minecraftName: userProfile.minecraftName || "",
        updatedAt: serverTimestamp(),
      });
    } else {
      await deleteDoc(doc(db, "directory", currentUser.uid));
    }
  } catch (error) {
    directorySyncSignature = "";
  }
}

function renderFriendships() {
  const requestsList = $("friends-requests-list");
  const requestsStatus = $("friends-requests-status");
  const friendsList = $("friends-list");
  const friendsStatus = $("friends-list-status");
  if (!requestsList || !friendsList) return;
  requestsList.innerHTML = "";
  friendsList.innerHTML = "";
  if (!currentUser) {
    if (requestsStatus) requestsStatus.textContent = "";
    if (friendsStatus) friendsStatus.textContent = "";
    return;
  }
  const me = currentUser.uid;
  const incoming = friendships.filter(
    (item) => item.status === "pending" && item.userB === me
  );
  const accepted = friendships.filter((item) => item.status === "accepted");
  if (requestsStatus) {
    requestsStatus.textContent = incoming.length === 0
      ? tSite("friends_no_requests", currentLanguage)
      : "";
  }
  for (const item of incoming) {
    const li = document.createElement("li");
    const other = friendshipOther(item, me);
    const row = document.createElement("div");
    row.className = "person-row";
    const avatarWrap = personAvatarWithPresence(
      other,
      friendProfiles.get(other),
      friendshipOtherEmail(item, me) || other,
    );
    const main = document.createElement("div");
    main.className = "person-main";
    const who = document.createElement("p");
    who.textContent = `${friendshipOtherEmail(item, me) || other} · ${tSite("friends_pending", currentLanguage)}`;
    void enrichFriendRow(who, avatarWrap, item, me, ` · ${tSite("friends_pending", currentLanguage)}`);
    main.append(who, presenceLine(other));
    row.append(avatarWrap, main);
    li.append(row);
    const accept = document.createElement("button");
    accept.type = "button";
    accept.className = "button";
    accept.textContent = tSite("friends_accept", currentLanguage);
    accept.addEventListener("click", () => void acceptFriendRequest(item.id));
    const decline = document.createElement("button");
    decline.type = "button";
    decline.className = "button";
    decline.textContent = tSite("friends_decline", currentLanguage);
    decline.addEventListener("click", () => void declineFriendRequest(item.id));
    li.append(accept, decline);
    requestsList.append(li);
  }
  if (friendsStatus) {
    friendsStatus.textContent = accepted.length === 0
      ? tSite("friends_none", currentLanguage)
      : "";
  }
  for (const item of accepted) {
    const li = document.createElement("li");
    const other = friendshipOther(item, me);
    const row = document.createElement("div");
    row.className = "person-row";
    const avatarWrap = personAvatarWithPresence(
      other,
      friendProfiles.get(other),
      friendshipOtherEmail(item, me) || other,
    );
    const main = document.createElement("div");
    main.className = "person-main";
    const who = document.createElement("p");
    who.textContent = friendshipOtherEmail(item, me) || other;
    void enrichFriendRow(who, avatarWrap, item, me);
    main.append(who, presenceLine(other));
    row.append(avatarWrap, main);
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "button";
    remove.textContent = tSite("friends_remove", currentLanguage);
    remove.addEventListener("click", () => void removeFriend(item.id));
    li.append(row, remove);
    friendsList.append(li);
  }
  syncPresenceListeners();
}

// Fill a friends-list row with the friend's profile name, badge
// and accent color (best effort, cached by UID): friends see each
// other's names and colors. Without a profile the row keeps the
// email or the shortened UID, as before. The row is re-rendered
// from scratch on every friendship change, so a stale enrichment
// never lingers.
async function enrichFriendRow(element, avatarWrap, friendship, me, suffix) {
  const other = friendshipOther(friendship, me);
  if (!other) return;
  let profile = friendProfiles.get(other);
  if (profile === undefined) {
    profile = null;
    try {
      const snapshot = await getDoc(
        doc(db, "users", other, "profile", "main"),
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
  if (avatarWrap) {
    const avatar = avatarWrap.querySelector(".person-avatar");
    if (avatar) fillAvatar(avatar, profile, profile.displayName);
  }
}

function mergeFriendships(docs) {
  const byId = new Map(friendships.map((item) => [item.id, item]));
  for (const docSnapshot of docs) {
    byId.set(docSnapshot.id, {
      id: docSnapshot.id,
      ...docSnapshot.data(),
    });
  }
  friendships = [...byId.values()].sort((a, b) => {
    const dateA = toDate(a.createdAt);
    const dateB = toDate(b.createdAt);
    return (dateB ? dateB.getTime() : 0) - (dateA ? dateA.getTime() : 0);
  });
  renderFriendships();
}

function watchFriendships(user) {
  if (unsubscribeFriendshipsA) unsubscribeFriendshipsA();
  if (unsubscribeFriendshipsB) unsubscribeFriendshipsB();
  friendships = [];
  renderFriendships();
  unsubscribeFriendshipsA = onSnapshot(
    query(collection(db, "friendships"), where("userA", "==", user.uid)),
    (snapshot) => mergeFriendships(snapshot.docs),
    () => {},
  );
  unsubscribeFriendshipsB = onSnapshot(
    query(collection(db, "friendships"), where("userB", "==", user.uid)),
    (snapshot) => mergeFriendships(snapshot.docs),
    () => {},
  );
}

async function submitFriendRequest(event) {
  event.preventDefault();
  const uidEl = $("friend-request-uid");
  const statusEl = $("friend-request-status");
  if (!uidEl || !statusEl || !currentUser) return;
  const typed = uidEl.value.trim();
  statusEl.textContent = tSite("friends_loading", currentLanguage);
  // People are found by @nick; a raw UID still works.
  let targetUid = typed;
  if (typed.startsWith("@")) {
    const nick = typed.slice(1).toLowerCase();
    if (!isValidNick(nick)) {
      statusEl.textContent = tSite("friends_invalid_uid", currentLanguage);
      return;
    }
    targetUid = await resolveNick(nick);
    if (!targetUid) {
      statusEl.textContent = tSite(
        "friends_nick_not_found",
        currentLanguage,
        { nick: "@" + nick },
      );
      return;
    }
  } else if (!isValidUid(targetUid)) {
    statusEl.textContent = tSite("friends_invalid_uid", currentLanguage);
    return;
  }
  if (targetUid === currentUser.uid) {
    statusEl.textContent = tSite("friends_request_self", currentLanguage);
    return;
  }
  try {
    for (const id of [`${currentUser.uid}_${targetUid}`, `${targetUid}_${currentUser.uid}`]) {
      // With the current rules a get on a missing friendship
      // simply reports "does not exist" (the get rule allows
      // resource == null). The rules published before 14 Dec
      // 2026 denied that get by dereferencing resource.data —
      // that denial broke adding friends — so a refused check
      // reads as "no record" and creating the friendship
      // surfaces any real refusal honestly.
      let existing = null;
      try {
        existing = await getDoc(doc(db, "friendships", id));
      } catch (error) {
        existing = null;
      }
      if (existing && existing.exists()) {
        statusEl.textContent = tSite("friends_request_exists", currentLanguage);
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
    // Best-effort inbox entry so the target is notified.
    await leaveFriendRequestNotification(targetUid);
    uidEl.value = "";
    statusEl.textContent = tSite("friends_request_sent", currentLanguage);
  } catch (error) {
    statusEl.textContent = tSite("friends_error", currentLanguage);
  }
}

async function acceptFriendRequest(friendshipId) {
  if (!currentUser) return;
  const statusEl = $("friend-request-status");
  try {
    await updateDoc(doc(db, "friendships", friendshipId), {
      status: "accepted",
      emailB: currentUser.email || "",
      decidedAt: serverTimestamp(),
    });
    if (statusEl) statusEl.textContent = tSite("friends_accepted", currentLanguage);
  } catch (error) {
    if (statusEl) statusEl.textContent = tSite("friends_error", currentLanguage);
  }
}

async function declineFriendRequest(friendshipId) {
  const statusEl = $("friend-request-status");
  try {
    await deleteDoc(doc(db, "friendships", friendshipId));
    if (statusEl) statusEl.textContent = tSite("friends_declined", currentLanguage);
  } catch (error) {
    if (statusEl) statusEl.textContent = tSite("friends_error", currentLanguage);
  }
}

async function removeFriend(friendshipId) {
  const statusEl = $("friend-request-status");
  try {
    await deleteDoc(doc(db, "friendships", friendshipId));
    if (statusEl) statusEl.textContent = tSite("friends_removed", currentLanguage);
  } catch (error) {
    if (statusEl) statusEl.textContent = tSite("friends_error", currentLanguage);
  }
}

on("friend-request-form", "submit", submitFriendRequest);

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

// Store search/sort controls (aplicacoes.html only; guarded).
on("apps-search", "input", (event) => {
  storeSearch = event.target.value;
  renderAllAppGrids();
});
on("apps-sort", "change", (event) => {
  storeSort = event.target.value;
  renderAllAppGrids();
});
renderStoreChips();

// The public pages show the same App Store catalogue without sign-in.
renderAllAppGrids();
renderLinkedAccounts();
loadGithubStats(); loadPcStats();
renderPremium();
