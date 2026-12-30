// Fake OS (admin-only): the app pretends to be a home screen —
// wallpaper, status bar, desktop icons, widgets, dock, app drawer
// and draggable windows. It is a presentation layer over the real
// app: every control inside the windows calls the same code the
// tabs use (admin terminal commands, theme/language preferences,
// friend-push toggle, test notification, GitHub stats). Nothing
// here fakes data; what is not wired says so. Only the admin
// session can open it (the nav button is hidden for everyone
// else, and open() re-checks), and hiding is presentation — the
// Firestore/RTDB rules remain the security boundary.

export const FAKE_OS_APPS = [
  "terminal",
  "utilizadores",
  "relatorios",
  "shield",
  "mensagens",
  "amigos",
  "galo",
  "paixel",
  "estatisticas",
  "definicoes",
  "relogio",
];

const STRINGS = {
  pt: {
    terminal: "Terminal", utilizadores: "Utilizadores",
    relatorios: "Relatórios", shield: "Shield",
    mensagens: "Mensagens", amigos: "Amigos", galo: "Jogo do galo",
    paixel: "PAixel AI", estatisticas: "Estatísticas",
    definicoes: "Definições", relogio: "Relógio",
    exit: "Sair do OS", lock: "Bloquear", drawer: "Todas as apps",
    unlock: "Toca para desbloquear (visual)",
    lockNote: "Ecrã de bloqueio visual — a sessão continua iniciada.",
    online: "online", offline: "offline",
    notifications: "notificações por ver",
    friendsOnline: "amigos online",
    noFriendsOnline: "Nenhum amigo online agora.",
    noConversations: "Sem conversas ainda.",
    openInApp: "Abrir na app",
    wallpaper: "Mudar papel de parede",
    widgets: "Widgets ligados/desligados",
    theme: "Tema", language: "Idioma",
    friendPush: "Push direto de amigos",
    testNotification: "Enviar notificação de teste",
    authMode: "Modo de entrada",
    devices: "Dispositivos registados",
    nickPlaceholder: "@nick do utilizador",
    reasonPlaceholder: "Motivo (obrigatório para punir)",
    show: "Ver premium", grant: "Atribuir", revoke: "Retirar premium",
    punish: "Punir", unpunish: "Levantar punição",
    punishments: "Punições", accessLog: "Registo de acessos",
    reports: "Reports da wiki", warnings: "Avisos de hack",
    status: "Estado", whoami: "Quem sou",
    statsError: "Não foi possível ler as estatísticas do GitHub agora.",
    statsLoading: "A ler do GitHub…",
    stars: "Estrelas", forks: "Forks", issues: "Issues abertas",
    updated: "Última atualização",
    commandPlaceholder: "Escreve help para ver os comandos…",
    run: "Executar",
    galoNote: "O jogo abre no ecrã próprio da app.",
    paixelNote: "A PAixel abre nas Mensagens da app.",
    shieldNote: "Dispositivos, aprovações e alertas vivem no separador Shield.",
    minimize: "Minimizar", maximize: "Maximizar", close: "Fechar",
  },
  en: {
    terminal: "Terminal", utilizadores: "Users",
    relatorios: "Reports", shield: "Shield",
    mensagens: "Messages", amigos: "Friends", galo: "Tic-tac-toe",
    paixel: "PAixel AI", estatisticas: "Statistics",
    definicoes: "Settings", relogio: "Clock",
    exit: "Exit OS", lock: "Lock", drawer: "All apps",
    unlock: "Tap to unlock (visual)",
    lockNote: "Visual lock screen — the session stays signed in.",
    online: "online", offline: "offline",
    notifications: "unseen notifications",
    friendsOnline: "friends online",
    noFriendsOnline: "No friends online right now.",
    noConversations: "No conversations yet.",
    openInApp: "Open in the app",
    wallpaper: "Change wallpaper",
    widgets: "Toggle widgets",
    theme: "Theme", language: "Language",
    friendPush: "Direct friend push",
    testNotification: "Send test notification",
    authMode: "Sign-in mode",
    devices: "Registered devices",
    nickPlaceholder: "User @nick",
    reasonPlaceholder: "Reason (required to punish)",
    show: "Show premium", grant: "Grant", revoke: "Revoke premium",
    punish: "Punish", unpunish: "Lift punishment",
    punishments: "Punishments", accessLog: "Access log",
    reports: "Wiki reports", warnings: "Hack warnings",
    status: "Status", whoami: "Who am I",
    statsError: "Could not read GitHub statistics right now.",
    statsLoading: "Reading from GitHub…",
    stars: "Stars", forks: "Forks", issues: "Open issues",
    updated: "Last updated",
    commandPlaceholder: "Type help to see the commands…",
    run: "Run",
    galoNote: "The game opens on its own app screen.",
    paixelNote: "PAixel opens in the app Messages.",
    shieldNote: "Devices, approvals and alerts live in the Shield tab.",
    minimize: "Minimize", maximize: "Maximize", close: "Close",
  },
};

const ICONS = {
  terminal: ">_", utilizadores: "👥", relatorios: "🚩",
  shield: "🛡️", mensagens: "💬", amigos: "🧑‍🤝‍🧑", galo: "❌",
  paixel: "🤖", estatisticas: "📊", definicoes: "⚙️", relogio: "🕐",
};

const WALLPAPERS = ["laranja", "azul", "roxo", "verde", "rosa"];

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

export function initFakeOs(ctx) {
  const root = document.getElementById("fake-os");
  if (!root) return { open() {}, close() {}, isOpen: () => false };
  const t = () => STRINGS[ctx.language() === "en" ? "en" : "pt"];
  let open = false;
  let zTop = 10;
  let clockTimer = null;
  const windows = new Map();

  root.textContent = "";
  const statusBar = el("div", "fos-statusbar");
  const statusClock = el("span", "fos-status-clock", "--:--");
  const statusRight = el("span", "fos-status-right", "");
  statusBar.append(statusClock, statusRight);
  const desktop = el("div", "fos-desktop");
  const widgets = el("div", "fos-widgets");
  const iconGrid = el("div", "fos-icons");
  desktop.append(widgets, iconGrid);
  const windowLayer = el("div", "fos-windows");
  const dock = el("nav", "fos-dock");
  const drawer = el("div", "fos-drawer");
  drawer.hidden = true;
  const menu = el("div", "fos-menu");
  menu.hidden = true;
  const lockScreen = el("div", "fos-lockscreen");
  lockScreen.hidden = true;
  root.append(statusBar, desktop, windowLayer, dock, drawer, menu, lockScreen);

  function wallpaper() {
    try {
      const saved = localStorage.getItem("cao-fakeos-wallpaper");
      return WALLPAPERS.includes(saved) ? saved : "laranja";
    } catch (error) {
      return "laranja";
    }
  }
  function applyWallpaper(name) {
    root.dataset.wallpaper = name;
    try {
      localStorage.setItem("cao-fakeos-wallpaper", name);
    } catch (error) {}
  }
  function widgetsOn() {
    try {
      return localStorage.getItem("cao-fakeos-widgets") !== "off";
    } catch (error) {
      return true;
    }
  }

  function tickClock() {
    const now = new Date();
    const lang = ctx.language() === "en" ? "en-GB" : "pt-PT";
    statusClock.textContent = now.toLocaleTimeString(lang, {
      hour: "2-digit", minute: "2-digit",
    });
    const date = now.toLocaleDateString(lang, {
      weekday: "short", day: "numeric", month: "short",
    });
    const net = navigator.onLine ? t().online : t().offline;
    statusRight.textContent = `${date} · ${net}`;
    if (navigator.getBattery) {
      navigator.getBattery().then((battery) => {
        if (open) {
          statusRight.textContent =
            `${date} · ${net} · 🔋${Math.round(battery.level * 100)}%`;
        }
      }).catch(() => {});
    }
    renderWidgets(now);
  }

  function renderWidgets(now = new Date()) {
    widgets.hidden = !widgetsOn();
    if (widgets.hidden) return;
    const lang = ctx.language() === "en" ? "en-GB" : "pt-PT";
    widgets.textContent = "";
    const clockWidget = el("div", "fos-widget fos-widget-clock");
    clockWidget.append(
      el("div", "fos-widget-time", now.toLocaleTimeString(lang, {
        hour: "2-digit", minute: "2-digit",
      })),
      el("div", "fos-widget-sub", now.toLocaleDateString(lang, {
        weekday: "long", day: "numeric", month: "long",
      }))
    );
    const notifWidget = el("button", "fos-widget fos-widget-button");
    notifWidget.type = "button";
    notifWidget.append(
      el("div", "fos-widget-big", String(ctx.notificationsCount())),
      el("div", "fos-widget-sub", t().notifications)
    );
    notifWidget.addEventListener("click", () => openApp("shield"));
    const friendsWidget = el("button", "fos-widget fos-widget-button");
    friendsWidget.type = "button";
    friendsWidget.append(
      el("div", "fos-widget-big", String(ctx.friendsOnline().length)),
      el("div", "fos-widget-sub", t().friendsOnline)
    );
    friendsWidget.addEventListener("click", () => openApp("amigos"));
    widgets.append(clockWidget, notifWidget, friendsWidget);
  }

  function appButton(id, className) {
    const button = el("button", className);
    button.type = "button";
    button.dataset.fosApp = id;
    button.append(
      el("span", "fos-icon-glyph", ICONS[id]),
      el("span", "fos-icon-label", t()[id])
    );
    button.addEventListener("click", () => {
      drawer.hidden = true;
      openApp(id);
    });
    return button;
  }

  function renderDesktop() {
    iconGrid.textContent = "";
    for (const id of FAKE_OS_APPS) {
      iconGrid.append(appButton(id, "fos-icon"));
    }
    drawer.textContent = "";
    const drawerGrid = el("div", "fos-drawer-grid");
    for (const id of FAKE_OS_APPS) {
      drawerGrid.append(appButton(id, "fos-icon"));
    }
    drawer.append(el("h2", "fos-drawer-title", t().drawer), drawerGrid);
    renderDock();
    renderWidgets();
  }

  function renderDock() {
    dock.textContent = "";
    for (const id of ["terminal", "mensagens", "shield", "definicoes"]) {
      dock.append(appButton(id, "fos-dock-app"));
    }
    for (const [id, win] of windows) {
      if (["terminal", "mensagens", "shield", "definicoes"].includes(id)) {
        continue;
      }
      const button = appButton(id, "fos-dock-app fos-dock-running");
      if (win.minimized) button.classList.add("fos-dock-minimized");
      dock.append(button);
    }
    const drawerButton = el("button", "fos-dock-app");
    drawerButton.type = "button";
    drawerButton.append(
      el("span", "fos-icon-glyph", "▦"),
      el("span", "fos-icon-label", t().drawer)
    );
    drawerButton.addEventListener("click", () => {
      drawer.hidden = !drawer.hidden;
    });
    const lockButton = el("button", "fos-dock-app");
    lockButton.type = "button";
    lockButton.append(
      el("span", "fos-icon-glyph", "🔒"),
      el("span", "fos-icon-label", t().lock)
    );
    lockButton.addEventListener("click", showLock);
    const exitButton = el("button", "fos-dock-app fos-dock-exit");
    exitButton.type = "button";
    exitButton.append(
      el("span", "fos-icon-glyph", "⏻"),
      el("span", "fos-icon-label", t().exit)
    );
    exitButton.addEventListener("click", close);
    dock.append(drawerButton, lockButton, exitButton);
  }

  function showLock() {
    const now = new Date();
    const lang = ctx.language() === "en" ? "en-GB" : "pt-PT";
    lockScreen.textContent = "";
    const unlock = el("button", "fos-unlock", t().unlock);
    unlock.type = "button";
    unlock.addEventListener("click", () => {
      lockScreen.hidden = true;
    windows.clear();
    windowLayer.textContent = "";
    });
    lockScreen.append(
      el("div", "fos-lock-time", now.toLocaleTimeString(lang, {
        hour: "2-digit", minute: "2-digit",
      })),
      el("div", "fos-lock-date", now.toLocaleDateString(lang, {
        weekday: "long", day: "numeric", month: "long",
      })),
      el("p", "fos-lock-note", t().lockNote),
      unlock
    );
    lockScreen.hidden = false;
  }

  function focusWindow(id) {
    const win = windows.get(id);
    if (!win) return;
    win.minimized = false;
    win.node.hidden = false;
    win.node.style.zIndex = String(++zTop);
    renderDock();
  }

  function openApp(id) {
    if (!FAKE_OS_APPS.includes(id)) return;
    if (windows.has(id)) {
      focusWindow(id);
      return;
    }
    const node = el("section", "fos-window");
    node.dataset.fosWindow = id;
    const titlebar = el("header", "fos-titlebar");
    const title = el("span", "fos-title", `${ICONS[id]} ${t()[id]}`);
    const controls = el("span", "fos-controls");
    const minButton = el("button", "fos-control", "—");
    minButton.type = "button";
    minButton.setAttribute("aria-label", t().minimize);
    const maxButton = el("button", "fos-control", "▢");
    maxButton.type = "button";
    maxButton.setAttribute("aria-label", t().maximize);
    const closeButton = el("button", "fos-control fos-control-close", "✕");
    closeButton.type = "button";
    closeButton.setAttribute("aria-label", t().close);
    controls.append(minButton, maxButton, closeButton);
    titlebar.append(title, controls);
    const body = el("div", "fos-window-body");
    node.append(titlebar, body);
    windowLayer.append(node);
    const offset = (windows.size % 5) * 18;
    node.style.left = `${12 + offset}px`;
    node.style.top = `${54 + offset}px`;
    const win = { node, body, minimized: false, maximized: false };
    windows.set(id, win);
    node.style.zIndex = String(++zTop);
    node.addEventListener("pointerdown", () => {
      node.style.zIndex = String(++zTop);
    });
    minButton.addEventListener("click", () => {
      win.minimized = true;
      node.hidden = true;
      renderDock();
    });
    maxButton.addEventListener("click", () => {
      win.maximized = !win.maximized;
      node.classList.toggle("fos-window-max", win.maximized);
    });
    closeButton.addEventListener("click", () => {
      windows.delete(id);
      node.remove();
      renderDock();
    });
    makeDraggable(node, titlebar, win);
    renderAppBody(id, body);
    renderDock();
  }

  function makeDraggable(node, handle, win) {
    handle.addEventListener("pointerdown", (event) => {
      if (event.target.closest(".fos-control") || win.maximized) return;
      const rect = node.getBoundingClientRect();
      const rootRect = root.getBoundingClientRect();
      const dx = event.clientX - rect.left;
      const dy = event.clientY - rect.top;
      handle.setPointerCapture(event.pointerId);
      const move = (moveEvent) => {
        const x = Math.min(
          Math.max(moveEvent.clientX - rootRect.left - dx, -rect.width + 80),
          rootRect.width - 60
        );
        const y = Math.min(
          Math.max(moveEvent.clientY - rootRect.top - dy, 34),
          rootRect.height - 90
        );
        node.style.left = `${x}px`;
        node.style.top = `${y}px`;
      };
      const up = () => {
        handle.removeEventListener("pointermove", move);
        handle.removeEventListener("pointerup", up);
        handle.removeEventListener("pointercancel", up);
      };
      handle.addEventListener("pointermove", move);
      handle.addEventListener("pointerup", up);
      handle.addEventListener("pointercancel", up);
    });
  }

  function logBox() {
    const log = el("div", "fos-log");
    log.setAttribute("role", "log");
    return {
      node: log,
      print(text) {
        log.append(el("div", "fos-log-line", text));
        log.scrollTop = log.scrollHeight;
      },
      clear() {
        log.textContent = "";
      },
    };
  }

  function commandRow(placeholder, onSubmit) {
    const form = el("form", "fos-command-row");
    const input = el("input", "fos-input");
    input.type = "text";
    input.placeholder = placeholder;
    input.autocomplete = "off";
    input.autocapitalize = "none";
    const submit = el("button", "fos-button fos-button-primary", t().run);
    submit.type = "submit";
    form.append(input, submit);
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      const value = input.value;
      input.value = "";
      onSubmit(value);
    });
    return form;
  }

  function actionButton(label, onClick) {
    const button = el("button", "fos-button", label);
    button.type = "button";
    button.addEventListener("click", onClick);
    return button;
  }

  function renderAppBody(id, body) {
    const s = t();
    body.textContent = "";
    if (id === "terminal" || id === "relatorios") {
      const log = logBox();
      const run = (command) =>
        ctx.runCommand(command, log.print, log.clear);
      if (id === "relatorios") {
        const row = el("div", "fos-button-row");
        row.append(
          actionButton(s.reports, () => run("reports")),
          actionButton(s.warnings, () => run("warnings")),
          actionButton(s.punishments, () => run("punishments")),
          actionButton(s.status, () => run("status")),
          actionButton(s.whoami, () => run("whoami"))
        );
        body.append(row, log.node);
      } else {
        body.append(
          log.node,
          commandRow(s.commandPlaceholder, (value) => {
            if (value.trim()) run(value);
          })
        );
        log.print("Terminal de administração — escreve help.");
      }
      return;
    }
    if (id === "utilizadores") {
      const log = logBox();
      const nick = el("input", "fos-input");
      nick.type = "text";
      nick.placeholder = s.nickPlaceholder;
      nick.autocapitalize = "none";
      const reason = el("input", "fos-input");
      reason.type = "text";
      reason.placeholder = s.reasonPlaceholder;
      const tier = el("select", "fos-input");
      for (const value of ["starter", "premium", "plus"]) {
        const option = el("option", "", value);
        option.value = value;
        tier.append(option);
      }
      const kind = el("select", "fos-input");
      for (const value of ["warn", "suspend", "ban"]) {
        const option = el("option", "", value);
        option.value = value;
        kind.append(option);
      }
      const target = () => nick.value.trim();
      const run = (command) => {
        if (!target()) {
          log.print(s.nickPlaceholder);
          return;
        }
        ctx.runCommand(command, log.print, log.clear);
      };
      const row1 = el("div", "fos-button-row");
      row1.append(
        actionButton(s.show, () => run(`premium show ${target()}`)),
        tier,
        actionButton(s.grant, () =>
          run(`premium grant ${target()} ${tier.value}`)),
        actionButton(s.revoke, () => run(`premium revoke ${target()}`))
      );
      const row2 = el("div", "fos-button-row");
      row2.append(
        kind,
        actionButton(s.punish, () =>
          run(`punish ${target()} ${kind.value} ${reason.value.trim()}`)),
        actionButton(s.unpunish, () => run(`unpunish ${target()}`)),
        actionButton(s.accessLog, () => run(`accesslog ${target()}`))
      );
      body.append(nick, reason, row1, row2, log.node);
      return;
    }
    if (id === "shield") {
      body.append(
        el("p", "fos-note", s.shieldNote),
        el("p", "fos-note", `${s.authMode}: ${ctx.authMode()}`),
        el("p", "fos-note", `${s.devices}: ${ctx.devicesCount()}`),
        el("p", "fos-note",
          `${ctx.notificationsCount()} ${s.notifications}`),
        actionButton(s.testNotification, () => ctx.testNotification()),
        actionButton(s.openInApp, () => {
          close();
          ctx.openTab("shield");
        })
      );
      return;
    }
    if (id === "mensagens") {
      const list = el("div", "fos-list");
      const conversations = ctx.conversations();
      if (conversations.length === 0) {
        list.append(el("p", "fos-note", s.noConversations));
      }
      for (const conversation of conversations) {
        const row = el("button", "fos-list-row");
        row.type = "button";
        row.append(
          el("span", "fos-list-name",
            conversation.name + (conversation.unread ? " •" : "")),
          el("span", "fos-list-sub", conversation.preview || "")
        );
        row.addEventListener("click", () => {
          close();
          ctx.openTab("mensagens");
        });
        list.append(row);
      }
      body.append(list);
      return;
    }
    if (id === "amigos") {
      const list = el("div", "fos-list");
      const friends = ctx.friendsOnline();
      if (friends.length === 0) {
        list.append(el("p", "fos-note", s.noFriendsOnline));
      }
      for (const friend of friends) {
        const row = el("div", "fos-list-row");
        row.append(
          el("span", "fos-list-name", `🟢 ${friend.name}`),
          el("span", "fos-list-sub", friend.presence || "")
        );
        list.append(row);
      }
      body.append(list, actionButton(s.openInApp, () => {
        close();
        ctx.openTab("amigos");
      }));
      return;
    }
    if (id === "galo" || id === "paixel") {
      body.append(
        el("p", "fos-note", id === "galo" ? s.galoNote : s.paixelNote),
        actionButton(s.openInApp, () => {
          close();
          ctx.openTab(id === "galo" ? "jogo" : "mensagens");
        })
      );
      return;
    }
    if (id === "estatisticas") {
      const status = el("p", "fos-note", s.statsLoading);
      body.append(status);
      fetch(ctx.githubApi)
        .then((response) => {
          if (!response.ok) throw new Error("github");
          return response.json();
        })
        .then((data) => {
          status.textContent = "";
          const grid = el("div", "fos-stat-grid");
          const stat = (label, value) => {
            const card = el("div", "fos-stat");
            card.append(
              el("div", "fos-widget-big", String(value)),
              el("div", "fos-widget-sub", label)
            );
            return card;
          };
          grid.append(
            stat(s.stars, data.stargazers_count ?? "—"),
            stat(s.forks, data.forks_count ?? "—"),
            stat(s.issues, data.open_issues_count ?? "—")
          );
          body.append(grid, el("p", "fos-note",
            `${s.updated}: ${data.updated_at || "—"}`));
        })
        .catch(() => {
          status.textContent = s.statsError;
        });
      return;
    }
    if (id === "definicoes") {
      const themeSelect = el("select", "fos-input");
      for (const [value, label] of [
        ["auto", "Auto"], ["dark", "Dark"], ["light", "Light"],
      ]) {
        const option = el("option", "", label);
        option.value = value;
        themeSelect.append(option);
      }
      themeSelect.value = ctx.theme();
      themeSelect.addEventListener("change", () =>
        ctx.setTheme(themeSelect.value));
      const languageSelect = el("select", "fos-input");
      for (const [value, label] of [["pt", "Português"], ["en", "English"]]) {
        const option = el("option", "", label);
        option.value = value;
        languageSelect.append(option);
      }
      languageSelect.value = ctx.language();
      languageSelect.addEventListener("change", () => {
        ctx.setLanguage(languageSelect.value);
        renderDesktop();
        renderAppBody(id, body);
      });
      const pushState = ctx.friendPushState();
      const pushToggle = el("input", "fos-checkbox");
      pushToggle.type = "checkbox";
      pushToggle.checked = pushState.checked;
      pushToggle.disabled = pushState.disabled;
      pushToggle.addEventListener("change", () =>
        ctx.setFriendPush(pushToggle.checked));
      const pushLabel = el("label", "fos-check-row");
      pushLabel.append(pushToggle, el("span", "", s.friendPush));
      const field = (label, control) => {
        const wrap = el("label", "fos-field");
        wrap.append(el("span", "", label), control);
        return wrap;
      };
      body.append(
        field(s.theme, themeSelect),
        field(s.language, languageSelect),
        pushLabel,
        actionButton(s.wallpaper, cycleWallpaper),
        actionButton(s.widgets, toggleWidgets)
      );
      return;
    }
    if (id === "relogio") {
      const now = new Date();
      const lang = ctx.language() === "en" ? "en-GB" : "pt-PT";
      body.append(el("div", "fos-big-clock", now.toLocaleTimeString(lang, {
        hour: "2-digit", minute: "2-digit", second: "2-digit",
      })));
      const year = now.getFullYear();
      const month = now.getMonth();
      const first = new Date(year, month, 1);
      const days = new Date(year, month + 1, 0).getDate();
      const grid = el("div", "fos-calendar");
      for (let i = 0; i < (first.getDay() + 6) % 7; i++) {
        grid.append(el("span", "fos-cal-day", ""));
      }
      for (let day = 1; day <= days; day++) {
        const cell = el("span", "fos-cal-day", String(day));
        if (day === now.getDate()) cell.classList.add("fos-cal-today");
        grid.append(cell);
      }
      body.append(
        el("p", "fos-note", now.toLocaleDateString(lang, {
          month: "long", year: "numeric",
        })),
        grid
      );
    }
  }

  function cycleWallpaper() {
    const next =
      WALLPAPERS[(WALLPAPERS.indexOf(wallpaper()) + 1) % WALLPAPERS.length];
    applyWallpaper(next);
  }
  function toggleWidgets() {
    try {
      localStorage.setItem(
        "cao-fakeos-widgets", widgetsOn() ? "off" : "on");
    } catch (error) {}
    renderWidgets();
  }

  function showMenu(x, y) {
    menu.textContent = "";
    menu.append(
      actionButton(t().wallpaper, () => {
        cycleWallpaper();
        menu.hidden = true;
      }),
      actionButton(t().widgets, () => {
        toggleWidgets();
        menu.hidden = true;
      }),
      actionButton(t().lock, () => {
        menu.hidden = true;
        showLock();
      }),
      actionButton(t().exit, () => {
        menu.hidden = true;
        close();
      })
    );
    menu.style.left = `${Math.min(x, root.clientWidth - 230)}px`;
    menu.style.top = `${Math.min(y, root.clientHeight - 220)}px`;
    menu.hidden = false;
  }
  desktop.addEventListener("contextmenu", (event) => {
    event.preventDefault();
    showMenu(event.clientX, event.clientY);
  });
  let longPressTimer = null;
  desktop.addEventListener("pointerdown", (event) => {
    if (event.target.closest("button")) return;
    longPressTimer = setTimeout(
      () => showMenu(event.clientX, event.clientY), 550);
  });
  for (const type of ["pointerup", "pointercancel", "pointermove"]) {
    desktop.addEventListener(type, () => clearTimeout(longPressTimer));
  }
  root.addEventListener("pointerdown", (event) => {
    if (!menu.hidden && !event.target.closest(".fos-menu")) {
      menu.hidden = true;
    }
  });

  function openFakeOs() {
    if (!ctx.isAdmin()) return;
    open = true;
    root.hidden = false;
    applyWallpaper(wallpaper());
    renderDesktop();
    tickClock();
    clearInterval(clockTimer);
    clockTimer = setInterval(tickClock, 15000);
  }
  function close() {
    open = false;
    root.hidden = true;
    drawer.hidden = true;
    menu.hidden = true;
    lockScreen.hidden = true;
    clearInterval(clockTimer);
  }

  return { open: openFakeOs, close, isOpen: () => open, openApp };
}
