// «A jogar agora» — widget do site C_A OS.
//
// Mostra quem está a jogar Minecraft agora através do C_A Launcher.
// Os dados vivem na Realtime Database em `playingNow/{uid}` e são
// escritos pelo Launcher (heartbeat). Só quem tem sessão C_A iniciada
// lê a lista: sem sessão mostramos apenas o convite para entrar e não
// lemos nada da base de dados.
//
// Uso: pôr `<div id="playing-now"></div>` na página, ligar
// `playing-now.css` e carregar este ficheiro como módulo:
//   <script type="module" src="playing-now.js"></script>
// Sem o elemento #playing-now, o módulo não faz nada (nem inicializa
// o Firebase), por isso pode ser incluído em qualquer página.
//
// `freshPlayers(data, now)` é um helper puro exportado para testes:
// recebe o objeto cru de `playingNow` e devolve só as entradas
// recentes (updatedAt nos últimos 90 s), normalizadas e ordenadas.

export const FRESH_WINDOW_MS = 90_000;

// Normaliza e filtra as entradas de `playingNow`.
// Aceita aliases de campos (nick/name, version/mcVersion,
// server/serverName, updatedAt/timestamp) para não partir se o
// Launcher mudar um nome. Devolve [{ uid, nick, version, server,
// updatedAt }] ordenado do mais recente para o mais antigo.
export function freshPlayers(data, now = Date.now()) {
  if (!data || typeof data !== "object") return [];
  const cutoff = now - FRESH_WINDOW_MS;
  const players = [];
  for (const [uid, entry] of Object.entries(data)) {
    if (!entry || typeof entry !== "object") continue;
    const updatedAt = Number(entry.updatedAt ?? entry.timestamp);
    if (!Number.isFinite(updatedAt) || updatedAt <= cutoff) continue;
    const nick = String(entry.nick ?? entry.name ?? entry.displayName ?? "").trim();
    if (!nick) continue;
    players.push({
      uid,
      nick,
      version: String(entry.version ?? entry.mcVersion ?? "").trim(),
      server: String(entry.server ?? entry.serverName ?? "").trim(),
      updatedAt,
    });
  }
  players.sort((a, b) => b.updatedAt - a.updatedAt);
  return players;
}

const STRINGS = {
  pt: {
    title: "🎮 A jogar agora",
    lead: "Quem está no Minecraft neste momento, pelo C_A Launcher.",
    signIn: "Entra com a tua conta C_A para veres quem está a jogar agora.",
    signInButton: "Entrar",
    loading: "A carregar quem está a jogar…",
    empty: "Ninguém está a jogar neste momento. Abre o C_A Launcher e sê o primeiro!",
    error:
      "Não foi possível ler quem está a jogar. As regras novas da base de dados podem ainda não estar publicadas — tenta mais tarde.",
    version: "Minecraft",
    server: "Servidor",
    singleplayer: "Um jogador",
  },
  en: {
    title: "🎮 Playing now",
    lead: "Who is in Minecraft right now, through the C_A Launcher.",
    signIn: "Sign in with your C_A account to see who is playing now.",
    signInButton: "Sign in",
    loading: "Loading who is playing…",
    empty: "Nobody is playing right now. Open the C_A Launcher and be the first!",
    error:
      "Could not load who is playing. The new database rules may not be published yet — try again later.",
    version: "Minecraft",
    server: "Server",
    singleplayer: "Singleplayer",
  },
};

function currentLang() {
  const lang = (document.documentElement.lang || "pt").toLowerCase();
  return lang.startsWith("en") ? "en" : "pt";
}

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text != null) node.textContent = text;
  return node;
}

async function init(root) {
  let lang = currentLang();
  let state = { kind: "loading" }; // loading | signed-out | players | error
  let lastData = null;

  function render() {
    const t = STRINGS[lang];
    root.textContent = "";
    root.classList.add("pn-widget");

    const header = el("div", "pn-header");
    header.append(el("h2", "pn-title", t.title));
    if (state.kind === "players") {
      const count = freshPlayers(lastData, Date.now()).length;
      header.append(el("span", "pn-count", String(count)));
    }
    root.append(header, el("p", "pn-lead", t.lead));

    if (state.kind === "loading") {
      root.append(el("p", "pn-status", t.loading));
      return;
    }
    if (state.kind === "signed-out") {
      const box = el("div", "pn-signin");
      box.append(el("p", "pn-status", t.signIn));
      const link = el("a", "pn-button", t.signInButton);
      link.href = "conta.html";
      box.append(link);
      root.append(box);
      return;
    }
    if (state.kind === "error") {
      const box = el("p", "pn-error", t.error);
      box.setAttribute("role", "alert");
      root.append(box);
      return;
    }
    // players
    const players = freshPlayers(lastData, Date.now());
    if (!players.length) {
      root.append(el("p", "pn-empty", t.empty));
      return;
    }
    const list = el("ul", "pn-list");
    for (const player of players) {
      const item = el("li", "pn-player");
      item.append(el("span", "pn-dot", ""));
      const main = el("span", "pn-main");
      main.append(el("strong", "pn-nick", player.nick));
      const details = [];
      if (player.version) details.push(`${t.version} ${player.version}`);
      details.push(player.server ? `${t.server}: ${player.server}` : t.singleplayer);
      main.append(el("span", "pn-details", details.join(" · ")));
      item.append(main);
      list.append(item);
    }
    root.append(list);
  }

  render();

  // Língua: segue <html lang> e o evento cao-language, se existir.
  document.addEventListener("cao-language", (event) => {
    const next = String(event?.detail?.lang ?? event?.detail ?? "").toLowerCase();
    lang = next.startsWith("en") ? "en" : next.startsWith("pt") ? "pt" : currentLang();
    render();
  });

  // Re-render periódico para as entradas expirarem aos 90 s mesmo
  // sem novos dados da base de dados.
  setInterval(() => {
    if (state.kind === "players") render();
  }, 15_000);

  try {
    const [{ initializeApp, getApps }, { getAuth, onAuthStateChanged },
           { getDatabase, ref, onValue }, { default: firebaseConfig }] =
      await Promise.all([
        import("https://www.gstatic.com/firebasejs/10.12.0/firebase-app.js"),
        import("https://www.gstatic.com/firebasejs/10.12.0/firebase-auth.js"),
        import("https://www.gstatic.com/firebasejs/10.12.0/firebase-database.js"),
        import("./firebase-config.js"),
      ]);

    // Reutiliza a app Firebase da página se app.js já a inicializou.
    const app = getApps().length ? getApps()[0] : initializeApp(firebaseConfig);
    const auth = getAuth(app);
    const db = getDatabase(app);

    let unsubscribePlayers = null;
    onAuthStateChanged(auth, (user) => {
      if (unsubscribePlayers) {
        unsubscribePlayers();
        unsubscribePlayers = null;
      }
      if (!user) {
        // Sem sessão não lemos dados nenhuns.
        state = { kind: "signed-out" };
        lastData = null;
        render();
        return;
      }
      state = { kind: "loading" };
      render();
      unsubscribePlayers = onValue(
        ref(db, "playingNow"),
        (snapshot) => {
          lastData = snapshot.val();
          state = { kind: "players" };
          render();
        },
        () => {
          // Erro visível e honesto (ex.: regras novas ainda por colar).
          state = { kind: "error" };
          render();
        },
      );
    });
  } catch {
    state = { kind: "error" };
    render();
  }
}

// Só inicializa no browser e se a página tiver o elemento.
if (typeof document !== "undefined") {
  const start = () => {
    const root = document.getElementById("playing-now");
    if (root) init(root);
  };
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", start, { once: true });
  } else {
    start();
  }
}
