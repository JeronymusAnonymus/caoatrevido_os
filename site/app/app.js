// C_A OS app (PWA): conta, mensagens, amigos, aplicações, perfil
// e C_A Shield numa app instalável, separada do site caoos.
// Firebase Web SDK v10+ via the official CDN (Auth + Firestore +
// Realtime Database for the chat, the same conversations the OS
// terminal uses).
// The Firebase project config is imported from ../firebase-config.js
// (the same committed public web identifiers the site uses; security
// is enforced by Auth + Firestore rules, not by hiding them) and the
// premium tier logic from ../premium.js, so the tier is computed
// exactly like the site, the OS and the rules. No config values are
// copied into this file, and every web address here stays on the
// Firebase CDN, like site/app.js. This app never shows, stores or
// logs passwords, and user data is only ever written with textContent.
import {
  getApp,
  getApps,
  initializeApp,
} from "https://www.gstatic.com/firebasejs/10.12.0/firebase-app.js";
import {
  EmailAuthProvider,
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
  get as rtdbGet,
  getDatabase,
  limitToLast as rtdbLimitToLast,
  onChildAdded,
  onDisconnect,
  onValue,
  orderByChild as rtdbOrderByChild,
  orderByKey,
  push as rtdbPush,
  query as rtdbQuery,
  ref as rtdbRef,
  remove as rtdbRemove,
  serverTimestamp as rtdbServerTimestamp,
  set as rtdbSet,
} from "https://www.gstatic.com/firebasejs/10.12.0/firebase-database.js";
// The browser Web Push sender the site uses (entry warnings),
// shared so the notification test below sends a real push the
// same way. Pure module: the caller passes settings/push in.
import { sendPushViaRelay, sendWebPush } from "../webpush.js";
import firebaseConfig from "../firebase-config.js";
// The admin terminal is the site's own module, shared: the app
// supplies its session and output sink, the commands are the
// same code admin.html runs (full parity by construction).
import {
  ADMIN_UID,
  runAdminCommand,
} from "../admin-terminal.js";
import {
  computeTier,
  PALETTE,
  DEFAULT_ACCENT_KEY,
  isValidAccentKey,
  filterDirectoryEntries,
  isValidMinecraftName,
  isValidNick,
  nickCandidates,
  parsePresence,
  presenceLabel,
  buildPaixelMessages,
  classifyPaixelError,
  paixelChunkText,
  sanitizePaixelHistory,
  mickeyReply,
  mickeyAiUrl,
  cleanMickeyAiReply,
  sanitizeMickeyHistory,
  sanitizeNickBase,
  applyTicTacToeMove,
  isValidTicTacToeCode,
  normalizeTheme,
  parseTicTacToeSession,
  resolveTheme,
  ticTacToeMarkFor,
  ticTacToeWinner,
  ticTacToeWinningLine,
  TIC_TAC_TOE_EMPTY_BOARD,
  normalizeAuthMode,
  authModeLoginApproval,
} from "../premium.js";
import {
  applyAppLanguage,
  normalizeAppLanguage,
} from "./app-lang.js";
import { initFakeOs } from "./fake-os.js";
// Gestão de conta partilhada com o site (resumo, ecossistema ao
// vivo, segurança + mudar palavra-passe, exportar/apagar conta).
import { initContaGestao } from "../conta-gestao.js";
import { initDesigner } from "./designer.js";
import { initComunidade } from "./comunidade.js";
import { initAdminZone } from "./admin-zone.js";
import {
  createLoginOwnerApproval,
  loginContentHash,
  removeLoginOwnerApproval,
  watchLoginOwnerApproval,
} from "../owner-approvals.js";

// The admin account (Miguel) holds the highest elevation: Premium
// Plus. ADMIN_UID is imported from ../admin-terminal.js (single
// source); it is an identifier, not a secret — the Firestore rules
// name it openly too. Here it drives display, the tier written to
// the profile, and whether the Terminal tab exists at all.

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

// The 89 apps published in the C_A OS App Store — the same catalogue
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

// admin-terminal.js initialises the default app at import time;
// reuse it instead of initialising twice (same config either way).
const app = getApps().length ? getApp() : initializeApp(firebaseConfig);
const auth = getAuth(app);
const db = getFirestore(app);
const rtdb = getDatabase(app);

const $ = (id) => document.getElementById(id);

// Gestão de conta (ecrã Perfil): mesmo módulo do site. Na app
// acrescenta mudar palavra-passe, ecossistema ao vivo, exportar
// e apagar conta; privacidade/bloqueios já vivem no cartão
// Pixpixelgram, por isso o módulo não os duplica aqui.
const contaGestao = initContaGestao($("conta-gestao"), {
  mode: "app",
  auth,
  db,
  fs: { doc, collection, getDoc, getDocs, setDoc, updateDoc,
        deleteDoc, query, limit },
  authFns: { EmailAuthProvider, reauthenticateWithCredential,
             updatePassword, deleteUser, sendEmailVerification,
             signOut },
  computeTier,
  adminUid: ADMIN_UID,
  avatarBase: ($("app-shell") || {}).dataset?.avatarBase || "",
  // Endereços do ecossistema: vivem em data-* no index.html
  // (política de URLs deste ficheiro: só CDN Firebase).
  urls: {
    pixpixelgram: ($("conta-gestao") || {}).dataset?.pixpixelgram || "",
    pixlet: ($("conta-gestao") || {}).dataset?.pixlet || "",
    usc: ($("conta-gestao") || {}).dataset?.usc || "",
    cloud: ($("conta-gestao") || {}).dataset?.cloud || "",
  },
  getLanguage: () => currentLanguage,
  onOpenShield: () => switchTab("shield"),
});

const designerArea = initDesigner($("designer-area"),
  $("tab-designer-button"), {
    db,
    fs: { doc, collection, getDoc, getDocs, addDoc, updateDoc,
          query, where, orderBy, limit, serverTimestamp },
    adminUid: ADMIN_UID,
    palette: PALETTE,
    getLanguage: () => currentLanguage,
  });

const comunidadeArea = initComunidade($("comunidade-area"), {
    db, rtdb,
    fs: { doc, collection, getDoc, getDocs, setDoc, addDoc, updateDoc,
          deleteDoc, query, where, orderBy, limit, serverTimestamp,
          onSnapshot },
    rt: { ref: rtdbRef, set: rtdbSet, remove: rtdbRemove, onValue,
          onDisconnect, serverTimestamp: rtdbServerTimestamp },
    adminUid: ADMIN_UID,
    getLanguage: () => currentLanguage,
  });

// Zona ADMIN (27.12.66): so o Miguel; o separador fica escondido
// para todos os outros e as regras recusam as colecoes admin.
const adminZone = initAdminZone($("admin-zone-area"), {
    db, rtdb,
    fs: { doc, collection, getDoc, getDocs, setDoc, addDoc, updateDoc,
          query, where, orderBy, limit, serverTimestamp },
    rt: { ref: rtdbRef, get: rtdbGet, set: rtdbSet, onValue,
          query: rtdbQuery, orderByChild: rtdbOrderByChild,
          limitToLast: rtdbLimitToLast },
    adminUid: ADMIN_UID,
    getLanguage: () => currentLanguage,
    onOpenTab: (name) => switchTab(name),
  });

let currentUser = null;
let devices = [];
let friendships = [];
let linkedAccounts = { usc: null, pixlet: null };
let premiumGrant = null;
let userProfile = null;
let selectedAccentKey = DEFAULT_ACCENT_KEY;
let pendingInstalls = {};
let installedApps = {};
let remoteCommands = [];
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
// Friend/message inbox arrivals are keyed by entry id, but the
// id is deterministic per sender+type and repeats overwrite
// it — so what is remembered is the entry's signature (type,
// sender, preview, createdAt), and a newer signature rings
// again. The first snapshot only seeds, like approvals.
let seenNotificationSignatures = null;
let unreadNotificationEntries = [];
let pendingApprovalCount = 0;
let securityAlertCount = 0;
let messageNotificationCount = 0;
let bannerTargetTab = "shield";
// True once this phone has a live push subscription saved in
// settings/push: arrivals then ring through the push event, so
// the local-notification fallback stays quiet (no doubles).
let pushNotificationsActive = false;
let currentAuthMode = "password";
let sessionLocked = false;
let freshPasswordSignIn = false;
let sessionLockUnsubscribe = null;
let sessionLockTimer = null;
let sessionLockRequestId = "";
let sessionLockOwnerUnsubscribe = null;
let sessionLockOwnerApprovalId = null;
const SESSION_LOCK_IDLE_MS = 15 * 60 * 1000;
let alertBannerTimer = null;
// Mensagens state: one entry per conversation (the general
// channel plus one DM per accepted friend), the last message
// seen in each (live RTDB listener, limitToLast 1) and the
// last-read instant per conversation (localStorage, per user)
// that drives the unread dots and the tab badge.
let conversations = new Map();
let conversationListeners = new Map();
let lastReadByConversation = {};
let openConversation = null;
let threadUnsubscribe = null;
let threadMessages = new Map();
// Group chats (Batch A): metadata lives at groups/{groupId},
// discovery at userGroups/{uid}/{groupId} (so groups are never
// listed to non-members), messages at
// chat/groups/{groupId}/messages. Reactions and typing are
// parallel RTDB nodes, never fields on a message.
let groups = new Map();
let groupListeners = new Map();
let localGroupIds = new Set();
let userGroupsUnsubscribe = null;
let threadReactions = new Map();
let reactionsUnsubscribe = null;
let typingUsers = new Map();
let typingUnsubscribe = null;
let typingExpiryTimer = null;
let lastTypingSentAt = 0;
let typingUid = null;
let reactionTargetId = null;
// Batch B: online presence (presence/{uid} in the RTDB), the
// opt-in @nick directory (directory/{uid} in Firestore) and
// Minecraft skin-head avatars. Presence is watched per known UID
// (accepted friends + group members) — the rules allow reading
// one presence/{uid} when you know the UID, never enumerating.
let presenceByUid = new Map();
let presenceListeners = new Map();
let presenceHeartbeat = null;
let directoryEntries = [];
let directoryLoaded = false;
// PAixel AI nativa (Puter): history lives only on this phone,
// per account; the Puter script loads lazily on first open.
let paixelHistory = [];
let paixelBusy = false;
let paixelGeneration = 0;
let paixelStreamingText = null;
// Mickey Macumbas: local bot, history on this device only.
let mickeyHistory = [];
let puterLoadPromise = null;
const avatarUuidCache = new Map();
// Batch C: account theme/language (settings/preferences, shared
// with site/OS) + multiplayer tic-tac-toe session state.
let currentLanguage = "pt";
let currentThemePreference = "auto";
let gameSession = null;
let gameUnsubscribe = null;
let openGamesUnsubscribe = null;
let openGames = [];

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
  return date
    ? date.toLocaleString(currentLanguage === "en" ? "en-GB" : "pt-PT")
    : "—";
}

// Relative time in the account language, e.g. "há 2 horas" /
// "2 hours ago" or "agora mesmo" / "just now".
function formatRelativeTime(value) {
  const date = toDate(value);
  if (!date) return "—";
  const seconds = Math.max(0, Math.floor((Date.now() - date.getTime()) / 1000));
  const en = currentLanguage === "en";
  if (seconds < 60) return en ? "just now" : "agora mesmo";
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) {
    if (en) return minutes === 1 ? "1 minute ago" : `${minutes} minutes ago`;
    return minutes === 1 ? "há 1 minuto" : `há ${minutes} minutos`;
  }
  const hours = Math.floor(minutes / 60);
  if (hours < 24) {
    if (en) return hours === 1 ? "1 hour ago" : `${hours} hours ago`;
    return hours === 1 ? "há 1 hora" : `há ${hours} horas`;
  }
  const days = Math.floor(hours / 24);
  if (days < 30) {
    if (en) return days === 1 ? "1 day ago" : `${days} days ago`;
    return days === 1 ? "há 1 dia" : `há ${days} dias`;
  }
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
      applyAccent();
      void syncDirectory();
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

// ---------- Terminal de administração (só admin) ----------
//
// The Terminal tab exists only for the admin session: everyone
// else never sees the button (the same pattern as the site nav
// link). Hiding is presentation, not the security boundary —
// runAdminCommand re-checks the admin UID and the Firestore /
// RTDB rules refuse admin writes and reads from anyone else.
let terminalHistory = [];
let terminalHistoryIndex = -1;
let terminalGreeted = false;

function isAdminUser(user) {
  return Boolean(user && user.uid === ADMIN_UID);
}

function printTerminalLine(text) {
  const log = $("app-terminal-log");
  if (!log) return;
  const line = document.createElement("div");
  line.textContent = text;
  log.append(line);
  log.scrollTop = log.scrollHeight;
}

// The sliding indicator is positioned from JS, not CSS :has():
// Safari did not reliably invalidate the :has() rules when the
// .active class moved (Miguel's iPhone showed the pill stuck on
// Início with Shield open), and the tab count changes with the
// admin Terminal tab. JS counts the visible tabs and the active
// one's place among them, so 6- and 8-tab bars both line up (admin adds OS + Terminal).
function updateTabIndicator() {
  const bar = document.querySelector(".tab-bar");
  if (!bar) return;
  const visible = [...bar.querySelectorAll(".tab-button")].filter(
    (button) => !button.hidden
  );
  const index = Math.max(
    0,
    visible.findIndex((button) => button.classList.contains("active"))
  );
  bar.style.setProperty("--tab-count", String(visible.length || 6));
  bar.style.setProperty("--active-index", String(index));
}

function updateAdminTerminalVisibility(user) {
  const admin = isAdminUser(user);
  const button = $("tab-terminal-button");
  if (button) button.hidden = !admin;
  const adminButton = $("tab-admin-button");
  if (adminButton) adminButton.hidden = !admin;
  const osButton = $("tab-os-button");
  if (osButton) osButton.hidden = !admin;
  if (!admin) fakeOs.close();
  const bar = document.querySelector(".tab-bar");
  if (bar) bar.classList.toggle("admin-tabs", admin);
  updateTabIndicator();
  if (admin && !terminalGreeted) {
    terminalGreeted = true;
    printTerminalLine(
      "Terminal de administração — escreve help para ver os comandos."
    );
  }
  if (!admin) {
    terminalGreeted = false;
    terminalHistory = [];
    terminalHistoryIndex = -1;
    const termLog = $("app-terminal-log");
    if (termLog) termLog.textContent = "";
    museMessages = [];
    autobuildMessages = [];
    autobuildPendingCount = 0;
    seenAutobuildIds = null;
    const threadLog = $("thread-messages");
    if (threadLog) threadLog.textContent = "";
    const screen = $("screen-terminal");
    if (screen && !screen.hidden) switchTab("inicio");
    const adminScreen = $("screen-admin");
    if (adminScreen && !adminScreen.hidden) switchTab("inicio");
  }
}

function switchTab(name) {
  if (name !== "mensagens") {
    clearTyping();
    hideReactionPicker();
  }
  // The Terminal screen is admin-only even via #terminal.
  if (name === "terminal" && !isAdminUser(currentUser)) name = "inicio";
  if (name === "admin" && !isAdminUser(currentUser)) name = "inicio";
  if (name === "designer" && $("tab-designer-button")?.hidden) name = "inicio";
  for (const tabButton of document.querySelectorAll(".tab-button")) {
    tabButton.classList.toggle("active", tabButton.dataset.tab === name);
  }
  for (const screen of document.querySelectorAll(".screen")) {
    screen.hidden = screen.id !== `screen-${name}`;
  }
  updateTabIndicator();
  $("app-main").scrollTop = 0;
  if (name === "shield") {
    // Opening the Shield tab answers the pulse.
    $("tab-shield-badge").classList.remove("pulse");
  }
  if (name === "amigos") {
    $("tab-amigos-badge").classList.remove("pulse");
    if (currentUser) void loadDirectory();
  }
  if (name === "mensagens") {
    $("tab-mensagens-badge").classList.remove("pulse");
    renderPixSyncStatus();
    if (currentUser && !pixLink.loaded) void loadPixUnify();
  }
  if (name === "jogo" && currentUser) {
    startOpenGamesListener();
    restoreLastGame();
    renderGame();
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
  if (!tabButton.dataset.tab) continue;
  tabButton.addEventListener("click", () => switchTab(tabButton.dataset.tab));
}

// Fake OS (admin-only home screen): presentation over the real
// app — every window control calls the same code as the tabs.
const fakeOs = initFakeOs({
  isAdmin: () => isAdminUser(currentUser),
  language: () => currentLanguage,
  theme: () => currentThemePreference,
  authMode: () => currentAuthMode,
  notificationsCount: () =>
    messageNotificationCount + pendingApprovalCount + securityAlertCount,
  friendsOnline: () =>
    acceptedFriendUids()
      .filter((uid) => {
        const presence = presenceByUid.get(uid);
        return presence && presence.online;
      })
      .map((uid) => ({
        name: profileLabel(friendProfiles.get(uid), friendLabel(uid)),
        presence: presenceText(uid),
      })),
  conversations: () =>
    [...conversations.values()].map((conversation) => ({
      name: conversationFallbackName(conversation),
      preview: conversation.lastMessage
        ? conversation.lastMessage.text
        : "",
      unread: conversationIsUnread(conversation),
    })),
  devicesCount: () => devices.length,
  runCommand: (command, printLine, clearLog) =>
    runAdminCommand(command, {
      db, rtdb, user: currentUser, printLine, clearLog,
    }),
  openTab: (name) => switchTab(name),
  setTheme: (value) => {
    applyThemePreference(value);
    void savePreferences();
  },
  setLanguage: (value) => {
    applyLanguagePreference(value);
    void savePreferences();
  },
  friendPushState: () => {
    const toggle = $("friend-push-toggle");
    return {
      checked: Boolean(toggle && toggle.checked),
      disabled: Boolean(!toggle || toggle.disabled),
    };
  },
  setFriendPush: (on) => {
    const toggle = $("friend-push-toggle");
    if (!toggle || toggle.disabled) return;
    toggle.checked = on;
    toggle.dispatchEvent(new Event("change"));
  },
  testNotification: () => void sendTestNotification(),
  githubApi:
    document.getElementById("app-shell")?.dataset.githubApi || "",
});
$("tab-os-button")?.addEventListener("click", () => fakeOs.open());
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
  fillAvatar($("home-avatar"), userProfile, name);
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
  // Incoming requests badge Amigos; unread conversations
  // badge Mensagens (updateMessagesBadge also counts message
  // inbox entries, so nothing is counted twice or missed).
  setTabBadge("tab-amigos-badge", incoming);
  updateMessagesBadge();
}

// ---------- Amigos ----------

function friendshipOther(item, me) {
  return item.userA === me ? item.userB : item.userA;
}

function friendshipOtherEmail(item, me) {
  return item.userA === me ? item.emailB : item.emailA;
}

// One user's profile document (or null), cached by UID — the
// friends list and the conversations share it. Best effort:
// a profile that cannot be read only loses the pretty name.
async function loadProfileCached(uid) {
  if (!uid) return null;
  let profile = friendProfiles.get(uid);
  if (profile === undefined) {
    profile = null;
    try {
      const snapshot = await getDoc(
        doc(db, "users", uid, "profile", "main")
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
    friendProfiles.set(uid, profile);
  }
  return profile;
}

// "Nome (@nick) ★ Premium" from a profile, or the fallback.
function profileLabel(profile, fallback) {
  if (!profile) return fallback;
  const badge = profileBadgeText(profile.tier);
  const nickText = isValidNick(profile.nick)
    ? " (@" + profile.nick + ")"
    : "";
  return profile.displayName + nickText + (badge ? " " + badge : "");
}

// ---------- Avatars (Minecraft skin head, colored initial) ----------
//
// With a Minecraft name on the profile, the avatar is the skin
// head render: name -> UUID via the Mojang API, then the avatar
// image — the same convention as the site's linked accounts, with
// both addresses in data attributes on #app-shell so this file
// stays free of non-Firebase URLs. Without a name (or when the
// lookup/render fails) the fallback is a colored initial. A name
// is only a claim: it never proves the Minecraft account is theirs.

function avatarInitialColor(seed) {
  const keys = Object.keys(PALETTE);
  let hash = 0;
  for (const char of String(seed || "?")) {
    hash = (hash * 31 + char.charCodeAt(0)) >>> 0;
  }
  return PALETTE[keys[hash % keys.length]];
}


// ---- Skin layers (outer layer / overlay) ----
// Renders the front of a 64x64 (or legacy 64x32) Minecraft skin on a
// canvas: base layer + outer layer (hat, jacket, sleeves, pants),
// each toggleable. Texture from Minotar /skin/<name> (CORS *).
const SKIN_PARTS=[
 // [sx,sy,w,h,dx,dy,layer]
 [8,8,8,8,4,0,'base'],[20,20,8,12,4,8,'base'],[44,20,4,12,0,8,'base'],
 [36,52,4,12,12,8,'base'],[4,20,4,12,4,20,'base'],[20,52,4,12,8,20,'base'],
 [40,8,8,8,4,0,'hat'],[20,36,8,12,4,8,'jacket'],[44,36,4,12,0,8,'sleeves'],
 [52,52,4,12,12,8,'sleeves'],[4,36,4,12,4,20,'pants'],[4,52,4,12,8,20,'pants']];
function skinLayers(){try{return Object.assign({hat:true,jacket:true,sleeves:true,pants:true},
 JSON.parse(localStorage.getItem('cao-skin-layers')||'{}'))}catch(e){return{hat:true,jacket:true,sleeves:true,pants:true}}}
function setSkinLayer(k,v){const l=skinLayers();l[k]=!!v;
 try{localStorage.setItem('cao-skin-layers',JSON.stringify(l))}catch(e){}
 document.querySelectorAll('canvas[data-skin]').forEach(c=>c.dataset.headOnly?drawSkinHead(c,c.dataset.skin):drawSkin(c,c.dataset.skin))}
function drawSkin(canvas,name){
 const scale=canvas.width/16,ctx=canvas.getContext('2d');
 ctx.imageSmoothingEnabled=false;ctx.clearRect(0,0,canvas.width,canvas.height);
 const img=new Image();img.crossOrigin='anonymous';
 img.onload=()=>{const legacy=img.height<=32,layers=skinLayers();
  for(const[sx,sy,w,h,dx,dy,layer]of SKIN_PARTS){
   if(layer!=='base'&&!layers[layer])continue;
   if(legacy&&sy>=32)continue;
   const grow=layer==='base'?0:scale*0.28; // outer layer sits proud
   ctx.drawImage(img,sx,sy,w,h,dx*scale-grow,dy*scale-grow,w*scale+2*grow,h*scale+2*grow);}
  if(legacy){ // mirror right limbs to the left
   ctx.save();ctx.translate(canvas.width,0);ctx.scale(-1,1);
   ctx.drawImage(img,44,20,4,12,0,8*scale,4*scale,12*scale);
   ctx.drawImage(img,4,20,4,12,4*scale,20*scale,4*scale,12*scale);ctx.restore();}
 };
 const shell=document.getElementById('app-shell');const base=shell?shell.dataset.skinBase:'';if(!base)return;img.src=base+encodeURIComponent(name||'MHF_Steve');}

function drawSkinHead(canvas,name){const ctx=canvas.getContext('2d');ctx.imageSmoothingEnabled=false;
 const img=new Image();img.crossOrigin='anonymous';
 img.onload=()=>{ctx.clearRect(0,0,64,64);ctx.drawImage(img,8,8,8,8,4,4,56,56);
  if(skinLayers().hat)ctx.drawImage(img,40,8,8,8,0,0,64,64);};
 const shell=document.getElementById('app-shell');const base=shell?shell.dataset.skinBase:'';
 if(base)img.src=base+encodeURIComponent(name);}
function minecraftAvatarUrl(minecraftName) {
  if (!minecraftName || !isValidMinecraftName(minecraftName)) return "";
  const shell = $("app-shell");
  const avatarBase = shell ? shell.dataset.avatarBase : "";
  if (!avatarBase) return "";
  return `${avatarBase}${encodeURIComponent(minecraftName)}/96.png`;
}

// Paint one avatar element: colored initial now, skin head over
// it when the Minecraft name resolves. `profile` may be null.
function fillAvatar(avatarEl, profile, fallbackName) {
  if (!avatarEl) return;
  const name =
    (profile && profile.displayName) || fallbackName || "?";
  avatarEl.textContent = name.slice(0, 1).toUpperCase();
  const hex = profileAccentHex(profile);
  avatarEl.style.background = hex || avatarInitialColor(name);
  avatarEl.style.color = "#fff";
  const minecraftName = profile ? profile.minecraftName || "" : "";
  if (!minecraftName) return;
  const canvas = document.createElement("canvas");
  canvas.width = 64; canvas.height = 64; canvas.dataset.skin = minecraftName;
  canvas.dataset.headOnly = "1"; canvas.setAttribute("aria-hidden", "true");
  avatarEl.append(canvas);
  drawSkinHead(canvas, minecraftName);
}

function personAvatar(profile, fallbackName, className) {
  const avatar = el("span", className || "conversation-avatar");
  avatar.setAttribute("aria-hidden", "true");
  fillAvatar(avatar, profile, fallbackName);
  return avatar;
}

// Avatar + presence dot for one known UID (friends, group
// members): the dot is green only while their heartbeat is fresh.
function personAvatarWithPresence(uid, profile, fallbackName) {
  const wrap = el("span", "avatar-wrap");
  wrap.append(personAvatar(profile, fallbackName));
  const presence = presenceByUid.get(uid);
  const dot = el(
    "span",
    "presence-dot" + (presence && presence.online ? " online" : "")
  );
  dot.setAttribute("aria-hidden", "true");
  wrap.append(dot);
  return wrap;
}

function presenceText(uid) {
  return presenceLabel(
    presenceByUid.get(uid) || null,
    Date.now(),
    currentLanguage
  );
}

function presenceLine(uid) {
  const presence = presenceByUid.get(uid);
  const line = el(
    "p",
    "person-presence" + (presence && presence.online ? " online" : ""),
    presenceText(uid)
  );
  line.hidden = !presenceText(uid);
  return line;
}

// ---------- Presença online ----------
//
// presence/{uid} = exactly {online, lastSeen, where: 'app'} while
// signed in and visible, a 30 s heartbeat, onDisconnect marks
// offline (server timestamp), hiding the app marks offline and
// showing it marks online again. One node per account, shared by
// app/site/OS: the last surface to write wins and heartbeats
// re-assert, so closing one surface can briefly show offline
// while another is still open. The Perfil toggle is local to
// this phone (the rules model has no visibility field): off =
// stop writing and clear the node. Honest limit, also in the UI:
// any signed-in user who knows the UID can read the node; the
// app only shows it for friends and group members.

const PRESENCE_OPT_OUT_KEY = "cao-presence-opt-out";
const PRESENCE_HEARTBEAT_MS = 30000;

function presenceOptedOut() {
  try {
    return window.localStorage.getItem(PRESENCE_OPT_OUT_KEY) === "1";
  } catch (error) {
    return false;
  }
}

function setPresenceOptedOut(optedOut) {
  try {
    if (optedOut) {
      window.localStorage.setItem(PRESENCE_OPT_OUT_KEY, "1");
    } else {
      window.localStorage.removeItem(PRESENCE_OPT_OUT_KEY);
    }
  } catch (error) {
    // Private mode etc.: the toggle still applies this session.
  }
}

function writePresence(online) {
  if (!currentUser || presenceOptedOut()) return Promise.resolve();
  const presenceRef = rtdbRef(rtdb, "presence/" + currentUser.uid);
  if (online) {
    try {
      void onDisconnect(presenceRef).set({
        online: false,
        lastSeen: rtdbServerTimestamp(),
        where: "app",
      });
    } catch (error) {
      // The heartbeat staleness rule covers a missing hook.
    }
  }
  return rtdbSet(presenceRef, {
    online,
    lastSeen: Date.now(),
    where: "app",
  }).catch(() => {
    // Presence is best-effort: offline/rules only lose the dot.
  });
}

function startPresence() {
  stopPresence(false);
  if (!currentUser || presenceOptedOut()) return;
  void writePresence(document.visibilityState !== "hidden");
  presenceHeartbeat = window.setInterval(() => {
    if (document.visibilityState !== "hidden") {
      void writePresence(true);
    }
  }, PRESENCE_HEARTBEAT_MS);
}

function stopPresence(writeOffline) {
  if (presenceHeartbeat) window.clearInterval(presenceHeartbeat);
  presenceHeartbeat = null;
  if (writeOffline && currentUser) {
    const presenceRef = rtdbRef(rtdb, "presence/" + currentUser.uid);
    try {
      void onDisconnect(presenceRef).cancel();
    } catch (error) {
      // Nothing to cancel is fine.
    }
    // Opting out clears the node entirely; signing out leaves an
    // honest "visto há…" behind.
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

// Watch presence for the UIDs we show it for: accepted friends
// and members of my groups. Rebuilt whenever those sets change.
function syncPresenceListeners() {
  if (!currentUser) return;
  const wanted = new Set(acceptedFriendUids());
  for (const group of groups.values()) {
    for (const uid of group.members) {
      if (uid !== currentUser.uid) wanted.add(uid);
    }
  }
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
      rtdbRef(rtdb, "presence/" + uid),
      (snapshot) => {
        const parsed = parsePresence(snapshot.val());
        if (parsed) presenceByUid.set(uid, parsed);
        else presenceByUid.delete(uid);
        renderFriendships();
        renderConversations();
        if (openConversation) {
          updateThreadHeader();
          renderGroupManage();
        }
      },
      () => {
        presenceByUid.delete(uid);
      }
    );
    presenceListeners.set(uid, unsubscribe);
  }
}

function stopPresenceListeners() {
  for (const unsubscribe of presenceListeners.values()) unsubscribe();
  presenceListeners.clear();
  presenceByUid.clear();
}

// ---------- Diretório público (@nick, opt-in) ----------
//
// directory/{uid} mirrors the profile while listed is on; the
// rules require the nick claimed by this UID and tier == the
// real computed tier, so sync always writes the computed tier.
// Turning listed off (or losing the nick) deletes the document —
// leaving the list is immediate. Sync runs on profile save, on
// nick claim and on sign-in (tier changes land then).

async function syncDirectory() {
  if (!currentUser || !userProfile) return;
  const listed = Boolean(userProfile.listed);
  const nick = userProfile.nick || "";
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
    // Best effort: the next save/sign-in re-syncs. A listed
    // profile without a claimed nick simply is not listed yet.
  }
}

async function loadDirectory() {
  const statusEl = $("directory-status");
  if (!currentUser) return;
  if (statusEl) statusEl.textContent = "A carregar a lista pública…";
  try {
    const snapshot = await getDocs(
      query(collection(db, "directory"), limit(200))
    );
    directoryEntries = snapshot.docs.map((docSnapshot) => ({
      uid: docSnapshot.id,
      ...docSnapshot.data(),
    }));
    directoryLoaded = true;
    renderDirectory();
  } catch (error) {
    if (statusEl) {
      statusEl.textContent =
        "Não foi possível carregar a lista pública. Tenta novamente.";
    }
  }
}

function friendshipStateWith(uid) {
  const item = friendships.find(
    (entry) =>
      currentUser &&
      friendshipOther(entry, currentUser.uid) === uid
  );
  if (!item) return "";
  if (item.status === "accepted") return "accepted";
  return item.userA === currentUser.uid ? "outgoing" : "incoming";
}

function renderDirectory() {
  const listEl = $("directory-list");
  const statusEl = $("directory-status");
  if (!listEl || !currentUser) return;
  const queryText = $("directory-search")
    ? $("directory-search").value
    : "";
  const entries = filterDirectoryEntries(
    directoryEntries,
    queryText,
    currentUser.uid
  );
  listEl.innerHTML = "";
  if (statusEl) {
    statusEl.textContent = !directoryLoaded
      ? ""
      : entries.length === 0
        ? queryText.trim()
          ? "Ninguém na lista pública corresponde à procura."
          : "Ainda ninguém apareceu na lista pública. Sê o primeiro: liga «Aparecer na lista pública» no Perfil."
        : `${entries.length} pessoa(s) na lista pública.`;
  }
  for (const entry of entries) {
    const li = el("li");
    const row = el("div", "person-row");
    row.append(personAvatar(entry, entry.displayName));
    const main = el("div", "person-main");
    const name = el("p", "row-name", profileLabel(entry, entry.displayName));
    const hex = profileAccentHex(entry);
    if (hex) name.style.color = hex;
    main.append(name);
    if (entry.minecraftName) {
      main.append(
        el("p", "person-presence", "Minecraft: " + entry.minecraftName)
      );
    }
    row.append(main);
    li.append(row);
    const state = friendshipStateWith(entry.uid);
    const actions = el("div", "row-actions");
    if (state === "accepted") {
      actions.append(el("span", "badge badge-ok", "Já são amigos"));
    } else if (state === "outgoing") {
      actions.append(el("span", "badge", "Pedido enviado"));
    } else if (state === "incoming") {
      actions.append(el("span", "badge", "Pediu-te amizade — responde em cima"));
    } else {
      actions.append(
        button("Adicionar amigo", "button button-primary", () => {
          void sendFriendRequestTo(entry.uid, statusEl).then((sent) => {
            if (sent) renderDirectory();
          });
        })
      );
    }
    li.append(actions);
    listEl.append(li);
  }
}

// Fill a friends row with the friend's profile name, badge,
// accent color and avatar (best effort, cached), like the site.
async function enrichFriendRow(element, avatarWrap, item, me, suffix) {
  const other = friendshipOther(item, me);
  if (!other) return;
  const profile = await loadProfileCached(other);
  if (!profile) return;
  element.textContent = profileLabel(profile, "") + (suffix || "");
  const hex = profileAccentHex(profile);
  if (hex) element.style.color = hex;
  if (avatarWrap) {
    const avatar = avatarWrap.querySelector(".conversation-avatar");
    if (avatar) fillAvatar(avatar, profile, profile.displayName);
  }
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
    const other = friendshipOther(item, me);
    const row = el("div", "person-row");
    const avatarWrap = personAvatarWithPresence(
      other,
      friendProfiles.get(other),
      friendshipOtherEmail(item, me) || other
    );
    const main = el("div", "person-main");
    const who = el(
      "p",
      "row-name",
      `${friendshipOtherEmail(item, me) || other} · pedido pendente`
    );
    void enrichFriendRow(who, avatarWrap, item, me, " · pedido pendente");
    main.append(who, presenceLine(other));
    row.append(avatarWrap, main);
    const actions = el("div", "row-actions");
    actions.append(
      button("Aceitar", "button button-primary", () =>
        void decideFriendRequest(item.id, true)
      ),
      button("Recusar", "button", () => void decideFriendRequest(item.id, false))
    );
    li.append(row, actions);
    requestsList.append(li);
  }

  $("friends-status").textContent =
    accepted.length === 0 && outgoing.length === 0
      ? "Ainda não tens amigos aqui. Pede amizade com o UID de um amigo."
      : "";
  for (const item of accepted) {
    const li = el("li");
    const other = friendshipOther(item, me);
    const row = el("div", "person-row");
    const avatarWrap = personAvatarWithPresence(
      other,
      friendProfiles.get(other),
      friendshipOtherEmail(item, me) || other
    );
    const main = el("div", "person-main");
    const who = el(
      "p",
      "row-name",
      friendshipOtherEmail(item, me) || other
    );
    void enrichFriendRow(who, avatarWrap, item, me);
    main.append(who, presenceLine(other));
    row.append(avatarWrap, main);
    const actions = el("div", "row-actions");
    actions.append(
      button("Mensagem", "button button-primary", () => {
        switchTab("mensagens");
        void openThread("dm", other);
      }),
      button("Remover", "button", () => void removeFriendship(item.id))
    );
    li.append(row, actions);
    friendsList.append(li);
  }
  for (const item of outgoing) {
    const li = el("li");
    const other = friendshipOther(item, me);
    const row = el("div", "person-row");
    const avatarWrap = personAvatarWithPresence(
      other,
      friendProfiles.get(other),
      other
    );
    const main = el("div", "person-main");
    const who = el("p", "row-name", `${other} · pedido enviado`);
    void enrichFriendRow(who, avatarWrap, item, me, " · pedido enviado");
    main.append(who, presenceLine(other));
    row.append(avatarWrap, main);
    const actions = el("div", "row-actions");
    actions.append(
      button("Cancelar pedido", "button", () => void removeFriendship(item.id))
    );
    li.append(row, actions);
    friendsList.append(li);
  }
  renderHome();
  // The accepted set drives the DM conversations list and who
  // we watch presence for; directory buttons reflect friendships.
  syncConversationListeners();
  syncPresenceListeners();
  renderConversations();
  if (directoryLoaded) renderDirectory();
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

// Leave one friend-request entry in the target's notification
// inbox (users/{uid}/notifications/friend_request_{myUid}).
// No direct push here: direct friend push needs an ACCEPTED
// friendship to read settings/push, and a requester is not a
// friend yet — the recipient's app/OS delivers this entry.
// Best-effort: the request itself has already been sent.
// Message entries (leaveMessageNotification below) follow the
// same shape the OS terminal writes, plus direct friend push.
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
        "friend_request_" + currentUser.uid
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
      }
    );
  } catch (error) {
    // Rules not republished yet / offline: only the
    // notification is missing, the request still stands.
  }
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
  if (await sendFriendRequestTo(targetUid, statusEl)) {
    uidEl.value = "";
  }
}

// The request itself, shared by the @nick form and the public
// directory's "Adicionar amigo": same document, same inbox
// notification. True when the request was sent.
async function sendFriendRequestTo(targetUid, statusEl) {
  if (!currentUser || !targetUid) return false;
  if (targetUid === currentUser.uid) {
    if (statusEl) statusEl.textContent = "Esse és tu próprio.";
    return false;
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
        if (statusEl) {
          statusEl.textContent =
            "Já existe uma amizade ou um pedido com essa conta.";
        }
        return false;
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
    await leaveFriendRequestNotification(targetUid);
    if (statusEl) statusEl.textContent = "Pedido enviado.";
    return true;
  } catch (error) {
    if (statusEl) {
      statusEl.textContent =
        "Não foi possível enviar o pedido. Tenta novamente.";
    }
    return false;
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

$("app-terminal-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const input = $("app-terminal-input");
  const value = input.value;
  input.value = "";
  if (value.trim()) {
    terminalHistory.push(value);
    terminalHistoryIndex = terminalHistory.length;
  }
  await runAdminCommand(value, {
    db,
    rtdb,
    user: currentUser,
    printLine: printTerminalLine,
    clearLog: () => {
      $("app-terminal-log").textContent = "";
    },
  });
});

// Command history with the arrow keys, where a keyboard exists.
$("app-terminal-input").addEventListener("keydown", (event) => {
  if (event.key !== "ArrowUp" && event.key !== "ArrowDown") return;
  if (terminalHistory.length === 0) return;
  event.preventDefault();
  if (event.key === "ArrowUp") {
    terminalHistoryIndex = Math.max(0, terminalHistoryIndex - 1);
  } else {
    terminalHistoryIndex = Math.min(
      terminalHistory.length,
      terminalHistoryIndex + 1
    );
  }
  event.target.value =
    terminalHistoryIndex < terminalHistory.length
      ? terminalHistory[terminalHistoryIndex]
      : "";
});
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

// ---------- Mensagens + Perfis unificados C_A = PixPixelGram ----------
//
// Uma só conversa direta por par de pessoas, nos dois lados:
// as mensagens novas vivem na Realtime Database em
// chat/dm/{uidA_uidB}/messages (a mesma caixa das Mensagens
// C_A e do terminal do OS; só os dois participantes leem/
// escrevem, pelas regras RTDB). O PixPixelGram passou a ler e
// escrever aí também, por isso uma mensagem enviada de um lado
// aparece no outro em tempo real, em qualquer aparelho com a
// mesma conta. O histórico antigo do PixPixelGram
// (pixgramChats/{uidA_uidB}/messages no Firestore) continua a
// ser lido e fundido na mesma conversa nos dois lados — nada
// se perde, mas mensagens novas já não vão para lá.
// Grupos e canal geral continuam só nas Mensagens C_A; o canal
// privado Muse/AutoBuild continua só do Miguel e nunca entra
// no PixPixelGram.
//
// Perfis associados, não iguais: a mesma conta (mesmo UID) tem
// @nick C_A e username PixPixelGram, que podem ser diferentes,
// com nome/foto/bio próprios em cada lado. Associar é opt-in:
// fica guardado na área privada da conta
// (users/{uid}/sync/pixpixelgram, só o dono lê) e, quando o
// campo link do perfil PixPixelGram está livre, também como
// link público para o perfil C_A (é isso que os outros veem
// hoje). O distintivo público garantido para todos precisa da
// coleção profileLinks das regras novas (ver
// regras-mensagens-unificadas/): o código já a lê/escreve e
// passa a usá-la sozinho quando o Miguel colar as regras —
// até lá, sem link livre, a associação é visível para o dono
// nos dois lados e dizemos isso sem fingir.
//
// Privacidade: bloquear e "quem me pode mandar mensagem" são
// controlos reais desta app e do PixPixelGram (escondem a
// conversa, recusam abrir/enviar e não notificam), mas são
// aplicados pelo cliente: as regras atuais não impedem a
// outra pessoa de escrever na caixa partilhada se souber o
// UID. Denunciar cria um registo que só o admin lê
// (pixgramReports, a mesma caixa das denúncias de posts).

// PIXUNIFY-PURE-START
function pixConvId(uidA, uidB) {
  return [uidA, uidB].sort().join("_");
}
function pixMergeMessages(primary, legacy) {
  const byKey = new Map();
  for (const message of [...(legacy || []), ...(primary || [])]) {
    if (!message || !message.from || !message.text) continue;
    const key =
      message.source + ":" + message.pushId;
    if (!byKey.has(key)) byKey.set(key, message);
  }
  return [...byKey.values()].sort((a, b) => {
    const timeA = Date.parse(a.createdAt) || 0;
    const timeB = Date.parse(b.createdAt) || 0;
    if (timeA !== timeB) return timeA - timeB;
    return a.pushId < b.pushId ? -1 : a.pushId > b.pushId ? 1 : 0;
  });
}
function pixCaMarkerUrl(nick) {
  return (
    "https://jeronymusanonymus.github.io/caoatrevido_os/app/#perfil-" +
    nick
  );
}
function pixMarkerNick(link) {
  const match =
    typeof link === "string" &&
    link.match(
      /^https:\/\/jeronymusanonymus\.github\.io\/caoatrevido_os\/app\/#perfil-([a-z0-9_]{3,20})$/
    );
  return match ? match[1] : "";
}
function pixLinkState(input) {
  const caNick = (input && input.caNick) || "";
  const pixUsername = (input && input.pixUsername) || "";
  if (!pixUsername) return "sem-perfil-pixpixelgram";
  if (!caNick) return "sem-nick-ca";
  if (input.optIn && input.savedNick === caNick &&
      input.savedUsername === pixUsername) return "associado";
  if (input.optIn) return "associacao-desatualizada";
  return "nao-associado";
}
function pixCanMessage(input) {
  if (!input || input.blocked) return false;
  if (input.privacy === "ninguem-novo" && !input.hasHistory) {
    return false;
  }
  if (input.privacy === "so-amigos") return Boolean(input.isFriend);
  return Boolean(input.isFriend || input.hasPixProfile);
}
// PIXUNIFY-PURE-END

const PIXPIXELGRAM_URL = "https://mcai14.github.io/PixGram/";
let pixProfilesByUid = new Map();
let myPixProfile = null;
let pixLink = {
  linked: false,
  caNick: "",
  pixUsername: "",
  messagePrivacy: "todos",
  blocked: [],
  publicBadge: false,
  loaded: false,
  error: "",
  loadedAt: null,
};
let pixLegacyUnsubscribe = null;

function pixSyncStatusText() {
  if (!navigator.onLine) {
    return "Sem ligação: vês o que já carregou; mensagens novas só sincronizam quando a ligação voltar.";
  }
  if (pixLink.error) {
    return "Sincronização PixPixelGram com problema: " + pixLink.error;
  }
  if (!pixLink.loaded) return "A ligar às conversas partilhadas…";
  const when = pixLink.loadedAt
    ? pixLink.loadedAt.toLocaleTimeString("pt-PT", {
        hour: "2-digit",
        minute: "2-digit",
      })
    : "";
  return (
    "Ligado: as conversas diretas são as mesmas aqui e no " +
    "PixPixelGram, em tempo real" +
    (when ? " (perfis atualizados às " + when + ")" : "") +
    "."
  );
}

function renderPixSyncStatus() {
  const statusEl = $("pix-sync-status");
  if (statusEl) statusEl.textContent = pixSyncStatusText();
}

async function loadPixUnify() {
  if (!currentUser) return;
  try {
    const [profilesSnap, ownSnap] = await Promise.all([
      getDocs(query(collection(db, "pixgramProfiles"), limit(100))),
      getDoc(doc(db, "users", currentUser.uid, "sync", "pixpixelgram")),
    ]);
    pixProfilesByUid = new Map(
      profilesSnap.docs.map((entry) => [
        entry.id,
        { uid: entry.id, ...entry.data() },
      ])
    );
    myPixProfile = pixProfilesByUid.get(currentUser.uid) || null;
    const own = ownSnap.exists() ? ownSnap.data() : {};
    pixLink = {
      linked: own.linked === true,
      caNick: typeof own.caNick === "string" ? own.caNick : "",
      pixUsername:
        typeof own.pixUsername === "string" ? own.pixUsername : "",
      messagePrivacy:
        own.messagePrivacy === "so-amigos" ||
        own.messagePrivacy === "ninguem-novo"
          ? own.messagePrivacy
          : "todos",
      blocked: Array.isArray(own.blocked)
        ? own.blocked.filter((uid) => typeof uid === "string")
        : [],
      publicBadge: false,
      loaded: true,
      error: "",
      loadedAt: new Date(),
    };
    // Distintivo público das regras novas, se já estiverem
    // coladas: leitura opcional, ausência não é erro.
    try {
      const badgeSnap = await getDoc(
        doc(db, "profileLinks", currentUser.uid)
      );
      pixLink.publicBadge =
        badgeSnap.exists() &&
        badgeSnap.data().pixUsername ===
          (myPixProfile && myPixProfile.username);
    } catch (error) {
      pixLink.publicBadge = false;
    }
  } catch (error) {
    pixLink.loaded = true;
    pixLink.error =
      error && error.code === "permission-denied"
        ? "o servidor recusou (regras do PixPixelGram por colar?)"
        : "não foi possível ler os perfis PixPixelGram";
  }
  renderPixSyncStatus();
  renderPixLinkCard();
  syncConversationListeners();
  renderConversations();
}

async function savePixLink(patch) {
  if (!currentUser) return false;
  const next = { ...pixLink, ...patch };
  try {
    await setDoc(doc(db, "users", currentUser.uid, "sync", "pixpixelgram"), {
      linked: next.linked === true,
      caNick: next.caNick || "",
      pixUsername: next.pixUsername || "",
      messagePrivacy: next.messagePrivacy || "todos",
      blocked: next.blocked || [],
      updatedAt: new Date().toISOString(),
    });
    pixLink = { ...next, loaded: true, error: "" };
    renderPixSyncStatus();
    return true;
  } catch (error) {
    pixLink.error = "não foi possível guardar a associação";
    renderPixSyncStatus();
    return false;
  }
}

function pixIsBlocked(uid) {
  return pixLink.blocked.includes(uid);
}

async function pixSetBlocked(uid, blocked) {
  const next = blocked
    ? [...new Set([...pixLink.blocked, uid])]
    : pixLink.blocked.filter((entry) => entry !== uid);
  const ok = await savePixLink({ blocked: next });
  if (ok) {
    syncConversationListeners();
    renderConversations();
    renderPixLinkCard();
  }
  return ok;
}

async function pixReportUser(uid, reason) {
  if (!currentUser || !uid || uid === currentUser.uid) return false;
  try {
    await addDoc(collection(db, "pixgramReports"), {
      reporterUid: currentUser.uid,
      postId: ("perfil:" + uid).slice(0, 128),
      reason: String(reason || "Denúncia de utilizador").slice(0, 300),
      createdAt: serverTimestamp(),
    });
    return true;
  } catch (error) {
    return false;
  }
}

async function pixAssociate() {
  const statusEl = $("pix-link-status");
  const nick = (userProfile && userProfile.nick) || "";
  if (!myPixProfile) {
    if (statusEl) {
      statusEl.textContent =
        "Ainda não tens perfil PixPixelGram. Abre o PixPixelGram, entra com esta mesma conta e cria o perfil (pode ter outro nome) — depois volta aqui e associa.";
    }
    return;
  }
  if (!isValidNick(nick)) {
    if (statusEl) {
      statusEl.textContent =
        "Guarda primeiro o teu perfil C_A com um @nick, depois associa.";
    }
    return;
  }
  const ok = await savePixLink({
    linked: true,
    caNick: nick,
    pixUsername: myPixProfile.username,
  });
  if (!ok) {
    if (statusEl) statusEl.textContent = "Não foi possível guardar. Tenta outra vez.";
    return;
  }
  let publicNote = "";
  // Link público no perfil PixPixelGram, só se estiver livre
  // ou já for o nosso marcador: nunca apagar o link da pessoa.
  try {
    if (!myPixProfile.link || pixMarkerNick(myPixProfile.link)) {
      const marker = pixCaMarkerUrl(nick);
      if (myPixProfile.link !== marker) {
        await setDoc(doc(db, "pixgramProfiles", currentUser.uid), {
          username: myPixProfile.username,
          displayName: myPixProfile.displayName,
          bio: myPixProfile.bio || "",
          avatarEmoji: myPixProfile.avatarEmoji || "👤",
          link: marker,
          createdAt: myPixProfile.createdAt,
          updatedAt: serverTimestamp(),
        });
        myPixProfile = { ...myPixProfile, link: marker };
        pixProfilesByUid.set(currentUser.uid, myPixProfile);
      }
      publicNote =
        " Quem abrir o teu perfil PixPixelGram vê o link para o teu perfil C_A.";
    } else {
      publicNote =
        " O link do teu perfil PixPixelGram já está ocupado, por isso não lhe mexemos: a associação fica visível para ti nos dois lados, e para os outros quando as regras novas do distintivo público forem coladas.";
    }
  } catch (error) {
    publicNote =
      " A associação ficou guardada na tua conta; o link público não foi atualizado.";
  }
  // Distintivo público (regras novas): se ainda não estiverem
  // coladas, isto é recusado e seguimos sem fingir.
  try {
    await setDoc(doc(db, "profileLinks", currentUser.uid), {
      caNick: nick,
      pixUsername: myPixProfile.username,
      linkedAt: serverTimestamp(),
    });
    pixLink.publicBadge = true;
    publicNote =
      " O distintivo público está ativo: os outros veem a associação nos dois perfis.";
  } catch (error) {
    pixLink.publicBadge = false;
  }
  if (statusEl) {
    statusEl.textContent =
      `Associado: @${nick} (C_A) ↔ @${myPixProfile.username} (PixPixelGram). ` +
      "Os nomes, fotos e bios continuam independentes." + publicNote;
  }
  renderPixLinkCard();
}

async function pixUnlink() {
  const statusEl = $("pix-link-status");
  const ok = await savePixLink({ linked: false });
  if (!ok) {
    if (statusEl) statusEl.textContent = "Não foi possível desassociar. Tenta outra vez.";
    return;
  }
  try {
    await deleteDoc(doc(db, "profileLinks", currentUser.uid));
  } catch (error) {
    // Regras novas ainda não coladas: nada a apagar no servidor.
  }
  pixLink.publicBadge = false;
  try {
    if (myPixProfile && pixMarkerNick(myPixProfile.link)) {
      await setDoc(doc(db, "pixgramProfiles", currentUser.uid), {
        username: myPixProfile.username,
        displayName: myPixProfile.displayName,
        bio: myPixProfile.bio || "",
        avatarEmoji: myPixProfile.avatarEmoji || "👤",
        link: "",
        createdAt: myPixProfile.createdAt,
        updatedAt: serverTimestamp(),
      });
      myPixProfile = { ...myPixProfile, link: "" };
      pixProfilesByUid.set(currentUser.uid, myPixProfile);
    }
  } catch (error) {
    // A associação já está desligada na conta; o link antigo
    // pode ser apagado no PixPixelGram, em Editar perfil.
  }
  if (statusEl) {
    statusEl.textContent =
      "Desassociado. As conversas continuam as mesmas (são da conta), só deixa de se mostrar que os perfis são da mesma pessoa.";
  }
  renderPixLinkCard();
}

function renderPixLinkCard() {
  const host = $("pix-link-card");
  if (!host || !currentUser) return;
  host.innerHTML = "";
  const title = el("h3", "", "📸 PixPixelGram — perfis e mensagens");
  const intro = el(
    "p",
    "muted small",
    "A mesma conta nos dois lados: as conversas diretas são as " +
      "mesmas aqui e no PixPixelGram, em tempo real. Os perfis " +
      "podem ficar associados sem serem iguais — nome, foto e " +
      "bio próprios em cada lado. Associar é opcional e podes " +
      "desassociar quando quiseres."
  );
  host.append(title, intro);
  const state = pixLinkState({
    caNick: (userProfile && userProfile.nick) || "",
    pixUsername: myPixProfile ? myPixProfile.username : "",
    optIn: pixLink.linked,
    savedNick: pixLink.caNick,
    savedUsername: pixLink.pixUsername,
  });
  const stateEl = el("p", "muted small");
  stateEl.setAttribute("role", "status");
  if (!pixLink.loaded) {
    stateEl.textContent = "A verificar a tua conta PixPixelGram…";
  } else if (state === "sem-perfil-pixpixelgram") {
    stateEl.textContent =
      "Ainda não tens perfil PixPixelGram nesta conta. Cria-o lá com esta mesma conta (o nome pode ser diferente do @nick) e volta aqui.";
  } else if (state === "sem-nick-ca") {
    stateEl.textContent = `Tens @${myPixProfile.username} no PixPixelGram. Guarda um @nick C_A acima para poderes associar os perfis.`;
  } else if (state === "associado") {
    stateEl.textContent =
      `Associado: @${pixLink.caNick} (C_A) ↔ @${pixLink.pixUsername} (PixPixelGram)` +
      (pixLink.publicBadge
        ? " · distintivo público ativo."
        : pixMarkerNick(myPixProfile.link)
          ? " · link público no perfil PixPixelGram."
          : " · visível para ti; distintivo público à espera das regras novas.");
  } else if (state === "associacao-desatualizada") {
    stateEl.textContent =
      "Um dos nomes mudou desde a associação. Associa outra vez para atualizar.";
  } else {
    stateEl.textContent = `Tens @${myPixProfile.username} no PixPixelGram e @${userProfile.nick} no C_A, ainda não associados. Ninguém vê que são da mesma pessoa até associares.`;
  }
  host.append(stateEl);
  const actions = el("div", "paixel-actions");
  const openPix = el("a", "button button-small", "Abrir PixPixelGram");
  openPix.href = myPixProfile
    ? PIXPIXELGRAM_URL +
      "#/perfil/" +
      encodeURIComponent(myPixProfile.username)
    : PIXPIXELGRAM_URL;
  openPix.target = "_blank";
  openPix.rel = "noopener";
  actions.append(openPix);
  if (state === "associado") {
    actions.append(
      button("Desassociar perfis", "button button-small", () =>
        void pixUnlink()
      )
    );
  } else if (myPixProfile) {
    actions.append(
      button(
        "Associar perfis",
        "button button-primary button-small",
        () => void pixAssociate()
      )
    );
  }
  host.append(actions);
  const statusEl = el("p", "muted small");
  statusEl.id = "pix-link-status";
  statusEl.setAttribute("role", "status");
  statusEl.setAttribute("aria-live", "polite");
  host.append(statusEl);
  // Privacidade das mensagens (vale nos dois lados, é da conta).
  const privacyLabel = el(
    "label",
    "field-label",
    "Quem me pode mandar mensagens diretas novas"
  );
  privacyLabel.htmlFor = "pix-message-privacy";
  const privacy = document.createElement("select");
  privacy.id = "pix-message-privacy";
  for (const [value, label] of [
    ["todos", "Amigos C_A e pessoas com perfil PixPixelGram"],
    ["so-amigos", "Só amigos C_A aceites"],
    ["ninguem-novo", "Ninguém novo (só conversas que já existem)"],
  ]) {
    const option = document.createElement("option");
    option.value = value;
    option.textContent = label;
    privacy.append(option);
  }
  privacy.value = pixLink.messagePrivacy;
  privacy.addEventListener("change", () => {
    void savePixLink({ messagePrivacy: privacy.value }).then((ok) => {
      statusEl.textContent = ok
        ? "Privacidade guardada na tua conta — vale aqui e no PixPixelGram. É aplicada pelas apps; não é uma garantia das regras do servidor."
        : "Não foi possível guardar a privacidade.";
      renderConversations();
    });
  });
  host.append(privacyLabel, privacy);
  if (pixLink.blocked.length > 0) {
    host.append(el("p", "field-label", "Pessoas bloqueadas"));
    const list = el("ul", "row-list");
    for (const uid of pixLink.blocked) {
      const pix = pixProfilesByUid.get(uid);
      const item = el("li", "row");
      item.append(
        el(
          "span",
          "",
          pix ? "@" + pix.username + " (PixPixelGram)" : "Utilizador bloqueado"
        ),
        button("Desbloquear", "button button-small", () =>
          void pixSetBlocked(uid, false)
        )
      );
      list.append(item);
    }
    host.append(list);
  }
  host.append(
    el(
      "p",
      "muted small",
      "Bloquear esconde a conversa e recusa mensagens dessa pessoa " +
        "nas duas apps. Honesto: é um controlo das apps — as regras " +
        "atuais do servidor não apagam a caixa partilhada."
    )
  );
}

function pixThreadActions(conversation) {
  const host = $("pix-thread-actions");
  if (!host) return;
  host.innerHTML = "";
  host.hidden = !conversation || conversation.kind !== "dm";
  if (host.hidden) return;
  const uid = conversation.friendUid;
  const pix = pixProfilesByUid.get(uid);
  if (pix) {
    const link = el(
      "a",
      "button button-small",
      "📸 @" + pix.username + " no PixPixelGram"
    );
    link.href =
      PIXPIXELGRAM_URL + "#/perfil/" + encodeURIComponent(pix.username);
    link.target = "_blank";
    link.rel = "noopener";
    host.append(link);
    const marker = pixMarkerNick(pix.link);
    if (marker) {
      host.append(
        el("span", "muted small", "Perfil C_A associado: @" + marker)
      );
    }
  }
  host.append(
    button(
      pixIsBlocked(uid) ? "Desbloquear" : "Bloquear",
      "button button-small",
      () => {
        const blocked = !pixIsBlocked(uid);
        if (
          blocked &&
          !window.confirm(
            "Bloquear esta pessoa? A conversa fica escondida aqui e no PixPixelGram e deixas de receber as mensagens dela nas apps."
          )
        ) {
          return;
        }
        void pixSetBlocked(uid, blocked).then(() => {
          if (blocked) backToConversations();
          else pixThreadActions(conversation);
        });
      }
    ),
    button("Denunciar", "button button-small", () => {
      const reason = window.prompt(
        "Porque denuncias esta pessoa? (só o admin lê)"
      );
      if (!reason || !reason.trim()) return;
      void pixReportUser(uid, reason.trim()).then((ok) => {
        $("thread-status").textContent = ok
          ? "Denúncia enviada. Obrigado — só o admin a lê."
          : "Não foi possível enviar a denúncia. Tenta outra vez.";
      });
    })
  );
}

window.addEventListener("online", renderPixSyncStatus);
window.addEventListener("offline", renderPixSyncStatus);


// ---------- Mensagens (amigos, grupos + canal geral) ----------
//
// The same DM/general conversations the OS terminal chats in
// (caoatrevido_os/chat.py), plus app-first group chats:
// DMs at chat/dm/{conv}/messages, the general channel at
// chat/general/messages and groups at
// chat/groups/{groupId}/messages in the Realtime Database.
// Group metadata is groups/{groupId} = {name, createdBy,
// createdAt, members:{uid:true}} (max 20 members; only the
// creator renames/adds/removes, members may leave, the creator
// stays), discovered through userGroups/{uid}/{groupId} so a
// group is never listed to non-members. A message is exactly
// {from, text, createdAt} — text 1-500 characters, createdAt
// an ISO string, no email anywhere. Reactions live beside the
// messages (reactions/{msgId}/{emoji}/{uid}: true, fixed emoji
// set, toggle your own) and typing beside that
// (typing/{dm|general|groups}/.../{uid}: epoch ms, fresh for
// 4 seconds) — neither is a field on a message, so the OS
// terminal reads the same threads unchanged. Sending a DM or
// group message also leaves the notification inbox entry
// (message_{uid} / group_message_{groupId}, preview of the
// first 80 characters), so recipients' app/OS notifies them.
// No editing, no deleting, no attachments.

const MAX_MESSAGE_LENGTH = 500;
const THREAD_MESSAGES_SHOWN = 50;
const GENERAL_CONVERSATION_KEY = "geral";
const MAX_GROUP_MEMBERS = 20;
const MAX_GROUP_NAME_LENGTH = 40;
const REACTION_EMOJIS = ["❤️", "😂", "👍", "😮", "😢", "🙏"];
const TYPING_FRESH_MS = 4000;
const TYPING_SEND_THROTTLE_MS = 2000;

function conversationId(uidA, uidB) {
  const [first, second] = [uidA, uidB].sort();
  return first + "_" + second;
}

function dmMessagesPath(friendUid) {
  return (
    "chat/dm/" +
    conversationId(currentUser.uid, friendUid) +
    "/messages"
  );
}

function conversationPath(conversation) {
  if (conversation.kind === "geral") return "chat/general/messages";
  if (conversation.kind === "group") {
    return "chat/groups/" + conversation.groupId + "/messages";
  }
  return dmMessagesPath(conversation.friendUid);
}

function reactionsPath(conversation) {
  if (conversation.kind === "geral") return "chat/general/reactions";
  if (conversation.kind === "group") {
    return "chat/groups/" + conversation.groupId + "/reactions";
  }
  return (
    "chat/dm/" +
    conversationId(currentUser.uid, conversation.friendUid) +
    "/reactions"
  );
}

function typingPath(conversation) {
  if (conversation.kind === "geral") return "typing/general";
  if (conversation.kind === "group") {
    return "typing/groups/" + conversation.groupId;
  }
  return (
    "typing/dm/" +
    conversationId(currentUser.uid, conversation.friendUid)
  );
}

function conversationKey(kind, id) {
  if (kind === "paixel") return "paixel";
  if (kind === "mickey") return "mickey";
  if (kind === "geral") return GENERAL_CONVERSATION_KEY;
  if (kind === "group") return "group:" + id;
  return id;
}

// Last-read instants live on this phone only, per account:
// unread is a display state, not account data.
function lastReadStorageKey() {
  return currentUser
    ? "cao-messages-last-read-" + currentUser.uid
    : null;
}

function loadLastRead() {
  lastReadByConversation = {};
  const key = lastReadStorageKey();
  if (!key) return;
  try {
    const parsed = JSON.parse(localStorage.getItem(key) || "{}");
    if (parsed && typeof parsed === "object") {
      lastReadByConversation = parsed;
    }
  } catch (error) {
    lastReadByConversation = {};
  }
}

function saveLastRead() {
  const key = lastReadStorageKey();
  if (!key) return;
  try {
    localStorage.setItem(key, JSON.stringify(lastReadByConversation));
  } catch (error) {
    // Unread dots are a nicety; losing them never blocks chat.
  }
}

function markConversationRead(key, whenIso) {
  lastReadByConversation[key] = whenIso || new Date().toISOString();
  saveLastRead();
  updateMessagesBadge();
}

function conversationIsUnread(conversation) {
  const last = conversation.lastMessage;
  if (!last || !currentUser || last.from === currentUser.uid) {
    return false;
  }
  if (
    openConversation &&
    openConversation.key === conversation.key &&
    !$("screen-mensagens").hidden
  ) {
    return false;
  }
  const lastRead = lastReadByConversation[conversation.key];
  if (!lastRead) return true;
  const lastTime = toDate(last.createdAt);
  const readTime = toDate(lastRead);
  return Boolean(
    lastTime && readTime && lastTime.getTime() > readTime.getTime()
  );
}

function updateMessagesBadge() {
  let unread = 0;
  for (const conversation of conversations.values()) {
    if (conversationIsUnread(conversation)) unread += 1;
  }
  // Message inbox entries cover the gap before the RTDB
  // listeners deliver (and a sender whose friendship was
  // removed); whichever count is higher is the honest badge.
  setTabBadge(
    "tab-mensagens-badge",
    Math.max(unread, messageNotificationCount) + autobuildPendingCount
  );
}

function parseChatMessage(pushId, data) {
  if (!data || typeof data !== "object") return null;
  if (typeof data.from !== "string" || !data.from) return null;
  if (typeof data.text !== "string" || !data.text.trim()) return null;
  if (data.text.length > MAX_MESSAGE_LENGTH) return null;
  if (typeof data.createdAt !== "string" || !data.createdAt) {
    return null;
  }
  return {
    pushId,
    from: data.from,
    text: data.text,
    createdAt: data.createdAt,
  };
}

function acceptedFriendUids() {
  if (!currentUser) return [];
  const me = currentUser.uid;
  return friendships
    .filter((item) => item.status === "accepted")
    .map((item) => friendshipOther(item, me))
    .filter(Boolean);
}

// One live last-message listener per conversation (general +
// each accepted friend). Rebuilt whenever the accepted set
// changes; listeners for removed friends are dropped.
function syncConversationListeners() {
  if (!currentUser) return;
  // The general channel's history is not "unread" on a fresh
  // install: seed its last-read once, then track normally.
  if (!lastReadByConversation[GENERAL_CONVERSATION_KEY]) {
    lastReadByConversation[GENERAL_CONVERSATION_KEY] =
      new Date().toISOString();
    saveLastRead();
  }
  const wanted = new Map();
  wanted.set(GENERAL_CONVERSATION_KEY, {
    key: GENERAL_CONVERSATION_KEY,
    kind: "geral",
    friendUid: null,
    groupId: null,
  });
  for (const friendUid of acceptedFriendUids()) {
    if (pixIsBlocked(friendUid)) continue;
    wanted.set(friendUid, {
      key: friendUid,
      kind: "dm",
      friendUid,
      groupId: null,
    });
  }
  // Pessoas só do PixPixelGram: a mesma conversa direta, mesmo
  // sem amizade C_A (é assim no PixPixelGram). A privacidade da
  // conta pode restringir a só amigos / ninguém novo.
  for (const pixUid of pixProfilesByUid.keys()) {
    if (pixUid === currentUser.uid || wanted.has(pixUid)) continue;
    if (!pixCanMessage({
      isFriend: false,
      hasPixProfile: true,
      blocked: pixIsBlocked(pixUid),
      privacy: pixLink.messagePrivacy,
      hasHistory: conversations.has(pixUid) &&
        Boolean(conversations.get(pixUid).lastMessage),
    })) continue;
    wanted.set(pixUid, {
      key: pixUid,
      kind: "dm",
      friendUid: pixUid,
      groupId: null,
    });
  }
  for (const group of groups.values()) {
    const key = conversationKey("group", group.id);
    wanted.set(key, {
      key,
      kind: "group",
      friendUid: null,
      groupId: group.id,
    });
  }
  for (const [key, unsubscribe] of conversationListeners) {
    if (!wanted.has(key)) {
      unsubscribe();
      conversationListeners.delete(key);
      conversations.delete(key);
    }
  }
  for (const [key, conversation] of wanted) {
    if (!conversations.has(key)) {
      conversations.set(key, { ...conversation, lastMessage: null });
    }
    if (conversationListeners.has(key)) continue;
    const lastMessageQuery = rtdbQuery(
      rtdbRef(rtdb, conversationPath(conversation)),
      orderByKey(),
      rtdbLimitToLast(1)
    );
    const unsubscribe = onValue(
      lastMessageQuery,
      (snapshot) => {
        const value = snapshot.val();
        let lastMessage = null;
        if (value && typeof value === "object") {
          for (const [pushId, data] of Object.entries(value)) {
            lastMessage = parseChatMessage(pushId, data) || lastMessage;
          }
        }
        const entry = conversations.get(key);
        if (!entry) return;
        entry.lastMessage = lastMessage;
        renderConversations();
        updateMessagesBadge();
      },
      () => {
        // RTDB unreachable/rules: the list still shows the
        // conversations, just without previews.
      }
    );
    conversationListeners.set(key, unsubscribe);
  }
}

function stopConversationListeners() {
  for (const unsubscribe of conversationListeners.values()) {
    unsubscribe();
  }
  conversationListeners.clear();
  conversations.clear();
}

function conversationFallbackName(conversation) {
  if (conversation.kind === "paixel") return "PAixel AI";
  if (conversation.kind === "mickey") return "Mickey Macumbas";
  if (conversation.kind === "geral") return "Canal geral";
  if (conversation.kind === "group") {
    const group = groups.get(conversation.groupId);
    return group ? group.name : "Grupo";
  }
  const item = friendships.find(
    (entry) =>
      entry.status === "accepted" &&
      friendshipOther(entry, currentUser.uid) ===
        conversation.friendUid
  );
  const pix = pixProfilesByUid.get(conversation.friendUid);
  return (
    (item && friendshipOtherEmail(item, currentUser.uid)) ||
    (pix ? "@" + pix.username : conversation.friendUid)
  );
}


// ---------- Grupos ----------

function parseGroup(groupId, data) {
  if (!data || typeof data !== "object") return null;
  if (
    typeof data.name !== "string" ||
    !data.name.trim() ||
    data.name.length > MAX_GROUP_NAME_LENGTH ||
    typeof data.createdBy !== "string" ||
    !data.createdBy ||
    typeof data.createdAt !== "string" ||
    !data.members ||
    typeof data.members !== "object"
  ) {
    return null;
  }
  const members = Object.entries(data.members)
    .filter(([, value]) => value === true)
    .map(([uid]) => uid);
  if (members.length === 0 || members.length > MAX_GROUP_MEMBERS) {
    return null;
  }
  return {
    id: groupId,
    name: data.name,
    createdBy: data.createdBy,
    createdAt: data.createdAt,
    members,
  };
}

function startGroupWatchers() {
  stopGroupWatchers();
  if (!currentUser) return;
  userGroupsUnsubscribe = onValue(
    rtdbRef(rtdb, "userGroups/" + currentUser.uid),
    (snapshot) => {
      const value = snapshot.val();
      const ids =
        value && typeof value === "object"
          ? Object.entries(value)
              .filter(([, enabled]) => enabled === true)
              .map(([groupId]) => groupId)
          : [];
      syncGroupMetadataListeners(ids);
    },
    () => {
      // Rules not republished yet / offline: DMs and the
      // general channel keep working; groups appear once the
      // RTDB rules land.
      syncGroupMetadataListeners([]);
    }
  );
}

function syncGroupMetadataListeners(groupIds) {
  const wanted = new Set([...groupIds, ...localGroupIds]);
  for (const [groupId, unsubscribe] of groupListeners) {
    if (!wanted.has(groupId)) {
      unsubscribe();
      groupListeners.delete(groupId);
      groups.delete(groupId);
      if (
        openConversation &&
        openConversation.kind === "group" &&
        openConversation.groupId === groupId
      ) {
        backToConversations();
        $("conversations-status").textContent =
          "Já não fazes parte desse grupo.";
      }
    }
  }
  for (const groupId of wanted) {
    if (groupListeners.has(groupId)) continue;
    const unsubscribe = onValue(
      rtdbRef(rtdb, "groups/" + groupId),
      (snapshot) => {
        const group = parseGroup(groupId, snapshot.val());
        if (
          !group ||
          !currentUser ||
          !group.members.includes(currentUser.uid)
        ) {
          groups.delete(groupId);
          if (
            openConversation &&
            openConversation.kind === "group" &&
            openConversation.groupId === groupId
          ) {
            backToConversations();
            $("conversations-status").textContent =
              "Já não fazes parte desse grupo.";
          }
        } else {
          groups.set(groupId, group);
          if (
            openConversation &&
            openConversation.kind === "group" &&
            openConversation.groupId === groupId
          ) {
            updateThreadHeader();
            renderGroupManage();
          }
        }
        syncConversationListeners();
        syncPresenceListeners();
        renderConversations();
      },
      () => {
        groups.delete(groupId);
        syncConversationListeners();
        syncPresenceListeners();
        renderConversations();
      }
    );
    groupListeners.set(groupId, unsubscribe);
  }
  syncConversationListeners();
  renderConversations();
}

function stopGroupWatchers() {
  if (userGroupsUnsubscribe) userGroupsUnsubscribe();
  userGroupsUnsubscribe = null;
  for (const unsubscribe of groupListeners.values()) unsubscribe();
  groupListeners.clear();
  groups.clear();
  localGroupIds.clear();
}

function friendLabel(uid) {
  const profile = friendProfiles.get(uid);
  if (profile) return profileLabel(profile, uid);
  void loadProfileCached(uid).then((loaded) => {
    if (!loaded) return;
    renderConversations();
    if (openConversation) {
      renderThreadMessages();
      renderTyping();
      renderGroupManage();
    }
    if (!$("group-create-view").hidden) renderGroupCreateFriends();
  });
  const item = friendships.find(
    (entry) =>
      entry.status === "accepted" &&
      friendshipOther(entry, currentUser.uid) === uid
  );
  return (
    (item && friendshipOtherEmail(item, currentUser.uid)) ||
    (uid.length > 12 ? uid.slice(0, 12) + "…" : uid)
  );
}

function groupFriendPicker(container, candidateUids) {
  container.innerHTML = "";
  if (candidateUids.length === 0) {
    container.append(
      el(
        "p",
        "muted small",
        "Sem amigos disponíveis. Adiciona amigos pelo @nick no separador Amigos."
      )
    );
    return;
  }
  for (const uid of candidateUids) {
    const label = el("label", "group-friend-option");
    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.value = uid;
    const text = el("span", "", friendLabel(uid));
    label.append(checkbox, text);
    container.append(label);
    void loadProfileCached(uid).then((profile) => {
      if (profile && text.isConnected) {
        text.textContent = profileLabel(profile, uid);
      }
    });
  }
}

function selectedPickerUids(container) {
  return [...container.querySelectorAll("input[type='checkbox']:checked")].map(
    (input) => input.value
  );
}

function renderGroupCreateFriends() {
  groupFriendPicker($("group-create-friends"), acceptedFriendUids());
}

function openGroupCreate() {
  closeThread();
  $("messages-list-view").hidden = true;
  $("messages-thread-view").hidden = true;
  $("group-create-view").hidden = false;
  $("group-create-status").textContent = "";
  renderGroupCreateFriends();
  $("group-create-name").focus();
}

function backFromGroupCreate() {
  $("group-create-view").hidden = true;
  $("messages-thread-view").hidden = true;
  $("messages-list-view").hidden = false;
  renderConversations();
}

async function writeGroupIndex(uid, groupId) {
  await rtdbSet(rtdbRef(rtdb, `userGroups/${uid}/${groupId}`), true);
}

async function createGroup(event) {
  event.preventDefault();
  if (!currentUser) return;
  const name = $("group-create-name").value.trim();
  const selected = selectedPickerUids($("group-create-friends"));
  const statusEl = $("group-create-status");
  if (!name || name.length > MAX_GROUP_NAME_LENGTH) {
    statusEl.textContent = "O nome do grupo precisa de 1 a 40 caracteres.";
    return;
  }
  if (selected.length === 0) {
    statusEl.textContent = "Escolhe pelo menos um amigo para o grupo.";
    return;
  }
  if (selected.length + 1 > MAX_GROUP_MEMBERS) {
    statusEl.textContent = `Um grupo pode ter no máximo ${MAX_GROUP_MEMBERS} membros.`;
    return;
  }
  const submit = $("group-create-submit");
  submit.disabled = true;
  statusEl.textContent = "A criar grupo…";
  try {
    const groupRef = rtdbPush(rtdbRef(rtdb, "groups"));
    const groupId = groupRef.key;
    const members = { [currentUser.uid]: true };
    for (const uid of selected) members[uid] = true;
    const group = {
      name,
      createdBy: currentUser.uid,
      createdAt: new Date().toISOString(),
      members,
    };
    await rtdbSet(groupRef, group);
    const indexResults = await Promise.allSettled(
      Object.keys(members).map((uid) => writeGroupIndex(uid, groupId))
    );
    groups.set(groupId, parseGroup(groupId, group));
    localGroupIds.add(groupId);
    $("group-create-name").value = "";
    syncConversationListeners();
    await openThread("group", groupId);
    if (indexResults.some((result) => result.status === "rejected")) {
      $("thread-status").textContent =
        "Grupo criado, mas nem todos os membros o vão ver na lista até as regras estarem publicadas.";
    }
  } catch (error) {
    statusEl.textContent =
      "Não foi possível criar o grupo. Verifica a ligação e se as regras da Realtime Database já foram publicadas.";
  } finally {
    submit.disabled = false;
  }
}

function openGroupManage() {
  if (!openConversation || openConversation.kind !== "group") return;
  $("group-manage-panel").hidden = false;
  renderGroupManage();
}

function renderGroupManage() {
  const panel = $("group-manage-panel");
  if (!panel || panel.hidden) return;
  if (!openConversation || openConversation.kind !== "group") {
    panel.hidden = true;
    return;
  }
  const group = groups.get(openConversation.groupId);
  if (!group || !currentUser) return;
  const creator = group.createdBy === currentUser.uid;
  $("group-manage-summary").textContent =
    `${group.members.length} membro(s) · ` +
    (creator
      ? "és o criador: podes renomear, adicionar e remover membros."
      : "só o criador renomeia, adiciona e remove membros; podes sair quando quiseres.");
  $("group-rename-form").hidden = !creator;
  if (creator && document.activeElement !== $("group-rename-name")) {
    $("group-rename-name").value = group.name;
  }
  const listEl = $("group-members-list");
  listEl.innerHTML = "";
  for (const uid of group.members) {
    const li = el("li");
    const suffix =
      (uid === group.createdBy ? " · criador" : "") +
      (uid === currentUser.uid ? " · tu" : "");
    const row = el("div", "person-row");
    const profile =
      uid === currentUser.uid ? userProfile : friendProfiles.get(uid);
    row.append(
      uid === currentUser.uid
        ? personAvatar(profile, displayName())
        : personAvatarWithPresence(uid, profile, friendLabel(uid))
    );
    const main = el("div", "person-main");
    main.append(el("p", "row-name", friendLabel(uid) + suffix));
    if (uid !== currentUser.uid) main.append(presenceLine(uid));
    row.append(main);
    li.append(row);
    if (creator && uid !== group.createdBy) {
      const actions = el("div", "row-actions");
      actions.append(
        button("Remover", "button", () => void removeGroupMember(uid))
      );
      li.append(actions);
    }
    listEl.append(li);
  }
  $("group-add-wrap").hidden = !creator;
  if (creator) {
    groupFriendPicker(
      $("group-add-friends"),
      acceptedFriendUids().filter((uid) => !group.members.includes(uid))
    );
  }
  $("group-leave").hidden = creator;
}

async function renameGroup(event) {
  event.preventDefault();
  if (!openConversation || openConversation.kind !== "group") return;
  const group = groups.get(openConversation.groupId);
  const name = $("group-rename-name").value.trim();
  const statusEl = $("group-manage-status");
  if (!group || group.createdBy !== currentUser.uid) return;
  if (!name || name.length > MAX_GROUP_NAME_LENGTH) {
    statusEl.textContent = "O nome do grupo precisa de 1 a 40 caracteres.";
    return;
  }
  try {
    await rtdbSet(rtdbRef(rtdb, `groups/${group.id}/name`), name);
    group.name = name;
    updateThreadHeader();
    renderConversations();
    statusEl.textContent = "Grupo renomeado.";
  } catch (error) {
    statusEl.textContent = "Não foi possível renomear o grupo.";
  }
}

async function addGroupMembers() {
  if (!openConversation || openConversation.kind !== "group") return;
  const group = groups.get(openConversation.groupId);
  const statusEl = $("group-manage-status");
  if (!group || group.createdBy !== currentUser.uid) return;
  const selected = selectedPickerUids($("group-add-friends"));
  if (selected.length === 0) {
    statusEl.textContent = "Escolhe pelo menos um amigo para adicionar.";
    return;
  }
  if (group.members.length + selected.length > MAX_GROUP_MEMBERS) {
    statusEl.textContent = `Um grupo pode ter no máximo ${MAX_GROUP_MEMBERS} membros.`;
    return;
  }
  const results = await Promise.allSettled(
    selected.map(async (uid) => {
      await rtdbSet(rtdbRef(rtdb, `groups/${group.id}/members/${uid}`), true);
      await writeGroupIndex(uid, group.id);
    })
  );
  statusEl.textContent = results.some(
    (result) => result.status === "rejected"
  )
    ? "Nem todos os amigos foram adicionados. Tenta novamente."
    : "Amigos adicionados ao grupo.";
}

async function removeGroupMember(uid) {
  if (!openConversation || openConversation.kind !== "group") return;
  const group = groups.get(openConversation.groupId);
  const statusEl = $("group-manage-status");
  if (!group || group.createdBy !== currentUser.uid) return;
  if (!window.confirm(`Remover ${friendLabel(uid)} do grupo?`)) return;
  try {
    await rtdbRemove(rtdbRef(rtdb, `groups/${group.id}/members/${uid}`));
    try {
      await rtdbRemove(rtdbRef(rtdb, `userGroups/${uid}/${group.id}`));
    } catch (error) {
      // A stale index only points at a group they can no
      // longer read; the app filters it out.
    }
    statusEl.textContent = "Membro removido.";
  } catch (error) {
    statusEl.textContent = "Não foi possível remover o membro.";
  }
}

async function leaveGroup() {
  if (!openConversation || openConversation.kind !== "group") return;
  const group = groups.get(openConversation.groupId);
  if (!group || group.createdBy === currentUser.uid) return;
  if (!window.confirm(`Sair do grupo ${group.name}?`)) return;
  try {
    await rtdbRemove(
      rtdbRef(rtdb, `groups/${group.id}/members/${currentUser.uid}`)
    );
    try {
      await rtdbRemove(
        rtdbRef(rtdb, `userGroups/${currentUser.uid}/${group.id}`)
      );
    } catch (error) {
      // Stale index is filtered by the group read.
    }
    groups.delete(group.id);
    localGroupIds.delete(group.id);
    backToConversations();
    $("conversations-status").textContent = "Saíste do grupo.";
  } catch (error) {
    $("group-manage-status").textContent =
      "Não foi possível sair do grupo. Tenta novamente.";
  }
}

// PAixel AI nativa (pedido do Miguel): a pinned entry in the
// chats list, right after the general channel, opening a real
// thread inside the app. Replies come from the Puter API
// (puter.ai.chat, user-pays: each user authenticates with
// their own Puter account; no API keys, no server, nothing
// written to Firebase). The Puter script loads lazily when
// the thread first opens; its address and the official-chat
// address live in data attributes in index.html, keeping
// app.js free of non-Firebase URLs. History is localStorage
// only, per account, capped in premium.js.
function paixelHistoryStorageKey() {
  return currentUser
    ? "cao-paixel-history-" + currentUser.uid
    : null;
}

function loadPaixelHistory() {
  paixelHistory = [];
  const key = paixelHistoryStorageKey();
  if (!key) return paixelHistory;
  try {
    paixelHistory = sanitizePaixelHistory(
      JSON.parse(localStorage.getItem(key) || "[]")
    );
  } catch (error) {
    paixelHistory = [];
  }
  return paixelHistory;
}

function savePaixelHistory() {
  paixelHistory = sanitizePaixelHistory(paixelHistory);
  const key = paixelHistoryStorageKey();
  if (!key) return;
  try {
    localStorage.setItem(key, JSON.stringify(paixelHistory));
  } catch (error) {
    // A full/blocked storage only loses the local history.
  }
}

function loadPuter() {
  if (window.puter && window.puter.ai) {
    return Promise.resolve(window.puter);
  }
  if (puterLoadPromise) return puterLoadPromise;
  const listEl = $("conversations-list");
  const src = listEl ? listEl.dataset.puterSrc : "";
  puterLoadPromise = new Promise((resolve, reject) => {
    if (!src) {
      reject(new Error("Puter script address missing"));
      return;
    }
    const script = document.createElement("script");
    script.src = src;
    script.async = true;
    script.onload = () => {
      if (window.puter && window.puter.ai) {
        resolve(window.puter);
      } else {
        puterLoadPromise = null;
        reject(new Error("Puter failed to load"));
      }
    };
    script.onerror = () => {
      puterLoadPromise = null;
      reject(new Error("Puter script failed to load (network)"));
    };
    document.head.append(script);
  });
  return puterLoadPromise;
}


let autobuildMessages = [];
let seenAutobuildIds = null;
let autobuildPendingCount = 0;
function autobuildConversationRow() {
  const li = el("li");
  const row = button("", "conversation-row", () => void openThread("autobuild", null));
  const avatar = el("span", "conversation-avatar", "A");
  const text = el("span", "conversation-text");
  text.append(el("span", "conversation-name", "AutoBuild"), el("span", "conversation-preview", "Resumos e pedidos de autorização — só ele manda"));
  row.append(avatar, text, el("span", "conversation-meta"));
  li.append(row); return li;
}
function renderAutobuildMessages() {
  const logEl = $("thread-messages"); if (!logEl) return;
  logEl.innerHTML = "";
  if (!autobuildMessages.length) {
    logEl.append(el("p", "thread-empty", "Olá Miguel, sou o AutoBuild. Aqui mando resumos do que construí e peço autorização quando preciso. Só eu mando nesta conversa; tu aprovas ou rejeitas nos botões."));
    return;
  }
  for (const m of autobuildMessages) {
    const row = el("div", "msg-row theirs");
    const sr = el("div", "msg-sender-row");
    sr.append(el("span", "conversation-avatar msg-sender-avatar", "A"), el("p", "msg-sender", "AutoBuild" + (m.kind === "autorizacao" ? " · pede autorização" : " · resumo")));
    row.append(sr, el("div", "msg-bubble", String(m.text || "")));
    if (m.kind === "autorizacao") {
      if (m.status === "aprovado" || m.status === "rejeitado") {
        row.append(el("p", "msg-time", m.status === "aprovado" ? "✓ Aprovado por ti" : "✗ Rejeitado por ti"));
      } else {
        const actions = el("div", "msg-actions");
        const decide = async (status) => {
          try { await updateDoc(doc(db, "users", currentUser.uid, "autobuildMessages", m.id), { status, decidedAt: serverTimestamp() }); }
          catch { $("thread-status").textContent = "Não deu para guardar a decisão — cola as regras novas."; }
        };
        actions.append(button("✓ Aprovar", "button button-primary", () => void decide("aprovado")), button("✗ Rejeitar", "button", () => void decide("rejeitado")));
        row.append(actions);
      }
    }
    logEl.append(row);
  }
  logEl.scrollTop = logEl.scrollHeight;
}

let museMessages = [];
function museConversationRow() {
  const li = el("li");
  const row = button("", "conversation-row", () => void openThread("muse", null));
  const avatar = el("span", "conversation-avatar", ":)");
  const text = el("span", "conversation-text");
  text.append(el("span", "conversation-name", "Muse · C_A AI"), el("span", "conversation-preview", "Fala comigo aqui — só para ti, Miguel"));
  row.append(avatar, text, el("span", "conversation-meta"));
  li.append(row); return li;
}
function renderMuseMessages() {
  const logEl = $("thread-messages"); if (!logEl) return;
  logEl.innerHTML = "";
  if (!museMessages.length) {
    logEl.append(el("p", "thread-empty", "Olá Miguel :) Sou a Muse. Escreve aqui quando quiseres falar comigo pelo site do C_A OS — respondo nesta conversa. Só tu vês este canal."));
    return;
  }
  for (const m of museMessages) {
    const mine = m.from === "miguel";
    const row = el("div", "msg-row " + (mine ? "mine" : "theirs"));
    if (!mine) {
      const sr = el("div", "msg-sender-row");
      sr.append(el("span", "conversation-avatar msg-sender-avatar", ":)"), el("p", "msg-sender", "Muse · C_A AI"));
      row.append(sr);
    }
    row.append(el("div", "msg-bubble", String(m.text || "")));
    if (mine) row.append(el("p", "msg-time", m.status === "respondido" ? "✓ Respondido" : m.status === "lido" ? "✓ Lido pela Muse" : "Enviado — a Muse vê na próxima verificação"));
    logEl.append(row);
  }
  logEl.scrollTop = logEl.scrollHeight;
}
// Mickey Macumbas (pedido do Miguel): pinned bot conversation
// in Mensagens, right after PAixel. Fully local: replies come
// from mickeyReply() in premium.js (always starting "Oh Oh!"),
// history is localStorage only, per account — no Firebase, no
// new rules, no network, no external account.
function mickeyHistoryStorageKey() {
  return currentUser
    ? "cao-mickey-history-" + currentUser.uid
    : null;
}
function loadMickeyHistory() {
  mickeyHistory = [];
  const key = mickeyHistoryStorageKey();
  if (!key) return mickeyHistory;
  try {
    mickeyHistory = sanitizeMickeyHistory(
      JSON.parse(localStorage.getItem(key) || "[]")
    );
  } catch (error) {
    mickeyHistory = [];
  }
  return mickeyHistory;
}
function saveMickeyHistory() {
  mickeyHistory = sanitizeMickeyHistory(mickeyHistory);
  const key = mickeyHistoryStorageKey();
  if (!key) return;
  try {
    localStorage.setItem(key, JSON.stringify(mickeyHistory));
  } catch (error) {
    // A full/blocked storage only loses the local history.
  }
}
function mickeyConversationRow() {
  const li = el("li");
  const row = button("", "conversation-row", () => {
    void openThread("mickey", null);
  });
  const avatar = el("span", "conversation-avatar", "M");
  avatar.setAttribute("aria-hidden", "true");
  const text = el("span", "conversation-text");
  const name = el("span", "conversation-name", "Mickey Macumbas ");
  name.append(el("span", "ia-badge", "BOT"));
  const history = loadMickeyHistory();
  const last = history[history.length - 1];
  const preview = el(
    "span",
    "conversation-preview",
    last
      ? (last.role === "user" ? "Tu: " : "") + last.content
      : "Oh Oh! Fala comigo — IA sem login, fallback local"
  );
  text.append(name, preview);
  const meta = el("span", "conversation-meta");
  if (last && last.createdAt) {
    meta.append(
      el("span", "conversation-time", formatRelativeTime(last.createdAt))
    );
  }
  row.append(avatar, text, meta);
  li.append(row);
  return li;
}
function renderMickeyMessages() {
  const logEl = $("thread-messages");
  if (!logEl) return;
  logEl.innerHTML = "";
  if (mickeyHistory.length === 0) {
    logEl.append(
      el(
        "p",
        "thread-empty",
        "Oh Oh! Olá! Sou o Mickey Macumbas, o bot do chat do " +
          "C_A OS. Escreve-me qualquer coisa!"
      )
    );
    return;
  }
  for (const entry of mickeyHistory) {
    const mine = entry.role === "user";
    const row = el("div", "msg-row " + (mine ? "mine" : "theirs"));
    if (!mine) {
      const senderRow = el("div", "msg-sender-row");
      const avatar = el(
        "span",
        "conversation-avatar msg-sender-avatar",
        "M"
      );
      avatar.setAttribute("aria-hidden", "true");
      senderRow.append(avatar, el("p", "msg-sender", "Mickey Macumbas"));
      row.append(senderRow);
    }
    row.append(el("div", "msg-bubble", entry.content));
    const when = toDate(entry.createdAt);
    row.append(
      el(
        "p",
        "msg-time",
        when
          ? when.toLocaleTimeString([], {
              hour: "2-digit",
              minute: "2-digit",
            })
          : ""
      )
    );
    logEl.append(row);
  }
  logEl.scrollTop = logEl.scrollHeight;
}
async function sendMickeyMessage(text) {
  const now = new Date().toISOString();
  const before = mickeyHistory.slice();
  mickeyHistory.push({ role: "user", content: text, createdAt: now });
  saveMickeyHistory();
  renderMickeyMessages();
  renderConversations();
  // IA gratuita sem login (Pollinations Classic, identidade
  // Mickey via system prompt). Limites honestos do servico:
  // ~1 pedido/45s e 100/dia por IP - se falhar/limitar/sem
  // rede, responde o bot local. Nada vai para o Firebase.
  let reply = "";
  try {
    const listEl = $("conversations-list");
    const base = listEl ? listEl.dataset.mickeyAiSrc : "";
    if (base) {
      const ctrl = new AbortController();
      const timer = setTimeout(() => ctrl.abort(), 30000);
      const res = await fetch(mickeyAiUrl(base, before, text),
        { signal: ctrl.signal });
      clearTimeout(timer);
      if (res.ok) reply = cleanMickeyAiReply(await res.text());
    }
  } catch (error) { reply = ""; }
  if (!reply) reply = mickeyReply(text);
  mickeyHistory.push({ role: "assistant", content: reply,
    createdAt: new Date().toISOString() });
  saveMickeyHistory();
  renderMickeyMessages();
  renderConversations();
}
function paixelConversationRow() {
  const li = el("li");
  const row = button("", "conversation-row paixel-row", () => {
    void openThread("paixel", null);
  });
  const avatar = el("span", "conversation-avatar paixel-avatar", "P");
  avatar.setAttribute("aria-hidden", "true");
  const text = el("span", "conversation-text");
  const name = el("span", "conversation-name", "PAixel AI ");
  name.append(el("span", "ia-badge", "IA"));
  const history = loadPaixelHistory();
  const last = history[history.length - 1];
  const preview = el(
    "span",
    "conversation-preview",
    last
      ? (last.role === "user" ? "Tu: " : "") + last.content
      : "Assistente de IA via Puter — as conversas são enviadas para a Puter"
  );
  text.append(name, preview);
  const meta = el("span", "conversation-meta");
  if (last && last.createdAt) {
    meta.append(
      el("span", "conversation-time", formatRelativeTime(last.createdAt))
    );
  }
  row.append(avatar, text, meta);
  li.append(row);
  return li;
}

function renderPaixelMessages() {
  const logEl = $("thread-messages");
  if (!logEl) return;
  logEl.innerHTML = "";
  if (paixelHistory.length === 0 && paixelStreamingText === null) {
    logEl.append(
      el(
        "p",
        "thread-empty",
        "Olá! Sou a PAixel AI. Pergunta-me o que quiseres — " +
          "sobre o C_A OS, a USC, a Pixlet ou outra coisa."
      )
    );
    return;
  }
  const entries = [...paixelHistory];
  if (paixelStreamingText !== null) {
    entries.push({
      role: "assistant",
      content: paixelStreamingText || "…",
      createdAt: "",
      streaming: true,
    });
  }
  for (const entry of entries) {
    const mine = entry.role === "user";
    const row = el("div", "msg-row " + (mine ? "mine" : "theirs"));
    if (!mine) {
      const senderRow = el("div", "msg-sender-row");
      const avatar = el(
        "span",
        "conversation-avatar msg-sender-avatar paixel-avatar",
        "P"
      );
      avatar.setAttribute("aria-hidden", "true");
      senderRow.append(avatar, el("p", "msg-sender", "PAixel AI"));
      row.append(senderRow);
    }
    // textContent only: AI output is never injected as HTML.
    row.append(el("div", "msg-bubble", entry.content));
    const when = toDate(entry.createdAt);
    row.append(
      el(
        "p",
        "msg-time",
        entry.streaming
          ? "a escrever…"
          : when
            ? when.toLocaleTimeString([], {
                hour: "2-digit",
                minute: "2-digit",
              })
            : ""
      )
    );
    logEl.append(row);
  }
  logEl.scrollTop = logEl.scrollHeight;
}

function setPaixelBusy(busy) {
  paixelBusy = busy;
  const send = $("thread-send");
  if (send) {
    send.disabled = false;
    send.textContent = busy ? "Parar" : "Enviar";
  }
  const typingEl = $("thread-typing");
  if (typingEl) {
    typingEl.textContent = busy ? "PAixel AI está a escrever…" : "";
  }
}

// Stop a streaming reply, keeping whatever already arrived.
function stopPaixel() {
  paixelGeneration += 1;
  if (paixelStreamingText && paixelStreamingText.trim()) {
    paixelHistory.push({
      role: "assistant",
      content: paixelStreamingText.trim(),
      createdAt: new Date().toISOString(),
    });
    savePaixelHistory();
  }
  paixelStreamingText = null;
  setPaixelBusy(false);
}

async function sendPaixelMessage(text) {
  const generation = ++paixelGeneration;
  paixelHistory.push({
    role: "user",
    content: text,
    createdAt: new Date().toISOString(),
  });
  savePaixelHistory();
  paixelStreamingText = "";
  renderPaixelMessages();
  setPaixelBusy(true);
  $("thread-status").textContent = "";
  $("paixel-signin").hidden = true;
  let answer = "";
  try {
    const puter = await loadPuter();
    if (generation !== paixelGeneration) return;
    // Default Puter model (no model parameter): the free,
    // user-pays default is the honest choice — no keys, and
    // each user's own Puter account covers their usage.
    const stream = await puter.ai.chat(
      buildPaixelMessages(paixelHistory, currentLanguage),
      { stream: true }
    );
    for await (const chunk of stream) {
      if (generation !== paixelGeneration) break;
      answer += paixelChunkText(chunk);
      paixelStreamingText = answer;
      renderPaixelMessages();
    }
    if (generation !== paixelGeneration) return;
    if (!answer.trim()) {
      throw new Error("Empty response from Puter");
    }
    paixelHistory.push({
      role: "assistant",
      content: answer.trim(),
      createdAt: new Date().toISOString(),
    });
    savePaixelHistory();
  } catch (error) {
    if (generation !== paixelGeneration) return;
    const kind = classifyPaixelError(error);
    if (kind === "auth") {
      $("thread-status").textContent =
        "A Puter pede início de sessão para responderes. " +
        "Usa o botão «Iniciar sessão na Puter» acima e " +
        "envia a mensagem outra vez.";
      $("paixel-signin").hidden = false;
    } else if (kind === "quota") {
      $("thread-status").textContent =
        "A Puter recusou por limite de utilização da tua " +
        "conta Puter. Tenta mais tarde.";
    } else if (kind === "network") {
      $("thread-status").textContent =
        "Não foi possível falar com a Puter. Verifica a " +
        "ligação (o script da Puter pode estar bloqueado) " +
        "e tenta outra vez.";
    } else {
      $("thread-status").textContent =
        "A PAixel AI não conseguiu responder agora. " +
        "Tenta outra vez daqui a pouco.";
    }
  } finally {
    if (generation === paixelGeneration) {
      paixelStreamingText = null;
      setPaixelBusy(false);
      if (
        openConversation &&
        openConversation.kind === "paixel"
      ) {
        renderPaixelMessages();
      }
      renderConversations();
    }
  }
}

function renderConversations() {
  const listEl = $("conversations-list");
  if (!listEl) return;
  listEl.innerHTML = "";
  if (!currentUser) return;
  const entries = [...conversations.values()].sort((a, b) => {
    if (a.kind === "geral") return -1;
    if (b.kind === "geral") return 1;
    const timeA = a.lastMessage ? toDate(a.lastMessage.createdAt) : null;
    const timeB = b.lastMessage ? toDate(b.lastMessage.createdAt) : null;
    return (timeB ? timeB.getTime() : 0) - (timeA ? timeA.getTime() : 0);
  });
  const hasFriends = entries.some((entry) => entry.kind === "dm");
  const hasGroups = entries.some((entry) => entry.kind === "group");
  $("conversations-empty").hidden = hasFriends || hasGroups;
  $("conversations-status").textContent =
    hasFriends || hasGroups
      ? ""
      : "O canal geral está aberto a todos. As conversas diretas são as mesmas aqui e no PixPixelGram: amigos C_A e pessoas com perfil PixPixelGram aparecem na mesma lista.";
  for (const conversation of entries) {
    const unread = conversationIsUnread(conversation);
    const li = el("li");
    const row = button(
      "",
      "conversation-row" + (unread ? " unread" : ""),
      () =>
        void openThread(
          conversation.kind,
          conversation.kind === "group"
            ? conversation.groupId
            : conversation.friendUid
        )
    );
    const fallback = conversationFallbackName(conversation);
    const group =
      conversation.kind === "group"
        ? groups.get(conversation.groupId)
        : null;
    const avatar = el(
      "span",
      "conversation-avatar",
      conversation.kind === "geral"
        ? "#"
        : fallback.slice(0, 1).toUpperCase()
    );
    avatar.setAttribute("aria-hidden", "true");
    if (conversation.kind === "dm") {
      fillAvatar(
        avatar,
        friendProfiles.get(conversation.friendUid),
        fallback
      );
    } else if (conversation.kind === "group") {
      avatar.style.background = avatarInitialColor(fallback);
      avatar.style.color = "#fff";
    }
    let avatarNode = avatar;
    if (conversation.kind === "dm") {
      const wrap = el("span", "avatar-wrap");
      const presence = presenceByUid.get(conversation.friendUid);
      const dot = el(
        "span",
        "presence-dot" + (presence && presence.online ? " online" : "")
      );
      dot.setAttribute("aria-hidden", "true");
      wrap.append(avatar, dot);
      avatarNode = wrap;
    }
    const text = el("span", "conversation-text");
    const pixProfile =
      conversation.kind === "dm"
        ? pixProfilesByUid.get(conversation.friendUid)
        : null;
    const name = el(
      "span",
      "conversation-name",
      fallback + (pixProfile ? " 📸" : "")
    );
    if (pixProfile) {
      name.title =
        "Também no PixPixelGram como @" + pixProfile.username +
        " — é a mesma conversa";
    }
    const last = conversation.lastMessage;
    const preview = el(
      "span",
      "conversation-preview",
      last
        ? (last.from === currentUser.uid ? "Tu: " : "") + last.text
        : conversation.kind === "geral"
          ? "Conversa com todos os utilizadores"
          : conversation.kind === "group" && group
            ? `${group.members.length} membros · Sem mensagens ainda`
            : "Sem mensagens ainda — diz olá!"
    );
    text.append(name, preview);
    if (conversation.kind === "dm") {
      const presence = presenceByUid.get(conversation.friendUid);
      const label = presenceText(conversation.friendUid);
      if (label) {
        text.append(
          el(
            "span",
            "conversation-presence" +
              (presence && presence.online ? " online" : ""),
            label
          )
        );
      }
    } else if (conversation.kind === "group" && group) {
      const onlineCount = group.members.filter(
        (uid) =>
          uid !== currentUser.uid &&
          presenceByUid.get(uid) &&
          presenceByUid.get(uid).online
      ).length;
      if (onlineCount > 0) {
        text.append(
          el(
            "span",
            "conversation-presence online",
            onlineCount === 1
              ? "1 membro online"
              : `${onlineCount} membros online`
          )
        );
      }
    }
    const meta = el("span", "conversation-meta");
    if (last) {
      meta.append(
        el(
          "span",
          "conversation-time",
          formatRelativeTime(last.createdAt)
        )
      );
    }
    if (unread) {
      const dot = el("span", "conversation-unread", "•");
      dot.setAttribute("aria-label", "Mensagens por ler");
      meta.append(dot);
    }
    row.append(avatarNode, text, meta);
    li.append(row);
    listEl.append(li);
    if (conversation.kind === "geral") {
      listEl.append(paixelConversationRow());
      listEl.append(mickeyConversationRow());
      if (isAdminUser(currentUser)) { listEl.append(museConversationRow()); listEl.append(autobuildConversationRow()); }
    }
    if (conversation.kind === "dm") {
      void loadProfileCached(conversation.friendUid).then((profile) => {
        if (!profile || !name.isConnected) return;
        name.textContent = profileLabel(profile, fallback);
        fillAvatar(avatar, profile, fallback);
        const hex = profileAccentHex(profile);
        if (hex) name.style.color = hex;
      });
    }
  }
}

function updateThreadHeader() {
  if (!openConversation) return;
  const fallback = conversationFallbackName(openConversation);
  $("thread-title").textContent = fallback;
  $("thread-title").style.color = "";
  $("group-manage-open").hidden = openConversation.kind !== "group";
  const headerAvatar = $("thread-avatar");
  $("paixel-panel").hidden = openConversation.kind !== "paixel";
  if (openConversation.kind === "muse") {
    headerAvatar.textContent = ":)";
    $("thread-subtitle").textContent = "Canal privado só para ti, Miguel — a Muse responde aqui";
  } else if (openConversation.kind === "autobuild") {
    headerAvatar.textContent = "A";
    $("thread-subtitle").textContent = "Só o AutoBuild manda — resumos e pedidos de autorização";
  } else if (openConversation.kind === "mickey") {
    headerAvatar.textContent = "M";
    headerAvatar.classList.remove("paixel-avatar");
    headerAvatar.style.background = "";
    headerAvatar.style.color = "";
    $("thread-subtitle").textContent =
      "Bot local do C_A OS — começa sempre por «Oh Oh!»";
  } else if (openConversation.kind === "paixel") {
    headerAvatar.textContent = "P";
    headerAvatar.classList.add("paixel-avatar");
    headerAvatar.style.background = "";
    headerAvatar.style.color = "";
    $("thread-subtitle").textContent =
      "Assistente de IA via Puter — as conversas são enviadas para a Puter";
  } else if (openConversation.kind === "geral") {
    headerAvatar.classList.remove("paixel-avatar");
    headerAvatar.textContent = "#";
    headerAvatar.style.background = "";
    headerAvatar.style.color = "";
    $("thread-subtitle").textContent =
      "Todos os utilizadores com sessão iniciada";
  } else if (openConversation.kind === "group") {
    headerAvatar.classList.remove("paixel-avatar");
    const group = groups.get(openConversation.groupId);
    fillAvatar(headerAvatar, null, fallback);
    const onlineCount = group
      ? group.members.filter(
          (uid) =>
            uid !== currentUser.uid &&
            presenceByUid.get(uid) &&
            presenceByUid.get(uid).online
        ).length
      : 0;
    $("thread-subtitle").textContent = group
      ? `Grupo · ${group.members.length} membros` +
        (onlineCount > 0 ? ` · ${onlineCount} online` : "")
      : "Grupo";
  } else {
    headerAvatar.classList.remove("paixel-avatar");
    fillAvatar(
      headerAvatar,
      friendProfiles.get(openConversation.friendUid),
      fallback
    );
    const label = presenceText(openConversation.friendUid);
    $("thread-subtitle").textContent =
      "Conversa direta" + (label ? " · " + label : "");
    const key = openConversation.key;
    const friendUid = openConversation.friendUid;
    void loadProfileCached(friendUid).then((profile) => {
      if (!profile || !openConversation || openConversation.key !== key) {
        return;
      }
      $("thread-title").textContent = profileLabel(profile, fallback);
      fillAvatar(headerAvatar, profile, fallback);
      const hex = profileAccentHex(profile);
      if (hex) $("thread-title").style.color = hex;
      const label = presenceText(friendUid);
      $("thread-subtitle").textContent =
        "Conversa direta" +
        (isValidNick(profile.nick) ? " · @" + profile.nick : "") +
        (label ? " · " + label : "");
    });
  }
}

async function openThread(kind, id) {
  if (!currentUser) return;
  if (kind === "dm" && pixIsBlocked(id)) {
    $("conversations-status").textContent =
      "Bloqueaste esta pessoa. Desbloqueia no Perfil, em PixPixelGram, se quiseres voltar a falar.";
    return;
  }
  if (
    kind === "dm" &&
    !pixCanMessage({
      isFriend: acceptedFriendUids().includes(id),
      hasPixProfile: pixProfilesByUid.has(id),
      blocked: false,
      privacy: pixLink.messagePrivacy,
      hasHistory: Boolean(
        conversations.get(id) && conversations.get(id).lastMessage
      ),
    })
  ) {
    $("conversations-status").textContent =
      "A tua privacidade de mensagens não permite abrir esta conversa nova. Muda-a no Perfil, em PixPixelGram, se quiseres.";
    return;
  }
  if (kind === "group") {
    const group = groups.get(id);
    if (!group || !group.members.includes(currentUser.uid)) {
      $("conversations-status").textContent =
        "Esse grupo ainda não está disponível. Se acabaste de ser adicionado, espera um instante e tenta outra vez.";
      return;
    }
  }
  closeThread();
  const key = conversationKey(kind, id);
  openConversation = {
    key,
    kind,
    friendUid: kind === "dm" ? id : null,
    groupId: kind === "group" ? id : null,
  };
  threadMessages = new Map();
  threadReactions = new Map();
  typingUsers = new Map();
  $("messages-list-view").hidden = true;
  $("group-create-view").hidden = true;
  $("messages-thread-view").hidden = false;
  $("group-manage-panel").hidden = true;
  $("thread-status").textContent = "";
  $("thread-input").value = "";
  updateThreadCounter();
  updateThreadHeader();
  pixThreadActions(openConversation);
  if (kind === "dm") {
    void dismissFriendNotification("message_" + id);
  } else if (kind === "group") {
    void dismissFriendNotification("group_message_" + id);
  }
  if (kind === "muse") {
    if (!isAdminUser(currentUser)) return;
    $("thread-form").hidden = false;
    renderMuseMessages();
    const q = query(collection(db, "users", currentUser.uid, "museMessages"), orderBy("createdAt", "asc"), limit(100));
    threadUnsubscribe = onSnapshot(q, (snap) => {
      museMessages = snap.docs.map((d) => ({ id: d.id, ...d.data() }));
      renderMuseMessages();
    }, () => { $("thread-status").textContent = "Sem acesso ao canal Muse — cola as regras novas (firestore-rules)."; });
    $("thread-input").focus();
    return;
  }
  if (kind === "autobuild") {
    if (!isAdminUser(currentUser)) return;
    $("thread-form").hidden = true;
    renderAutobuildMessages();
    const q = query(collection(db, "users", currentUser.uid, "autobuildMessages"), orderBy("createdAt", "asc"), limit(100));
    threadUnsubscribe = onSnapshot(q, (snap) => {
      autobuildMessages = snap.docs.map((d) => ({ id: d.id, ...d.data() }));
      renderAutobuildMessages();
    }, () => { $("thread-status").textContent = "Sem acesso às mensagens do AutoBuild — cola as regras novas."; });
    return;
  }
  $("thread-form").hidden = false;
  if (kind === "mickey") {
    loadMickeyHistory();
    renderMickeyMessages();
    $("thread-input").focus();
    return;
  }
  if (kind === "paixel") {
    loadPaixelHistory();
    paixelStreamingText = null;
    setPaixelBusy(false);
    $("paixel-signin").hidden = true;
    renderPaixelMessages();
    // Lazy: the Puter script only loads when PAixel opens.
    void loadPuter().catch(() => {
      if (openConversation && openConversation.kind === "paixel") {
        $("thread-status").textContent =
          "Não foi possível carregar a Puter. Verifica a " +
          "ligação e tenta outra vez.";
      }
    });
    $("thread-input").focus();
    return;
  }
  markConversationRead(key);
  renderThreadMessages();
  renderTyping();
  const conversation = openConversation;
  const threadQuery = rtdbQuery(
    rtdbRef(rtdb, conversationPath(conversation)),
    orderByKey(),
    rtdbLimitToLast(THREAD_MESSAGES_SHOWN)
  );
  threadUnsubscribe = onChildAdded(
    threadQuery,
    (snapshot) => {
      const message = parseChatMessage(snapshot.key, snapshot.val());
      if (!message) return;
      threadMessages.set(message.pushId, message);
      renderThreadMessages();
      if (message.from !== currentUser.uid) {
        markConversationRead(key, message.createdAt);
      }
    },
    () => {
      $("thread-status").textContent =
        "Não foi possível carregar as mensagens. Verifica a ligação e tenta outra vez.";
    }
  );
  // Histórico antigo do PixPixelGram, fundido na mesma conversa.
  if (kind === "dm") {
    const legacyId = pixConvId(currentUser.uid, conversation.friendUid);
    pixLegacyUnsubscribe = onSnapshot(
      query(
        collection(db, "pixgramChats", legacyId, "messages"),
        orderBy("createdAt", "asc"),
        limit(100)
      ),
      (snap) => {
        for (const entry of snap.docs) {
          const data = entry.data();
          if (!data || typeof data.text !== "string") continue;
          const when =
            data.createdAt && data.createdAt.toDate
              ? data.createdAt.toDate().toISOString()
              : new Date(0).toISOString();
          threadMessages.set("pix:" + entry.id, {
            pushId: "pix:" + entry.id,
            from: data.uid,
            text: data.text,
            createdAt: when,
            source: "pixpixelgram-antigo",
          });
        }
        renderThreadMessages();
      },
      () => {
        // Sem histórico antigo acessível: a conversa nova continua.
      }
    );
  }
  reactionsUnsubscribe = onValue(
    rtdbRef(rtdb, reactionsPath(conversation)),
    (snapshot) => {
      threadReactions = parseReactions(snapshot.val());
      renderThreadMessages();
    },
    () => {
      // Reactions are an extra: without the new RTDB rules the
      // thread still reads and sends exactly as before.
    }
  );
  typingUnsubscribe = onValue(
    rtdbRef(rtdb, typingPath(conversation)),
    (snapshot) => {
      typingUsers = parseTyping(snapshot.val());
      renderTyping();
    },
    () => {
      typingUsers = new Map();
      renderTyping();
    }
  );
  $("thread-input").focus();
}

function closeThread() {
  // Leaving the PAixel thread stops any streaming reply.
  if (paixelBusy || paixelStreamingText !== null) stopPaixel();
  const paixelPanel = $("paixel-panel");
  if (paixelPanel) paixelPanel.hidden = true;
  clearTyping();
  hideReactionPicker();
  if (threadUnsubscribe) threadUnsubscribe();
  if (pixLegacyUnsubscribe) pixLegacyUnsubscribe();
  pixLegacyUnsubscribe = null;
  if (reactionsUnsubscribe) reactionsUnsubscribe();
  if (typingUnsubscribe) typingUnsubscribe();
  threadUnsubscribe = null;
  reactionsUnsubscribe = null;
  typingUnsubscribe = null;
  openConversation = null;
  threadMessages = new Map();
  threadReactions = new Map();
  typingUsers = new Map();
  if (typingExpiryTimer) window.clearTimeout(typingExpiryTimer);
  typingExpiryTimer = null;
  const typingEl = $("thread-typing");
  if (typingEl) typingEl.textContent = "";
  const panel = $("group-manage-panel");
  if (panel) panel.hidden = true;
}

function backToConversations() {
  closeThread();
  $("messages-thread-view").hidden = true;
  $("group-create-view").hidden = true;
  $("messages-list-view").hidden = false;
  renderConversations();
  updateMessagesBadge();
}

function threadSenderLabel(message) {
  if (message.from === currentUser.uid) return "Tu";
  return friendLabel(message.from);
}

// ---------- Reações ----------

function parseReactions(value) {
  const parsed = new Map();
  if (!value || typeof value !== "object") return parsed;
  for (const [messageId, byEmoji] of Object.entries(value)) {
    if (!byEmoji || typeof byEmoji !== "object") continue;
    const emojiMap = new Map();
    for (const emoji of REACTION_EMOJIS) {
      const users = byEmoji[emoji];
      if (!users || typeof users !== "object") continue;
      const uids = new Set(
        Object.entries(users)
          .filter(([, enabled]) => enabled === true)
          .map(([uid]) => uid)
      );
      if (uids.size > 0) emojiMap.set(emoji, uids);
    }
    if (emojiMap.size > 0) parsed.set(messageId, emojiMap);
  }
  return parsed;
}

function reactionSummary(messageId) {
  const byEmoji = threadReactions.get(messageId);
  if (!byEmoji) return [];
  return REACTION_EMOJIS.filter((emoji) => byEmoji.has(emoji)).map(
    (emoji) => ({
      emoji,
      count: byEmoji.get(emoji).size,
      mine: Boolean(
        currentUser && byEmoji.get(emoji).has(currentUser.uid)
      ),
    })
  );
}

function hideReactionPicker() {
  reactionTargetId = null;
  const picker = $("reaction-picker");
  if (picker) picker.hidden = true;
}

function openReactionPicker(message) {
  const picker = $("reaction-picker");
  if (!picker) return;
  reactionTargetId = message.pushId;
  picker.innerHTML = "";
  for (const emoji of REACTION_EMOJIS) {
    const choice = button(emoji, "", () =>
      void toggleReaction(message, emoji)
    );
    choice.setAttribute("aria-label", `Reagir com ${emoji}`);
    picker.append(choice);
  }
  picker.hidden = false;
}

async function toggleReaction(message, emoji) {
  if (!currentUser || !openConversation) return;
  if (!REACTION_EMOJIS.includes(emoji)) return;
  const mine = reactionSummary(message.pushId).some(
    (entry) => entry.emoji === emoji && entry.mine
  );
  const path =
    reactionsPath(openConversation) +
    "/" +
    message.pushId +
    "/" +
    emoji +
    "/" +
    currentUser.uid;
  hideReactionPicker();
  try {
    if (mine) {
      await rtdbRemove(rtdbRef(rtdb, path));
    } else {
      await rtdbSet(rtdbRef(rtdb, path), true);
    }
  } catch (error) {
    $("thread-status").textContent =
      "Não foi possível guardar a reação. As regras da Realtime Database podem ainda não estar publicadas.";
  }
}

// ---------- Indicador de escrita ----------

function parseTyping(value) {
  const parsed = new Map();
  if (!value || typeof value !== "object") return parsed;
  for (const [uid, timestamp] of Object.entries(value)) {
    if (typeof timestamp === "number" && timestamp > 0) {
      parsed.set(uid, timestamp);
    }
  }
  return parsed;
}

function freshTypingUids(now = Date.now()) {
  return [...typingUsers.entries()]
    .filter(
      ([uid, timestamp]) =>
        uid !== (currentUser && currentUser.uid) &&
        now - timestamp < TYPING_FRESH_MS &&
        timestamp <= now + 60000
    )
    .sort((a, b) => b[1] - a[1])
    .map(([uid]) => uid);
}

function renderTyping() {
  const typingEl = $("thread-typing");
  if (!typingEl) return;
  if (typingExpiryTimer) window.clearTimeout(typingExpiryTimer);
  typingExpiryTimer = null;
  const uids = freshTypingUids();
  if (uids.length === 0) {
    typingEl.textContent = "";
    return;
  }
  const labels = uids.slice(0, 2).map((uid) => friendLabel(uid));
  typingEl.textContent =
    uids.length === 1
      ? `${labels[0]} está a escrever…`
      : uids.length === 2
        ? `${labels[0]} e ${labels[1]} estão a escrever…`
        : `${labels[0]}, ${labels[1]} e mais ${uids.length - 2} estão a escrever…`;
  typingExpiryTimer = window.setTimeout(renderTyping, 1000);
}

function markTyping() {
  if (!currentUser || !openConversation) return;
  if (openConversation.kind === "paixel") return;
  if (openConversation.kind === "mickey") return;
  const now = Date.now();
  if (now - lastTypingSentAt < TYPING_SEND_THROTTLE_MS) return;
  lastTypingSentAt = now;
  typingUid = currentUser.uid;
  const typingRef = rtdbRef(
    rtdb,
    typingPath(openConversation) + "/" + currentUser.uid
  );
  try {
    void onDisconnect(typingRef).remove();
  } catch (error) {
    // Freshness expiry covers a missing onDisconnect hook.
  }
  void rtdbSet(typingRef, now).catch(() => {
    // Typing is ephemeral: rules/offline only lose the hint.
  });
}

function clearTyping() {
  if (!openConversation || !typingUid) return;
  if (openConversation.kind === "paixel") return;
  if (openConversation.kind === "mickey") return;
  const path = typingPath(openConversation) + "/" + typingUid;
  lastTypingSentAt = 0;
  void rtdbRemove(rtdbRef(rtdb, path)).catch(() => {});
}

function renderThreadMessages() {
  if (openConversation && openConversation.kind === "paixel") {
    renderPaixelMessages();
    return;
  }
  if (openConversation && openConversation.kind === "mickey") {
    renderMickeyMessages();
    return;
  }
  const logEl = $("thread-messages");
  if (!logEl || !currentUser) return;
  const nearBottom =
    logEl.scrollHeight - logEl.scrollTop - logEl.clientHeight < 120;
  logEl.innerHTML = "";
  const messages = pixMergeMessages(
    [...threadMessages.values()].map((message) => ({
      ...message,
      source: message.source || "ca",
    })),
    []
  );
  if (messages.length === 0) {
    logEl.append(
      el(
        "p",
        "thread-empty",
        openConversation && openConversation.kind === "geral"
          ? "Ainda não há mensagens no canal geral. Escreve a primeira!"
          : openConversation && openConversation.kind === "group"
            ? "Ainda não há mensagens neste grupo. Escreve a primeira!"
            : "Ainda não há mensagens nesta conversa. Diz olá!"
      )
    );
    return;
  }
  for (const message of messages) {
    const mine = message.from === currentUser.uid;
    const row = el("div", "msg-row " + (mine ? "mine" : "theirs"));
    if (!mine && openConversation && openConversation.kind !== "dm") {
      const senderRow = el("div", "msg-sender-row");
      const profile = friendProfiles.get(message.from);
      senderRow.append(
        personAvatar(
          profile,
          threadSenderLabel(message),
          "conversation-avatar msg-sender-avatar"
        )
      );
      const sender = el("p", "msg-sender", threadSenderLabel(message));
      const hex = profile ? profileAccentHex(profile) : null;
      if (hex) sender.style.color = hex;
      senderRow.append(sender);
      row.append(senderRow);
    }
    const bubble = el("div", "msg-bubble", message.text);
    let longPressTimer = null;
    bubble.addEventListener("pointerdown", () => {
      longPressTimer = window.setTimeout(
        () => openReactionPicker(message),
        550
      );
    });
    for (const eventName of ["pointerup", "pointerleave", "pointercancel"]) {
      bubble.addEventListener(eventName, () => {
        if (longPressTimer) window.clearTimeout(longPressTimer);
        longPressTimer = null;
      });
    }
    bubble.addEventListener("contextmenu", (event) => {
      event.preventDefault();
      openReactionPicker(message);
    });
    const reactButton = button("☺", "msg-react-button", () =>
      openReactionPicker(message)
    );
    reactButton.setAttribute("aria-label", "Reagir à mensagem");
    const wrap = el("div", "msg-bubble-wrap");
    wrap.append(bubble, reactButton);
    row.append(wrap);

    const reactions = reactionSummary(message.pushId);
    if (reactions.length > 0) {
      const reactionsEl = el("div", "msg-reactions");
      for (const reaction of reactions) {
        const chip = button(
          `${reaction.emoji} ${reaction.count}`,
          "reaction-chip" + (reaction.mine ? " mine" : ""),
          () => void toggleReaction(message, reaction.emoji)
        );
        chip.setAttribute(
          "aria-label",
          `${reaction.count} reação(ões) ${reaction.emoji}` +
            (reaction.mine ? ", incluindo a tua" : "")
        );
        reactionsEl.append(chip);
      }
      row.append(reactionsEl);
    }

    const when = toDate(message.createdAt);
    row.append(
      el(
        "p",
        "msg-time",
        when
          ? when.toLocaleTimeString([], {
              hour: "2-digit",
              minute: "2-digit",
            })
          : ""
      )
    );
    logEl.append(row);
  }
  if (nearBottom || messages[messages.length - 1].from === currentUser.uid) {
    logEl.scrollTop = logEl.scrollHeight;
  }
}

function updateThreadCounter() {
  const length = $("thread-input").value.length;
  $("thread-counter").textContent =
    length > 0 ? `${length}/${MAX_MESSAGE_LENGTH}` : "";
}

// Push relay (Puter Worker, Miguel approved 2026-12-15): the
// direct browser POST to the push service is refused by CORS
// (Apple, confirmed live), so the relay is the primary path —
// it forwards one Web Push server-side, where there is no
// CORS. The worker reads settings/push with the sender's own
// Firebase session credential, so the same rules decide
// (owner, or accepted friend with friendPush on) and the
// recipient's private key
// exists only in that request's memory there. The relay URL
// lives in the shell's data-push-relay attribute (URL policy),
// never as a literal here. Returns the relay client's honest
// state object, or null when no relay is configured / no
// session — either way the caller falls back.
function pushRelayUrl() {
  const shell = $("app-shell");
  return shell ? shell.dataset.pushRelay || "" : "";
}

async function pushViaRelay(targetUid, payload) {
  const relayUrl = pushRelayUrl();
  if (!relayUrl || !currentUser) return null;
  try {
    return await sendPushViaRelay(relayUrl, currentUser, targetUid, payload);
  } catch (error) {
    return null;
  }
}

// Direct friend push (Miguel's choice: "a opção dos amigos
// com acesso"): an accepted friend may read the recipient's
// settings/push (rules: friendship accepted in either id
// order and friendPush absent or true), so the sender rings
// the recipient's phone — even with the recipient's OS off.
// Order: relay first (no CORS server-side), then the direct
// browser send (kept: a relay outage or unpublished worker
// must not lose what the old path would deliver), then the
// inbox entry + recipient OS poller. Same title/body/tag/url
// the poller uses, and ONLY on confirmed acceptance is the
// inbox entry marked notifiedAt so the poller does not ring
// it again. Every failure (no subscription, friendPush off,
// rules refusing, relay down, CORS) is silent. Best-effort,
// never blocks sending.
async function markFriendNotificationNotified(targetUid, entryId) {
  try {
    await updateDoc(
      doc(db, "users", targetUid, "notifications", entryId),
      { notifiedAt: serverTimestamp() }
    );
  } catch (error) {
    // The phone already rang; a failed mark can only mean
    // one repeat from the recipient's OS poll later.
  }
}

async function pushDirectToFriend(targetUid, entryId, payload) {
  const relay = await pushViaRelay(targetUid, payload);
  if (relay && relay.state === "accepted") {
    await markFriendNotificationNotified(targetUid, entryId);
    return true;
  }
  try {
    const snapshot = await getDoc(
      doc(db, "users", targetUid, "settings", "push")
    );
    if (!snapshot.exists()) return false;
    const settings = snapshot.data();
    if (settings.enabled !== true || settings.friendPush === false) {
      return false;
    }
    const status = await sendWebPush(settings, payload);
    if (status < 200 || status >= 300) return false;
    await markFriendNotificationNotified(targetUid, entryId);
    return true;
  } catch (error) {
    return false;
  }
}

function ownNickLabel() {
  return userProfile && isValidNick(userProfile.nick)
    ? "@" + userProfile.nick
    : "Alguém";
}

// The message inbox entry the OS terminal also writes
// (users/{uid}/notifications/message_{myUid}, preview of the
// first 80 characters), then a direct friend push. Best-effort
// — the message itself has already been sent.
async function leaveMessageNotification(targetUid, text) {
  if (!currentUser || !targetUid || targetUid === currentUser.uid) {
    return;
  }
  const entryId = "message_" + currentUser.uid;
  try {
    await setDoc(
      doc(db, "users", targetUid, "notifications", entryId),
      {
        type: "message",
        fromUid: currentUser.uid,
        fromNick:
          userProfile && isValidNick(userProfile.nick)
            ? userProfile.nick
            : "",
        preview: text.slice(0, 80),
        createdAt: serverTimestamp(),
      }
    );
  } catch (error) {
    // Rules not republished yet / offline: only the
    // notification is missing, the message still stands.
    return;
  }
  await pushDirectToFriend(targetUid, entryId, {
    title: "Mensagem de " + ownNickLabel(),
    body: text.slice(0, 80),
    tag: "notification-" + entryId,
    url: "./#mensagens",
  });
}

// One group_message entry per other member (group capped at
// 20, so at most 19 writes), deterministic per group so a
// burst overwrites instead of piling up, then a direct friend
// push to each member who allows it. Best-effort.
async function leaveGroupMessageNotifications(group, text) {
  if (!currentUser || !group) return;
  const targets = group.members.filter(
    (uid) => uid !== currentUser.uid
  );
  const entryId = "group_message_" + group.id;
  await Promise.allSettled(
    targets.map(async (targetUid) => {
      await setDoc(
        doc(db, "users", targetUid, "notifications", entryId),
        {
          type: "group_message",
          fromUid: currentUser.uid,
          fromNick:
            userProfile && isValidNick(userProfile.nick)
              ? userProfile.nick
              : "",
          preview: text.slice(0, 80),
          createdAt: serverTimestamp(),
          groupId: group.id,
          groupName: group.name.slice(0, MAX_GROUP_NAME_LENGTH),
        }
      );
      await pushDirectToFriend(targetUid, entryId, {
        title: "Mensagem em " + group.name.slice(0, MAX_GROUP_NAME_LENGTH),
        body: ownNickLabel() + ": " + text.slice(0, 80),
        tag: "notification-" + entryId,
        url: "./#mensagens",
      });
    })
  );
}

async function sendThreadMessage(event) {
  event.preventDefault();
  if (!currentUser || !openConversation) return;
  if (openConversation.kind === "muse") {
    if (!isAdminUser(currentUser)) return;
    const museInput = $("thread-input");
    const museText = museInput.value.trim();
    if (!museText || museText.length > 2000) {
      $("thread-status").textContent = "A mensagem tem de ter 1 a 2000 caracteres.";
      return;
    }
    $("thread-send").disabled = true;
    try {
      // Muse replies in Miguel's saved session prefixing "Muse: ";
      // the app stores those as from="muse" so both sides are clear.
      const asMuse = museText.startsWith("Muse: ");
      await addDoc(collection(db, "users", currentUser.uid, "museMessages"), {
        text: asMuse ? museText.slice(6) : museText,
        from: asMuse ? "muse" : "miguel",
        status: asMuse ? "respondido" : "pendente",
        createdAt: serverTimestamp(),
      });
      museInput.value = ""; updateThreadCounter();
      $("thread-status").textContent = "Enviado :) A Muse verifica este canal regularmente e responde aqui.";
    } catch {
      $("thread-status").textContent = "Não deu para enviar — cola as regras novas (firestore-rules) e tenta outra vez.";
    } finally { $("thread-send").disabled = false; museInput.focus(); }
    return;
  } else if (openConversation.kind === "mickey") {
    const mickeyInput = $("thread-input");
    const mickeyText = mickeyInput.value.trim();
    if (!mickeyText || mickeyText.length > MAX_MESSAGE_LENGTH) {
      $("thread-status").textContent =
        `A mensagem tem de ter 1 a ${MAX_MESSAGE_LENGTH} caracteres.`;
      return;
    }
    mickeyInput.value = "";
    updateThreadCounter();
    $("thread-status").textContent = "";
    sendMickeyMessage(mickeyText);
    mickeyInput.focus();
    return;
  } else if (openConversation.kind === "paixel") {
    if (paixelBusy) {
      // The send button reads "Parar" while streaming.
      stopPaixel();
      renderPaixelMessages();
      renderConversations();
      return;
    }
    const paixelInput = $("thread-input");
    const paixelText = paixelInput.value.trim();
    if (!paixelText || paixelText.length > MAX_MESSAGE_LENGTH) {
      $("thread-status").textContent =
        `A mensagem tem de ter 1 a ${MAX_MESSAGE_LENGTH} caracteres.`;
      return;
    }
    paixelInput.value = "";
    updateThreadCounter();
    void sendPaixelMessage(paixelText);
    return;
  }
  const input = $("thread-input");
  const text = input.value.trim();
  if (!text || text.length > MAX_MESSAGE_LENGTH) {
    $("thread-status").textContent =
      `A mensagem tem de ter 1 a ${MAX_MESSAGE_LENGTH} caracteres.`;
    return;
  }
  const conversation = openConversation;
  if (conversation.kind === "dm" && pixIsBlocked(conversation.friendUid)) {
    $("thread-status").textContent =
      "Bloqueaste esta pessoa — desbloqueia no Perfil para voltar a enviar.";
    return;
  }
  if (
    conversation.kind === "dm" &&
    !pixCanMessage({
      isFriend: acceptedFriendUids().includes(conversation.friendUid),
      hasPixProfile: pixProfilesByUid.has(conversation.friendUid),
      blocked: false,
      privacy: pixLink.messagePrivacy,
      hasHistory: threadMessages.size > 0,
    })
  ) {
    $("thread-status").textContent =
      "A tua privacidade de mensagens não permite esta conversa nova.";
    return;
  }
  const group =
    conversation.kind === "group"
      ? groups.get(conversation.groupId)
      : null;
  if (
    conversation.kind === "group" &&
    (!group || !group.members.includes(currentUser.uid))
  ) {
    $("thread-status").textContent =
      "Já não fazes parte deste grupo.";
    return;
  }
  $("thread-send").disabled = true;
  $("thread-status").textContent = "";
  try {
    await rtdbPush(rtdbRef(rtdb, conversationPath(conversation)), {
      from: currentUser.uid,
      text,
      createdAt: new Date().toISOString(),
    });
    input.value = "";
    updateThreadCounter();
    clearTyping();
    hideReactionPicker();
    markConversationRead(conversation.key);
    if (conversation.kind === "dm") {
      void leaveMessageNotification(conversation.friendUid, text);
      if (myPixProfile && pixProfilesByUid.has(conversation.friendUid)) {
        void addDoc(collection(db, "pixgramNotifications"), {
          toUid: conversation.friendUid,
          fromUid: currentUser.uid,
          fromUsername: myPixProfile.username,
          type: "message",
          postId: "",
          text: "mandou-te uma mensagem ✉️",
          read: false,
          createdAt: serverTimestamp(),
        }).catch(() => {});
      }
    } else if (conversation.kind === "group") {
      void leaveGroupMessageNotifications(group, text);
    }
  } catch (error) {
    $("thread-status").textContent =
      "Não foi possível enviar a mensagem. Verifica a ligação e tenta outra vez.";
  } finally {
    $("thread-send").disabled = false;
    input.focus();
  }
}

$("thread-back").addEventListener("click", backToConversations);
$("thread-form").addEventListener("submit", (event) => {
  void sendThreadMessage(event);
});
$("thread-input").addEventListener("input", () => {
  updateThreadCounter();
  if (openConversation && openConversation.kind === "paixel") return;
  if (openConversation && openConversation.kind === "mickey") return;
  if ($("thread-input").value.trim()) {
    markTyping();
  } else {
    clearTyping();
  }
});
$("thread-input").addEventListener("blur", clearTyping);
$("paixel-clear").addEventListener("click", () => {
  if (!window.confirm("Limpar a conversa com a PAixel AI neste telemóvel?")) {
    return;
  }
  paixelGeneration += 1;
  paixelStreamingText = null;
  setPaixelBusy(false);
  paixelHistory = [];
  savePaixelHistory();
  $("thread-status").textContent = "";
  renderPaixelMessages();
  renderConversations();
});
$("paixel-official").addEventListener("click", () => {
  const listEl = $("conversations-list");
  const url = listEl ? listEl.dataset.paixelUrl : "";
  if (url) window.open(url, "_blank", "noopener");
});
$("paixel-signin").addEventListener("click", () => {
  void (async () => {
    try {
      const puter = await loadPuter();
      await puter.auth.signIn();
      $("paixel-signin").hidden = true;
      $("thread-status").textContent =
        "Sessão Puter iniciada. Envia a mensagem outra vez.";
    } catch (error) {
      $("thread-status").textContent =
        "Não foi possível iniciar sessão na Puter. " +
        "Tenta outra vez, ou usa o chat oficial.";
    }
  })();
});
$("group-create-open").addEventListener("click", openGroupCreate);
$("group-create-back").addEventListener("click", backFromGroupCreate);
$("group-create-form").addEventListener("submit", (event) => {
  void createGroup(event);
});
$("group-manage-open").addEventListener("click", openGroupManage);
$("group-manage-close").addEventListener("click", () => {
  $("group-manage-panel").hidden = true;
});
$("group-rename-form").addEventListener("submit", (event) => {
  void renameGroup(event);
});
$("group-add-submit").addEventListener("click", () => {
  void addGroupMembers();
});
$("group-leave").addEventListener("click", () => void leaveGroup());
window.addEventListener("beforeunload", clearTyping);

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
  const minecraftEl = $("profile-minecraft");
  if (minecraftEl && document.activeElement !== minecraftEl) {
    minecraftEl.value = (userProfile && userProfile.minecraftName) || "";
  }
  fillAvatar($("profile-avatar"), userProfile, displayName());
  const skinCanvas=$("profile-skin");
  if(skinCanvas){const mc=(userProfile&&userProfile.minecraftName)||"MHF_Steve";
   skinCanvas.dataset.skin=mc;drawSkin(skinCanvas,mc);
   document.querySelectorAll("[data-layer]").forEach(t=>{t.checked=skinLayers()[t.dataset.layer];
    t.onchange=()=>setSkinLayer(t.dataset.layer,t.checked);});}
  const listedEl = $("profile-listed");
  if (listedEl) listedEl.checked = Boolean(userProfile && userProfile.listed);
  const presenceEl = $("presence-toggle");
  if (presenceEl) presenceEl.checked = !presenceOptedOut();
  void refreshFriendPushToggle();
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
  renderPixLinkCard();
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
  const minecraftName = $("profile-minecraft").value.trim();
  if (!isValidMinecraftName(minecraftName)) {
    statusEl.textContent =
      "Nome Minecraft inválido: 3 a 16 caracteres (letras, números ou sublinhado), ou vazio para a inicial colorida.";
    return;
  }
  const listed = Boolean($("profile-listed").checked);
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
      minecraftName,
      listed,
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
      minecraftName,
      listed,
    };
    // The public directory mirrors the profile while listed;
    // turning it off deletes the entry right away.
    await syncDirectory();
    statusEl.textContent =
      listed && !isValidNick(nick)
        ? "Perfil guardado. Para apareceres na lista pública precisas de um @nick — guarda outra vez daqui a um instante."
        : "Perfil guardado.";
  } catch (error) {
    statusEl.textContent = "Não foi possível guardar o perfil. Tenta novamente.";
    return;
  }
  renderProfile();
  void designerArea.setUser(user, userProfile?.nick || "");
  void comunidadeArea.setUser(user, userProfile?.nick || "");
  adminZone.setUser(user);
  applyAccent();
  if (!isValidNick(nick)) void ensureOwnNick();
}

$("profile-save").addEventListener("click", () => void saveProfile());

$("presence-toggle").addEventListener("change", (event) => {
  const show = Boolean(event.target.checked);
  setPresenceOptedOut(!show);
  if (show) {
    startPresence();
    $("profile-status").textContent =
      "Presença ligada neste telemóvel: os teus amigos veem quando estás online.";
  } else {
    stopPresence(true);
    $("profile-status").textContent =
      "Presença desligada neste telemóvel: deixaste de publicar e o registo foi apagado.";
  }
});

// Direct friend push toggle (Perfil): writes friendPush on
// settings/push. Absent means on, so existing activations are
// on until the owner turns it off. Without an active push
// subscription there is nothing to toggle yet.
async function refreshFriendPushToggle() {
  const toggle = $("friend-push-toggle");
  const note = $("friend-push-note");
  const state = $("friend-push-state");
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
  const on = hasPush && saved.friendPush !== false;
  toggle.checked = on;
  toggle.disabled = !hasPush;
  if (note) {
    note.textContent = hasPush
      ? "Ligado, uma mensagem de um amigo toca neste telemóvel na hora, mesmo com o teu C_A OS desligado. Para isso, amigos aceites podem ler o teu «cartão de push» e o envio passa por um relay gratuito no Puter (o navegador sozinho é recusado pelo serviço de notificações); o relay só vê a chave na memória do pedido e nunca a guarda. Em teoria, um amigo poderia enviar-te notificações falsas; remover a amizade corta o acesso de imediato. Uma notificação falsa de aprovação não aprova nada: aprovar continua a ser aqui na app, num pedido real. Desligado, as mensagens só tocam com o teu OS a correr ou quando abrires a app."
      : "Ativa primeiro as notificações no separador Shield. Depois, com o push direto de amigos ligado, uma mensagem de um amigo toca neste telemóvel na hora, mesmo com o teu C_A OS desligado.";
  }
  if (state) {
    state.textContent = !hasPush
      ? ""
      : on
        ? "Push direto de amigos: ligado — mensagens de amigos tocam mesmo com o C_A OS desligado. Muda-se no Perfil."
        : "Push direto de amigos: desligado — mensagens de amigos só tocam com o teu C_A OS a correr ou ao abrires a app. Muda-se no Perfil.";
  }
}

$("friend-push-toggle").addEventListener("change", async (event) => {
  const toggle = event.target;
  if (!currentUser) return;
  const on = Boolean(toggle.checked);
  toggle.disabled = true;
  try {
    await updateDoc(
      doc(db, "users", currentUser.uid, "settings", "push"),
      { friendPush: on, updatedAt: serverTimestamp() }
    );
    $("profile-status").textContent = on
      ? "Push direto de amigos ligado: mensagens de amigos tocam mesmo com o C_A OS desligado."
      : "Push direto de amigos desligado: amigos já não conseguem ler o teu cartão de push.";
  } catch (error) {
    toggle.checked = !on;
    $("profile-status").textContent =
      "Não foi possível mudar o push direto de amigos. Se as regras novas do Firebase ainda não foram publicadas, é preciso publicá-las primeiro.";
  } finally {
    toggle.disabled = false;
    void refreshFriendPushToggle();
  }
});

$("directory-search").addEventListener("input", renderDirectory);
$("directory-refresh").addEventListener("click", () => void loadDirectory());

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
    if (device.trusted && !device.revoked) {
      head.append(el("span", "badge", "De confiança"));
    }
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
          await updateDoc(device.ref, {
            revoked: !device.revoked,
            // Revoking removes approval-only trust immediately.
            ...(device.revoked ? {} : { trusted: false }),
          });
        } catch (error) {
          showDevicesError(`Não foi possível mudar a revogação: ${error.message}`);
        }
      }),
      button(device.trusted ? "Deixar de confiar" : "Confiar", "button", async () => {
        try {
          await updateDoc(device.ref, { trusted: !device.trusted });
        } catch (error) {
          showDevicesError(`Não foi possível mudar a confiança: ${error.message}`);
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
  renderRemoteControl();
  renderHome();
  renderApps();
}

function renderRemoteControl() {
  const select = $("remote-device");
  if (!select) return;
  const previous = select.value;
  select.innerHTML = "";
  for (const device of devices.filter((d) => !d.revoked)) {
    const option = document.createElement("option");
    option.value = device.id;
    option.textContent = `${device.name || device.id} · ${device.osVersion || "OS"}`;
    select.append(option);
  }
  if (previous) select.value = previous;
  const list = $("remote-commands-list");
  list.innerHTML = "";
  for (const cmd of remoteCommands.slice(0, 10)) {
    list.append(el("li", "", `${cmd.type} · ${cmd.status}${cmd.result ? " · " + cmd.result : ""}`));
  }
  $("remote-status").textContent = devices.length
    ? "Escolhe um dispositivo ligado e envia um comando."
    : "Sem dispositivos OS registados.";
}

document.querySelectorAll("[data-remote-command]").forEach((buttonEl) => {
  buttonEl.addEventListener("click", async () => {
    const deviceId = $("remote-device").value;
    if (!currentUser || !deviceId) return;
    const type = buttonEl.dataset.remoteCommand;
    const device = devices.find((d) => d.id === deviceId);
    const deviceName = (device && device.name) || deviceId;
    const command = {
      type,
      targetDeviceId: deviceId,
      status: "pending",
      createdAt: serverTimestamp(),
    };
    if (type === "message") {
      const text = (window.prompt("Mensagem para mostrar no PC (máx. 200 caracteres):") || "").trim();
      if (!text) return;
      command.text = text.slice(0, 200);
    }
    if (buttonEl.dataset.remoteConfirm) {
      const typed = (window.prompt(
        `Confirmar "${type}" em ${deviceName}: escreve o nome do dispositivo:`) || "").trim();
      if (typed !== deviceName) {
        $("remote-status").textContent = "Cancelado: o nome não bate certo.";
        return;
      }
      command.confirm = typed;
      command.deviceName = deviceName;
    }
    buttonEl.disabled = true;
    try {
      await addDoc(collection(db, "users", currentUser.uid, "remoteCommands"), command);
      $("remote-status").textContent = "Comando na fila. O OS executa quando estiver ligado e emparelhado (até 20 s); expira em 10 minutos.";
    } catch (error) {
      $("remote-status").textContent = "Não foi possível enviar. Se as regras novas ainda não foram publicadas, publica-as primeiro.";
    } finally { buttonEl.disabled = false; }
  });
});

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

function authModeStatusText(mode) {
  return mode === "approval-only"
    ? "Só aprovação: dispositivos de confiança retomam e desbloqueiam por aprovação; um dispositivo novo prova a palavra-passe uma vez e precisa de aprovação para passar a de confiança."
    : mode === "password-approval"
      ? "Palavra-passe + aprovação: cada início de sessão no OS e em navegadores não confiáveis espera pela tua aprovação aqui."
      : "Palavra-passe: o C_A OS entra só com a palavra-passe.";
}

async function loadLoginApprovalSetting() {
  if (!currentUser) return;
  const select = $("auth-mode-select");
  const statusEl = $("login-approval-status");
  try {
    const snapshot = await getDoc(
      doc(db, "users", currentUser.uid, "settings", "security")
    );
    currentAuthMode = normalizeAuthMode(
      snapshot.exists() ? snapshot.data() : {}
    );
    if (select) {
      select.value = currentAuthMode;
      select.dataset.mode = currentAuthMode;
    }
    statusEl.textContent = authModeStatusText(currentAuthMode);
    // A just-proved password counts as activity: without this,
    // a stale timestamp from a previous session would lock the
    // app immediately after sign-in. A restored session (no
    // fresh password) still locks after 15 idle minutes.
    if (freshPasswordSignIn) {
      freshPasswordSignIn = false;
      noteSessionActivity(true);
    }
    maybeLockSession();
  } catch (error) {
    statusEl.textContent = "Não foi possível ler esta definição.";
  }
}

$("auth-mode-select").addEventListener("change", async (event) => {
  if (!currentUser) return;
  const select = event.target;
  const mode = normalizeAuthMode({ authMode: select.value });
  const previous = select.dataset.mode || currentAuthMode;
  const statusEl = $("login-approval-status");
  try {
    await setDoc(doc(db, "users", currentUser.uid, "settings", "security"), {
      authMode: mode,
      loginApproval: authModeLoginApproval(mode),
      updatedAt: serverTimestamp(),
    });
    currentAuthMode = mode;
    select.dataset.mode = mode;
    statusEl.textContent = authModeStatusText(mode);
    noteSessionActivity(true);
  } catch (error) {
    statusEl.textContent = "Não foi possível guardar esta definição.";
    select.value = previous;
  }
});

// Approval-only session lock. Firebase keeps this PWA signed
// in; after 15 idle minutes the shell is covered and another
// authenticated session must approve source "unlock". Denial,
// expiry or cancel never unlocks. Password recovery is a fresh
// sign-in, because approval alone cannot mint a Firebase
// session and this locked session must not approve itself.
function sessionActivityKey() {
  return currentUser
    ? `cao-app-last-activity-${currentUser.uid}`
    : "cao-app-last-activity";
}

function noteSessionActivity(force = false) {
  if (!currentUser || sessionLocked) return;
  const now = Date.now();
  try {
    const previous = Number(
      window.localStorage.getItem(sessionActivityKey()) || 0
    );
    if (force || !previous || now - previous > 30000) {
      window.localStorage.setItem(sessionActivityKey(), String(now));
    }
  } catch (error) {}
}

function sessionIdleTooLong() {
  if (!currentUser || currentAuthMode !== "approval-only") return false;
  try {
    const last = Number(
      window.localStorage.getItem(sessionActivityKey()) || 0
    );
    if (!last) {
      noteSessionActivity(true);
      return false;
    }
    return Date.now() - last >= SESSION_LOCK_IDLE_MS;
  } catch (error) {
    return false;
  }
}

function appDeviceId() {
  try {
    let id = window.localStorage.getItem("cao-app-device-id");
    if (!id) {
      id =
        window.crypto && typeof window.crypto.randomUUID === "function"
          ? window.crypto.randomUUID()
          : "app-" + Date.now().toString(36);
      window.localStorage.setItem("cao-app-device-id", id);
    }
    return id;
  } catch (error) {
    return "app-ephemeral";
  }
}

function ownerApprovalDeps() {
  return {
    pushEntry: async (payload) => {
      const entryRef = rtdbPush(rtdbRef(rtdb, "ownerApprovals"), payload);
      await entryRef;
      return entryRef.key;
    },
    watchEntry: (id, callback) =>
      onValue(rtdbRef(rtdb, `ownerApprovals/${id}`), (snapshot) =>
        callback(snapshot.exists() ? snapshot.val() : null)
      ),
    removeEntry: (id) => rtdbRemove(rtdbRef(rtdb, `ownerApprovals/${id}`)),
  };
}

function cleanupSessionLockRequest() {
  if (sessionLockOwnerUnsubscribe) sessionLockOwnerUnsubscribe();
  sessionLockOwnerUnsubscribe = null;
  if (sessionLockUnsubscribe) sessionLockUnsubscribe();
  sessionLockUnsubscribe = null;
  if (sessionLockTimer) window.clearTimeout(sessionLockTimer);
  sessionLockTimer = null;
}

async function requestSessionUnlock() {
  if (!currentUser || !sessionLocked) return;
  const statusEl = $("session-lock-status");
  cleanupSessionLockRequest();
  statusEl.textContent = "A pedir aprovação…";
  try {
    const requestRef = await addDoc(
      collection(db, "users", currentUser.uid, "loginApprovals"),
      {
        deviceId: appDeviceId(),
        deviceName: "App C_A OS",
        source: "unlock",
        createdAt: serverTimestamp(),
        status: "pending",
      }
    );
    sessionLockRequestId = requestRef.id;
    // Shortcut RTDB (so Miguel): mirror the unlock request
    // into ownerApprovals kind "login"; Shortcut decision is
    // applied here once, app approval keeps working.
    if (currentUser.uid === ADMIN_UID) {
      const expectedHash = await loginContentHash(requestRef.id, appDeviceId());
      const ownerId = await createLoginOwnerApproval(ownerApprovalDeps(), {
        loginApprovalId: requestRef.id,
        deviceId: appDeviceId(),
        deviceName: "App C_A OS",
        source: "unlock",
      });
      sessionLockOwnerApprovalId = ownerId;
      if (ownerId) {
        sessionLockOwnerUnsubscribe = watchLoginOwnerApproval(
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
          }
        );
      }
    }
    statusEl.textContent =
      "À espera de aprovação noutra sessão autenticada. O pedido expira ao fim de 5 minutos.";
    sessionLockTimer = window.setTimeout(() => {
      cleanupSessionLockRequest();
      statusEl.textContent =
        "O pedido expirou e não desbloqueou. Pede outra vez ou usa a palavra-passe.";
      deleteDoc(requestRef).catch(() => {});
    }, 5 * 60 * 1000);
    sessionLockUnsubscribe = onSnapshot(requestRef, (decision) => {
      if (!decision.exists()) return;
      const status = decision.data().status;
      if (status === "approved") {
        cleanupSessionLockRequest();
        sessionLocked = false;
        $("session-lock").hidden = true;
        noteSessionActivity(true);
      } else if (status === "denied") {
        cleanupSessionLockRequest();
        statusEl.textContent =
          "Desbloqueio recusado. Pede outra vez ou usa a palavra-passe.";
      }
    });
  } catch (error) {
    statusEl.textContent =
      "Não foi possível pedir aprovação. Usa a palavra-passe como recuperação.";
  }
}

function maybeLockSession() {
  if (!currentUser || sessionLocked || !sessionIdleTooLong()) return;
  sessionLocked = true;
  $("session-lock").hidden = false;
  void requestSessionUnlock();
}

$("session-lock-retry").addEventListener("click", () => {
  void requestSessionUnlock();
});
$("session-lock-password").addEventListener("click", async () => {
  cleanupSessionLockRequest();
  sessionLocked = false;
  $("session-lock").hidden = true;
  stopPresence(true);
  await signOut(auth);
});
for (const eventName of ["pointerdown", "keydown"]) {
  window.addEventListener(eventName, () => noteSessionActivity(), {
    passive: true,
  });
}
window.setInterval(maybeLockSession, 60000);
document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "visible") maybeLockSession();
});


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
  ok.addEventListener("click", () => { oneTapDismissed.add(entry.id); box.remove(); void decideLoginApproval(entry, "approved"); });
  const no = document.createElement("button");
  no.textContent = "Recusar";
  no.className = "button";
  no.style.cssText = "flex:1;padding:14px;font-size:16px";
  no.addEventListener("click", () => { oneTapDismissed.add(entry.id); box.remove(); void decideLoginApproval(entry, "denied"); });
  row.append(ok, no); box.append(title, body, row);
  document.body.append(box);
}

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
  if (pending.length) showOneTapApproval(pending[0]);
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
          `${entry.deviceName || entry.deviceId || "Um dispositivo"} ${entry.source === "unlock" ? "quer desbloquear a sessão" : `quer entrar ${entry.source === "site" ? "no site" : "no C_A OS"}`}.`,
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
        `${entry.source === "site" ? "Site (navegador)" : entry.source === "unlock" ? "Desbloqueio de sessão" : "C_A OS"} · ${entry.deviceName || entry.deviceId || "—"} · ${formatDate(entry.createdAt)}`
      )
    );
    const actions = el("div", "row-actions");
    actions.append(
      button("Aprovar", "button button-primary", () =>
        void decideLoginApproval(entry, "approved")
      ),
      button("Recusar", "button", () => void decideLoginApproval(entry, "denied"))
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
        `${label} · ${entry.source === "site" ? "Site (navegador)" : entry.source === "unlock" ? "Desbloqueio de sessão" : "C_A OS"} · ${entry.deviceName || entry.deviceId || "—"} · ${formatDate(entry.decidedAt || entry.createdAt)}`
      )
    );
  }
}

async function decideLoginApproval(entry, status) {
  if (!currentUser) return;
  const requestId = typeof entry === "string" ? entry : entry.id;
  try {
    await updateDoc(doc(db, "users", currentUser.uid, "loginApprovals", requestId), {
      status,
      decidedAt: serverTimestamp(),
    });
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

function showAlertBanner(title, body, targetTab = "shield") {
  bannerTargetTab = targetTab;
  $("alert-banner-title").textContent = title;
  $("alert-banner-body").textContent = body;
  $("alert-banner").hidden = false;
  if (alertBannerTimer !== null) clearTimeout(alertBannerTimer);
  alertBannerTimer = setTimeout(hideAlertBanner, 20000);
}

$("alert-banner-open").addEventListener("click", () => {
  hideAlertBanner();
  switchTab(bannerTargetTab);
});
$("alert-banner-dismiss").addEventListener("click", hideAlertBanner);

// Local notification fallback: only when push is NOT active (a
// live subscription already rings through the service worker's
// push event, and two notifications for one request would be
// noise), permission is granted and the user has not turned
// notifications off here.
async function showLocalNotification(
  title,
  body,
  tag,
  targetTab = "shield",
  force = false
) {
  if (pushNotificationsActive && !force) return false;
  if (!notificationsLocallyEnabled()) return false;
  if (!("Notification" in window) || Notification.permission !== "granted") {
    return false;
  }
  const options = {
    body,
    tag,
    icon: "icons/icon-192.png",
    badge: "icons/icon-192.png",
    requireInteraction: true,
    vibrate: [200, 100, 200],
    data: { url: "./#" + targetTab },
  };
  try {
    const registration = await swRegistrationPromise;
    if (registration && registration.showNotification) {
      await registration.showNotification(title, options);
      return true;
    }
    throw new Error("sem service worker");
  } catch (error) {
    try {
      const notification = new Notification(title, options);
      notification.onclick = () => {
        window.focus();
        switchTab(targetTab);
        notification.close();
      };
      return true;
    } catch (ignored) {
      // The banner + badge already announced it in the app.
      return false;
    }
  }
}

// One arrival, every surface: banner in the app, pulsing tab
// badge, and the local notification when push is not doing
// it. onLocalShown runs only when a local notification really
// rang — friend/message entries use it to mark notifiedAt, so
// the OS does not ring the same entry again later.
function announceArrival(
  title,
  body,
  tag,
  targetTab = "shield",
  onLocalShown = null,
  force = false
) {
  showAlertBanner(title, body, targetTab);
  const badgeId =
    targetTab === "amigos"
      ? "tab-amigos-badge"
      : targetTab === "mensagens"
        ? "tab-mensagens-badge"
        : "tab-shield-badge";
  $(badgeId).classList.add("pulse");
  void showLocalNotification(title, body, tag, targetTab, force).then(
    (shown) => {
      if (shown && onLocalShown) void onLocalShown();
    }
  );
}

const SECURITY_ALERT_LABEL = {
  revoked_device_login: "Tentativa de entrada em dispositivo revogado",
  revoked_device_session_ended: "Sessão terminada — dispositivo revogado",
  site_login_new_device: "Novo dispositivo web entrou",
  revoked_web_device_login: "Tentativa de entrada em navegador revogado",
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
        `${entry.source === "site" ? "Site (navegador)" : entry.source === "unlock" ? "Desbloqueio de sessão" : "C_A OS"} · ${entry.deviceName || entry.deviceId || "—"} · ${formatDate(entry.createdAt)}`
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

// ---------- Notificações de amigos e mensagens ----------
//
// Senders leave one entry per type in this inbox
// (users/{uid}/notifications/{type_fromUid}). Accepted friends
// also push directly (pushDirectToFriend) unless friendPush
// is off; friend requests never push directly (not friends
// yet). This app announces arrivals live (banner + badge +
// local notification when push is not active) and the running
// C_A OS polls the same inbox as the fallback sender.
// notifiedAt is the shared "already rung" mark: whichever
// surface rings first sets it, so the phone never rings twice
// for one entry.

function notificationSignature(entry) {
  const created = toDate(entry.createdAt);
  return [
    entry.type || "",
    entry.fromUid || "",
    entry.fromNick || "",
    entry.preview || "",
    entry.groupId || "",
    entry.groupName || "",
    created ? created.getTime() : 0,
  ].join("|");
}

async function markNotificationNotified(notificationId) {
  if (!currentUser) return;
  try {
    await updateDoc(
      doc(db, "users", currentUser.uid, "notifications", notificationId),
      { notifiedAt: serverTimestamp() }
    );
  } catch (error) {
    // The phone already rang; a failed mark can only mean one
    // repeat from the OS poll later.
  }
}

async function clearNotificationCentre() {
  // Abrir/ler a app limpa a central de notificações do telemóvel.
  try {
    const registration = await swRegistrationPromise;
    if (registration && registration.getNotifications) {
      const shown = await registration.getNotifications();
      for (const notification of shown) notification.close();
    }
  } catch (error) {}
  for (const entry of unreadNotificationEntries) {
    void markNotificationNotified(entry.id);
  }
}

document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "visible" && currentUser) {
    void clearNotificationCentre();
  }
});

function renderFriendNotifications(snapshot) {
  const listEl = $("friend-notifications-list");
  const statusEl = $("friend-notifications-status");
  listEl.innerHTML = "";
  const entries = snapshot.docs.map((entryDoc) => ({
    id: entryDoc.id,
    ...entryDoc.data(),
  }));
  messageNotificationCount = entries.filter(
    (entry) => entry.type === "message" || entry.type === "group_message" || (entry.type === "autobuild" && entry.fromUid === ADMIN_UID)
  ).length;
  renderHome();
  updateMessagesBadge();
  statusEl.textContent =
    entries.length === 0
      ? "Sem notificações. Pedidos de amizade e mensagens de amigos aparecem aqui."
      : `${entries.length} notificação(ões) por ver.`;
  unreadNotificationEntries = entries;
  if (seenNotificationSignatures === null) {
    seenNotificationSignatures = new Map(
      entries.map((entry) => [entry.id, notificationSignature(entry)])
    );
    // Abrir a app com notificações por ler: já foram lidas aqui,
    // por isso saem da central de notificações do telemóvel.
    void clearNotificationCentre();
  } else {
    for (const entry of entries) {
      const signature = notificationSignature(entry);
      if (seenNotificationSignatures.get(entry.id) === signature) {
        continue;
      }
      seenNotificationSignatures.set(entry.id, signature);
      const who = isValidNick(entry.fromNick)
        ? "@" + entry.fromNick
        : "Alguém";
      if (entry.type === "friend_request") {
        announceArrival(
          "Pedido de amizade — " + who,
          who + " enviou-te um pedido de amizade.",
          "notification-" + entry.id,
          "amigos",
          () => markNotificationNotified(entry.id)
        );
      } else if (entry.type === "message") {
        announceArrival(
          "Mensagem de " + who,
          entry.preview || "",
          "notification-" + entry.id,
          "mensagens",
          () => markNotificationNotified(entry.id)
        );
      } else if (entry.type === "autobuild" && entry.fromUid === ADMIN_UID) {
        announceArrival(
          "AutoBuild",
          entry.preview || "Nova mensagem do AutoBuild.",
          "notification-" + entry.id,
          "mensagens",
          () => markNotificationNotified(entry.id)
        );
      } else if (entry.type === "group_message") {
        announceArrival(
          "Mensagem em " + (entry.groupName || "grupo"),
          who + ": " + (entry.preview || ""),
          "notification-" + entry.id,
          "mensagens",
          () => markNotificationNotified(entry.id)
        );
      }
    }
  }
  for (const entry of entries) {
    const who = isValidNick(entry.fromNick)
      ? "@" + entry.fromNick
      : "Alguém";
    const item = el("li");
    item.append(
      el(
        "p",
        "row-name",
        entry.type === "group_message"
          ? `Mensagem em ${entry.groupName || "grupo"} de ${who}`
          : entry.type === "message"
            ? "Mensagem de " + who
            : "Pedido de amizade de " + who
      ),
      el(
        "p",
        "muted small",
        (entry.preview ? entry.preview + " · " : "") +
          formatDate(entry.createdAt)
      )
    );
    const actions = el("div", "row-actions");
    if (entry.type === "message" && entry.fromUid) {
      actions.append(
        button("Abrir conversa", "button button-primary", () => {
          switchTab("mensagens");
          void openThread("dm", entry.fromUid);
        })
      );
    }
    if (entry.type === "group_message" && entry.groupId) {
      actions.append(
        button("Abrir grupo", "button button-primary", () => {
          switchTab("mensagens");
          void openThread("group", entry.groupId);
          if (!groups.has(entry.groupId)) {
            window.setTimeout(
              () => void openThread("group", entry.groupId),
              700
            );
          }
        })
      );
    }
    actions.append(
      button("Dispensar", "button", () =>
        void dismissFriendNotification(entry.id)
      )
    );
    item.append(actions);
    listEl.append(item);
  }
}

async function dismissFriendNotification(notificationId) {
  if (!currentUser) return;
  try {
    await deleteDoc(
      doc(db, "users", currentUser.uid, "notifications", notificationId)
    );
  } catch (error) {
    $("friend-notifications-status").textContent =
      "Não foi possível dispensar a notificação. Tenta novamente.";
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

// The card's honest states: active on this phone, active on
// another device (the saved subscription is not this
// browser's — a signed-in session here can still send the
// test to that phone, the same cross-device path direct
// friend push uses), unsupported browser, iPhone without the
// home-screen install (push cannot work there), permission
// blocked, or ready to enable. The saved settings/push doc is
// read first, before any support/permission gate: sending a
// remote test needs neither push support nor permission here,
// and activating here would REPLACE the other device's
// subscription — the copy warns about exactly that.
async function refreshNotificationsCard() {
  const statusEl = $("notifications-status");
  const enableButton = $("notifications-enable");
  const disableButton = $("notifications-disable");
  const testButton = $("notifications-test");
  enableButton.hidden = true;
  disableButton.hidden = true;
  // The test only means anything once notifications are
  // active somewhere; before that the card points at
  // activating first.
  testButton.hidden = true;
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
  const savedEnabled = Boolean(
    saved && saved.enabled === true && saved.endpoint
  );
  const supported = pushSupported();
  const permission = supported ? Notification.permission : null;
  let subscription = null;
  if (supported) {
    try {
      const registration = await swRegistrationPromise;
      if (registration) {
        subscription = await registration.pushManager.getSubscription();
      }
    } catch (error) {
      subscription = null;
    }
  }
  const savedHere = Boolean(
    savedEnabled &&
      subscription &&
      saved.endpoint === subscription.endpoint
  );
  const active = Boolean(savedHere && permission === "granted");
  // A live subscription that is not this browser's: the test
  // can be sent to that device from here, without activating
  // anything here (activating would steal the subscription).
  const savedElsewhere = savedEnabled && !savedHere;
  pushNotificationsActive = active;
  if (active) {
    statusEl.textContent =
      "Ativas neste telemóvel. Vais receber pedidos de aprovação, alertas, pedidos de amizade e mensagens na central de notificações, mesmo com a app fechada. Mensagens de amigos tocam diretamente, mesmo com o teu C_A OS desligado (podes desligar o push direto de amigos no Perfil); pedidos de amizade esperam pelo teu OS ou pela app.";
    disableButton.hidden = false;
    testButton.hidden = false;
  } else if (savedElsewhere) {
    // No disable button here: disabling would delete the
    // other device's subscription. Enable stays available
    // when this browser could take over, but only behind the
    // warning — moving notifications here is a real choice,
    // it just must never happen by accident while testing.
    testButton.hidden = false;
    if (!supported) {
      statusEl.textContent = isIos && !isStandalone
        ? "As notificações estão ativas noutro dispositivo (o teu telemóvel). Neste iPhone, só as podes ativar com a app instalada no ecrã principal (Partilhar → «Adicionar ao ecrã principal») — e isso substituiria as do outro dispositivo. Para só testares, envia a notificação de teste abaixo: vai para o telemóvel onde estão ativas."
        : "As notificações estão ativas noutro dispositivo (o teu telemóvel). Este navegador não suporta notificações push, por isso não as podes ativar aqui — mas podes enviar uma notificação de teste para o telemóvel com o botão abaixo.";
    } else if (permission === "denied") {
      statusEl.textContent =
        "As notificações estão ativas noutro dispositivo (o teu telemóvel) e bloqueadas neste navegador. Podes enviar uma notificação de teste para o telemóvel com o botão abaixo. Só desbloqueies e atives aqui se quiseres mesmo mudar as notificações para este dispositivo — isso substituiria as do telemóvel.";
    } else {
      statusEl.textContent =
        "As notificações estão ativas noutro dispositivo (o teu telemóvel), não neste. Podes enviar uma notificação de teste para lá com o botão abaixo, sem ativares nada aqui. Não carregues em «Ativar notificações» neste dispositivo a não ser que queiras mesmo mudar as notificações para aqui — isso substituiria as do telemóvel, que deixaria de as receber.";
      enableButton.hidden = false;
    }
  } else if (savedHere) {
    // The saved subscription is this browser's, but the
    // permission is not granted here (revoked or reset since
    // activation). The test still goes to the saved endpoint.
    statusEl.textContent =
      "As notificações estão guardadas para este navegador, mas não estão ativas aqui (a permissão não está concedida). Podes enviar a notificação de teste para a subscrição guardada, ou ativar outra vez aqui.";
    testButton.hidden = false;
    if (permission !== "denied") enableButton.hidden = false;
  } else if (!supported) {
    statusEl.textContent = isIos && !isStandalone
      ? "No iPhone, instala primeiro a app no ecrã principal (Partilhar → «Adicionar ao ecrã principal») e abre-a de lá para ativares as notificações."
      : "Este navegador não suporta notificações push. Os pedidos continuam a aparecer aqui no Shield quando abrires a app.";
  } else if (permission === "denied") {
    statusEl.textContent =
      "As notificações estão bloqueadas para esta app. Ativa-as nas definições do telemóvel ou do navegador e volta aqui.";
  } else {
    statusEl.textContent =
      "Ainda não estão ativas neste telemóvel. Ativa para receberes aprovações, alertas, pedidos de amizade e mensagens na central de notificações, mesmo com a app fechada.";
    enableButton.hidden = false;
  }
  void refreshFriendPushToggle();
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
    // Preserve the owner's direct-friend-push choice across
    // re-activation: absent means on, false stays off.
    let friendPush = true;
    try {
      const previous = await getDoc(
        doc(db, "users", currentUser.uid, "settings", "push")
      );
      if (previous.exists() && previous.data().friendPush === false) {
        friendPush = false;
      }
    } catch (error) {
      // First activation / rules not republished: default on.
    }
    await setDoc(doc(db, "users", currentUser.uid, "settings", "push"), {
      endpoint: subscription.endpoint,
      p256dh: subscriptionJson.keys.p256dh,
      auth: subscriptionJson.keys.auth,
      vapidPublicKey,
      vapidPrivateKey: privateJwk.d,
      enabled: true,
      friendPush,
      updatedAt: serverTimestamp(),
    });
    setNotificationsLocallyEnabled(true);
    statusEl.textContent =
      "Ativas neste telemóvel. Vais receber pedidos de aprovação, alertas, pedidos de amizade e mensagens na central de notificações, mesmo com a app fechada. Mensagens de amigos tocam diretamente, mesmo com o teu C_A OS desligado (podes desligar o push direto de amigos no Perfil); pedidos de amizade esperam pelo teu OS ou pela app.";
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

// Notification test (pedido do Miguel: "teste de notificação
// para quem quiser verificar"). Sends a real Web Push with
// the shared browser sender (../webpush.js) to the owner's
// own saved settings/push subscription — the same path the
// site uses for entry warnings, and the same cross-device
// path direct friend push uses. That subscription may live
// on another device (the phone) while this session is just a
// browser somewhere else: the test still goes to the phone,
// and nothing is activated here (activating here would
// replace the phone's subscription). The result is reported
// honestly: the push service accepting it is the real
// verification. The relay is tried first (server-side, no
// CORS), the direct browser send second. If neither is
// accepted and the subscription is this
// phone's, a local notification is shown instead and the
// copy says that only proves permission, not background
// push. For a remote test there is NO local fallback — a
// notification on the wrong device would prove nothing —
// the copy says the send was refused here and points at
// testing from the phone itself or via a friend's message.
// Rate-limited client-side (10s) so the button cannot spam
// the phone.
let lastNotificationTestAt = 0;

async function sendTestNotification() {
  const statusEl = $("notifications-test-status");
  const testButton = $("notifications-test");
  if (!currentUser) {
    statusEl.textContent =
      "Inicia sessão primeiro e depois faz o teste.";
    return;
  }
  const now = Date.now();
  if (now - lastNotificationTestAt < 10000) {
    statusEl.textContent =
      "Espera uns segundos antes de enviar outro teste.";
    return;
  }
  testButton.disabled = true;
  statusEl.textContent = "A enviar a notificação de teste…";
  const title = "Notificação de teste — C_A Shield";
  const body =
    "Se estás a ver isto na central de notificações, está tudo a funcionar.";
  let attempted = false;
  let remote = false;
  try {
    const snapshot = await getDoc(
      doc(db, "users", currentUser.uid, "settings", "push")
    );
    const saved = snapshot.exists() ? snapshot.data() : null;
    if (!saved || saved.enabled !== true || !saved.endpoint) {
      statusEl.textContent =
        "Ainda não há notificações ativas em nenhum dispositivo. Ativa-as no telemóvel e depois faz o teste.";
      return;
    }
    // Remote unless the saved subscription is this browser's
    // own live one. Computed here, not read from the card
    // state, so a stale card can never mislabel the test.
    let subscription = null;
    if (pushSupported()) {
      try {
        const registration = await swRegistrationPromise;
        if (registration) {
          subscription =
            await registration.pushManager.getSubscription();
        }
      } catch (error) {
        subscription = null;
      }
    }
    remote = !(
      subscription && saved.endpoint === subscription.endpoint
    );
    attempted = true;
    lastNotificationTestAt = now;
    const payload = {
      title,
      body,
      tag: "notification-test",
      url: "./#shield",
    };
    // Relay first (the direct browser POST is refused by CORS
    // at Apple — that refusal is exactly what this test hit
    // live), direct browser send as fallback, honest copy if
    // neither is accepted. The owner testing their own phone
    // is not blocked by their own friendPush toggle: the rules
    // let the owner read settings/push, and the worker knows
    // the caller is the owner.
    const relay = await pushViaRelay(currentUser.uid, payload);
    const status =
      relay && relay.state === "accepted"
        ? 201
        : await sendWebPush(saved, payload);
    if (status >= 200 && status < 300) {
      statusEl.textContent = remote
        ? "Teste enviado para o telemóvel onde as notificações estão ativas e aceite pelo serviço de notificações. Confirma na central de notificações desse telemóvel — é essa a verificação a sério."
        : "Teste enviado e aceite pelo serviço de notificações. Fecha a app e confirma na central de notificações do telemóvel — é essa a verificação a sério.";
    } else {
      throw new Error("serviço recusou: " + status);
    }
  } catch (error) {
    if (!attempted) {
      // Reading the saved subscription failed: nothing was
      // sent anywhere, and no fallback can change that.
      statusEl.textContent =
        "Não foi possível enviar o teste. Verifica a ligação e tenta outra vez.";
      return;
    }
    if (remote) {
      // Browser push-send refused (CORS is the usual
      // suspect) on a remote test: do NOT show a local
      // notification on this device — it would land on the
      // wrong screen and prove nothing about the phone.
      statusEl.textContent =
        "Nem o relay nem o envio direto conseguiram entregar o teste ao telemóvel — e não mostrei nenhuma notificação aqui, porque isso não provaria nada. Testa a partir do próprio telemóvel (Shield → «Enviar notificação de teste») ou pede a um amigo que te envie uma mensagem.";
      return;
    }
    // This phone's own subscription: fall back to a local
    // notification and say plainly what it does and does
    // not prove.
    let shown = false;
    try {
      const registration = await swRegistrationPromise;
      if (registration && registration.showNotification) {
        await registration.showNotification(title, {
          body,
          tag: "notification-test",
          icon: "icons/icon-192.png",
          badge: "icons/icon-192.png",
          data: { url: "./#shield" },
        });
        shown = true;
      }
    } catch (ignored) {
      shown = false;
    }
    statusEl.textContent = shown
      ? "Nem o relay nem o envio direto entregaram o teste, por isso mostrei uma notificação local. Isto só prova a permissão, não o push com a app fechada. Para verificares a sério, fecha a app e espera um pedido real, ou vê a central de notificações."
      : "Não foi possível enviar o teste. Verifica a permissão de notificações e a ligação, e tenta outra vez.";
  } finally {
    if (attempted) {
      setTimeout(() => {
        testButton.disabled = false;
      }, 10000);
    } else {
      testButton.disabled = false;
    }
  }
}

$("notifications-test").addEventListener("click", () => {
  void sendTestNotification();
});

// ---------- Dispositivos web (navegadores) ----------
//
// Browsers registered at site sign-in
// (users/{uid}/webDevices/{deviceId}), managed here alongside
// OS devices: revoke/un-revoke, trust, rename, remove. A
// revoked browser is refused at site sign-in; a trusted one
// skips the approval wait. The app itself is not gated — it
// is where approvals are decided.
function renderWebDevices(snapshot) {
  const listEl = $("web-devices-list");
  const statusEl = $("web-devices-status");
  if (!listEl || !statusEl) return;
  listEl.innerHTML = "";
  const entries = snapshot.docs.map((entryDoc) => ({
    id: entryDoc.id,
    ...entryDoc.data(),
  }));
  statusEl.textContent = entries.length
    ? `${entries.length} navegador(es) registado(s).`
    : "Ainda não há navegadores registados. Entra no site e o navegador aparece aqui.";
  for (const entry of entries) {
    const item = el("li");
    const marks = [];
    if (entry.trusted) marks.push("de confiança");
    if (entry.revoked) marks.push("revogado");
    item.append(
      el(
        "p",
        "row-name",
        `${entry.name || "Navegador"}${marks.length ? ` (${marks.join(", ")})` : ""}`
      ),
      el(
        "p",
        "muted small",
        `Navegador · visto pela última vez ${formatDate(entry.lastSeenAt)}`
      )
    );
    const actions = el("div", "row-actions");
    actions.append(
      button(
        entry.revoked ? "Des-revogar" : "Revogar",
        "button",
        () =>
          void updateWebDevice(
            entry.id,
            entry.revoked
              ? { revoked: false }
              : { revoked: true, trusted: false }
          )
      ),
      button(
        entry.trusted ? "Deixar de confiar" : "Confiar",
        "button",
        () => void updateWebDevice(entry.id, { trusted: !entry.trusted })
      ),
      button("Renomear", "button", () => {
        const name = window.prompt(
          "Nome deste navegador:",
          entry.name || ""
        );
        if (name && name.trim()) {
          void updateWebDevice(entry.id, {
            name: name.trim().slice(0, 60),
          });
        }
      }),
      button("Remover", "button", () => void removeWebDevice(entry.id))
    );
    item.append(actions);
    listEl.append(item);
  }
}

async function updateWebDevice(deviceId, patch) {
  if (!currentUser) return;
  try {
    await updateDoc(
      doc(db, "users", currentUser.uid, "webDevices", deviceId),
      patch
    );
  } catch (error) {
    $("web-devices-status").textContent =
      "Não foi possível guardar a alteração. Tenta novamente.";
  }
}

async function removeWebDevice(deviceId) {
  if (!currentUser) return;
  try {
    await deleteDoc(
      doc(db, "users", currentUser.uid, "webDevices", deviceId)
    );
  } catch (error) {
    $("web-devices-status").textContent =
      "Não foi possível remover o navegador. Tenta novamente.";
  }
}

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
      query(collection(db, "users", user.uid, "remoteCommands"), orderBy("createdAt", "desc"), limit(20)),
      (snapshot) => { remoteCommands = snapshot.docs.map((d) => ({ id: d.id, ...d.data() })); renderRemoteControl(); },
      () => { remoteCommands = []; }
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
    ),
    onSnapshot(
      query(
        collection(db, "users", user.uid, "webDevices"),
        orderBy("lastSeenAt", "desc"),
        limit(20)
      ),
      renderWebDevices,
      () => {
        $("web-devices-status").textContent =
          "Não foi possível carregar os dispositivos web.";
      }
    ),
    onSnapshot(
      query(
        collection(db, "users", user.uid, "notifications"),
        orderBy("createdAt", "desc"),
        limit(20)
      ),
      renderFriendNotifications,
      () => {
        $("friend-notifications-status").textContent =
          "Não foi possível carregar as notificações de amigos e mensagens.";
      }
    )
  );
  if (isAdminUser(user)) {
    unsubscribers.push(onSnapshot(
      query(collection(db, "users", user.uid, "autobuildMessages"), orderBy("createdAt", "desc"), limit(20)),
      (snap) => {
        const msgs = snap.docs.map((d) => ({ id: d.id, ...d.data() }));
        autobuildPendingCount = msgs.filter((m) => m.kind === "autorizacao" && (!m.status || m.status === "pendente")).length;
        updateMessagesBadge();
        if (seenAutobuildIds === null) { seenAutobuildIds = new Set(msgs.map((m) => m.id)); return; }
        for (const m of msgs) {
          if (seenAutobuildIds.has(m.id)) continue;
          seenAutobuildIds.add(m.id);
          announceArrival("AutoBuild" + (m.kind === "autorizacao" ? " pede autorização" : ""), String(m.text || "").slice(0, 120), "autobuild-" + m.id, "mensagens");
        }
      },
      () => {}
    ));
  }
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
    freshPasswordSignIn = true;
  } catch (error) {
    errorEl.textContent = authErrorMessage(error);
    errorEl.hidden = false;
  } finally {
    signinButton.disabled = false;
    signinButton.textContent = "Entrar";
  }
});

window.__caoAppReady = true;

$("signout-button").addEventListener("click", async () => {
  stopPresence(true);
  await signOut(auth);
});

onAuthStateChanged(auth, async (user) => {
  currentUser = user;
  $("auth-screen").hidden = Boolean(user);
  $("app-shell").hidden = !user;
  if (!user) {
    cleanupSessionLockRequest();
    sessionLocked = false;
    currentAuthMode = "password";
    $("session-lock").hidden = true;
    updateAdminTerminalVisibility(null);
    stopPresence(false);
    stopPresenceListeners();
    directoryEntries = [];
    directoryLoaded = false;
    paixelHistory = [];
    stopWatchers();
    stopGroupWatchers();
    stopGameListeners();
    stopConversationListeners();
    closeThread();
    lastReadByConversation = {};
    $("messages-thread-view").hidden = true;
    $("group-create-view").hidden = true;
    $("messages-list-view").hidden = false;
    devices = [];
    friendships = [];
    linkedAccounts = { usc: null, pixlet: null };
    premiumGrant = null;
    userProfile = null;
    pendingInstalls = {};
    installedApps = {};
    remoteCommands = [];
    friendProfiles.clear();
    pixProfilesByUid = new Map();
    myPixProfile = null;
    pixLink = { ...pixLink, linked: false, blocked: [], loaded: false };
    seenApprovalIds = null;
    seenAlertIds = null;
    seenNotificationSignatures = null;
    unreadNotificationEntries = [];
    pendingApprovalCount = 0;
    securityAlertCount = 0;
    messageNotificationCount = 0;
    pushNotificationsActive = false;
    hideAlertBanner();
    updateShieldBadge();
    applyAccent();
    contaGestao.setUser(null);
    void designerArea.setUser(null);
    void comunidadeArea.setUser(null);
    adminZone.setUser(null);
    return;
  }
  // Reveal the Terminal tab for the admin session (this call
  // was missing, so the tab never appeared) before landing.
  updateAdminTerminalVisibility(user);
  contaGestao.setUser(user);
  void designerArea.setUser(user, userProfile?.nick || "");
  void comunidadeArea.setUser(user, userProfile?.nick || "");
  adminZone.setUser(user);
  // A tapped notification lands on its tab (#shield for
  // approvals and alerts; #amigos for friend requests;
  // #mensagens for friend messages); anything else starts
  // at Início as before.
  switchTab(
    location.hash === "#shield"
      ? "shield"
      : location.hash === "#amigos"
        ? "amigos"
        : location.hash === "#mensagens"
          ? "mensagens"
          : location.hash === "#terminal"
            ? "terminal"
            : location.hash === "#jogo"
              ? "jogo"
              : "inicio"
  );
  loadLastRead();
  renderApps();
  startPresence();
  startWatchers(user);
  startGroupWatchers();
  syncConversationListeners();
  renderConversations();
  await Promise.all([
    loadProfile(),
    refreshPremiumGrant(),
    loadPreferences(),
  ]);
  renderProfile();
  applyAccent();
  void syncDirectory();
  void loadAccessLog();
  void loadLoginApprovalSetting();
  void refreshNotificationsCard();
  void loadPixUnify();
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
  // Tapping a notification focuses this window and asks for
  // its tab (see notificationclick in sw.js).
  navigator.serviceWorker.addEventListener("message", (event) => {
    if (!event.data) return;
    if (event.data.type === "open-tab") {
      hideAlertBanner();
      switchTab(
        ["amigos", "mensagens", "shield"].includes(event.data.tab)
          ? event.data.tab
          : "shield"
      );
    } else if (event.data.type === "open-shield") {
      hideAlertBanner();
      switchTab("shield");
    }
  });
}

window.addEventListener("hashchange", () => {
  if (!currentUser) return;
  if (location.hash === "#shield") switchTab("shield");
  if (location.hash === "#amigos") switchTab("amigos");
  if (location.hash === "#mensagens") switchTab("mensagens");
  if (location.hash === "#terminal") switchTab("terminal");
  if (location.hash === "#jogo") switchTab("jogo");
});

// ---------- Batch C: tema, idioma e jogo do galo ----------
//
// Theme + language live in users/{uid}/settings/preferences
// ({language, theme, updatedAt} — the shape the pasted rules
// already validate), shared with the site and the OS. The
// inline script in index.html applies the localStorage cache
// before first paint; loadPreferences() then reconciles with
// the account after sign-in, and the Perfil selectors write
// back. "auto" follows prefers-color-scheme live.

const THEME_CACHE_KEY = "cao-app-theme";
const LANGUAGE_CACHE_KEY = "cao-app-language";
const darkSchemeQuery = window.matchMedia("(prefers-color-scheme: dark)");

function applyThemePreference(preference) {
  currentThemePreference = normalizeTheme(preference);
  const resolved = resolveTheme(
    currentThemePreference,
    darkSchemeQuery.matches
  );
  document.documentElement.dataset.theme = resolved;
  document.documentElement.dataset.themePreference =
    currentThemePreference;
  const meta = $("theme-color");
  if (meta) {
    meta.setAttribute(
      "content",
      resolved === "light" ? "#f4f5f7" : "#0d0f14"
    );
  }
  const select = $("theme-select");
  if (select) select.value = currentThemePreference;
  try {
    localStorage.setItem(THEME_CACHE_KEY, currentThemePreference);
  } catch (error) {
    // Cache is best-effort; the account preference still saves.
  }
}

function applyLanguagePreference(language, options) {
  currentLanguage = normalizeAppLanguage(language);
  applyAppLanguage(currentLanguage);
  const select = $("language-select");
  if (select) select.value = currentLanguage;
  // Only a manual choice writes the shared cache key; the
  // detected locale and the account preference must not turn
  // into a fake manual choice (manual > account > locale).
  if (!options || options.cache !== false) {
    try {
      localStorage.setItem(LANGUAGE_CACHE_KEY, currentLanguage);
    } catch (error) {
      // Cache is best-effort; the account preference still saves.
    }
  }
  if (currentUser) {
    // Dates, relative times and presence labels are rendered
    // strings: re-render the lists that carry them.
    contaGestao.refresh();
    renderHome();
    renderFriendships();
    renderConversations();
    renderApps();
    renderGame();
    if (openConversation) updateThreadHeader();
    void loadAccessLog();
  }
}

async function loadPreferences() {
  if (!currentUser) return;
  try {
    const snapshot = await getDoc(
      doc(db, "users", currentUser.uid, "settings", "preferences")
    );
    const data = snapshot.exists() ? snapshot.data() : {};
    applyThemePreference(data.theme);
    // A manual PT/EN choice on this device wins over the account.
    if (window.CAO_LANG_SOURCE !== "saved") {
      applyLanguagePreference(data.language, { cache: false });
      if (typeof window.caoApplyLanguage === "function") {
        window.caoApplyLanguage(currentLanguage);
      }
    }
  } catch (error) {
    // Offline / rules not published: keep the cached surface
    // preference and never block sign-in.
  }
}

async function savePreferences() {
  if (!currentUser) return;
  const statusEl = $("preferences-status");
  try {
    await setDoc(
      doc(db, "users", currentUser.uid, "settings", "preferences"),
      {
        language: currentLanguage,
        theme: currentThemePreference,
        updatedAt: serverTimestamp(),
      }
    );
    if (statusEl) statusEl.textContent = "Preferências guardadas.";
  } catch (error) {
    if (statusEl) {
      statusEl.textContent =
        "Não foi possível guardar as preferências. Tenta novamente.";
    }
  }
}

$("theme-select").addEventListener("change", (event) => {
  applyThemePreference(event.target.value);
  void savePreferences();
});
$("language-select").addEventListener("change", (event) => {
  applyLanguagePreference(event.target.value);
  if (typeof window.caoSetLanguage === "function") {
    window.caoSetLanguage(currentLanguage);
  }
  void savePreferences();
});
// Nav/auth PT/EN selector (cao-lang.js, visible without an
// account): manual local choice; it does not rewrite the account
// preference by itself.
document.addEventListener("cao-language", (event) => {
  const lang = event.detail && event.detail.lang;
  if (lang && lang !== currentLanguage) applyLanguagePreference(lang);
});
darkSchemeQuery.addEventListener("change", () => {
  if (currentThemePreference === "auto") {
    applyThemePreference("auto");
  }
});

// Detected language first: cao-lang.js already decided before
// paint (manual choice, else browser locale — non-pt browsers
// land in English). The account preference reconciles after
// sign-in only when there is no manual choice.
try {
  applyThemePreference(localStorage.getItem(THEME_CACHE_KEY));
  applyLanguagePreference(
    window.CAO_LANG || localStorage.getItem(LANGUAGE_CACHE_KEY),
    { cache: false }
  );
} catch (error) {
  applyThemePreference("auto");
  applyLanguagePreference(window.CAO_LANG || "pt", { cache: false });
}

// ---------- Jogo do galo multijogador ----------
//
// Sessions are the OS terminal's own: games/tictactoe/{code}
// (multiplayer.py). Host is X and moves first; the board is a
// 9-char string; statuses waiting/playing/finished. App-created
// sessions omit emails and carry hostName/hostNick (guest* on
// join) — the optional fields the pasted RTDB rules allow — so
// a game created here joins from `multiplayer join <código>`
// and a terminal game joins here. Writes preserve every field
// already on the session (including terminal-written emails);
// only the transition fields change, exactly as the rules
// demand. A finished session cannot restart (rules), so a
// rematch is a brand-new session/code.

const GAME_SESSION_FIELDS = [
  "host",
  "hostEmail",
  "hostName",
  "hostNick",
  "guest",
  "guestEmail",
  "guestName",
  "guestNick",
  "board",
  "turn",
  "status",
  "winner",
  "createdAt",
  "updatedAt",
];

function gameStatus(message) {
  const statusEl = $("game-status");
  if (statusEl) statusEl.textContent = message;
}

function readRtdbOnce(path) {
  return new Promise((resolve, reject) => {
    onValue(
      rtdbRef(rtdb, path),
      (snapshot) => resolve(snapshot.val()),
      (error) => reject(error),
      { onlyOnce: true }
    );
  });
}

function preservedSessionWrite(raw, patch) {
  const write = {};
  for (const field of GAME_SESSION_FIELDS) {
    if (raw && raw[field] !== undefined) write[field] = raw[field];
  }
  return { ...write, ...patch };
}

function ownGameName() {
  const name =
    (userProfile && userProfile.displayName) || displayName() || "";
  return String(name).slice(0, 30);
}

function ownGameNick() {
  return userProfile && isValidNick(userProfile.nick)
    ? userProfile.nick
    : "";
}

function newGameCode() {
  const alphabet =
    "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnpqrstuvwxyz23456789";
  const bytes = new Uint8Array(8);
  crypto.getRandomValues(bytes);
  return [...bytes].map((byte) => alphabet[byte % alphabet.length]).join("");
}

async function createGame() {
  if (!currentUser) return null;
  for (let attempt = 0; attempt < 5; attempt += 1) {
    const code = newGameCode();
    const existing = await readRtdbOnce(`games/tictactoe/${code}`);
    if (existing) continue;
    const now = new Date().toISOString();
    await rtdbSet(rtdbRef(rtdb, `games/tictactoe/${code}`), {
      host: currentUser.uid,
      hostName: ownGameName(),
      hostNick: ownGameNick(),
      guest: "",
      guestName: "",
      guestNick: "",
      board: TIC_TAC_TOE_EMPTY_BOARD,
      turn: "X",
      status: "waiting",
      winner: "",
      createdAt: now,
      updatedAt: now,
    });
    return code;
  }
  return null;
}

const LAST_GAME_KEY = "cao-last-game-code";

function rememberGame(code) {
  try {
    if (code) window.localStorage.setItem(LAST_GAME_KEY, code);
    else window.localStorage.removeItem(LAST_GAME_KEY);
  } catch (error) {
    // Private mode: the game still works, it just is not
    // restored after a reload.
  }
}

// Reopen the game this device last had open (reload / app
// restart used to drop the board with no way back except the
// waiting list). Only when nothing is open yet.
function restoreLastGame() {
  if (gameSession || gameUnsubscribe || !currentUser) return;
  let code = "";
  try {
    code = window.localStorage.getItem(LAST_GAME_KEY) || "";
  } catch (error) {
    code = "";
  }
  if (isValidTicTacToeCode(code)) openGame(code);
}

function openGame(code) {
  rememberGame(code);
  if (gameUnsubscribe) gameUnsubscribe();
  gameSession = null;
  renderGame();
  gameUnsubscribe = onValue(
    rtdbRef(rtdb, `games/tictactoe/${code}`),
    (snapshot) => {
      gameSession = parseTicTacToeSession(snapshot.val(), code);
      if (!gameSession) {
        rememberGame("");
        gameStatus("Não encontrei nenhum jogo com esse código.");
      } else {
        // A live board clears any stale error above it.
        gameStatus("");
      }
      renderGame();
    },
    () => {
      // Let the next entry retry instead of pinning the error
      // for the whole session.
      gameUnsubscribe = null;
      gameStatus(
        "Não foi possível entrar no jogo. Verifica a ligação e se as regras da Realtime Database já foram publicadas."
      );
    }
  );
}

async function joinGame(code) {
  if (!currentUser) return;
  const clean = String(code || "").trim();
  if (!isValidTicTacToeCode(clean)) {
    gameStatus("Esse código não parece válido.");
    return;
  }
  try {
    const raw = await readRtdbOnce(`games/tictactoe/${clean}`);
    const session = parseTicTacToeSession(raw, clean);
    if (!session) {
      gameStatus("Não encontrei nenhum jogo com esse código.");
      return;
    }
    if (ticTacToeMarkFor(session, currentUser.uid)) {
      openGame(clean);
      if (session.status === "waiting") {
        gameStatus(
          "Este jogo é teu: partilha o código com um amigo. " +
            "É preciso outra conta para entrar — a mesma conta " +
            "noutro aparelho não conta como adversário."
        );
      }
      return;
    }
    if (session.status === "finished") {
      gameStatus(
        "Esse jogo já terminou. Cria um novo ou pede uma revanche."
      );
      return;
    }
    if (session.status !== "waiting" || session.guest) {
      gameStatus("Esse jogo já tem dois jogadores.");
      return;
    }
    await rtdbSet(
      rtdbRef(rtdb, `games/tictactoe/${clean}`),
      preservedSessionWrite(raw, {
        guest: currentUser.uid,
        guestName: ownGameName(),
        guestNick: ownGameNick(),
        status: "playing",
        updatedAt: new Date().toISOString(),
      })
    );
    openGame(clean);
    gameStatus("");
  } catch (error) {
    gameStatus(
      "Não foi possível entrar no jogo. Verifica a ligação e se as regras da Realtime Database já foram publicadas."
    );
  }
}

async function playGameCell(cell) {
  if (!currentUser || !gameSession) return;
  const session = gameSession;
  const mark = ticTacToeMarkFor(session, currentUser.uid);
  if (!mark || session.status !== "playing" || session.turn !== mark) {
    return;
  }
  const board = applyTicTacToeMove(session.board, cell, mark);
  if (!board) return;
  const winner = ticTacToeWinner(board);
  try {
    const raw = await readRtdbOnce(`games/tictactoe/${session.code}`);
    const fresh = parseTicTacToeSession(raw, session.code);
    if (
      !fresh ||
      fresh.status !== "playing" ||
      fresh.turn !== mark ||
      fresh.board !== session.board
    ) {
      return;
    }
    await rtdbSet(
      rtdbRef(rtdb, `games/tictactoe/${session.code}`),
      preservedSessionWrite(raw, {
        board,
        turn: mark === "X" ? "O" : "X",
        status: winner ? "finished" : "playing",
        winner: winner || "",
        updatedAt: new Date().toISOString(),
      })
    );
  } catch (error) {
    gameStatus(
      "Não foi possível jogar. Verifica a ligação e tenta outra vez."
    );
  }
}

function closeGame() {
  if (gameUnsubscribe) gameUnsubscribe();
  gameUnsubscribe = null;
  gameSession = null;
  rememberGame("");
  renderGame();
}

async function leaveGame() {
  if (!currentUser || !gameSession) return;
  const session = gameSession;
  const mark = ticTacToeMarkFor(session, currentUser.uid);
  if (!mark || session.status === "finished") {
    closeGame();
    gameStatus("Saíste do jogo.");
    return;
  }
  try {
    const raw = await readRtdbOnce(`games/tictactoe/${session.code}`);
    await rtdbSet(
      rtdbRef(rtdb, `games/tictactoe/${session.code}`),
      preservedSessionWrite(raw, {
        status: "finished",
        winner: "",
        updatedAt: new Date().toISOString(),
      })
    );
    closeGame();
    gameStatus("Saíste do jogo.");
  } catch (error) {
    gameStatus("Não foi possível sair do jogo. Tenta novamente.");
  }
}

function gameInviteText(code) {
  // Short on purpose: the notification preview truncates at
  // 80 chars and the code must survive it.
  return currentLanguage === "en"
    ? `Tic-tac-toe — code ${code}. Join in the app or: multiplayer join ${code}`
    : `Jogo do galo — código ${code}. Entra na app ou: multiplayer join ${code}`;
}

async function sendGameInvite(friendUid, code) {
  const text = gameInviteText(code);
  const conversation = {
    kind: "dm",
    friendUid,
    groupId: null,
    key: friendUid,
  };
  await rtdbPush(rtdbRef(rtdb, conversationPath(conversation)), {
    from: currentUser.uid,
    text,
    createdAt: new Date().toISOString(),
  });
  void leaveMessageNotification(friendUid, text);
}

async function rematchGame() {
  if (!currentUser || !gameSession) return;
  const opponentUid =
    gameSession.host === currentUser.uid
      ? gameSession.guest
      : gameSession.host;
  try {
    const code = await createGame();
    if (!code) throw new Error("no code");
    openGame(code);
    gameStatus("");
    if (opponentUid && acceptedFriendUids().includes(opponentUid)) {
      try {
        await sendGameInvite(opponentUid, code);
        gameStatus("Convite enviado por mensagem direta.");
      } catch (error) {
        // The new game stands; only the invite DM failed.
      }
    }
  } catch (error) {
    gameStatus(
      "Não foi possível criar o jogo. Verifica a ligação e se as regras da Realtime Database já foram publicadas."
    );
  }
}

function renderGamePlayer(elementId, session, mark) {
  const box = $(elementId);
  if (!box) return;
  box.innerHTML = "";
  const uid = mark === "X" ? session.host : session.guest;
  const name =
    (mark === "X" ? session.hostName : session.guestName) || "";
  const nick =
    (mark === "X" ? session.hostNick : session.guestNick) || "";
  box.classList.toggle(
    "active",
    session.status === "playing" && session.turn === mark
  );
  box.append(el("span", "game-mark", mark));
  if (!uid) {
    box.append(el("span", "game-player-name muted", "À espera…"));
    return;
  }
  const fallback =
    name || (isValidNick(nick) ? "@" + nick : uid.slice(0, 12) + "…");
  const avatar = personAvatar(
    uid === currentUser.uid ? userProfile : friendProfiles.get(uid),
    fallback,
    "avatar avatar-small"
  );
  box.append(avatar);
  const label =
    fallback +
    (name && isValidNick(nick) ? " (@" + nick + ")" : "");
  box.append(el("span", "game-player-name", label));
  if (uid !== currentUser.uid && !friendProfiles.has(uid)) {
    void loadProfileCached(uid).then(() => renderGame());
  }
}

function renderGame() {
  const card = $("game-board-card");
  if (!card) return;
  const session = gameSession;
  card.hidden = !session;
  if (!session || !currentUser) return;
  renderGamePlayer("game-player-x", session, "X");
  renderGamePlayer("game-player-o", session, "O");
  $("game-code").textContent = session.code;
  const myMark = ticTacToeMarkFor(session, currentUser.uid);
  const turnEl = $("game-turn");
  if (session.status === "waiting") {
    turnEl.textContent =
      "À espera de um adversário… Partilha o código com um " +
      "amigo (precisa de outra conta).";
  } else if (session.status === "playing") {
    turnEl.textContent =
      session.turn === myMark
        ? "A tua vez"
        : "À espera que o adversário jogue…";
  } else if (session.winner === "draw") {
    turnEl.textContent = "Empate!";
  } else if (session.winner && session.winner === myMark) {
    turnEl.textContent = "Ganhaste!";
  } else if (session.winner) {
    turnEl.textContent = "Perdeste.";
  } else {
    turnEl.textContent = "Jogo terminado.";
  }
  const winning = ticTacToeWinningLine(session.board) || [];
  const boardEl = $("game-board");
  boardEl.innerHTML = "";
  for (let index = 0; index < 9; index += 1) {
    const mark = session.board[index];
    const playable =
      session.status === "playing" &&
      session.turn === myMark &&
      mark === " ";
    const cell = button(
      mark === " " ? "" : mark,
      "game-cell" +
        (mark === "X" ? " mark-x" : mark === "O" ? " mark-o" : "") +
        (playable ? " playable" : "") +
        (winning.includes(index) ? " winning" : ""),
      () => void playGameCell(index + 1)
    );
    cell.disabled = !playable;
    cell.setAttribute("role", "gridcell");
    boardEl.append(cell);
  }
  $("game-rematch").hidden = !(
    session.status === "finished" && myMark
  );
  $("game-invite").hidden = session.status === "finished";
  $("game-copy").hidden = session.status === "finished";
}

function renderOpenGames() {
  const listEl = $("game-open-list");
  const statusEl = $("game-open-status");
  if (!listEl || !currentUser) return;
  listEl.innerHTML = "";
  const dayAgo = Date.now() - 24 * 60 * 60 * 1000;
  const visible = openGames.filter((session) => {
    if (ticTacToeMarkFor(session, currentUser.uid)) return true;
    if (session.status !== "waiting") return false;
    // Abandoned waiting games used to list forever; joining
    // one starts a game against someone who never moves.
    const created = Date.parse(session.createdAt);
    return Number.isNaN(created) || created >= dayAgo;
  });
  statusEl.textContent =
    visible.length === 0
      ? "Sem jogos à espera. Cria o primeiro!"
      : "";
  for (const session of visible) {
    const mine = ticTacToeMarkFor(session, currentUser.uid);
    const hostLabel =
      session.hostName ||
      (isValidNick(session.hostNick)
        ? "@" + session.hostNick
        : session.host.slice(0, 12) + "…");
    const item = el("li");
    const head = el("div", "row-head");
    head.append(
      el(
        "span",
        "game-open-title",
        (mine ? "O teu jogo" : hostLabel) + " · " + session.code
      )
    );
    item.append(head);
    const actions = el("div", "row-actions");
    actions.append(
      button(
        mine ? "Abrir jogo" : "Entrar neste jogo",
        "button button-primary",
        () => void joinGame(session.code)
      )
    );
    item.append(actions);
    listEl.append(item);
  }
}

function startOpenGamesListener() {
  if (openGamesUnsubscribe || !currentUser) return;
  const openQuery = rtdbQuery(
    rtdbRef(rtdb, "games/tictactoe"),
    orderByKey(),
    // By key, not recency (no index in the pasted rules), so
    // take a wide window: finished games consume slots and a
    // fresh waiting game must not fall outside it.
    rtdbLimitToLast(200)
  );
  openGamesUnsubscribe = onValue(
    openQuery,
    (snapshot) => {
      const value = snapshot.val() || {};
      openGames = Object.entries(value)
        .map(([code, data]) => parseTicTacToeSession(data, code))
        .filter(Boolean)
        .filter((session) => session.status !== "finished")
        .sort((a, b) =>
          String(b.createdAt).localeCompare(String(a.createdAt))
        );
      renderOpenGames();
    },
    () => {
      openGamesUnsubscribe = null;
      const statusEl = $("game-open-status");
      if (statusEl) {
        statusEl.textContent =
          "Não foi possível carregar os jogos à espera.";
      }
    }
  );
}

function stopGameListeners() {
  if (gameUnsubscribe) gameUnsubscribe();
  if (openGamesUnsubscribe) openGamesUnsubscribe();
  gameUnsubscribe = null;
  openGamesUnsubscribe = null;
  gameSession = null;
  openGames = [];
}

let gameCreateBusy = false;
$("game-create").addEventListener("click", async () => {
  if (gameCreateBusy) return;
  gameCreateBusy = true;
  $("game-create").disabled = true;
  gameStatus("A criar o jogo…");
  try {
    const code = await createGame();
    if (!code) throw new Error("no code");
    openGame(code);
    gameStatus("");
  } catch (error) {
    gameStatus(
      "Não foi possível criar o jogo. Verifica a ligação e se as regras da Realtime Database já foram publicadas."
    );
  } finally {
    gameCreateBusy = false;
    $("game-create").disabled = false;
  }
});
$("game-join-form").addEventListener("submit", (event) => {
  event.preventDefault();
  void joinGame($("game-join-code").value);
});
$("game-copy").addEventListener("click", async () => {
  if (!gameSession) return;
  try {
    await navigator.clipboard.writeText(gameSession.code);
    gameStatus(
      "Código copiado. Partilha-o com um amigo — ou entra no terminal do C_A OS com multiplayer join."
    );
  } catch (error) {
    gameStatus(
      "Não foi possível copiar — seleciona o código e copia manualmente."
    );
  }
});
$("game-invite").addEventListener("click", () => {
  const box = $("game-invite-box");
  const select = $("game-invite-friend");
  const friends = acceptedFriendUids();
  select.innerHTML = "";
  for (const uid of friends) {
    const option = document.createElement("option");
    option.value = uid;
    option.textContent = friendLabel(uid);
    select.append(option);
  }
  box.hidden = !box.hidden;
  if (friends.length === 0) {
    gameStatus(
      "Sem amigos para convidar. Adiciona amigos pelo @nick no separador Amigos."
    );
  }
});
$("game-invite-send").addEventListener("click", async () => {
  const friendUid = $("game-invite-friend").value;
  if (!gameSession || !friendUid) {
    gameStatus("Escolhe um amigo para convidar.");
    return;
  }
  try {
    await sendGameInvite(friendUid, gameSession.code);
    $("game-invite-box").hidden = true;
    gameStatus("Convite enviado por mensagem direta.");
  } catch (error) {
    gameStatus(
      "Não foi possível enviar o convite. Copia o código e partilha-o tu."
    );
  }
});
$("game-rematch").addEventListener("click", () => void rematchGame());
$("game-leave").addEventListener("click", () => void leaveGame());
