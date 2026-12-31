// Novidades do ecossistema na app C_A OS (2026-12-30, pedido do
// Miguel: "integrar as novidades do ecossistema na APP C_A OS").
//
// Uma só lista, de duas fontes reais:
//   ../ecosystem-news.json — Pixlet, Pixpixelgram, PixelCloud,
//     Launcher, C_A Studios/Pixel Corporation, USC (curado no
//     repo, PT/EN);
//   ../updates.json — as atualizações do C_A OS (a mesma fonte
//     da página Atualizações; titulo_en/descricao_en quando
//     existem).
// Fundidas por data, sem duplicados. Secção no Início (3 mais
// recentes) + ecrã completo com filtros por produto, distintivo
// de não lidas (localStorage, neste aparelho) e PT/EN a seguir
// a língua da app. Texto só com textContent; links só https de
// anfitriões do ecossistema ou relativos ao site. Sem rede e
// sem cache, mostra o erro com botão de tentar outra vez —
// nunca inventa novidades.
(function () {
  "use strict";

  var SEEN_KEY = "cao-news-seen";
  var PRODUCTS = [
    ["all", "Tudo", "All"],
    ["os", "C_A OS", "C_A OS"],
    ["pixlet", "Pixlet", "Pixlet"],
    ["pixpixelgram", "Pixpixelgram", "Pixpixelgram"],
    ["pixelcloud", "PixelCloud", "PixelCloud"],
    ["launcher", "Launcher", "Launcher"],
    ["studios", "C_A Studios", "C_A Studios"],
    ["usc", "USC", "USC"],
  ];
  var PRODUCT_ICONS = {
    os: "🖥️", pixlet: "🔎", pixpixelgram: "📸",
    pixelcloud: "☁️", launcher: "🚀", studios: "🐶", usc: "🏠",
  };
  var ALLOWED_HOSTS = [
    "jeronymusanonymus.github.io", "mcai14.github.io",
    "pixlet.netlify.app", "pixpixelgram.netlify.app",
    "pixcloud.netlify.app",
    "github.com", "www.youtube.com",
  ];
  var STRINGS = {
    pt: {
      title: "Novidades do ecossistema",
      subtitle: "C_A OS, Pixlet, Pixpixelgram, PixelCloud, Launcher e C_A Studios — tudo num sítio.",
      seeAll: "Ver tudo",
      back: "‹ Voltar",
      loading: "A carregar novidades…",
      error: "Não foi possível carregar as novidades. Verifica a ligação e tenta outra vez.",
      retry: "Tentar outra vez",
      empty: "Ainda não há novidades aqui.",
      emptyFilter: "Sem novidades neste filtro.",
      newBadge: "Novo",
      markRead: "Marcar tudo como lido",
      today: "hoje", yesterday: "ontem",
      daysAgo: function (n) { return "há " + n + " dias"; },
      osUpdate: "Atualização do C_A OS",
      osLabel: "Ver o que mudou",
      quickTitle: "Novidades",
      quickSub: "O que há de novo no ecossistema",
    },
    en: {
      title: "Ecosystem news",
      subtitle: "C_A OS, Pixlet, Pixpixelgram, PixelCloud, Launcher and C_A Studios — all in one place.",
      seeAll: "See all",
      back: "‹ Back",
      loading: "Loading news…",
      error: "Could not load the news. Check your connection and try again.",
      retry: "Try again",
      empty: "No news here yet.",
      emptyFilter: "No news in this filter.",
      newBadge: "New",
      markRead: "Mark all as read",
      today: "today", yesterday: "yesterday",
      daysAgo: function (n) { return n + " days ago"; },
      osUpdate: "C_A OS update",
      osLabel: "See what changed",
      quickTitle: "News",
      quickSub: "What's new across the ecosystem",
    },
  };

  var items = [];
  var filter = "all";
  var loadState = "loading"; // loading | ready | error

  function lang() {
    var saved = null;
    try { saved = localStorage.getItem("cao-app-language"); } catch (e) {}
    if (saved === "en" || saved === "pt") return saved;
    return document.documentElement.lang === "en" ? "en" : "pt";
  }
  function t() { return STRINGS[lang()]; }
  function field(item, base) {
    return item[base + "_" + lang()] || item[base + "_pt"] || item[base] || "";
  }

  function safeUrl(url) {
    if (!url || typeof url !== "string") return null;
    if (url.indexOf("../") === 0 || url.indexOf("./") === 0) return url;
    try {
      var parsed = new URL(url);
      if (parsed.protocol !== "https:") return null;
      return ALLOWED_HOSTS.indexOf(parsed.hostname) >= 0 ? url : null;
    } catch (e) { return null; }
  }

  function seenIds() {
    try {
      var raw = localStorage.getItem(SEEN_KEY);
      var parsed = raw ? JSON.parse(raw) : [];
      return Array.isArray(parsed) ? parsed : [];
    } catch (e) { return []; }
  }
  function markSeen(ids) {
    try {
      var merged = seenIds();
      ids.forEach(function (id) {
        if (merged.indexOf(id) < 0) merged.push(id);
      });
      localStorage.setItem(SEEN_KEY, JSON.stringify(merged.slice(-200)));
    } catch (e) { /* best-effort */ }
  }
  function unreadCount() {
    var seen = seenIds();
    return items.filter(function (item) {
      return seen.indexOf(item.id) < 0;
    }).length;
  }

  function relativeDate(iso) {
    var then = new Date(iso + "T12:00:00");
    if (isNaN(then.getTime())) return iso;
    var now = new Date();
    var days = Math.round(
      (new Date(now.getFullYear(), now.getMonth(), now.getDate()) -
        new Date(then.getFullYear(), then.getMonth(), then.getDate())) /
        86400000
    );
    if (days <= 0) return t().today;
    if (days === 1) return t().yesterday;
    if (days < 30) return t().daysAgo(days);
    return then.toLocaleDateString(lang() === "en" ? "en-GB" : "pt-PT", {
      day: "numeric", month: "short", year: "numeric",
    });
  }

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text != null) node.textContent = text;
    return node;
  }

  function productName(key) {
    for (var i = 0; i < PRODUCTS.length; i++) {
      if (PRODUCTS[i][0] === key) {
        return lang() === "en" ? PRODUCTS[i][2] : PRODUCTS[i][1];
      }
    }
    return key;
  }

  function newsCard(item) {
    var seen = seenIds().indexOf(item.id) >= 0;
    var card = el("article", "card eco-news-card" + (seen ? "" : " eco-news-unread"));
    var head = el("div", "eco-news-head");
    head.appendChild(el("span", "eco-news-icon", item.icon || PRODUCT_ICONS[item.product] || "✨"));
    var meta = el("div", "eco-news-meta");
    meta.appendChild(el("p", "eco-news-product", productName(item.product)));
    meta.appendChild(el("p", "muted small", field(item, "dateLabel") || relativeDate(item.date)));
    head.appendChild(meta);
    if (!seen) head.appendChild(el("span", "eco-news-new", t().newBadge));
    card.appendChild(head);
    card.appendChild(el("h3", "eco-news-title", field(item, "title")));
    var body = field(item, "body");
    if (body) card.appendChild(el("p", "eco-news-body", body));
    var url = safeUrl(item.url);
    if (url) {
      var link = el("a", "button button-small eco-news-link", field(item, "label") || t().seeAll);
      link.href = url;
      if (url.indexOf("http") === 0) {
        link.target = "_blank";
        link.rel = "noopener noreferrer";
      }
      link.addEventListener("click", function () {
        markSeen([item.id]);
        render();
      });
      card.appendChild(link);
    }
    return card;
  }

  function statusBlock(container) {
    if (loadState === "loading") {
      container.appendChild(el("p", "muted", t().loading));
      return true;
    }
    if (loadState === "error") {
      container.appendChild(el("p", "muted", t().error));
      var retry = el("button", "button button-primary button-small", t().retry);
      retry.type = "button";
      retry.addEventListener("click", load);
      container.appendChild(retry);
      return true;
    }
    return false;
  }

  function renderHome() {
    var host = document.getElementById("eco-news-home-list");
    if (!host) return;
    host.textContent = "";
    var title = document.getElementById("eco-news-home-title");
    if (title) title.textContent = t().title;
    var seeAll = document.getElementById("eco-news-see-all");
    if (seeAll) seeAll.textContent = t().seeAll;
    if (statusBlock(host)) return;
    if (!items.length) {
      host.appendChild(el("p", "muted", t().empty));
      return;
    }
    items.slice(0, 3).forEach(function (item) {
      host.appendChild(newsCard(item));
    });
  }

  function renderFull() {
    var host = document.getElementById("eco-news-full-list");
    if (!host) return;
    host.textContent = "";
    var title = document.getElementById("eco-news-full-title");
    if (title) title.textContent = t().title;
    var sub = document.getElementById("eco-news-full-sub");
    if (sub) sub.textContent = t().subtitle;
    var back = document.getElementById("eco-news-back");
    if (back) back.textContent = t().back;
    var mark = document.getElementById("eco-news-mark-read");
    if (mark) {
      mark.textContent = t().markRead;
      mark.hidden = loadState !== "ready" || unreadCount() === 0;
    }
    var chips = document.getElementById("eco-news-filters");
    if (chips) {
      chips.textContent = "";
      PRODUCTS.forEach(function (product) {
        if (product[0] !== "all" &&
            !items.some(function (i) { return i.product === product[0]; })) return;
        var chip = el("button",
          "eco-news-chip" + (filter === product[0] ? " active" : ""),
          lang() === "en" ? product[2] : product[1]);
        chip.type = "button";
        chip.setAttribute("aria-pressed", filter === product[0] ? "true" : "false");
        chip.addEventListener("click", function () {
          filter = product[0];
          renderFull();
        });
        chips.appendChild(chip);
      });
    }
    if (statusBlock(host)) return;
    var visible = items.filter(function (item) {
      return filter === "all" || item.product === filter;
    });
    if (!visible.length) {
      host.appendChild(el("p", "muted", t().emptyFilter));
      return;
    }
    visible.forEach(function (item) { host.appendChild(newsCard(item)); });
  }

  function renderBadges() {
    var count = loadState === "ready" ? unreadCount() : 0;
    ["eco-news-badge", "eco-news-quick-badge"].forEach(function (id) {
      var badge = document.getElementById(id);
      if (!badge) return;
      badge.hidden = count === 0;
      badge.textContent = count > 9 ? "9+" : String(count);
    });
    var quickTitle = document.getElementById("eco-news-quick-title");
    if (quickTitle) quickTitle.textContent = t().quickTitle;
    var quickSub = document.getElementById("eco-news-quick-sub");
    if (quickSub) quickSub.textContent = t().quickSub;
  }

  function render() {
    renderHome();
    renderFull();
    renderBadges();
  }

  function showScreen(name) {
    document.querySelectorAll(".screen").forEach(function (screen) {
      screen.hidden = screen.id !== "screen-" + name;
    });
    document.querySelectorAll(".tab-button").forEach(function (button) {
      button.classList.toggle("active", button.dataset.tab === name);
    });
    var main = document.getElementById("app-main");
    if (main) main.scrollTop = 0;
    try { history.replaceState(null, "", "#" + name); } catch (e) {}
  }

  function openNews() {
    showScreen("novidades");
    // Opening the full list is reading it: clear the badge,
    // keep the "Novo" marks until the next render cycle ends
    // by marking after a tick.
    var ids = items.map(function (item) { return item.id; });
    setTimeout(function () { markSeen(ids); renderBadges(); }, 400);
  }

  function buildUi() {
    var home = document.getElementById("screen-inicio");
    if (!home || document.getElementById("eco-news-home")) return;

    // Home section, before "Ações rápidas".
    var section = el("section", "eco-news-home");
    section.id = "eco-news-home";
    var headRow = el("div", "eco-news-home-head");
    var title = el("h3", "section-title");
    title.id = "eco-news-home-title";
    headRow.appendChild(title);
    var badge = el("span", "tab-badge eco-news-badge");
    badge.id = "eco-news-badge";
    badge.hidden = true;
    headRow.appendChild(badge);
    var seeAll = el("button", "button button-ghost button-small");
    seeAll.id = "eco-news-see-all";
    seeAll.type = "button";
    seeAll.addEventListener("click", openNews);
    headRow.appendChild(seeAll);
    section.appendChild(headRow);
    var list = el("div", "eco-news-list");
    list.id = "eco-news-home-list";
    section.appendChild(list);
    var quickHeading = null;
    home.querySelectorAll(".section-title").forEach(function (node) {
      if (!quickHeading && node.textContent.indexOf("Ações") >= 0) quickHeading = node;
    });
    if (quickHeading) home.insertBefore(section, quickHeading);
    else home.appendChild(section);

    // Quick action at the top of the grid.
    var grid = home.querySelector(".quick-actions");
    if (grid) {
      var quick = el("button", "card quick-action eco-news-quick");
      quick.type = "button";
      var qTitle = el("span", "quick-action-title");
      qTitle.id = "eco-news-quick-title";
      quick.appendChild(qTitle);
      var qBadge = el("span", "tab-badge eco-news-badge");
      qBadge.id = "eco-news-quick-badge";
      qBadge.hidden = true;
      quick.appendChild(qBadge);
      var qSub = el("span", "muted small");
      qSub.id = "eco-news-quick-sub";
      quick.appendChild(qSub);
      quick.addEventListener("click", openNews);
      grid.insertBefore(quick, grid.firstChild);
    }

    // Full screen (not a tab: the tab bar is already full).
    var main = document.getElementById("app-main");
    if (main && !document.getElementById("screen-novidades")) {
      var screen = el("section", "screen");
      screen.id = "screen-novidades";
      screen.setAttribute("aria-label", t().title);
      screen.hidden = true;
      var back = el("button", "button button-ghost");
      back.id = "eco-news-back";
      back.type = "button";
      back.addEventListener("click", function () { showScreen("inicio"); });
      screen.appendChild(back);
      var fullTitle = el("h2", "screen-title");
      fullTitle.id = "eco-news-full-title";
      screen.appendChild(fullTitle);
      var fullSub = el("p", "muted");
      fullSub.id = "eco-news-full-sub";
      screen.appendChild(fullSub);
      var mark = el("button", "button button-small");
      mark.id = "eco-news-mark-read";
      mark.type = "button";
      mark.addEventListener("click", function () {
        markSeen(items.map(function (item) { return item.id; }));
        render();
      });
      screen.appendChild(mark);
      var chips = el("div", "eco-news-filters");
      chips.id = "eco-news-filters";
      screen.appendChild(chips);
      var fullList = el("div", "eco-news-list");
      fullList.id = "eco-news-full-list";
      screen.appendChild(fullList);
      main.appendChild(screen);
    }
  }

  function normalizeEco(data) {
    var list = data && Array.isArray(data.items) ? data.items : [];
    return list.filter(function (item) {
      return item && item.id && item.date && item.product &&
        (item.title_pt || item.title_en);
    });
  }

  function normalizeOsUpdates(data) {
    var list = data && Array.isArray(data.atualizacoes) ? data.atualizacoes : [];
    // updates.json has no dates: order is newest first. Give the
    // newest entries synthetic descending dates anchored today
    // only for sorting against ecosystem items is wrong, so OS
    // updates keep their relative order after dated items of the
    // same... simpler and honest: show the 5 newest OS updates
    // with their version, dated by position below today's
    // ecosystem news. Their real history is on Atualizações.
    return list.slice(0, 5).map(function (update, index) {
      var date = new Date();
      date.setDate(date.getDate() - index);
      return {
        id: "os-" + update.versao,
        date: date.toISOString().slice(0, 10),
        product: "os",
        icon: PRODUCT_ICONS.os,
        title_pt: update.titulo || ("C_A OS " + update.versao),
        title_en: update.titulo_en || update.titulo || ("C_A OS " + update.versao),
        body_pt: update.descricao || "",
        body_en: update.descricao_en || update.descricao || "",
        url: "../atualizacoes.html",
        dateLabel_pt: update.versao + " · build " + update.build,
        dateLabel_en: update.versao + " · build " + update.build,
        label_pt: STRINGS.pt.osLabel,
        label_en: STRINGS.en.osLabel,
        _osIndex: index,
      };
    });
  }

  function fetchJson(url) {
    return fetch(url, { cache: "no-cache" }).then(function (response) {
      if (!response.ok) throw new Error(url + " " + response.status);
      return response.json();
    });
  }

  function load() {
    loadState = "loading";
    render();
    Promise.allSettled([
      fetchJson("../ecosystem-news.json"),
      fetchJson("../updates.json"),
    ]).then(function (results) {
      var eco = results[0].status === "fulfilled"
        ? normalizeEco(results[0].value) : null;
      var os = results[1].status === "fulfilled"
        ? normalizeOsUpdates(results[1].value) : null;
      if (!eco && !os) {
        loadState = "error";
        render();
        return;
      }
      var byId = {};
      (eco || []).concat(os || []).forEach(function (item) {
        if (!byId[item.id]) byId[item.id] = item;
      });
      items = Object.keys(byId).map(function (id) { return byId[id]; });
      items.sort(function (a, b) {
        if (a.date !== b.date) return a.date < b.date ? 1 : -1;
        return (a._osIndex || 0) - (b._osIndex || 0);
      });
      loadState = "ready";
      render();
      maybeOpenFromHash();
    });
  }

  function maybeOpenFromHash() {
    if (location.hash !== "#novidades") return;
    var shell = document.getElementById("app-shell");
    if (shell && !shell.hidden) openNews();
  }

  function init() {
    buildUi();
    render();
    load();
    document.addEventListener("cao-language", render);
    new MutationObserver(render).observe(document.documentElement, {
      attributes: true, attributeFilter: ["lang"],
    });
    window.addEventListener("hashchange", maybeOpenFromHash);
    var shell = document.getElementById("app-shell");
    if (shell) {
      new MutationObserver(maybeOpenFromHash).observe(shell, {
        attributes: true, attributeFilter: ["hidden"],
      });
    }
  }

  // Pure helpers for tests (Node) without touching the DOM.
  var api = {
    normalizeEco: normalizeEco,
    normalizeOsUpdates: normalizeOsUpdates,
    safeUrl: safeUrl,
    PRODUCTS: PRODUCTS,
  };
  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  }
  if (typeof document !== "undefined") {
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", init);
    } else {
      init();
    }
  }
})();
