// Área «Comunidade» da app C_A OS: a jogar agora (RTDB
// playingNow, opt-in), mural de desejos 2027 (Firestore
// wishes2027, 1/dia, reações), salas Pomodoro partilhadas
// (RTDB pomodoroRooms, código de 6), votação Designer
// (Firestore designShowcase — só o Miguel/admin publica na
// montra e fecha; designer não ganha poderes aqui), enquete
// semanal (Firestore polls) e badges (Firestore badges/{uid}).
// Padrão do designer.js: init*(host, ctx) -> { setUser },
// PT/EN por ctx.getLanguage(), texto sempre com textContent,
// erros visíveis e honestos — as coleções/nós novos só
// funcionam quando o Miguel colar as regras novas; até lá
// cada secção mostra o erro em vez de falhar em silêncio.
// ctx = { db, rtdb,
//   fs: { doc, collection, getDoc, getDocs, setDoc, addDoc,
//         updateDoc, deleteDoc, query, where, orderBy, limit,
//         serverTimestamp, onSnapshot },
//   rt: { ref, set, remove, onValue, onDisconnect,
//         serverTimestamp },
//   adminUid, getLanguage }
// Sem rt.update no ctx: escritas RTDB parciais fazem-se com
// set() no caminho do campo (ex.: pomodoroRooms/{code}/state).

export const BADGE_IDS = [
  "first-visit", "playing", "wish",
  "pomodoro", "design-vote", "poll-vote",
];

const WISH_MIN = 3;
const WISH_MAX = 280;
const REACTION_READ_LIMIT = 200;
const VOTE_READ_LIMIT = 500;
const PLAYING_HEARTBEAT_MS = 30000;
const BREAK_MIN = 5;
const DESIGN_CATEGORIES = [
  "tema", "wallpaper", "icones", "dock", "bloqueio",
  "launcher", "site-app", "outro",
];

// ---------- Helpers puros (testáveis sem Firebase) ----------

// Desejo válido: 3 a 280 caracteres depois de aparar espaços.
export function validWishText(text) {
  const value = String(text == null ? "" : text).trim();
  return value.length >= WISH_MIN && value.length <= WISH_MAX;
}

// Id do documento do desejo do dia: {uid}_YYYY-MM-DD. Aceita
// Date (usa a data local de quem escreve) ou string já
// formatada; outra coisa devolve só o uid com sufixo vazio
// para o chamador validar antes de gravar.
export function wishDocId(uid, date) {
  let stamp = "";
  if (date instanceof Date && !Number.isNaN(date.getTime())) {
    const pad = (n) => String(n).padStart(2, "0");
    stamp = date.getFullYear() + "-" + pad(date.getMonth() + 1) +
      "-" + pad(date.getDate());
  } else if (typeof date === "string" &&
             /^\d{4}-\d{2}-\d{2}$/.test(date)) {
    stamp = date;
  }
  return String(uid || "") + "_" + stamp;
}

// Verdadeiro se o texto contém um endereço IP (IPv4, com ou
// sem porta, ou IPv6 com «::»). Serve para recusar IPs no
// nome do servidor em «a jogar agora»: nome sim, IP não —
// ninguém deve publicar o endereço de um servidor caseiro.
export function isIpLike(text) {
  const value = String(text == null ? "" : text);
  if (/(?:^|[^\d.])(?:\d{1,3}\.){3}\d{1,3}(?:$|[^\d.])/.test(value)) {
    return true;
  }
  // IPv4 com espaços à volta dos pontos (disfarce comum).
  if (/\d{1,3}\s*\.\s*\d{1,3}\s*\.\s*\d{1,3}\s*\.\s*\d{1,3}/.test(value)) {
    return true;
  }
  // IPv6: dois pontos duplos ou vários grupos hexadecimais.
  if (/[0-9a-fA-F]{0,4}::[0-9a-fA-F:]*/.test(value) &&
      value.includes("::")) {
    return true;
  }
  return false;
}

// Milissegundos que faltam numa sala Pomodoro. Em foco/pausa
// conta a partir de endsAt (epoch ms partilhado); pausado usa
// remainingMs guardado pelo dono ao pausar. Nunca negativo.
export function pomodoroRemainingMs(room, now) {
  if (!room || typeof room !== "object") return 0;
  const at = typeof now === "number" ? now : Date.now();
  if (room.state === "paused") {
    const stored = Number(room.remainingMs);
    if (Number.isFinite(stored)) return Math.max(0, stored);
    const full = Number(room.durationMin) * 60000;
    return Number.isFinite(full) ? Math.max(0, full) : 0;
  }
  if (room.state === "focus" || room.state === "break") {
    const endsAt = Number(room.endsAt);
    if (!Number.isFinite(endsAt) || endsAt <= 0) return 0;
    return Math.max(0, endsAt - at);
  }
  return 0;
}

// Percentagens inteiras de uma enquete a partir das contagens
// por opção. Método do maior resto: soma sempre 100 quando há
// votos; sem votos devolve zeros (nunca NaN).
export function pollPercents(counts) {
  const list = Array.isArray(counts) ? counts : [];
  const safe = list.map((n) => {
    const value = Number(n);
    return Number.isFinite(value) && value > 0 ? value : 0;
  });
  const total = safe.reduce((sum, n) => sum + n, 0);
  if (total === 0) return safe.map(() => 0);
  const exact = safe.map((n) => (n / total) * 100);
  const result = exact.map((n) => Math.floor(n));
  let missing = 100 - result.reduce((sum, n) => sum + n, 0);
  const order = exact
    .map((n, index) => ({ index, rest: n - Math.floor(n) }))
    .sort((a, b) => b.rest - a.rest || a.index - b.index);
  for (const entry of order) {
    if (missing <= 0) break;
    result[entry.index] += 1;
    missing -= 1;
  }
  return result;
}

// Código de sala Pomodoro: 6 caracteres sem ambíguos (sem
// 0/O/1/I/L) para se ditar por voz sem confusão.
function newRoomCode() {
  const alphabet = "ABCDEFGHJKMNPQRSTUVWXYZ23456789";
  let code = "";
  const bytes = new Uint8Array(6);
  if (globalThis.crypto && globalThis.crypto.getRandomValues) {
    globalThis.crypto.getRandomValues(bytes);
  } else {
    for (let i = 0; i < bytes.length; i += 1) {
      bytes[i] = Math.floor(Math.random() * 256);
    }
  }
  for (const byte of bytes) code += alphabet[byte % alphabet.length];
  return code;
}

function validRoomCode(code) {
  return /^[A-Z0-9]{6}$/.test(String(code || ""));
}

const STRINGS = {
  pt: {
    title: "Comunidade",
    lead: "A jogar agora, desejos para 2027, Pomodoro em grupo, votação Designer, enquete da semana e os teus badges — tudo com a tua conta C_A.",
    signIn: "Entra na tua conta para veres e participares na Comunidade.",
    rulesHint: " (as regras novas podem ainda não estar publicadas)",
    loadError: "Não consegui ler: ",
    saveError: "Não consegui guardar: ",
    playingTitle: "A jogar agora",
    playingLead: "Opt-in: só apareces se ligares. Mostra @nick, versão e nome do servidor — nunca um IP (é recusado). Desliga ou fecha a app e sais da lista.",
    playingVersion: "Versão (ex.: 1.21.4)",
    playingServer: "Nome do servidor (sem IP)",
    playingOn: "Estou a jogar — mostrar-me",
    playingOff: "Deixar de me mostrar",
    playingEmpty: "Ninguém a jogar agora (ou ninguém ligou o opt-in).",
    playingSince: "desde ",
    playingInvalid: "Confere: versão 1-20 caracteres e nome do servidor 1-40, sem endereço IP.",
    playingIp: "Isso parece um IP. Escreve o nome do servidor (ex.: Hypixel, o nosso Aternos), nunca o endereço.",
    wishesTitle: "Mural de desejos 2027",
    wishesLead: "Um desejo por dia para 2027. Reage com coração ou estrela; o Miguel pode esconder ou apagar desejos.",
    wishLabel: "O teu desejo (3 a 280 caracteres)",
    wishSend: "Publicar desejo de hoje",
    wishSent: "Desejo publicado no mural.",
    wishAlready: "Já publicaste o desejo de hoje. Amanhã há outro.",
    wishInvalid: "O desejo precisa de 3 a 280 caracteres.",
    wishEmpty: "Ainda nenhum desejo no mural. Sê o primeiro!",
    wishHidden: "escondido pelo Miguel",
    wishHide: "Esconder",
    wishShow: "Mostrar",
    wishDelete: "Apagar",
    wishDeleted: "Desejo apagado.",
    pomoTitle: "Pomodoro em grupo",
    pomoLead: "Cria uma sala e partilha o código de 6 caracteres, ou entra com um código. O dono controla o temporizador; todos veem a mesma contagem.",
    pomoName: "Nome da sala",
    pomoMinutes: "Minutos de foco",
    pomoCreate: "Criar sala",
    pomoJoinCode: "Código da sala",
    pomoJoin: "Entrar",
    pomoCode: "Código: ",
    pomoMembers: "Na sala: ",
    pomoFocus: "Foco",
    pomoBreak: "Pausa",
    pomoPaused: "Pausado",
    pomoDone: "Tempo terminado!",
    pomoStartFocus: "Iniciar foco",
    pomoStartBreak: "Iniciar pausa (5 min)",
    pomoPause: "Pausar",
    pomoResume: "Retomar",
    pomoStop: "Terminar",
    pomoLeave: "Sair da sala",
    pomoOwnerNote: "És o dono: se saíres, a sala fecha para todos.",
    pomoWaiting: "À espera que o dono inicie…",
    pomoNotFound: "Não encontrei essa sala. Confere o código.",
    pomoEnded: "A sala terminou (o dono saiu ou fechou-a).",
    pomoInvalid: "Confere: nome 1-40 caracteres, foco 1-120 minutos; código com 6 caracteres.",
    showcaseTitle: "Votação Designer",
    showcaseLead: "Propostas de design aceites pelo Miguel, na montra para a comunidade votar (1 voto por pessoa). Só o Miguel publica e fecha — o cargo Designer não dá poderes aqui.",
    showcaseEmpty: "Nada na montra agora. Quando o Miguel aceitar uma proposta, ela aparece aqui para votação.",
    showcaseVote: "Votar",
    showcaseVoted: "Votaste ✓",
    showcaseVotes: " votos",
    showcaseClosed: "Votação fechada",
    showcaseOutcome: "Resultado: ",
    showcaseBy: "por @",
    adminShowcaseTitle: "Miguel: publicar proposta aceite na montra",
    adminShowcaseTitleLabel: "Título",
    adminShowcaseCategory: "Categoria",
    adminShowcaseColors: "Cores",
    adminShowcaseNick: "@nick do designer",
    adminShowcasePublish: "Publicar na montra (votação aberta)",
    adminShowcasePublished: "Publicado na montra.",
    adminShowcaseInvalid: "Confere: título 3-80 caracteres e @nick do designer.",
    adminCloseLabel: "Resultado ao fechar (ex.: aceite para a próxima versão)",
    adminClose: "Fechar votação",
    pollTitle: "Enquete da semana",
    pollLead: "Uma pergunta, um voto por pessoa. Os resultados aparecem depois de votares.",
    pollEmpty: "Sem enquete ativa agora. O Miguel publica a próxima em breve.",
    pollVotes: " votos",
    pollVoted: "O teu voto ✓",
    adminPollTitle: "Miguel: nova enquete",
    adminPollQuestion: "Pergunta",
    adminPollOption: "Opção ",
    adminPollCreate: "Publicar enquete",
    adminPollCreated: "Enquete publicada (a mais recente ativa é a que aparece).",
    adminPollInvalid: "Confere: pergunta 3-140 caracteres e pelo menos 2 opções.",
    badgesTitle: "Os teus badges",
    badgesLead: "Ganhas badges ao participares na Comunidade. Ficam guardados na tua conta.",
    badgeEarned: "Ganhaste a ",
    badgeLocked: "Ainda não",
    badges: {
      "first-visit": ["Primeira visita", "Abriste a Comunidade pela primeira vez."],
      playing: ["A jogar", "Mostraste-te em «A jogar agora»."],
      wish: ["Desejo 2027", "Publicaste um desejo no mural."],
      pomodoro: ["Foco em grupo", "Criaste ou entraste numa sala Pomodoro."],
      "design-vote": ["Voz no design", "Votaste numa proposta Designer."],
      "poll-vote": ["Voz da semana", "Votaste na enquete semanal."],
    },
    category: { tema: "Tema / Liquid Glass", wallpaper: "Wallpaper",
      icones: "Ícones", dock: "Dock", bloqueio: "Ecrã de bloqueio",
      launcher: "Launcher", "site-app": "Site/App", outro: "Outro" },
  },
  en: {
    title: "Community",
    lead: "Playing now, wishes for 2027, group Pomodoro, Designer vote, the weekly poll and your badges — all with your C_A account.",
    signIn: "Sign in to see and join the Community.",
    rulesHint: " (the new rules may not be published yet)",
    loadError: "Could not read: ",
    saveError: "Could not save: ",
    playingTitle: "Playing now",
    playingLead: "Opt-in: you only show up if you turn it on. It shows @nick, version and server name — never an IP (those are refused). Turn it off or close the app and you leave the list.",
    playingVersion: "Version (e.g. 1.21.4)",
    playingServer: "Server name (no IP)",
    playingOn: "I'm playing — show me",
    playingOff: "Stop showing me",
    playingEmpty: "Nobody playing right now (or nobody turned the opt-in on).",
    playingSince: "since ",
    playingInvalid: "Check: version 1-20 characters and server name 1-40, with no IP address.",
    playingIp: "That looks like an IP. Write the server name (e.g. Hypixel, our Aternos), never the address.",
    wishesTitle: "2027 wishes wall",
    wishesLead: "One wish per day for 2027. React with a heart or a star; Miguel can hide or delete wishes.",
    wishLabel: "Your wish (3 to 280 characters)",
    wishSend: "Post today's wish",
    wishSent: "Wish posted on the wall.",
    wishAlready: "You already posted today's wish. Another one tomorrow.",
    wishInvalid: "A wish needs 3 to 280 characters.",
    wishEmpty: "No wishes on the wall yet. Be the first!",
    wishHidden: "hidden by Miguel",
    wishHide: "Hide",
    wishShow: "Show",
    wishDelete: "Delete",
    wishDeleted: "Wish deleted.",
    pomoTitle: "Group Pomodoro",
    pomoLead: "Create a room and share the 6-character code, or join with a code. The owner controls the timer; everyone sees the same countdown.",
    pomoName: "Room name",
    pomoMinutes: "Focus minutes",
    pomoCreate: "Create room",
    pomoJoinCode: "Room code",
    pomoJoin: "Join",
    pomoCode: "Code: ",
    pomoMembers: "In the room: ",
    pomoFocus: "Focus",
    pomoBreak: "Break",
    pomoPaused: "Paused",
    pomoDone: "Time's up!",
    pomoStartFocus: "Start focus",
    pomoStartBreak: "Start break (5 min)",
    pomoPause: "Pause",
    pomoResume: "Resume",
    pomoStop: "Stop",
    pomoLeave: "Leave room",
    pomoOwnerNote: "You own this room: if you leave, it closes for everyone.",
    pomoWaiting: "Waiting for the owner to start…",
    pomoNotFound: "Room not found. Check the code.",
    pomoEnded: "The room ended (the owner left or closed it).",
    pomoInvalid: "Check: name 1-40 characters, focus 1-120 minutes; code with 6 characters.",
    showcaseTitle: "Designer vote",
    showcaseLead: "Design proposals Miguel accepted, in the showcase for the community to vote on (1 vote per person). Only Miguel publishes and closes — the Designer role gives no powers here.",
    showcaseEmpty: "Nothing in the showcase right now. When Miguel accepts a proposal, it shows up here for voting.",
    showcaseVote: "Vote",
    showcaseVoted: "You voted ✓",
    showcaseVotes: " votes",
    showcaseClosed: "Voting closed",
    showcaseOutcome: "Outcome: ",
    showcaseBy: "by @",
    adminShowcaseTitle: "Miguel: publish an accepted proposal to the showcase",
    adminShowcaseTitleLabel: "Title",
    adminShowcaseCategory: "Category",
    adminShowcaseColors: "Colours",
    adminShowcaseNick: "Designer's @nick",
    adminShowcasePublish: "Publish to showcase (voting open)",
    adminShowcasePublished: "Published to the showcase.",
    adminShowcaseInvalid: "Check: title 3-80 characters and the designer's @nick.",
    adminCloseLabel: "Outcome when closing (e.g. accepted for the next version)",
    adminClose: "Close voting",
    pollTitle: "Weekly poll",
    pollLead: "One question, one vote per person. Results show after you vote.",
    pollEmpty: "No active poll right now. Miguel will publish the next one soon.",
    pollVotes: " votes",
    pollVoted: "Your vote ✓",
    adminPollTitle: "Miguel: new poll",
    adminPollQuestion: "Question",
    adminPollOption: "Option ",
    adminPollCreate: "Publish poll",
    adminPollCreated: "Poll published (the newest active one is the one shown).",
    adminPollInvalid: "Check: question 3-140 characters and at least 2 options.",
    badgesTitle: "Your badges",
    badgesLead: "Earn badges by taking part in the Community. They are saved to your account.",
    badgeEarned: "Earned on ",
    badgeLocked: "Not yet",
    badges: {
      "first-visit": ["First visit", "You opened the Community for the first time."],
      playing: ["Playing", "You showed up in “Playing now”."],
      wish: ["2027 wish", "You posted a wish on the wall."],
      pomodoro: ["Group focus", "You created or joined a Pomodoro room."],
      "design-vote": ["Design voice", "You voted on a Designer proposal."],
      "poll-vote": ["Voice of the week", "You voted in the weekly poll."],
    },
    category: { tema: "Theme / Liquid Glass", wallpaper: "Wallpaper",
      icones: "Icons", dock: "Dock", bloqueio: "Lock screen",
      launcher: "Launcher", "site-app": "Site/App", outro: "Other" },
  },
};

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function field(label, input) {
  const wrap = el("label", "com-field");
  wrap.append(el("span", "com-field-label", label), input);
  return wrap;
}

function statusLine(className) {
  const line = el("p", "muted small com-status " + (className || ""));
  line.setAttribute("role", "status");
  return line;
}

function timeLabel(epochMs, language) {
  const value = Number(epochMs);
  if (!Number.isFinite(value) || value <= 0) return "";
  try {
    return new Date(value).toLocaleTimeString(
      language === "en" ? "en-GB" : "pt-PT",
      { hour: "2-digit", minute: "2-digit" });
  } catch (error) {
    return "";
  }
}

function dateLabel(epochMs, language) {
  const value = Number(epochMs);
  if (!Number.isFinite(value) || value <= 0) return "";
  try {
    return new Date(value).toLocaleDateString(
      language === "en" ? "en-GB" : "pt-PT");
  } catch (error) {
    return "";
  }
}

function clockLabel(ms) {
  const totalSeconds = Math.ceil(Math.max(0, ms) / 1000);
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  return String(minutes).padStart(2, "0") + ":" +
    String(seconds).padStart(2, "0");
}

export function initComunidade(host, ctx) {
  if (!host) return { setUser() {} };
  const fs = ctx.fs;
  const rt = ctx.rt;
  let user = null;
  let nick = "";
  let unsubscribers = [];
  let heartbeatTimer = null;
  let pomoTickTimer = null;

  // Estado por secção (sobrevive a re-render por língua).
  let playingOn = false;
  let playingEntries = [];
  const playingForm = { version: "", serverName: "" };
  let wishes = [];
  const wishReactions = new Map(); // id -> {heart, star, mine}
  let pomoCode = "";
  let pomoRoom = null;
  let pomoUnsubscribe = null;
  const pomoForm = { name: "", minutes: "25", joinCode: "" };
  let showcase = [];
  const showcaseVotes = new Map(); // id -> {count, mine}
  let poll = null;
  let pollCounts = [];
  let myPollOption = null;
  let earnedBadges = {};
  let badgesLoaded = false;

  const S = () => STRINGS[ctx.getLanguage() === "en" ? "en" : "pt"];
  const lang = () => (ctx.getLanguage() === "en" ? "en" : "pt");
  const isAdmin = () => Boolean(user && user.uid === ctx.adminUid);
  const errText = (error) =>
    String((error && error.message) || error || "") + S().rulesHint;

  function sectionStatus(selector, text) {
    const line = host.querySelector(selector);
    if (line) line.textContent = text || "";
  }

  function teardownListeners() {
    for (const unsubscribe of unsubscribers) {
      try { unsubscribe(); } catch (error) { /* já fechado */ }
    }
    unsubscribers = [];
    if (pomoUnsubscribe) {
      try { pomoUnsubscribe(); } catch (error) { /* já fechado */ }
      pomoUnsubscribe = null;
    }
    if (heartbeatTimer) window.clearInterval(heartbeatTimer);
    heartbeatTimer = null;
    if (pomoTickTimer) window.clearInterval(pomoTickTimer);
    pomoTickTimer = null;
  }

  async function setUser(nextUser, nextNick) {
    const previousUid = user && user.uid;
    const sameUser = Boolean(nextUser && previousUid === nextUser.uid);
    teardownListeners();
    user = nextUser || null;
    nick = String(nextNick || "").slice(0, 20);
    if (!sameUser) {
      // Troca de conta/sessão: estado da conta anterior não
      // passa para a nova. Se estava «a jogar», o onDisconnect
      // (ou o remove abaixo, se ainda houver sessão) limpa.
      if (playingOn && previousUid) {
        try {
          await rt.remove(rt.ref(ctx.rtdb, "playingNow/" + previousUid));
        } catch (error) { /* sem sessão: onDisconnect trata */ }
      }
      playingOn = false;
      playingEntries = [];
      wishes = [];
      wishReactions.clear();
      pomoCode = "";
      pomoRoom = null;
      showcase = [];
      showcaseVotes.clear();
      poll = null;
      pollCounts = [];
      myPollOption = null;
      earnedBadges = {};
      badgesLoaded = false;
    }
    host.textContent = "";
    if (!user) {
      host.append(el("h2", "screen-title", S().title));
      const card = el("article", "card com-card");
      card.append(el("p", "muted", S().signIn));
      host.append(card);
      return;
    }
    render();
    subscribePlaying();
    subscribeWishes();
    subscribeShowcase();
    subscribePoll();
    if (pomoCode) subscribePomoRoom(pomoCode);
    if (playingOn) {
      registerPlayingDisconnect();
      startHeartbeat();
    }
    void loadBadges(true);
  }

  // ---------- Esqueleto ----------

  function render() {
    const s = S();
    host.textContent = "";
    host.append(el("h2", "screen-title", s.title));
    const lead = el("article", "card com-card");
    lead.append(el("p", "muted", s.lead));
    host.append(lead);
    host.append(renderPlayingCard(), renderWishesCard(),
      renderPomoCard(), renderShowcaseCard(), renderPollCard(),
      renderBadgesCard());
    renderPlayingList();
    renderWishesList();
    renderPomoRoom();
    renderShowcaseList();
    renderPollBody();
    renderBadges();
  }

  function sectionCard(title, leadText, bodyClass) {
    const card = el("article", "card com-card");
    card.append(el("h3", "com-title", title));
    if (leadText) card.append(el("p", "muted small", leadText));
    const body = el("div", bodyClass);
    card.append(body);
    return { card, body };
  }

  // ---------- 6) Badges ----------

  async function loadBadges(awardFirstVisit) {
    if (!user) return;
    try {
      const snap = await fs.getDoc(fs.doc(ctx.db, "badges", user.uid));
      const data = snap.exists() ? snap.data() : null;
      earnedBadges = (data && data.earned) || {};
      badgesLoaded = true;
    } catch (error) {
      badgesLoaded = false;
      sectionStatus(".com-badges-status", S().loadError + errText(error));
    }
    renderBadges();
    if (awardFirstVisit) void awardBadge("first-visit");
  }

  async function awardBadge(badgeId) {
    if (!user || !BADGE_IDS.includes(badgeId)) return;
    if (earnedBadges[badgeId]) return;
    const next = { ...earnedBadges, [badgeId]: Date.now() };
    try {
      await fs.setDoc(fs.doc(ctx.db, "badges", user.uid), {
        nick,
        earned: next,
        updatedAt: Date.now(),
      });
      earnedBadges = next;
      badgesLoaded = true;
      renderBadges();
    } catch (error) {
      // Badge é bónus: erro visível na secção, sem bloquear a
      // ação que o mereceu (regras podem não estar coladas).
      sectionStatus(".com-badges-status", S().saveError + errText(error));
    }
  }

  function renderBadgesCard() {
    const s = S();
    const { card, body } = sectionCard(s.badgesTitle, s.badgesLead,
      "com-badges-body");
    body.append(el("div", "com-badge-grid"), statusLine("com-badges-status"));
    return card;
  }

  function renderBadges() {
    const grid = host.querySelector(".com-badge-grid");
    if (!grid) return;
    const s = S();
    grid.textContent = "";
    for (const badgeId of BADGE_IDS) {
      const [name, description] = s.badges[badgeId] || [badgeId, ""];
      const earnedAt = earnedBadges[badgeId];
      const item = el("article",
        "com-badge" + (earnedAt ? " com-badge-earned" : " com-badge-locked"));
      item.append(el("p", "com-badge-name",
        (earnedAt ? "★ " : "☆ ") + name));
      item.append(el("p", "muted small", description));
      item.append(el("p", "muted small", earnedAt
        ? s.badgeEarned + dateLabel(earnedAt, lang())
        : s.badgeLocked));
      grid.append(item);
    }
  }

  // ---------- 1) A jogar agora (RTDB playingNow) ----------

  function renderPlayingCard() {
    const s = S();
    const { card, body } = sectionCard(s.playingTitle, s.playingLead,
      "com-playing-body");
    const version = el("input", "com-input");
    version.maxLength = 20;
    version.placeholder = "1.21.4";
    version.value = playingForm.version;
    version.addEventListener("input", () => {
      playingForm.version = version.value;
    });
    const server = el("input", "com-input");
    server.maxLength = 40;
    server.placeholder = "Hypixel";
    server.value = playingForm.serverName;
    server.addEventListener("input", () => {
      playingForm.serverName = server.value;
    });
    const toggle = el("button",
      "button com-playing-toggle" +
        (playingOn ? "" : " button-primary"),
      playingOn ? s.playingOff : s.playingOn);
    toggle.type = "button";
    toggle.setAttribute("aria-pressed", playingOn ? "true" : "false");
    toggle.addEventListener("click", () => {
      void (playingOn ? stopPlaying() : startPlaying());
    });
    const form = el("div", "com-form");
    form.append(field(s.playingVersion, version),
      field(s.playingServer, server), toggle);
    body.append(form, el("div", "com-playing-list"),
      statusLine("com-playing-status"));
    return card;
  }

  function refreshPlayingToggle() {
    const toggle = host.querySelector(".com-playing-toggle");
    if (!toggle) return;
    toggle.textContent = playingOn ? S().playingOff : S().playingOn;
    toggle.classList.toggle("button-primary", !playingOn);
    toggle.setAttribute("aria-pressed", playingOn ? "true" : "false");
  }

  function subscribePlaying() {
    const unsubscribe = rt.onValue(
      rt.ref(ctx.rtdb, "playingNow"),
      (snapshot) => {
        const value = snapshot.val() || {};
        playingEntries = Object.entries(value)
          .map(([uid, entry]) => ({ uid, ...(entry || {}) }))
          .filter((entry) => entry.nick)
          .sort((a, b) =>
            Number(b.startedAt || 0) - Number(a.startedAt || 0));
        renderPlayingList();
      },
      (error) => {
        sectionStatus(".com-playing-status",
          S().loadError + errText(error));
      });
    unsubscribers.push(unsubscribe);
  }

  function renderPlayingList() {
    const list = host.querySelector(".com-playing-list");
    if (!list) return;
    const s = S();
    list.textContent = "";
    if (!playingEntries.length) {
      list.append(el("p", "muted small", s.playingEmpty));
      return;
    }
    for (const entry of playingEntries) {
      const row = el("div", "com-row com-playing-row");
      const since = timeLabel(entry.startedAt, lang());
      row.append(
        el("span", "com-dot", "●"),
        el("span", "com-row-main", "@" + String(entry.nick).slice(0, 20)),
        el("span", "muted small",
          [entry.version, entry.serverName,
           since ? s.playingSince + since : ""]
            .filter(Boolean).join(" · ")));
      list.append(row);
    }
  }

  function registerPlayingDisconnect() {
    if (!user) return;
    try {
      void rt.onDisconnect(
        rt.ref(ctx.rtdb, "playingNow/" + user.uid)).remove();
    } catch (error) { /* heartbeat/expiração cobre */ }
  }

  function startHeartbeat() {
    if (heartbeatTimer) window.clearInterval(heartbeatTimer);
    heartbeatTimer = window.setInterval(() => {
      if (!user || !playingOn) return;
      void rt.set(
        rt.ref(ctx.rtdb, "playingNow/" + user.uid + "/updatedAt"),
        rt.serverTimestamp()).catch(() => {
          // Falha de heartbeat não desliga o opt-in; a entrada
          // fica com updatedAt antigo e sai no onDisconnect.
        });
    }, PLAYING_HEARTBEAT_MS);
  }

  async function startPlaying() {
    if (!user) return;
    const s = S();
    const version = playingForm.version.trim();
    const serverName = playingForm.serverName.trim();
    if (isIpLike(serverName) || isIpLike(version)) {
      sectionStatus(".com-playing-status", s.playingIp);
      return;
    }
    if (!version || version.length > 20 ||
        !serverName || serverName.length > 40) {
      sectionStatus(".com-playing-status", s.playingInvalid);
      return;
    }
    try {
      registerPlayingDisconnect();
      await rt.set(rt.ref(ctx.rtdb, "playingNow/" + user.uid), {
        nick,
        version,
        serverName,
        startedAt: rt.serverTimestamp(),
        updatedAt: rt.serverTimestamp(),
      });
      playingOn = true;
      refreshPlayingToggle();
      startHeartbeat();
      sectionStatus(".com-playing-status", "");
      void awardBadge("playing");
    } catch (error) {
      sectionStatus(".com-playing-status", s.saveError + errText(error));
    }
  }

  async function stopPlaying() {
    if (!user) return;
    playingOn = false;
    if (heartbeatTimer) window.clearInterval(heartbeatTimer);
    heartbeatTimer = null;
    refreshPlayingToggle();
    try {
      try {
        void rt.onDisconnect(
          rt.ref(ctx.rtdb, "playingNow/" + user.uid)).cancel();
      } catch (error) { /* nada para cancelar */ }
      await rt.remove(rt.ref(ctx.rtdb, "playingNow/" + user.uid));
      sectionStatus(".com-playing-status", "");
    } catch (error) {
      sectionStatus(".com-playing-status",
        S().saveError + errText(error));
    }
  }

  // ---------- 2) Mural de desejos 2027 (Firestore) ----------

  function renderWishesCard() {
    const s = S();
    const { card, body } = sectionCard(s.wishesTitle, s.wishesLead,
      "com-wishes-body");
    const text = el("textarea", "com-input com-wish-input");
    text.maxLength = WISH_MAX;
    text.rows = 3;
    const send = el("button", "button button-primary", s.wishSend);
    send.type = "button";
    send.addEventListener("click", async () => {
      if (!user) return;
      if (!validWishText(text.value)) {
        sectionStatus(".com-wishes-status", s.wishInvalid);
        return;
      }
      send.disabled = true;
      try {
        const id = wishDocId(user.uid, new Date());
        const ref = fs.doc(ctx.db, "wishes2027", id);
        const existing = await fs.getDoc(ref);
        if (existing.exists()) {
          sectionStatus(".com-wishes-status", s.wishAlready);
          return;
        }
        await fs.setDoc(ref, {
          fromUid: user.uid,
          nick,
          text: text.value.trim().slice(0, WISH_MAX),
          status: "visible",
          createdAt: fs.serverTimestamp(),
        });
        text.value = "";
        sectionStatus(".com-wishes-status", s.wishSent);
        void awardBadge("wish");
      } catch (error) {
        sectionStatus(".com-wishes-status", s.saveError + errText(error));
      } finally {
        send.disabled = false;
      }
    });
    const form = el("div", "com-form");
    form.append(field(s.wishLabel, text), send);
    body.append(form, el("div", "com-wishes-list"),
      statusLine("com-wishes-status"));
    return card;
  }

  function subscribeWishes() {
    const q = fs.query(fs.collection(ctx.db, "wishes2027"),
      fs.orderBy("createdAt", "desc"), fs.limit(50));
    const unsubscribe = fs.onSnapshot(q, (snapshot) => {
      wishes = snapshot.docs.map((entry) =>
        ({ id: entry.id, ...entry.data() }));
      renderWishesList();
      void loadWishReactions();
    }, (error) => {
      sectionStatus(".com-wishes-status", S().loadError + errText(error));
    });
    unsubscribers.push(unsubscribe);
  }

  // Contagem de reações por leitura limitada da subcoleção de
  // cada desejo visível (sem contadores desnormalizados: a
  // verdade são os documentos reactions/{uid}).
  async function loadWishReactions(onlyId) {
    const targets = wishes.filter((wish) =>
      (!onlyId || wish.id === onlyId) &&
      (wish.status === "visible" || isAdmin()));
    await Promise.all(targets.map(async (wish) => {
      try {
        const snap = await fs.getDocs(fs.query(
          fs.collection(ctx.db, "wishes2027", wish.id, "reactions"),
          fs.limit(REACTION_READ_LIMIT)));
        const counts = { heart: 0, star: 0, mine: null };
        for (const entry of snap.docs) {
          const kind = entry.data().kind;
          if (kind === "heart" || kind === "star") counts[kind] += 1;
          if (user && entry.id === user.uid) counts.mine = kind;
        }
        wishReactions.set(wish.id, counts);
      } catch (error) {
        wishReactions.set(wish.id, { heart: 0, star: 0, mine: null });
      }
    }));
    renderWishesList();
  }

  async function toggleReaction(wish, kind) {
    if (!user) return;
    const counts = wishReactions.get(wish.id) ||
      { heart: 0, star: 0, mine: null };
    const ref = fs.doc(ctx.db, "wishes2027", wish.id,
      "reactions", user.uid);
    try {
      if (counts.mine === kind) {
        await fs.deleteDoc(ref);
      } else {
        await fs.setDoc(ref, {
          kind,
          createdAt: fs.serverTimestamp(),
        });
      }
      await loadWishReactions(wish.id);
    } catch (error) {
      sectionStatus(".com-wishes-status",
        S().saveError + errText(error));
    }
  }

  function renderWishesList() {
    const list = host.querySelector(".com-wishes-list");
    if (!list) return;
    const s = S();
    list.textContent = "";
    const visible = wishes.filter((wish) =>
      wish.status === "visible" || isAdmin());
    if (!visible.length) {
      list.append(el("p", "muted small", s.wishEmpty));
      return;
    }
    for (const wish of visible) {
      const item = el("article", "com-wish" +
        (wish.status !== "visible" ? " com-wish-hidden" : ""));
      const head = el("p", "com-wish-head",
        "@" + String(wish.nick || "?").slice(0, 20) +
        (wish.status !== "visible" ? " · " + s.wishHidden : ""));
      item.append(head, el("p", "com-wish-text",
        String(wish.text || "").slice(0, WISH_MAX)));
      const counts = wishReactions.get(wish.id) ||
        { heart: 0, star: 0, mine: null };
      const actions = el("div", "com-actions");
      for (const [kind, symbol] of [["heart", "♥"], ["star", "★"]]) {
        const button = el("button",
          "button button-small com-reaction" +
            (counts.mine === kind ? " com-reaction-mine" : ""),
          symbol + " " + counts[kind]);
        button.type = "button";
        button.setAttribute("aria-pressed",
          counts.mine === kind ? "true" : "false");
        button.addEventListener("click", () => {
          void toggleReaction(wish, kind);
        });
        actions.append(button);
      }
      if (isAdmin()) {
        const hide = el("button", "button button-small",
          wish.status === "visible" ? s.wishHide : s.wishShow);
        hide.type = "button";
        hide.addEventListener("click", async () => {
          try {
            await fs.updateDoc(fs.doc(ctx.db, "wishes2027", wish.id), {
              status: wish.status === "visible" ? "hidden" : "visible",
            });
          } catch (error) {
            sectionStatus(".com-wishes-status",
              s.saveError + errText(error));
          }
        });
        actions.append(hide);
      }
      if (isAdmin() || (user && wish.fromUid === user.uid)) {
        const remove = el("button", "button button-small", s.wishDelete);
        remove.type = "button";
        remove.addEventListener("click", async () => {
          try {
            // Apaga o desejo; reações ficam órfãs na
            // subcoleção (Firestore não apaga em cascata) —
            // limite honesto, sem Cloud Functions pagas.
            await fs.deleteDoc(fs.doc(ctx.db, "wishes2027", wish.id));
            sectionStatus(".com-wishes-status", s.wishDeleted);
          } catch (error) {
            sectionStatus(".com-wishes-status",
              s.saveError + errText(error));
          }
        });
        actions.append(remove);
      }
      item.append(actions);
      list.append(item);
    }
  }

  // ---------- 3) Pomodoro em grupo (RTDB pomodoroRooms) ----------

  function renderPomoCard() {
    const s = S();
    const { card, body } = sectionCard(s.pomoTitle, s.pomoLead,
      "com-pomo-body");
    const name = el("input", "com-input");
    name.maxLength = 40;
    name.value = pomoForm.name;
    name.addEventListener("input", () => { pomoForm.name = name.value; });
    const minutes = el("input", "com-input");
    minutes.type = "number";
    minutes.min = "1";
    minutes.max = "120";
    minutes.value = pomoForm.minutes;
    minutes.addEventListener("input", () => {
      pomoForm.minutes = minutes.value;
    });
    const create = el("button", "button button-primary", s.pomoCreate);
    create.type = "button";
    create.addEventListener("click", () => { void createPomoRoom(); });
    const joinCode = el("input", "com-input com-pomo-code-input");
    joinCode.maxLength = 6;
    joinCode.placeholder = "ABC234";
    joinCode.value = pomoForm.joinCode;
    joinCode.addEventListener("input", () => {
      pomoForm.joinCode = joinCode.value.toUpperCase();
      joinCode.value = pomoForm.joinCode;
    });
    const join = el("button", "button", s.pomoJoin);
    join.type = "button";
    join.addEventListener("click", () => {
      void joinPomoRoom(pomoForm.joinCode.trim());
    });
    const form = el("div", "com-form com-pomo-form");
    form.append(field(s.pomoName, name), field(s.pomoMinutes, minutes),
      create, field(s.pomoJoinCode, joinCode), join);
    body.append(form, el("div", "com-pomo-room"),
      statusLine("com-pomo-status"));
    return card;
  }

  function rtOnce(path) {
    return new Promise((resolve, reject) => {
      rt.onValue(rt.ref(ctx.rtdb, path),
        (snapshot) => resolve(snapshot.val()),
        (error) => reject(error),
        { onlyOnce: true });
    });
  }

  async function createPomoRoom() {
    if (!user) return;
    const s = S();
    const name = pomoForm.name.trim();
    const durationMin = Math.round(Number(pomoForm.minutes));
    if (!name || name.length > 40 ||
        !Number.isFinite(durationMin) ||
        durationMin < 1 || durationMin > 120) {
      sectionStatus(".com-pomo-status", s.pomoInvalid);
      return;
    }
    try {
      let code = newRoomCode();
      // Colisão improvável mas possível: tenta até 5 códigos.
      for (let attempt = 0; attempt < 5; attempt += 1) {
        const existing = await rtOnce("pomodoroRooms/" + code);
        if (!existing) break;
        code = newRoomCode();
      }
      await rt.set(rt.ref(ctx.rtdb, "pomodoroRooms/" + code), {
        name,
        ownerUid: user.uid,
        ownerNick: nick,
        state: "paused",
        phase: "focus",
        endsAt: 0,
        remainingMs: durationMin * 60000,
        durationMin,
        createdAt: rt.serverTimestamp(),
        members: {
          [user.uid]: { nick, joinedAt: rt.serverTimestamp() },
        },
      });
      sectionStatus(".com-pomo-status", "");
      subscribePomoRoom(code);
      void awardBadge("pomodoro");
    } catch (error) {
      sectionStatus(".com-pomo-status", s.saveError + errText(error));
    }
  }

  async function joinPomoRoom(code) {
    if (!user) return;
    const s = S();
    const clean = String(code || "").trim().toUpperCase();
    if (!validRoomCode(clean)) {
      sectionStatus(".com-pomo-status", s.pomoInvalid);
      return;
    }
    try {
      const room = await rtOnce("pomodoroRooms/" + clean);
      if (!room) {
        sectionStatus(".com-pomo-status", s.pomoNotFound);
        return;
      }
      await rt.set(
        rt.ref(ctx.rtdb,
          "pomodoroRooms/" + clean + "/members/" + user.uid),
        { nick, joinedAt: rt.serverTimestamp() });
      sectionStatus(".com-pomo-status", "");
      subscribePomoRoom(clean);
      void awardBadge("pomodoro");
    } catch (error) {
      sectionStatus(".com-pomo-status", s.saveError + errText(error));
    }
  }

  function subscribePomoRoom(code) {
    if (pomoUnsubscribe) {
      try { pomoUnsubscribe(); } catch (error) { /* já fechado */ }
      pomoUnsubscribe = null;
    }
    pomoCode = code;
    pomoUnsubscribe = rt.onValue(
      rt.ref(ctx.rtdb, "pomodoroRooms/" + code),
      (snapshot) => {
        const value = snapshot.val();
        if (!value) {
          // Dono saiu/apagou: sala acabou para todos.
          const wasInRoom = Boolean(pomoRoom);
          pomoRoom = null;
          pomoCode = "";
          if (pomoUnsubscribe) {
            try { pomoUnsubscribe(); } catch (error) { /* ok */ }
            pomoUnsubscribe = null;
          }
          renderPomoRoom();
          if (wasInRoom) {
            sectionStatus(".com-pomo-status", S().pomoEnded);
          }
          return;
        }
        pomoRoom = value;
        renderPomoRoom();
      },
      (error) => {
        sectionStatus(".com-pomo-status", S().loadError + errText(error));
      });
    startPomoTick();
  }

  function startPomoTick() {
    if (pomoTickTimer) window.clearInterval(pomoTickTimer);
    pomoTickTimer = window.setInterval(() => {
      const clock = host.querySelector(".com-pomo-clock");
      if (!clock || !pomoRoom) return;
      const remaining = pomodoroRemainingMs(pomoRoom, Date.now());
      clock.textContent = clockLabel(remaining);
      const stateLine = host.querySelector(".com-pomo-state");
      if (stateLine && remaining === 0 &&
          (pomoRoom.state === "focus" || pomoRoom.state === "break")) {
        stateLine.textContent = S().pomoDone;
      }
    }, 1000);
  }

  async function pomoWrite(fields) {
    // Sem rt.update: set() por campo, em paralelo.
    await Promise.all(Object.entries(fields).map(([key, value]) =>
      rt.set(rt.ref(ctx.rtdb, "pomodoroRooms/" + pomoCode + "/" + key),
        value)));
  }

  async function pomoControl(action) {
    if (!user || !pomoRoom || !pomoCode) return;
    const now = Date.now();
    const durationMin = Number(pomoRoom.durationMin) || 25;
    try {
      if (action === "start-focus") {
        await pomoWrite({
          state: "focus", phase: "focus",
          endsAt: now + durationMin * 60000,
          remainingMs: durationMin * 60000,
        });
      } else if (action === "start-break") {
        await pomoWrite({
          state: "break", phase: "break",
          endsAt: now + BREAK_MIN * 60000,
          remainingMs: BREAK_MIN * 60000,
        });
      } else if (action === "pause") {
        await pomoWrite({
          state: "paused",
          phase: pomoRoom.state === "break" ? "break" : "focus",
          remainingMs: pomodoroRemainingMs(pomoRoom, now),
          endsAt: 0,
        });
      } else if (action === "resume") {
        const remaining = pomodoroRemainingMs(pomoRoom, now);
        await pomoWrite({
          state: pomoRoom.phase === "break" ? "break" : "focus",
          endsAt: now + remaining,
        });
      } else if (action === "stop") {
        await pomoWrite({
          state: "paused", phase: "focus",
          remainingMs: durationMin * 60000, endsAt: 0,
        });
      }
      sectionStatus(".com-pomo-status", "");
    } catch (error) {
      sectionStatus(".com-pomo-status",
        S().saveError + errText(error));
    }
  }

  async function leavePomoRoom() {
    if (!user || !pomoCode) return;
    const code = pomoCode;
    const owner = pomoRoom && pomoRoom.ownerUid === user.uid;
    try {
      if (owner) {
        await rt.remove(rt.ref(ctx.rtdb, "pomodoroRooms/" + code));
      } else {
        await rt.remove(rt.ref(ctx.rtdb,
          "pomodoroRooms/" + code + "/members/" + user.uid));
      }
    } catch (error) {
      sectionStatus(".com-pomo-status",
        S().saveError + errText(error));
      return;
    }
    if (pomoUnsubscribe) {
      try { pomoUnsubscribe(); } catch (error) { /* ok */ }
      pomoUnsubscribe = null;
    }
    pomoCode = "";
    pomoRoom = null;
    renderPomoRoom();
  }

  function renderPomoRoom() {
    const wrap = host.querySelector(".com-pomo-room");
    if (!wrap) return;
    const s = S();
    wrap.textContent = "";
    if (!pomoRoom || !pomoCode) return;
    const room = pomoRoom;
    const owner = Boolean(user && room.ownerUid === user.uid);
    const remaining = pomodoroRemainingMs(room, Date.now());
    const stateText = remaining === 0 &&
        (room.state === "focus" || room.state === "break")
      ? s.pomoDone
      : room.state === "focus" ? s.pomoFocus
      : room.state === "break" ? s.pomoBreak
      : s.pomoPaused;
    const panel = el("div", "com-pomo-panel");
    panel.append(
      el("p", "com-pomo-name", String(room.name || "")),
      el("p", "com-pomo-code", s.pomoCode + pomoCode),
      el("p", "com-pomo-clock", clockLabel(remaining)),
      el("p", "muted small com-pomo-state", stateText));
    const members = Object.values(room.members || {})
      .map((member) => "@" + String(member.nick || "?").slice(0, 20));
    panel.append(el("p", "muted small",
      s.pomoMembers + members.join(", ")));
    if (owner) {
      panel.append(el("p", "muted small", s.pomoOwnerNote));
      const actions = el("div", "com-actions");
      const buttons = room.state === "paused"
        ? [["resume", s.pomoResume],
           ["start-focus", s.pomoStartFocus],
           ["start-break", s.pomoStartBreak]]
        : [["pause", s.pomoPause], ["stop", s.pomoStop]];
      for (const [action, label] of buttons) {
        const button = el("button",
          "button button-small" +
            (action === "resume" || action === "start-focus"
              ? " button-primary" : ""), label);
        button.type = "button";
        button.addEventListener("click", () => {
          void pomoControl(action);
        });
        actions.append(button);
      }
      panel.append(actions);
    } else if (room.state === "paused") {
      panel.append(el("p", "muted small", s.pomoWaiting));
    }
    const leave = el("button", "button button-small", s.pomoLeave);
    leave.type = "button";
    leave.addEventListener("click", () => { void leavePomoRoom(); });
    panel.append(leave);
    wrap.append(panel);
  }

  // ---------- 4) Votação Designer (Firestore designShowcase) --

  function renderShowcaseCard() {
    const s = S();
    const { card, body } = sectionCard(s.showcaseTitle,
      s.showcaseLead, "com-showcase-body");
    body.append(el("div", "com-showcase-list"));
    if (isAdmin()) body.append(renderShowcaseAdminForm());
    body.append(statusLine("com-showcase-status"));
    return card;
  }

  function renderShowcaseAdminForm() {
    const s = S();
    const wrap = el("div", "com-admin-form");
    wrap.append(el("h4", "com-subtitle", s.adminShowcaseTitle));
    const title = el("input", "com-input");
    title.maxLength = 80;
    const category = el("select", "com-input");
    for (const key of DESIGN_CATEGORIES) {
      const option = el("option", "", s.category[key]);
      option.value = key;
      category.append(option);
    }
    const colorInputs = ["#ff6b2c", "#3478f6", "#8b5cf6"].map((value) => {
      const input = el("input", "com-color");
      input.type = "color";
      input.value = value;
      return input;
    });
    const colorsRow = el("div", "com-colors");
    colorsRow.append(...colorInputs);
    const designerNick = el("input", "com-input");
    designerNick.maxLength = 20;
    designerNick.placeholder = "tattzyaurego";
    const publish = el("button", "button button-primary",
      s.adminShowcasePublish);
    publish.type = "button";
    publish.addEventListener("click", async () => {
      const cleanTitle = title.value.trim();
      const cleanNick = designerNick.value.trim().replace(/^@/, "");
      if (cleanTitle.length < 3 || cleanTitle.length > 80 ||
          !cleanNick) {
        sectionStatus(".com-showcase-status", s.adminShowcaseInvalid);
        return;
      }
      publish.disabled = true;
      try {
        await fs.addDoc(fs.collection(ctx.db, "designShowcase"), {
          title: cleanTitle,
          category: category.value,
          colors: colorInputs.map((input) => input.value).join(","),
          designerNick: cleanNick.slice(0, 20),
          status: "voting",
          outcome: "",
          createdBy: user.uid,
          createdAt: fs.serverTimestamp(),
        });
        title.value = "";
        designerNick.value = "";
        sectionStatus(".com-showcase-status",
          s.adminShowcasePublished);
      } catch (error) {
        sectionStatus(".com-showcase-status",
          s.saveError + errText(error));
      } finally {
        publish.disabled = false;
      }
    });
    wrap.append(field(s.adminShowcaseTitleLabel, title),
      field(s.adminShowcaseCategory, category),
      field(s.adminShowcaseColors, colorsRow),
      field(s.adminShowcaseNick, designerNick), publish);
    return wrap;
  }

  function subscribeShowcase() {
    const q = fs.query(fs.collection(ctx.db, "designShowcase"),
      fs.orderBy("createdAt", "desc"), fs.limit(20));
    const unsubscribe = fs.onSnapshot(q, (snapshot) => {
      showcase = snapshot.docs
        .map((entry) => ({ id: entry.id, ...entry.data() }))
        .filter((item) =>
          item.status === "voting" || item.status === "closed");
      renderShowcaseList();
      void loadShowcaseVotes();
    }, (error) => {
      sectionStatus(".com-showcase-status",
        S().loadError + errText(error));
    });
    unsubscribers.push(unsubscribe);
  }

  async function loadShowcaseVotes(onlyId) {
    const targets = showcase.filter((item) =>
      !onlyId || item.id === onlyId);
    await Promise.all(targets.map(async (item) => {
      try {
        const snap = await fs.getDocs(fs.query(
          fs.collection(ctx.db, "designShowcase", item.id, "votes"),
          fs.limit(VOTE_READ_LIMIT)));
        showcaseVotes.set(item.id, {
          count: snap.docs.length,
          mine: Boolean(user &&
            snap.docs.some((entry) => entry.id === user.uid)),
        });
      } catch (error) {
        showcaseVotes.set(item.id, { count: 0, mine: false });
      }
    }));
    renderShowcaseList();
  }

  async function voteShowcase(item) {
    if (!user || item.status !== "voting") return;
    try {
      // votes/{uid}: 1 voto por pessoa por construção do id.
      await fs.setDoc(
        fs.doc(ctx.db, "designShowcase", item.id, "votes", user.uid),
        { value: 1, createdAt: fs.serverTimestamp() });
      await loadShowcaseVotes(item.id);
      void awardBadge("design-vote");
    } catch (error) {
      sectionStatus(".com-showcase-status",
        S().saveError + errText(error));
    }
  }

  function renderShowcaseList() {
    const list = host.querySelector(".com-showcase-list");
    if (!list) return;
    const s = S();
    list.textContent = "";
    if (!showcase.length) {
      list.append(el("p", "muted small", s.showcaseEmpty));
      return;
    }
    for (const item of showcase) {
      const card = el("article", "com-showcase-item");
      card.append(el("p", "com-showcase-head",
        String(item.title || "—") + " · " +
        (s.category[item.category] || item.category || "")));
      if (item.designerNick) {
        card.append(el("p", "muted small",
          s.showcaseBy + String(item.designerNick).slice(0, 20)));
      }
      if (item.colors) {
        const row = el("div", "com-colors");
        for (const hex of String(item.colors).split(",")) {
          const clean = hex.trim();
          if (!/^#[0-9a-fA-F]{6}$/.test(clean)) continue;
          const chip = el("span", "com-chip", clean);
          chip.style.background = clean;
          row.append(chip);
        }
        if (row.childNodes.length) card.append(row);
      }
      const votes = showcaseVotes.get(item.id) ||
        { count: 0, mine: false };
      const actions = el("div", "com-actions");
      actions.append(el("span", "muted small",
        votes.count + s.showcaseVotes));
      if (item.status === "voting") {
        const vote = el("button",
          "button button-small" + (votes.mine ? "" : " button-primary"),
          votes.mine ? s.showcaseVoted : s.showcaseVote);
        vote.type = "button";
        vote.disabled = votes.mine;
        vote.addEventListener("click", () => {
          void voteShowcase(item);
        });
        actions.append(vote);
      } else {
        actions.append(el("span", "muted small", s.showcaseClosed +
          (item.outcome ? " · " + s.showcaseOutcome + item.outcome : "")));
      }
      card.append(actions);
      if (isAdmin() && item.status === "voting") {
        const outcome = el("input", "com-input");
        outcome.maxLength = 140;
        const close = el("button", "button button-small", s.adminClose);
        close.type = "button";
        close.addEventListener("click", async () => {
          try {
            await fs.updateDoc(
              fs.doc(ctx.db, "designShowcase", item.id), {
                status: "closed",
                outcome: outcome.value.trim().slice(0, 140),
                closedAt: fs.serverTimestamp(),
              });
          } catch (error) {
            sectionStatus(".com-showcase-status",
              s.saveError + errText(error));
          }
        });
        const adminRow = el("div", "com-form");
        adminRow.append(field(s.adminCloseLabel, outcome), close);
        card.append(adminRow);
      }
      list.append(card);
    }
  }

  // ---------- 5) Enquete semanal (Firestore polls) ----------

  function renderPollCard() {
    const s = S();
    const { card, body } = sectionCard(s.pollTitle, s.pollLead,
      "com-poll-body");
    body.append(el("div", "com-poll-main"));
    if (isAdmin()) body.append(renderPollAdminForm());
    body.append(statusLine("com-poll-status"));
    return card;
  }

  function renderPollAdminForm() {
    const s = S();
    const wrap = el("div", "com-admin-form");
    wrap.append(el("h4", "com-subtitle", s.adminPollTitle));
    const question = el("input", "com-input");
    question.maxLength = 140;
    const optionInputs = [1, 2, 3, 4].map(() => {
      const input = el("input", "com-input");
      input.maxLength = 60;
      return input;
    });
    const create = el("button", "button button-primary",
      s.adminPollCreate);
    create.type = "button";
    create.addEventListener("click", async () => {
      const cleanQuestion = question.value.trim();
      const options = optionInputs
        .map((input) => input.value.trim())
        .filter(Boolean)
        .slice(0, 4);
      if (cleanQuestion.length < 3 || cleanQuestion.length > 140 ||
          options.length < 2) {
        sectionStatus(".com-poll-status", s.adminPollInvalid);
        return;
      }
      create.disabled = true;
      try {
        await fs.addDoc(fs.collection(ctx.db, "polls"), {
          question: cleanQuestion,
          options,
          status: "active",
          createdBy: user.uid,
          createdAt: fs.serverTimestamp(),
        });
        question.value = "";
        for (const input of optionInputs) input.value = "";
        sectionStatus(".com-poll-status", s.adminPollCreated);
      } catch (error) {
        sectionStatus(".com-poll-status", s.saveError + errText(error));
      } finally {
        create.disabled = false;
      }
    });
    wrap.append(field(s.adminPollQuestion, question));
    optionInputs.forEach((input, index) => {
      wrap.append(field(s.adminPollOption + (index + 1), input));
    });
    wrap.append(create);
    return wrap;
  }

  function subscribePoll() {
    // Sem where+orderBy (índice composto): lê as 5 mais
    // recentes e escolhe a ativa mais nova no cliente.
    const q = fs.query(fs.collection(ctx.db, "polls"),
      fs.orderBy("createdAt", "desc"), fs.limit(5));
    const unsubscribe = fs.onSnapshot(q, (snapshot) => {
      const polls = snapshot.docs.map((entry) =>
        ({ id: entry.id, ...entry.data() }));
      const active = polls.find((entry) => entry.status === "active");
      const changed = !poll || !active || poll.id !== active.id;
      poll = active || null;
      if (changed) {
        pollCounts = [];
        myPollOption = null;
      }
      renderPollBody();
      if (poll) void loadPollVotes();
    }, (error) => {
      sectionStatus(".com-poll-status", S().loadError + errText(error));
    });
    unsubscribers.push(unsubscribe);
  }

  async function loadPollVotes() {
    if (!poll) return;
    const options = Array.isArray(poll.options) ? poll.options : [];
    try {
      const snap = await fs.getDocs(fs.query(
        fs.collection(ctx.db, "polls", poll.id, "votes"),
        fs.limit(VOTE_READ_LIMIT)));
      pollCounts = options.map(() => 0);
      myPollOption = null;
      for (const entry of snap.docs) {
        const option = Number(entry.data().option);
        if (Number.isInteger(option) &&
            option >= 0 && option < options.length) {
          pollCounts[option] += 1;
        }
        if (user && entry.id === user.uid) myPollOption = option;
      }
    } catch (error) {
      pollCounts = options.map(() => 0);
    }
    renderPollBody();
  }

  async function votePoll(option) {
    if (!user || !poll || myPollOption !== null) return;
    try {
      await fs.setDoc(
        fs.doc(ctx.db, "polls", poll.id, "votes", user.uid),
        { option, createdAt: fs.serverTimestamp() });
      myPollOption = option;
      await loadPollVotes();
      void awardBadge("poll-vote");
    } catch (error) {
      sectionStatus(".com-poll-status",
        S().saveError + errText(error));
    }
  }

  function renderPollBody() {
    const wrap = host.querySelector(".com-poll-main");
    if (!wrap) return;
    const s = S();
    wrap.textContent = "";
    if (!poll) {
      wrap.append(el("p", "muted small", s.pollEmpty));
      return;
    }
    const options = Array.isArray(poll.options) ? poll.options : [];
    wrap.append(el("p", "com-poll-question",
      String(poll.question || "")));
    const voted = myPollOption !== null;
    const percents = pollPercents(pollCounts);
    options.forEach((option, index) => {
      if (!voted) {
        const button = el("button", "button com-poll-option",
          String(option));
        button.type = "button";
        button.addEventListener("click", () => {
          void votePoll(index);
        });
        wrap.append(button);
        return;
      }
      const row = el("div", "com-poll-result" +
        (myPollOption === index ? " com-poll-mine" : ""));
      const head = el("div", "com-row");
      head.append(
        el("span", "com-row-main", String(option) +
          (myPollOption === index ? " · " + s.pollVoted : "")),
        el("span", "muted small",
          percents[index] + "% · " +
          (pollCounts[index] || 0) + s.pollVotes));
      const bar = el("div", "com-poll-bar");
      const fill = el("div", "com-poll-fill");
      fill.style.width = percents[index] + "%";
      bar.append(fill);
      row.append(head, bar);
      wrap.append(row);
    });
  }

  return { setUser };
}
