// Catálogo gigante da Wiki do C_A OS — gerado por combinações, honesto:
// 200 guias (25 temas x 8 contextos), 3.000 artigos (50 PCs x 60 tarefas)
// e 10.000.000 combinações de roteiro de vídeo (200 x 50 x 10 idiomas x
// 5 níveis x 4 formatos x 5 durações). Combinações NÃO são vídeos gravados
// nem artigos escritos/testados um a um: são gerados no browser a partir
// de modelos revistos, para a Wiki escalar sem pesar a página.
(function () {
  "use strict";
  var $ = function (id) { return document.getElementById(id); };
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function norm(s) {
    return String(s || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
  }
  function store(key, fallback) {
    try { var v = JSON.parse(localStorage.getItem(key)); return v == null ? fallback : v; }
    catch (e) { return fallback; }
  }
  function save(key, value) {
    try { localStorage.setItem(key, JSON.stringify(value)); } catch (e) {}
  }

  // ---------- Guias: 25 temas x 8 contextos = 200 ----------
  var TEMAS = [
    ["Instalar o C_A OS", "instalacao", "💾", "Do download ao primeiro arranque, sem saltar avisos."],
    ["Preparar uma pen USB de instalação", "instalacao", "🔌", "Gravar a ISO com verificação e arrancar pela pen."],
    ["Instalar sem pen a partir do Windows", "instalacao", "🪟", "O instalador sem pen: preflight, espaço e reinício único."],
    ["Fazer dual-boot com o Windows", "instalacao", "⚖️", "C_A OS ao lado do Windows, sem apagar o Windows."],
    ["Experimentar sem instalar (live)", "instalacao", "👀", "Ver o ambiente completo antes de decidir instalar."],
    ["Entrar na conta e aprovar o 2FA", "conta", "🔐", "PIN, aprovação com 1 toque e dispositivos."],
    ["Recuperar o acesso à conta", "conta", "🛟", "O que fazer quando a palavra-passe ou o 2FA falham."],
    ["Gerir dispositivos no C_A Shield", "conta", "🛡️", "Ver, renomear e revogar dispositivos com sessão."],
    ["Atualizar o C_A OS em segurança", "problemas", "⬆️", "Definições → C_A Update, guardar antes do reinício."],
    ["Recuperar de um ecrã preto no arranque", "problemas", "⬛", "Bootlogo preso, recovery e os passos por ordem."],
    ["Arranque preso ou em ciclo de recuperação", "problemas", "🔁", "Sair do ciclo sem apagar os teus ficheiros."],
    ["Ligar o Wi-Fi e resolver sem-internet", "problemas", "📶", "Rede, palavra-passe e o que verificar primeiro."],
    ["Teclado sem @ ou com layout errado", "problemas", "⌨️", "PT/US, acentos e símbolos no sítio certo."],
    ["Som, microfone e chamadas", "problemas", "🎧", "Saída, entrada e permissões de microfone."],
    ["Imprimir e digitalizar", "problemas", "🖨️", "Adicionar impressora, imprimir PDF e testar."],
    ["Instalar aplicações da Loja", "instalacao", "🛍️", "Loja C_A, Flatpak e o que cada fonte significa."],
    ["Usar o Office e o Solitaire da Microsoft", "conta", "📄", "Word/Excel/PowerPoint/Outlook web e Solitaire oficial."],
    ["Modo Como o Windows", "instalacao", "🪟", "Barra de tarefas, Iniciar e hábitos do Windows."],
    ["Modo Fácil para quem está a começar", "instalacao", "🏠", "Botões grandes, ajuda guiada e sem terminal."],
    ["Jogar Minecraft com o C_A Launcher", "instalacao", "⛏️", "Perfis, mods, HUD e Turbo sem promessas de FPS."],
    ["Fazer cópias de segurança", "problemas", "💾", "Ficheiros importantes fora do disco do sistema."],
    ["Libertar espaço no disco", "problemas", "🧹", "Ver o que ocupa, apagar com segurança."],
    ["Acelerar um PC antigo", "problemas", "🚀", "Arranque limpo, apps pesadas e limites honestos."],
    ["Partilhar ficheiros em casa (Ponte)", "conta", "🌉", "C_A Ponte na rede local, com código e cuidado."],
    ["Reportar um erro bem reportado", "problemas", "🐞", "Foto do erro, versão e passos que reproduzem."]
  ];
  var CONTEXTOS = [
    "no Windows", "no Mac Intel", "num portátil antigo", "num PC de secretária",
    "em dual-boot", "sem pen USB", "para a família", "para a escola e o trabalho"
  ];
  var GUIAS = [];
  TEMAS.forEach(function (t, ti) {
    CONTEXTOS.forEach(function (ctx, ci) {
      GUIAS.push({
        id: "g" + (ti * 8 + ci), tipo: "guia", cat: t[1], emoji: t[2],
        titulo: t[0] + " " + ctx, desc: t[3],
        tema: t[0], contexto: ctx, hue: (ti * 37 + ci * 13) % 360
      });
    });
  });

  // ---------- Artigos: 50 PCs x 60 tarefas = 3.000 ----------
  // Modelos genéricos populares. Nenhum artigo afirma teste neste modelo
  // exato; a tecla de boot é a típica da marca/família.
  var PCS = [
    ["Lenovo IdeaPad Slim 3", "Fn+F12 (menu de boot) ou F2 (BIOS); botão Novo em alguns modelos"],
    ["Lenovo ThinkPad T480", "F12 (menu de boot) ou Enter e depois F12"],
    ["Lenovo ThinkPad X1 Carbon", "F12 (menu de boot) ou F1 (BIOS)"],
    ["Lenovo IdeaPad 3", "Fn+F12 ou botão Novo lateral"],
    ["Lenovo Legion 5", "F12 (menu de boot) ou F2 (BIOS)"],
    ["HP EliteBook 840", "Esc e depois F9 (menu de boot)"],
    ["HP ProBook 450", "Esc e depois F9 (menu de boot)"],
    ["HP Pavilion 15", "Esc e depois F9 (menu de boot)"],
    ["HP Envy x360", "Esc e depois F9 (menu de boot)"],
    ["HP EliteDesk 800", "Esc e depois F9 (menu de boot)"],
    ["Dell Latitude 5420", "F12 (menu de boot) ou F2 (BIOS)"],
    ["Dell XPS 13", "F12 (menu de boot) ou F2 (BIOS)"],
    ["Dell Inspiron 15", "F12 (menu de boot) ou F2 (BIOS)"],
    ["Dell Precision 3561", "F12 (menu de boot) ou F2 (BIOS)"],
    ["Dell OptiPlex 7080", "F12 (menu de boot) ou F2 (BIOS)"],
    ["Asus VivoBook 15", "Esc (menu de boot) ou F2 (BIOS)"],
    ["Asus ZenBook 14", "Esc (menu de boot) ou F2 (BIOS)"],
    ["Asus TUF Gaming F15", "Esc (menu de boot) ou F2 (BIOS)"],
    ["Asus ROG Strix G15", "Esc (menu de boot) ou F2 (BIOS)"],
    ["Acer Aspire 5", "F12 (menu de boot, pode precisar de ativar na BIOS) ou F2"],
    ["Acer Swift 3", "F12 (menu de boot) ou F2 (BIOS)"],
    ["Acer Nitro 5", "F12 (menu de boot) ou F2 (BIOS)"],
    ["MSI Modern 14", "F11 (menu de boot) ou Delete (BIOS)"],
    ["MSI Katana GF66", "F11 (menu de boot) ou Delete (BIOS)"],
    ["Samsung Galaxy Book", "F10 (menu de boot) ou F2 (BIOS)"],
    ["LG gram 14", "F10 (menu de boot) ou F2 (BIOS)"],
    ["Huawei MateBook D15", "F12 (menu de boot) ou F2 (BIOS)"],
    ["Xiaomi RedmiBook 15", "F12 (menu de boot) ou F2 (BIOS)"],
    ["Apple MacBook Air Intel", "Manter ⌥ Option ao ligar e escolher EFI Boot"],
    ["Apple MacBook Pro Intel", "Manter ⌥ Option ao ligar e escolher EFI Boot"],
    ["Apple iMac Intel", "Manter ⌥ Option ao ligar e escolher EFI Boot"],
    ["Apple Mac mini Intel", "Manter ⌥ Option ao ligar e escolher EFI Boot"],
    ["Toshiba Satellite Pro", "F12 (menu de boot) ou F2 (BIOS)"],
    ["Fujitsu LifeBook", "F12 (menu de boot) ou F2 (BIOS)"],
    ["Razer Blade 14", "F12 (menu de boot) ou F1/Delete (BIOS)"],
    ["Gigabyte Aorus 15", "F12 (menu de boot) ou F2/Delete (BIOS)"],
    ["Medion Akoya", "F12 ou F8 (menu de boot), F2 (BIOS)"],
    ["Positivo Motion", "F7/F12 (menu de boot) ou F2 (BIOS)"],
    ["Chuwi HeroBook", "F7 (menu de boot) ou Esc/Delete (BIOS)"],
    ["PC montado Asus (placa-mãe)", "F8 (menu de boot) ou Delete (BIOS)"],
    ["PC montado MSI (placa-mãe)", "F11 (menu de boot) ou Delete (BIOS)"],
    ["PC montado Gigabyte (placa-mãe)", "F12 (menu de boot) ou Delete (BIOS)"],
    ["PC montado ASRock (placa-mãe)", "F11 (menu de boot) ou F2/Delete (BIOS)"],
    ["Intel NUC", "F10 (menu de boot) ou F2 (BIOS)"],
    ["Minisforum mini PC", "F7 (menu de boot) ou Delete (BIOS)"],
    ["Beelink mini PC", "F7 (menu de boot) ou Delete (BIOS)"],
    ["Microsoft Surface Laptop", "Manter Volume+ ao ligar (UEFI) e ordem de boot"],
    ["Microsoft Surface Pro", "Manter Volume+ ao ligar (UEFI) e ordem de boot"],
    ["Chromebook (modo desenvolvedor)", "Esc+Refresh+Power; requer modo desenvolvedor, processo avançado"],
    ["Portátil genérico UEFI", "F12, F11, F10, F9 ou Esc ao ligar (varia por marca)"]
  ];
  var TAREFAS = [
    "Instalar o C_A OS", "Arrancar pela pen USB", "Entrar na BIOS/UEFI",
    "Desligar o Secure Boot (só se for preciso)", "Ativar o arranque USB",
    "Fazer dual-boot com o Windows", "Instalar sem pen", "Experimentar em live",
    "Recuperar o arranque", "Ecrã preto ao ligar", "Não aparece a pen no boot",
    "A pen abre o Windows outra vez", "Wi-Fi não aparece", "Wi-Fi liga mas sem internet",
    "Bluetooth não emparelha", "Som sem saída", "Microfone sem som",
    "Webcam não detetada", "Teclado sem @", "Touchpad não responde",
    "Rato USB não responde", "Ecrã com resolução errada", "Segundo monitor não detetado",
    "Brilho não muda", "Suspender não acorda", "Bateria gasta depressa",
    "Ventoinhas sempre no máximo", "PC aquece a jogar", "Disco cheio",
    "SSD não aparece no instalador", "Partição não encolhe", "BitLocker bloqueia a instalação",
    "Atualização presa", "Updater diz que está atualizado mas não está",
    "Loja não instala apps", "Chrome/Chromium não abre", "Discord sem áudio na chamada",
    "Minecraft não arranca", "Launcher não guarda conta/versão", "HUD não aparece no jogo",
    "Mods em conflito", "Impressora não imprime", "Scanner não detetado",
    "Telemóvel ligado por USB não aparece", "Pen USB não monta", "Disco externo NTFS só de leitura",
    "Conta não entra", "2FA não chega", "Dispositivo revogado no Shield",
    "Esqueci a palavra-passe local", "Relógio com hora errada", "Idioma do sistema errado",
    "Letras pequenas demais", "Modo Como o Windows", "Modo Fácil",
    "Office da Microsoft no C_A OS", "Solitaire da Microsoft", "Cópia de segurança antes de instalar",
    "Apagar o C_A OS e voltar só ao Windows", "Vender/dar o PC com o C_A OS limpo"
  ];
  function catTarefa(i) {
    if (i < 12 || i === 31 || i === 58 || i === 59) return "instalacao";
    if (i >= 46 && i <= 49) return "conta";
    return "problemas";
  }
  var ARTIGOS = [];
  PCS.forEach(function (pc, pi) {
    TAREFAS.forEach(function (tarefa, ti) {
      ARTIGOS.push({
        id: "a" + (pi * 60 + ti), tipo: "artigo", cat: catTarefa(ti),
        emoji: ti < 12 ? "💾" : (ti >= 46 && ti <= 49 ? "🔐" : "🛠"),
        titulo: tarefa + " — " + pc[0],
        desc: "Passos para " + pc[0] + ", com a tecla de boot típica e os avisos de admin/backup.",
        pc: pc[0], boot: pc[1], tarefa: tarefa, hue: (pi * 29 + ti * 7) % 360
      });
    });
  });
  var TODOS = GUIAS.concat(ARTIGOS);

  // ---------- Estado / grelha ----------
  var grid = $("wiki-cat-grid"), countEl = $("wiki-cat-count"),
      moreBtn = $("wiki-cat-more"), section = $("wiki-catalogo"),
      detail = $("wiki-cat-detail"), search = $("wiki-search");
  if (!grid || !section) return;
  var chip = "todos", shown = 48, filtered = TODOS, current = null;

  function thumb(item) {
    return '<span class="wiki-thumb" style="--hue:' + item.hue + '">' +
      '<span class="wiki-thumb-emoji" aria-hidden="true">' + item.emoji + "</span>" +
      '<span class="wiki-thumb-title">' + esc(item.titulo) + "</span>" +
      '<span class="wiki-thumb-badge">' + (item.tipo === "guia" ? "Guia" : "Artigo · PC") + "</span></span>";
  }
  function render() {
    grid.innerHTML = "";
    filtered.slice(0, shown).forEach(function (item) {
      var b = document.createElement("button");
      b.type = "button"; b.className = "wiki-card";
      b.setAttribute("aria-label", "Abrir: " + item.titulo);
      b.innerHTML = thumb(item) +
        '<span class="wiki-card-meta"><span class="wiki-avatar wiki-avatar-sm" aria-hidden="true">C_A</span>' +
        '<span class="wiki-card-text"><strong>' + esc(item.titulo) + "</strong>" +
        "<small>C_A Studios · Wiki gerada</small><small>" + esc(item.desc) + "</small></span></span>";
      b.addEventListener("click", function () { openItem(item.id, true); });
      grid.appendChild(b);
    });
    countEl.textContent = filtered.length.toLocaleString("pt-PT") +
      (filtered.length === 1 ? " resultado" : " resultados") +
      " · a mostrar " + Math.min(shown, filtered.length).toLocaleString("pt-PT") +
      " (200 guias + 3.000 artigos gerados por combinação; carrega mais ou procura pelo teu PC/tema)";
    moreBtn.hidden = shown >= filtered.length;
    section.hidden = chip === "videos" || chip === "roteiros";
  }
  function apply() {
    var q = norm((search && search.value) || "").trim();
    filtered = TODOS.filter(function (item) {
      var okChip =
        chip === "todos" ? true :
        chip === "guias" ? item.tipo === "guia" :
        chip === "artigos" || chip === "pcs" ? item.tipo === "artigo" :
        chip === "instalacao" || chip === "conta" || chip === "problemas" ? item.cat === chip :
        false;
      if (!okChip) return false;
      if (!q) return true;
      return norm(item.titulo + " " + item.desc + " " + (item.pc || "") + " " +
        (item.tema || "") + " " + (item.tarefa || "")).includes(q);
    });
    shown = 48;
    render();
  }
  moreBtn.addEventListener("click", function () { shown += 48; render(); });
  if (search) search.addEventListener("input", apply);
  document.querySelectorAll(".wiki-chip").forEach(function (c) {
    c.addEventListener("click", function () {
      chip = c.dataset.chip;
      var rot = $("wiki-roteiros");
      if (rot) rot.hidden = chip !== "roteiros" && chip !== "todos";
      apply();
    });
  });

  // ---------- Corpo gerado ----------
  function passos(item) {
    var boot = item.boot || "a tecla de boot do teu PC (F12/F11/F9/Esc, ou Fn+F12 em muitos Lenovo)";
    var alvo = item.pc ? " no " + item.pc : " " + (item.contexto || "");
    return [
      "Antes de começar: liga o PC à corrente, guarda o trabalho aberto e faz cópia dos ficheiros importantes para fora do disco. Se o passo pedir admin/palavra-passe, é normal — mas nunca mostres a palavra-passe a ninguém nem em vídeos.",
      "Confirma a versão: Definições → C_A Update mostra a versão instalada. Muitos problemas antigos já estão corrigidos nas versões novas; atualiza primeiro se houver update (o update reinicia sozinho, por isso guarda tudo antes).",
      "Para «" + (item.tarefa || item.tema) + "»" + alvo + ": segue a ordem — primeiro o caminho gráfico (Definições/Loja/ajuda guiada), só depois caminhos avançados. O terminal fica escondido de propósito; só aparece escrevendo cao-secret-terminal na pesquisa, e só para quem sabe o que está a fazer.",
      "Se envolver arrancar por pen/BIOS neste PC: desliga por completo (não suspender), liga e prime logo " + boot + ". Escolhe a entrada UEFI da pen, se existir. A ISO atual já tem Secure Boot assinado (shim Microsoft + GRUB Debian), por isso em princípio não é preciso desligar o Secure Boot.",
      "Se o Windows usar BitLocker, mexer em partições/arranque pode pedir a chave de recuperação. Confirma que a tens guardada antes de instalar em dual-boot ou sem pen — o instalador sem pen recusa BitLocker ligado de propósito.",
      "Testa o resultado: reinicia uma vez, confirma que entra no ambiente de trabalho sem recovery/atalhos manuais, e abre a app/coisa que estavas a arranjar. Tira uma foto do ecrã se algo falhar — a foto do erro exato vale mais que dez descrições.",
      "Se falhar: anota a versão do C_A OS, o modelo do PC e a mensagem exata, e reporta na Wiki/app. Não apagues partições ao acaso para «tentar outra vez»: apagar a partição errada apaga o Windows e os ficheiros."
    ];
  }
  function openItem(id, scroll) {
    var item = TODOS.find(function (x) { return x.id === id; });
    if (!item) return;
    current = item;
    detail.hidden = false;
    $("wiki-cat-title").textContent = item.titulo;
    $("wiki-cat-meta").textContent =
      (item.tipo === "guia" ? "📄 Guia gerado" : "🖥 Artigo gerado por PC") +
      " · C_A Studios · modelo revisto, gerado por combinação — não é um texto escrito nem testado só para este caso exato.";
    $("wiki-cat-body").innerHTML =
      "<p>" + esc(item.desc) + "</p><ol>" +
      passos(item).map(function (p) { return "<li>" + esc(p) + "</li>"; }).join("") +
      "</ol><p><strong>Honesto:</strong> este " + (item.tipo === "guia" ? "guia" : "artigo") +
      " faz parte do catálogo gerado da Wiki (200 guias + 3.000 artigos). Os passos são os do C_A OS atual" +
      (item.pc ? " adaptados ao " + esc(item.pc) + " (tecla de boot típica: " + esc(item.boot) + ")" : "") +
      ", mas este modelo/contexto exato pode variar. Se algo aqui estiver errado para o teu PC, reporta — é assim que o modelo melhora para todos.</p>";
    renderCatComments(); renderCatLike(); renderRelated(item);
    window.history.replaceState(null, "", "#" + item.id);
    if (scroll) detail.scrollIntoView({ behavior: "smooth" });
  }
  function renderRelated(item) {
    var box = $("wiki-cat-related"); box.innerHTML = "";
    TODOS.filter(function (x) {
      return x.id !== item.id &&
        (item.pc ? x.pc === item.pc : x.tema === item.tema);
    }).slice(0, 6).forEach(function (x) {
      var b = document.createElement("button");
      b.type = "button"; b.className = "wiki-upnext-card";
      b.innerHTML = '<span class="wiki-thumb wiki-thumb-sm" style="--hue:' + x.hue + '">' +
        '<span class="wiki-thumb-emoji" aria-hidden="true">' + x.emoji + "</span></span>" +
        '<span class="wiki-card-text"><strong>' + esc(x.titulo) + "</strong>" +
        "<small>Wiki gerada</small></span>";
      b.addEventListener("click", function () { openItem(x.id, true); });
      box.appendChild(b);
    });
  }
  $("wiki-cat-back").addEventListener("click", function () {
    detail.hidden = true; current = null;
    window.history.replaceState(null, "", location.pathname + location.search);
    section.scrollIntoView({ behavior: "smooth" });
  });
  // Gosto/partilhar/comentários locais (mesmas chaves dos vídeos)
  function renderCatLike() {
    var on = current && store("cao-wiki-likes", {})[current.id];
    var btn = $("wiki-cat-like");
    btn.setAttribute("aria-pressed", on ? "true" : "false");
    btn.classList.toggle("is-on", Boolean(on));
    $("wiki-cat-like-label").textContent = on ? "Gostei" : "Gosto";
  }
  $("wiki-cat-like").addEventListener("click", function () {
    if (!current) return;
    var l = store("cao-wiki-likes", {}); l[current.id] = !l[current.id];
    save("cao-wiki-likes", l); renderCatLike();
  });
  $("wiki-cat-share").addEventListener("click", function () {
    var url = location.origin + location.pathname + "#" + (current ? current.id : "");
    var done = function () { $("wiki-cat-share-status").textContent = "Link copiado: " + url; };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(url).then(done, function () {
        $("wiki-cat-share-status").textContent = url; });
    } else $("wiki-cat-share-status").textContent = url;
  });
  function renderCatComments() {
    var list = $("wiki-cat-comments-list"); list.innerHTML = "";
    var items = (current && store("cao-wiki-comments", {})[current.id]) || [];
    $("wiki-cat-comments-count").textContent = items.length;
    if (!items.length) {
      var li = document.createElement("li");
      li.className = "meta";
      li.textContent = "Ainda sem comentários neste aparelho (ficam só aqui, não são públicos).";
      list.appendChild(li); return;
    }
    items.slice().reverse().forEach(function (c, revIdx) {
      var idx = items.length - 1 - revIdx;
      var li = document.createElement("li"); li.className = "wiki-comment";
      li.innerHTML = '<span class="wiki-avatar wiki-avatar-sm" aria-hidden="true">🙂</span>' +
        '<span class="wiki-comment-body"><strong>' + esc(c.name || "Visitante") +
        "</strong><p>" + esc(c.text) + "</p></span>";
      var del = document.createElement("button");
      del.type = "button"; del.className = "wiki-text-btn"; del.textContent = "Apagar";
      del.addEventListener("click", function () {
        var all = store("cao-wiki-comments", {});
        all[current.id].splice(idx, 1); save("cao-wiki-comments", all);
        renderCatComments();
      });
      li.appendChild(del); list.appendChild(li);
    });
  }
  $("wiki-cat-comment-form").addEventListener("submit", function (ev) {
    ev.preventDefault();
    if (!current) return;
    var text = $("wiki-cat-comment-text").value.trim();
    if (!text) return;
    var all = store("cao-wiki-comments", {});
    (all[current.id] = all[current.id] || []).push({
      name: $("wiki-cat-comment-name").value.trim(), text: text, ts: Date.now() });
    save("cao-wiki-comments", all);
    $("wiki-cat-comment-text").value = ""; renderCatComments();
  });

  // ---------- Roteiros de vídeo: 10.000.000 combinações ----------
  var IDIOMAS = ["Português", "English", "Español", "Français", "Deutsch",
    "Italiano", "Nederlands", "Polski", "日本語", "한국어"];
  var NIVEIS = ["primeira vez", "iniciante", "intermédio", "avançado", "para ajudar a família"];
  var FORMATOS = ["passo a passo com rato", "só ecrã e voz", "Short vertical", "ao vivo com perguntas"];
  var DURACOES = ["30 segundos", "1 minuto", "3 minutos", "8 minutos", "15 minutos"];
  function fillSelect(id, items, label) {
    var sel = $(id); if (!sel) return;
    items.forEach(function (it, i) {
      var o = document.createElement("option");
      o.value = i; o.textContent = label ? label(it) : it;
      sel.appendChild(o);
    });
  }
  fillSelect("wiki-rot-tema", GUIAS, function (g) { return g.titulo; });
  fillSelect("wiki-rot-pc", PCS, function (p) { return p[0]; });
  fillSelect("wiki-rot-idioma", IDIOMAS);
  fillSelect("wiki-rot-nivel", NIVEIS);
  fillSelect("wiki-rot-formato", FORMATOS);
  fillSelect("wiki-rot-duracao", DURACOES);
  var rotBtn = $("wiki-rot-gerar");
  if (rotBtn) rotBtn.addEventListener("click", function () {
    var guia = GUIAS[Number($("wiki-rot-tema").value) || 0];
    var pc = PCS[Number($("wiki-rot-pc").value) || 0];
    var idioma = IDIOMAS[Number($("wiki-rot-idioma").value) || 0];
    var nivel = NIVEIS[Number($("wiki-rot-nivel").value) || 0];
    var formato = FORMATOS[Number($("wiki-rot-formato").value) || 0];
    var duracao = DURACOES[Number($("wiki-rot-duracao").value) || 0];
    var titulo = guia.titulo + " — " + pc[0] + " (" + idioma + ")";
    var texto =
      "Roteiro de vídeo Wiki (combinação gerada, ainda não gravado)\n" +
      "Título: " + titulo + "\n" +
      "Nível: " + nivel + " · Formato: " + formato + " · Duração: " + duracao + "\n\n" +
      "0:00 Abertura: dizer o que o vídeo resolve e para quem é (" + nivel + ").\n" +
      "Aviso de segurança: admin/palavra-passe nunca se mostra; backup antes de mexer em disco/arranque; BitLocker pode pedir chave de recuperação.\n" +
      "Passo 1: mostrar o ponto de partida no " + pc[0] + " e tocar com o rato em cada sítio antes de clicar.\n" +
      "Passo 2: executar «" + guia.tema + "» " + guia.contexto + ", devagar, nomeando cada botão.\n" +
      "Se envolver boot: desligar por completo, ligar e prime " + pc[1] + "; escolher a entrada UEFI.\n" +
      "Passo 3: mostrar o resultado a funcionar e reiniciar uma vez para provar.\n" +
      "Fecho: o que fazer se falhar + convite a comentar/reportar na Wiki.\n\n" +
      "Grava este roteiro e propõe o vídeo em «Publicar os teus vídeos» — só o Miguel publica, por segurança.";
    $("wiki-rot-output").textContent = texto;
    $("wiki-rot-output").hidden = false;
    var st = $("wiki-suggest-title"), sd = $("wiki-suggest-desc");
    if (st && !st.value) st.value = titulo.slice(0, 90);
    if (sd && !sd.value) sd.value = ("Roteiro gerado: " + formato + ", " + duracao +
      ", nível " + nivel + ". (Envio o ficheiro do vídeo a seguir.)").slice(0, 500);
  });

  // Deep link #g123 / #a1234 (vídeos usam #v=)
  var m = /^#([ga]\d+)$/.exec(location.hash || "");
  apply();
  if (m) openItem(m[1], false);
  // Contagens honestas para quem lê o código/testes
  window.CAO_WIKI_CATALOGO = {
    guias: GUIAS.length, artigos: ARTIGOS.length, pcs: PCS.length,
    tarefas: TAREFAS.length,
    combinacoesRoteiro: GUIAS.length * PCS.length * IDIOMAS.length *
      NIVEIS.length * FORMATOS.length * DURACOES.length
  };
})();
