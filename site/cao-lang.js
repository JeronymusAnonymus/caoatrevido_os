/* C_A OS site/app language: detection, manual PT/EN selector and
   the English phrase pass for the static pages.
 *
 * Rule (Miguel, 30 Dec 2026): English visitors must not land on
 * Portuguese. Precedence: manual saved choice (localStorage
 * "cao-app-language", shared site+app) > account preference
 * (applied by app.js / app/app.js only when there is NO manual
 * choice) > browser locale (pt* -> PT, anything else -> EN).
 *
 * This is a classic script loaded in <head> on every page, so the
 * language is decided before first paint. Pages whose strings are
 * owned by another dictionary (the app PWA, app/app-lang.js) load
 * it with data-no-phrases: detector + selector only, no DOM pass,
 * so the two passes never fight.
 *
 * The phrase pass translates exact Portuguese UI literals (the
 * pages were written in PT) and keeps every original, so switching
 * back to PT restores the page exactly. It never touches user
 * content: message bubbles, conversation previews, names, wiki
 * comments, code/pre, form values, or [data-i18n] elements (those
 * belong to lang.js / app.js).
 */
(function () {
  "use strict";
  var KEY = "cao-app-language";
  var scriptEl = typeof document !== "undefined" ? document.currentScript : null;
  var NO_PHRASES = !!(scriptEl && scriptEl.dataset && scriptEl.dataset.noPhrases != null);

  function fromLocale(languages) {
    var langs = languages && languages.length ? languages : [""];
    for (var i = 0; i < langs.length; i++) {
      var l = String(langs[i] || "").toLowerCase();
      if (!l) continue;
      return l.indexOf("pt") === 0 ? "pt" : "en";
    }
    return "pt";
  }
  function savedChoice(storage) {
    try {
      var v = storage.getItem(KEY);
      return v === "pt" || v === "en" ? v : null;
    } catch (e) {
      return null;
    }
  }
  function detect(storage, languages) {
    var saved = savedChoice(storage);
    return { lang: saved || fromLocale(languages), source: saved ? "saved" : "locale" };
  }

  var nav = typeof navigator !== "undefined" ? navigator : {};
  var store = typeof localStorage !== "undefined" ? localStorage : { getItem: function () { return null; }, setItem: function () {} };
  var detected = detect(store, nav.languages && nav.languages.length ? nav.languages : [nav.language || ""]);
  var current = detected.lang;

  if (typeof window !== "undefined") {
    window.CAO_LANG = current;
    window.CAO_LANG_SOURCE = detected.source;
  }
  if (typeof document !== "undefined" && document.documentElement) {
    document.documentElement.lang = current === "en" ? "en" : "pt-PT";
    if (document.documentElement.dataset) document.documentElement.dataset.caoLang = current;
    // Avoid a Portuguese flash for EN visitors: hide until the
    // phrase pass has run (DOMContentLoaded), with a hard fallback
    // so the page can never stay blank if something throws.
    if (current === "en" && !NO_PHRASES && document.head) {
      var guard = document.createElement("style");
      guard.id = "cao-lang-guard";
      guard.textContent = "body{visibility:hidden!important}";
      document.head.appendChild(guard);
      setTimeout(removeGuard, 2000);
    }
  }
  function removeGuard() {
    var g = typeof document !== "undefined" && document.getElementById("cao-lang-guard");
    if (g) g.remove();
  }

  var PHRASES = {
    "(a ISO atual, com Secure Boot e setup.exe para dual-boot), grava-a numa pen e arranca por ela — sem instalar Python nem comandos. Depois de instalar, o C_A Update mantém-te na": "(the current ISO, with Secure Boot and setup.exe for dual-boot), write it to a USB stick and boot from it — no Python install, no commands. After installing, C_A Update keeps you on",
    "(baseado em Debian 13, honesto) na": "(based on Debian 13, honestly) at",
    "(novo: instalar no Windows e Mac, em inglês),": "(new: installing on Windows and Mac, in English),",
    "), apps e sites que detetam": "), apps and sites that detect",
    ", atualizações gráficas documentadas e o": ", documented graphical updates and the",
    ", três modos de ambiente (incluindo": ", three desktop modes (including",
    ". Instalam-se dentro do C_A OS com": ". They install inside C_A OS with",
    ". Vê a lista completa na": ". See the full list on the",
    ". É a experiência de um utilizador real — não um benchmark — mas mostra o desktop leve a trabalhar bem em hardware antigo.": ". It is one real user's experience — not a benchmark — but it shows the light desktop working well on old hardware.",
    "1 GB ou menos": "1 GB or less",
    "200 guias": "200 guides",
    "24.085 funcionalidades": "24,085 features",
    "2FA por aprovação no telemóvel e modo só-aprovação em dispositivos de confiança": "2FA by phone approval and approval-only mode on trusted devices",
    "3.000 artigos por PC específico": "3,000 articles per specific PC",
    "40 GB ou mais": "40 GB or more",
    "50 funcionalidades, uma a uma": "50 features, one by one",
    "7 vídeos reais": "7 real videos",
    "8 GB ou mais": "8 GB or more",
    "89 aplicações prontas a instalar dentro do C_A OS — da calculadora ao CodePode e ao PAixel — sem saíres do ambiente de trabalho.": "89 apps ready to install inside C_A OS — from the calculator to CodePode and PAixel — without leaving the desktop.",
    "99 ícones exclusivos do C_A OS, gerados na build": "99 exclusive C_A OS icons, generated in the build",
    ": a app QVET Clínica fica fixada na barra do Modo Como o Windows e abre o Go QVET oficial em janela de app, com a sessão guardada. A palavra-passe nunca é guardada por nós, e só endereços HTTPS oficiais são aceites.": ": the QVET Clinic app is pinned to the Like Windows mode bar and opens the official Go QVET in an app window, with the session kept. The password is never stored by us, and only official HTTPS addresses are accepted.",
    "A": "The",
    "A ISO usa shim assinado pela Microsoft + GRUB assinado pela Debian: arranca com Secure Boot ligado, sem mexer na BIOS. Depois de instalar, Definições → C_A Update atualiza graficamente, com todas as versões documentadas.": "The ISO uses a Microsoft-signed shim + Debian-signed GRUB: it boots with Secure Boot on, without touching the BIOS. After installing, Settings → C_A Update updates graphically, with every version documented.",
    "Além do registo de 24.085 funcionalidades espalhadas pelo OS, estas são 50 funcionalidades reais e nomeadas do C_A OS — todas já construídas e publicadas, sem promessas futuras.": "Beyond the registry of 24,085 features spread across the OS, these are 50 real, named C_A OS features — all already built and published, no future promises.",
    "Amigos pelo @nick único da conta": "Friends by the account's unique @nick",
    "Apps e sites detetam": "Apps and sites detect",
    "Apps novas": "New apps",
    "Arranca da pen ou do disco para um desktop Liquid Glass com dock, Launchpad e Spotlight. O terminal fica escondido no uso normal — ninguém precisa de comandos para usar o C_A OS.": "Boots from the USB stick or the disk into a Liquid Glass desktop with dock, Launchpad and Spotlight. The terminal stays hidden in normal use — nobody needs commands to use C_A OS.",
    "Atualizações": "Updates",
    "Backup e restauro dos teus dados": "Backup and restore of your data",
    "Barra de tarefas em baixo com Iniciar e Pesquisar, relógio à direita e ícones à esquerda — para quem vem do Windows e não quer reaprender nada. Na barra ficam fixados": "Taskbar at the bottom with Start and Search, clock on the right and icons on the left — for people coming from Windows who do not want to relearn anything. Pinned to the bar are",
    "Bluetooth para áudio e dispositivos": "Bluetooth for audio and devices",
    "Boot «Hey!» com a skin do Cao_Atrevido": "“Hey!” boot with the Cao_Atrevido skin",
    "Boot «Hey!», Local Profile com PIN e chave USB, lock screen estilo Windows 10 com o poster «C_A STUDIOS — The power in my hands!», assistente «Let's begin our journey!».": "“Hey!” boot, Local Profile with PIN and USB key, Windows 10-style lock screen with the “C_A STUDIOS — The power in my hands!” poster, “Let's begin our journey!” assistant.",
    "C_A AutoBuild só para o Cao_Atrevido, com portas de risco e rollback de 1 clique": "C_A AutoBuild only for Cao_Atrevido, with risk gates and 1-click rollback",
    "C_A OS Linux — versão 27.12.47 build 116": "C_A OS Linux — version 27.12.47 build 116",
    "C_A OS — Sistema Linux grátis da C_A Studios": "C_A OS — Free Linux system by C_A Studios",
    "C_A Shield — segurança por dispositivo": "C_A Shield — per-device security",
    "C_A Shield: revogação imediata de dispositivos e registo de acessos": "C_A Shield: instant device revocation and sign-in log",
    "C_A Studios · Código aberto · Grátis": "C_A Studios · Open source · Free",
    "C_A Tools para Windows (.exe) e macOS (.app)": "C_A Tools for Windows (.exe) and macOS (.app)",
    "C_A Tools: pen de update limpo com checksum e backup primeiro": "C_A Tools: clean-update USB stick with checksum and backup first",
    "Cada dispositivo regista-se na tua conta. Se perderes um computador ou vires um acesso estranho, revoga o dispositivo aqui e ele deixa de conseguir iniciar sessão.": "Each device registers to your account. If you lose a computer or see a strange sign-in, revoke the device here and it can no longer sign in.",
    "Centro de controlo com toggles rápidos": "Control centre with quick toggles",
    "Chat com mensagens diretas, canal geral, grupos, reações e «a escrever…»": "Chat with direct messages, general channel, groups, reactions and “typing…”",
    "Chrome/Chromium, o navegador Pixlet-Go, Discord, Spotify e apps Debian/Flatpak a sério — e o C_A Launcher para Minecraft já integrado na dock.": "Chrome/Chromium, the Pixlet-Go browser, Discord, Spotify and real Debian/Flatpak apps — and the C_A Launcher for Minecraft already in the dock.",
    "Como o Windows": "Like Windows",
    "Conta, social e segurança": "Account, social and security",
    "Criação de pen de chave USB de login nas C_A Tools": "Creating a login USB key stick in C_A Tools",
    "Códigos QR e tradutor offline": "QR codes and offline translator",
    "Descarrega a": "Download the",
    "Descarregar": "Download",
    "Descarregar o C_A OS": "Download C_A OS",
    "Descarregar o Launcher →": "Download the Launcher →",
    "Desktop Linux a sério": "A real Linux desktop",
    "Desktop e aplicações": "Desktop and apps",
    "Dock de vidro com magnificação ao passar o rato": "Glass dock with magnification on hover",
    "Dos desenhos em papel": "From the paper drawings",
    "Ecrã de bloqueio estilo Windows 10 com o poster da torre": "Windows 10-style lock screen with the tower poster",
    "Editor de código e pré-visualização Markdown": "Code editor and Markdown preview",
    "Encriptação de disco LUKS opcional no instalador": "Optional LUKS disk encryption in the installer",
    "Entrar na minha conta": "Sign in to my account",
    "Escolhe uma opção e dizemos-te o modo certo. Podes mudar depois em Definições → Acessibilidade → Modo do ambiente, sem perder ficheiros nem apps.": "Pick an option and we will tell you the right mode. You can change later in Settings → Accessibility → Desktop mode, without losing files or apps.",
    "Espalhadas pelo terminal, desktop, dock, Explorer, Definições, Shield e widgets — contagem honesta: muitas são combinações geradas executáveis.": "Spread across the terminal, desktop, dock, Explorer, Settings, Shield and widgets — honest count: many are executable generated combinations.",
    "Espaço livre": "Free space",
    "Estas são as 89 aplicações publicadas no": "These are the 89 apps published in the",
    "Explorer com pesquisa recursiva de ficheiros": "Explorer with recursive file search",
    "Explorer, memórias por semanas, personalização Premium, calendário, tempo, PDF, música, cofre, vídeo, código, Git, desenho, tradutor e jogos.": "Explorer, memories by week, Premium personalisation, calendar, weather, PDF, music, vault, video, code, Git, drawing, translator and games.",
    "Ferramentas": "Tools",
    "Ferramentas de PDF e de arquivos comprimidos": "PDF and compressed-archive tools",
    "Ficheiros .caonote, .caourl e .caosys (este nunca executa)": ".caonote, .caourl and .caosys files (the last one never runs)",
    "Firewall e VPN WireGuard": "Firewall and WireGuard VPN",
    "GameMode e MangoHud para medir o desempenho": "GameMode and MangoHud to measure performance",
    "Hardware e jogos": "Hardware and games",
    "Histórico da área de transferência": "Clipboard history",
    "Honesto:": "Honestly:",
    "ISO com Secure Boot + updates": "Secure Boot ISO + updates",
    "Identidade C_A OS": "C_A OS identity",
    "Impressoras CUPS, incluindo imprimir resultados das tarefas do OS": "CUPS printers, including printing OS task results",
    "Instalador em português com dual-boot só em espaço livre": "Portuguese installer with dual-boot only in free space",
    "Interface gráfica para Git": "Graphical interface for Git",
    "Início de sessão com chave USB": "Sign-in with a USB key",
    "Java built-in (JRE + compilador) nos updates novos": "Built-in Java (JRE + compiler) in new updates",
    "Jogos e hardware": "Games and hardware",
    "Launcher nativo de Minecraft (Português/English): Modo Turbo FPS máximo por defeito, Hub C_A com portais para os teus servidores, erros de mods resolvidos automaticamente sem ecrã de erro, Perfis/modpacks, Datapacks e Pontos C_A.": "Native Minecraft launcher (Portuguese/English): Turbo max-FPS mode by default, C_A Hub with portals to your servers, mod errors resolved automatically with no error screen, Profiles/modpacks, Datapacks and C_A Points.",
    "Launchpad em ecrã inteiro com pesquisa": "Full-screen Launchpad with search",
    "Login com PIN local": "Local PIN login",
    "Loja com 89 aplicações e instalação remota a partir do site": "Store with 89 apps and remote install from the site",
    "Loja de aplicações": "App Store",
    "Lunar Client no primeiro clique": "Lunar Client on first click",
    "Microsoft Word, Excel, PowerPoint, Outlook e Microsoft Solitaire": "Microsoft Word, Excel, PowerPoint, Outlook and Microsoft Solitaire",
    "Modo de foco e pomodoro": "Focus mode and pomodoro",
    "Mínimo: PC 64-bit, 2 GB de RAM. Recomendado: 4 GB de RAM e 20 GB livres.": "Minimum: 64-bit PC, 2 GB of RAM. Recommended: 4 GB of RAM and 20 GB free.",
    "No primeiro arranque o C_A OS pergunta. Experimenta aqui — carrega numa opção:": "On first boot C_A OS asks. Try it here — tap an option:",
    "Notificações push no telemóvel, mesmo com o PC desligado": "Push notifications on your phone, even with the PC off",
    "O meu PC aguenta?": "Can my PC handle it?",
    "O que entrou nas últimas publicações — tudo já no update gráfico, sem terminal.": "What landed in the latest releases — all already in the graphical update, no terminal.",
    "O que o C_A OS faz": "What C_A OS does",
    "O teu computador, à maneira da C_A Studios.": "Your computer, the C_A Studios way.",
    "O trailer oficial do C_A OS Linux, do canal Cao_Atrevido no YouTube.": "The official C_A OS Linux trailer, from the Cao_Atrevido YouTube channel.",
    "Os teus ficheiros de texto do espaço de trabalho sincronizam com a tua conta Firebase e acompanham-te entre computadores.": "Your workspace text files sync with your Firebase account and follow you between computers.",
    "PAixel AI nativa na app de mensagens": "Native PAixel AI in the messages app",
    "Perfil local genérico com o teu nome (ADMIN só para o Cao_Atrevido)": "Generic local profile with your name (ADMIN only for Cao_Atrevido)",
    "Perfis de otimização gaming (GameMode, MangoHud), impressoras CUPS, scanner, Bluetooth, firewall fechada por defeito, sandbox de apps sem rede, verificações de arranque (Secure Boot/TPM/LUKS + hashes de /boot), acessibilidade e 99 ícones exclusivos.": "Gaming optimisation profiles (GameMode, MangoHud), CUPS printers, scanner, Bluetooth, firewall closed by default, app sandbox without network, boot checks (Secure Boot/TPM/LUKS + /boot hashes), accessibility and 99 exclusive icons.",
    "Perfis de otimização gaming reversíveis": "Reversible gaming optimisation profiles",
    "Persistência seletiva em modo live (só as tuas pastas sobrevivem)": "Selective persistence in live mode (only your folders survive)",
    "Personalização Premium com cor de destaque": "Premium personalisation with an accent colour",
    "Premium por contas USC e Pixlet ligadas e verificadas": "Premium from linked, verified USC and Pixlet accounts",
    "Presença online e diretório público opcional de @nick": "Online presence and optional public @nick directory",
    "Primeira execução": "First run",
    "Qual é o teu modo?": "Which mode is yours?",
    "Review your memories: memórias agrupadas por semanas": "Review your memories: memories grouped by week",
    "Scanner com SANE": "Scanner with SANE",
    "Secure Boot ligado": "Secure Boot on",
    "Segundo monitor e luz noturna": "Second monitor and night light",
    "Sincronização na nuvem": "Cloud sync",
    "Sistema e arranque": "System and boot",
    "Spotlight com Ctrl+Space para apps e ficheiros": "Spotlight with Ctrl+Space for apps and files",
    "Suporte ao": "Support for",
    "TLauncher no primeiro clique (launcher não oficial de terceiros)": "TLauncher on first click (unofficial third-party launcher)",
    "Também há o": "There is also the",
    "Teclado português por defeito, com botões PT/US nas Definições": "Portuguese keyboard by default, with PT/US buttons in Settings",
    "Terminal e comandos": "Terminal and commands",
    "Testa em modo live ou instala em dual-boot, numa partição à escolha ou no disco inteiro (GPT ou MBR), com encriptação LUKS opcional e confirmação escrita antes de mexer em discos.": "Try it in live mode or install in dual-boot, on a partition of your choice or on the whole disk (GPT or MBR), with optional LUKS encryption and a written confirmation before touching disks.",
    "Testado num Mac i3": "Tested on an i3 Mac",
    "Um": "A",
    "Um amigo do Miguel testou o C_A OS num Mac com processador i3 e relatou que, nesse Mac, o sistema correu mais rápido do que o macOS, a usar cerca de": "A friend of Miguel's tested C_A OS on a Mac with an i3 processor and reported that, on that Mac, the system ran faster than macOS, using about",
    "Um programa no Windows prepara tudo sem Rufus: verifica a ISO, encolhe o disco com as ferramentas do Windows, cria a partição do C_A OS em dual-boot e reinicia uma vez para instalar.": "A program on Windows prepares everything without Rufus: it verifies the ISO, shrinks the disk with Windows tools, creates the C_A OS partition in dual-boot and reboots once to install.",
    "Updater com backup, rollback e recuperação de triggers interrompidos": "Updater with backup, rollback and recovery of interrupted triggers",
    "Ver como descarregar": "See how to download",
    "Ver no GitHub": "View on GitHub",
    "Ver no YouTube": "Watch on YouTube",
    "Verificar": "Check",
    "Vê o C_A OS em ação": "See C_A OS in action",
    "Widgets de calendário, tempo e notas no desktop": "Calendar, weather and notes widgets on the desktop",
    "Wiki": "Wiki",
    "agora tem grelha de vídeos com player, pesquisa, histórico para continuar onde ficaste, comentários e ajuda para publicares os teus tutoriais. São": "now has a video grid with a player, search, history to pick up where you left off, comments and help to publish your tutorials. There are",
    "aplicações na Loja": "apps in the Store",
    "com a versão real em vez de «Linux» genérico (os-release, desktop e User-Agent do browser). O kernel continua Linux — base Debian assumida, sem fingir.": "with the real version instead of generic “Linux” (os-release, desktop and browser User-Agent). The kernel is still Linux — Debian base owned openly, no pretending.",
    "e": "and",
    "e nas seguintes. PC 64-bit, 2 GB de RAM no mínimo.": "and later versions. 64-bit PC, 2 GB of RAM minimum.",
    "funcionalidades": "features",
    "gerados por combinação de modelos revistos — rotulados como gerados, não escritos nem testados um a um.": "generated by combining reviewed templates — labelled as generated, not written or tested one by one.",
    "menos de 10 GB": "less than 10 GB",
    "oficiais da Microsoft (versões web, em janela própria; precisam de internet e conta Microsoft). Sem anúncios, notícias nem processos escondidos a desacelerar o PC.": "official Microsoft apps (web versions, in their own window; they need internet and a Microsoft account). No ads, news or hidden processes slowing the PC down.",
    "para Minecraft integrado. A antiga simulação em Python foi arquivada.": "for Minecraft built in. The old Python simulation has been archived.",
    "para Windows/Linux, com auto-update e HUD 1.7.0. Os passos completos estão na": "for Windows/Linux, with auto-update and HUD 1.7.0. The full steps are on the",
    "página de Aplicações": "Apps page",
    "página de Descarregar": "Download page",
    "repositório da Loja": "Store repository",
    "sistema Linux arrancável": "bootable Linux system",
    "versão 27.12.47 build 116": "version 27.12.47 build 116",
    "é um protótipo experimental provado em máquina virtual — primeiro teste só em PC sobresselente, nunca no PC de trabalho, e com BitLocker ligado ele recusa. A pen continua a ser o caminho seguro.": "it is an experimental prototype proven in a virtual machine — first test only on a spare PC, never on your work PC, and with BitLocker on it refuses. The USB stick is still the safe path.",
    "ícones exclusivos": "exclusive icons",
    "— ISO que arranca com": "— an ISO that boots with",
    "— por exemplo,": "— for example,",
    "— sem serviços pagos": "— no paid services",
    "✨ Quero o C_A normal": "✨ I want the normal C_A",
    "⭐ Pontos": "⭐ Points",
    "🆕 Novo no C_A OS": "🆕 New in C_A OS",
    "🏠 Estou a começar": "🏠 I am just starting",
    "🏥 QVET Clínica": "🏥 QVET Clinic",
    "👤 Entrar": "👤 Sign in",
    "💾 Instalar sem pen (protótipo)": "💾 Install without a USB stick (prototype)",
    "📺 Wiki estilo YouTube": "📺 YouTube-style Wiki",
    "🪟 Modo Como o Windows": "🪟 Like Windows mode",
    "🪟 Venho do Windows / trabalho no PC": "🪟 I come from Windows / I work on the PC",
    "(hash curto e data); o site atualiza sozinho a cada publicação no ramo principal.": "(short hash and date); the site updates itself with every release on the main branch.",
    ") e na página da conta.": ") and on the account page.",
    "), só para Premium e Premium Plus.": "), only for Premium and Premium Plus.",
    ", com sessão iniciada, carrega em «Instalar no meu C_A OS» e a aplicação aparece no sistema quando ele arrancar ou sincronizar.": ", signed in, tap “Install on my C_A OS” and the app appears in the system when it starts or syncs.",
    ". Também dá pelo site: na": ". It also works from the site: on the",
    "20 dez 2026 — Versão 27.0 build 53: novo esquema de versões 27.x": "20 Dec 2026 — Version 27.0 build 53: new 27.x version scheme",
    "20 dez 2026 — Versão 27.2 build 55: loja Debian + Launchpad automático e jogos offline na app": "20 Dec 2026 — Version 27.2 build 55: Debian store + automatic Launchpad and offline games in the app",
    "20 dez 2026 — Versão 27.4 build 57: arranque só bootlogo, sem terminal (Shift/Esc = recuperação)": "20 Dec 2026 — Version 27.4 build 57: bootlogo-only boot, no terminal (Shift/Esc = recovery)",
    "21 dez 2026 — Versão 27.10 build 63: 200+ línguas (45 core, RTL) + vantagens Premium no OS; grátis sem bloqueio do essencial": "21 Dec 2026 — Version 27.10 build 63: 200+ languages (45 core, RTL) + Premium perks in the OS; free with nothing essential locked",
    "21 dez 2026 — Versão 27.11 build 64: ficheiros/pastas no desktop, arrastar para qualquer sítio com posição guardada, duplo clique abre, clique direito cria/renomeia/lixo": "21 Dec 2026 — Version 27.11 build 64: files/folders on the desktop, drag anywhere with saved position, double-click opens, right-click creates/renames/trashes",
    "21 dez 2026 — Versão 27.11.1 build 65: update de teste (selo TESTE) + correção permanente plymouth-quit-wait preso no arranque": "21 Dec 2026 — Version 27.11.1 build 65: test update (TEST badge) + permanent fix for plymouth-quit-wait stuck at boot",
    "21 dez 2026 — Versão 27.5 build 58: cao-rapido, o que atrasa o arranque": "21 Dec 2026 — Version 27.5 build 58: cao-rapido, what slows boot down",
    "21 dez 2026 — Versão 27.6 build 59: download novo + instalar em discos MBR (não-GPT)": "21 Dec 2026 — Version 27.6 build 59: new download + install on MBR (non-GPT) disks",
    "21 dez 2026 — Versão 27.8 build 61: AutoBuild em papel só para o Miguel; digitalizar em qualquer C_A OS, decisão só com código dele": "21 Dec 2026 — Version 27.8 build 61: paper AutoBuild for Miguel only; scan on any C_A OS, decision only with his code",
    "21 dez 2026 — Versão 27.9 build 62: linha de updates separada só para o admin; outros ficam no stable": "21 Dec 2026 — Version 27.9 build 62: separate update line for the admin only; others stay on stable",
    "27.12.52 build 121 (Linux, base Debian 13)": "27.12.52 build 121 (Linux, Debian 13 base)",
    "28 dez 2026 — C_A Launcher 3.0.10 + HUD 1.7.0": "28 Dec 2026 — C_A Launcher 3.0.10 + HUD 1.7.0",
    "28 dez 2026 — Versão 27.12.44 build 113: apps e sites detetam C_A OS": "28 Dec 2026 — Version 27.12.44 build 113: apps and sites detect C_A OS",
    "29 dez 2026 — Instalador sem pen (protótipo 0.1)": "29 Dec 2026 — No-USB installer (prototype 0.1)",
    "29 dez 2026 — Versão 27.12.45 build 114: ISO com Secure Boot": "29 Dec 2026 — Version 27.12.45 build 114: Secure Boot ISO",
    "29 dez 2026 — Versão 27.12.46 build 115: Modo Como o Windows": "29 Dec 2026 — Version 27.12.46 build 115: Like Windows mode",
    "29 dez 2026 — Versão 27.12.47 build 116: suporte QVET (QVETWS)": "29 Dec 2026 — Version 27.12.47 build 116: QVET support (QVETWS)",
    "29 dez 2026 — Wiki estilo YouTube + catálogo gigante": "29 Dec 2026 — YouTube-style Wiki + giant catalogue",
    "3.0.10 + HUD 1.7.0 (Windows/Linux, Português/English)": "3.0.10 + HUD 1.7.0 (Windows/Linux, Portuguese/English)",
    "50 funcionalidades": "50 features",
    "649 testes a passar.": "649 tests passing.",
    "89 aplicações grátis para o C_A OS, com pesquisa e categorias. Com sessão iniciada, instala remotamente no teu C_A OS a partir do site.": "89 free apps for C_A OS, with search and categories. Signed in, install remotely to your C_A OS from the site.",
    ": botão direto para a ISO, instalador leve para Windows/Linux/Mac e os passos para gravar a pen e instalar.": ": direct button for the ISO, light installer for Windows/Linux/Mac and the steps to write the stick and install.",
    ": jogo do galo com um amigo, pela Realtime Database.": ": tic-tac-toe with a friend, via the Realtime Database.",
    ": mensagens diretas só para amigos e canal geral, pela Realtime Database.": ": direct messages for friends only and a general channel, via the Realtime Database.",
    ": só conta PCs onde o dono ligou": ": it only counts PCs where the owner turned on",
    "A ativação passou a ser só início de sessão Firebase e C_A Shield.": "Activation became just Firebase sign-in and C_A Shield.",
    "A empresa-mãe da C_A Studios e da família Pixlet/Pixel: produtos, história e contactos.": "The parent company of C_A Studios and the Pixlet/Pixel family: products, history and contacts.",
    "A pesquisa e a loja do ecossistema. A conta Pixlet é própria: liga-a na tua conta para valer premium.": "The ecosystem search and store. The Pixlet account is its own: link it in your account to earn premium.",
    "A página inicial mostra números ao vivo do GitHub: commits, última publicação, issues, forks e contribuidores.": "The home page shows live numbers from GitHub: commits, latest release, issues, forks and contributors.",
    "A tua conta C_A é a mesma no C_A OS, neste site, na app, no Pixpixelgram e na PixelCloud: o mesmo email e a mesma palavra-passe. A Pixlet e a USC são contas próprias, que ligas de forma verificada na": "Your C_A account is the same one in C_A OS, on this site, in the app, on Pixpixelgram and on PixelCloud: the same email and the same password. Pixlet and USC are their own accounts, which you link in a verified way in",
    "A wiki vive num ficheiro do site e o OS vai buscá-la lá — os dois mostram o mesmo.": "The wiki lives in a site file and the OS fetches it from there — both show the same thing.",
    "Abrir a Loja": "Open the Store",
    "Abrir a PixelCloud": "Open PixelCloud",
    "Abrir a Pixlet": "Open Pixlet",
    "Abrir o Pixpixelgram": "Open Pixpixelgram",
    "Ambiente de trabalho, terminal e comandos, ficheiros locais.": "Desktop, terminal and commands, local files.",
    "Aplicações na Loja": "Apps in the Store",
    "App QVET Clínica fixada na barra do Modo Como o Windows, a abrir o Go QVET oficial em janela de app; palavra-passe nunca guardada.": "QVET Clinic app pinned to the Like Windows mode bar, opening the official Go QVET in an app window; password never stored.",
    "Apps instaladas na Loja Debian entram sozinhas no Launchpad com o ícone real; jogos Snake/2048/Memória/Galo na app, em cache, sem rede.": "Apps installed in the Debian store enter the Launchpad by themselves with the real icon; Snake/2048/Memory/Tic-tac-toe games in the app, cached, no network.",
    "Apresentação do C_A OS": "C_A OS introduction",
    "As apps da Loja só aparecem depois de instaladas — e instalam-se também pelo site.": "Store apps only appear after being installed — and they can also be installed from the site.",
    "Avisos de hack e castigos no terminal de admin, e": "Hack warnings and punishments in the admin terminal, and",
    "Barra de tarefas com Iniciar/Pesquisar e Microsoft Word, Excel, PowerPoint, Outlook e Solitaire oficiais (web) fixados; Modo Fácil de botões grandes como terceira opção.": "Taskbar with Start/Search and official Microsoft Word, Excel, PowerPoint, Outlook and Solitaire (web) pinned; big-button Easy mode as the third option.",
    "Boot «Hey!», PIN e chave USB, lock screen Win10, wallpaper da torre.": "“Hey!” boot, PIN and USB key, Win10 lock screen, tower wallpaper.",
    "C_A OS: sistema Linux arrancável e grátis da C_A Studios, versão 27.12.47, Modo Como o Windows, ISO com Secure Boot, C_A Launcher 3.0.10 para Minecraft, loja de 89 aplicações e C_A Shield.": "C_A OS: free bootable Linux system by C_A Studios, version 27.12.47, Like Windows mode, Secure Boot ISO, C_A Launcher 3.0.10 for Minecraft, store with 89 apps and C_A Shield.",
    "C_A Tools tipo 3uTools: pen de update limpo com checksum e backup, chave USB de login, backup/restauro, verificar ISO, discos e recuperação — em .exe para Windows e .app para macOS.": "3uTools-style C_A Tools: clean-update stick with checksum and backup, login USB key, backup/restore, verify ISO, disks and recovery — as .exe for Windows and .app for macOS.",
    "Cada conta escolhe português ou inglês, e o idioma segue a conta no site, no terminal e no ambiente de trabalho.": "Each account picks Portuguese or English, and the language follows the account on the site, in the terminal and on the desktop.",
    "Cada mensagem guarda só quem a escreveu, o texto e a hora; o terminal mostra as últimas 20.": "Each message stores only who wrote it, the text and the time; the terminal shows the last 20.",
    "Comando": "Command",
    "Como descarrego o C_A OS?": "How do I download C_A OS?",
    "Como instalo uma aplicação?": "How do I install an app?",
    "Conhecer a Pixel Corporation": "Meet Pixel Corporation",
    "Contagem honesta e": "Honest count and",
    "Contas ligadas e Premium": "Linked accounts and Premium",
    "Correção da importação dos testes do terminal; a suíte voltou a passar.": "Fix for the terminal test import; the suite passes again.",
    "Deixamos as fases: a partir de agora são versões 27.0, 27.2, 27.2… O build continua sem saltos e o updater trata 27.0 como mais novo que 5.0.": "We leave the phases behind: from now on versions are 27.0, 27.2, 27.2… The build keeps counting without gaps and the updater treats 27.0 as newer than 5.0.",
    "Dentro do C_A OS, na Loja, com": "Inside C_A OS, in the Store, with",
    "Ecossistema C_A": "C_A ecosystem",
    "Ecossistema C_A — a mesma conta": "C_A ecosystem — the same account",
    "Em números": "In numbers",
    "Entra para veres o teu perfil e os teus pontos": "Sign in to see your profile and your points",
    "Estado e estatísticas": "Status and statistics",
    "Explorer, Review your memories e Personalisation dos desenhos; 24.085 funcionalidades espalhadas pelo OS; otimização gaming.": "Explorer, Review your memories and Personalisation from the drawings; 24,085 features spread across the OS; gaming optimisation.",
    "Factos sobre o C_A OS, verificados no repositório a 29 dez 2026.": "Facts about C_A OS, verified in the repository on 29 Dec 2026.",
    "Fotos, stories e mensagens com a mesma conta C_A — as conversas diretas são as mesmas na app e lá.": "Photos, stories and messages with the same C_A account — direct conversations are the same in the app and there.",
    "Funcionalidades": "Features",
    "Grelha de vídeos com player, pesquisa, histórico e comentários locais; 7 vídeos reais, 200 guias e 3.000 artigos por PC gerados por combinação (rotulados como gerados).": "Video grid with player, search, history and local comments; 7 real videos, 200 guides and 3,000 per-PC articles generated by combination (labelled as generated).",
    "Hub C_A com portais no menu principal, erros de mods resolvidos automaticamente sem mostrar erro, e janela completa em English (Português por defeito).": "C_A Hub with portals in the main menu, mod errors resolved automatically without showing an error, and the full window in English (Portuguese by default).",
    "Identidade com a versão real no sistema, no desktop e no browser; kernel continua Linux, assumido.": "Identity with the real version in the system, on the desktop and in the browser; the kernel stays Linux, owned openly.",
    "Impressoras CUPS e imprimir resultados das tarefas, scanner, backup, 91 ícones exclusivos, Bluetooth, acessibilidade, firewall/VPN, OCR, calendário, tempo, PDF, música, cofre, vídeo, código, Git, desenho, tradutor e jogos.": "CUPS printers and printing task results, scanner, backup, 91 exclusive icons, Bluetooth, accessibility, firewall/VPN, OCR, calendar, weather, PDF, music, vault, video, code, Git, drawing, translator and games.",
    "Instalar a partir do Windows sem Rufus nem pen, provado em máquina virtual. Experimental: primeiro teste em PC sobresselente; BitLocker ligado = recusa.": "Install from Windows without Rufus or a USB stick, proven in a virtual machine. Experimental: first test on a spare PC; BitLocker on = refusal.",
    "Início de sessão Firebase e sincronização na nuvem.": "Firebase sign-in and cloud sync.",
    "Jogo exclusivo pedra-papel-tesoura no terminal (": "Exclusive rock-paper-scissors game in the terminal (",
    "Ligar a conta USC e a conta Pixlet na página da conta; cada uma vale premium.": "Link the USC account and the Pixlet account on the account page; each one earns premium.",
    "Ligações do rodapé": "Footer links",
    "Lista de verificação de segurança no C_A Shield.": "Security checklist in C_A Shield.",
    "Melhor lista de dispositivos, com procura e selo de revogado.": "Better device list, with search and a revoked badge.",
    "Na": "In",
    "Navegação principal": "Main navigation",
    "Novidades": "What's new",
    "Novo no C_A OS": "New in C_A OS",
    "O C_A Shield torna o início de sessão mais seguro, mas nenhum sistema é inviolável. Lê o": "C_A Shield makes sign-in safer, but no system is inviolable. Read the",
    "O OS constrói-se a si mesmo, só para o Cao_Atrevido, com portas de risco e rollback.": "The OS builds itself, only for Cao_Atrevido, with risk gates and rollback.",
    "O ambiente de trabalho abre logo depois do início de sessão.": "The desktop opens right after sign-in.",
    "O anfitrião cria a sessão e partilha o código; o convidado entra com ele.": "The host creates the session and shares the code; the guest joins with it.",
    "O download passou a trazer só a pasta do sistema.": "The download now brings only the system folder.",
    "O nível é calculado da mesma maneira no OS, no site e nas regras; um premium Pixlet ativo já não conta para o nível C_A.": "The tier is calculated the same way in the OS, on the site and in the rules; an active Pixlet premium no longer counts towards the C_A tier.",
    "O que mudou em cada publicação do C_A OS, da mais recente para a mais antiga. Cada entrada é uma publicação no": "What changed in each C_A OS release, newest to oldest. Each entry is a release on",
    "O que preciso para correr o C_A OS?": "What do I need to run C_A OS?",
    "O que é o C_A OS?": "What is C_A OS?",
    "O sistema de 12 tokens de ativação foi removido por completo.": "The 12 activation-token system was removed completely.",
    "O sistema mudou-se para a pasta": "The system moved to the folder",
    "Onde está a wiki?": "Where is the wiki?",
    "Os teus ficheiros na nuvem, com a mesma conta C_A (10 MB por ficheiro, 50 MB no total). No C_A OS, a pasta PixelCloud sincroniza em segundo plano se ligares a sincronização (opcional, desligada por defeito).": "Your files in the cloud, with the same C_A account (10 MB per file, 50 MB in total). In C_A OS, the PixelCloud folder syncs in the background if you turn sync on (optional, off by default).",
    "PCs registados": "Registered PCs",
    "Pedidos de amizade e lista de amigos no terminal (": "Friend requests and friends list in the terminal (",
    "Perfil com nome e bio para o Premium Starter; cor de destaque (uma de 8 cores) e nome colorido com selo ★ Premium para o Premium e o Premium Plus.": "Profile with name and bio for Premium Starter; accent colour (one of 8 colours) and coloured name with ★ Premium badge for Premium and Premium Plus.",
    "Perguntas frequentes": "Frequently asked questions",
    "Primeira versão do site e da criação de utilizador local.": "First version of the site and of local user creation.",
    "Publicado a partir do repositório no GitHub Pages, a cada publicação no ramo principal": "Published from the repository on GitHub Pages, with every release on the main branch",
    "Página pública com Loja de aplicações, download e C_A Shield.": "Public page with App Store, download and C_A Shield.",
    "Páginas da wiki": "Wiki pages",
    "Qual é o teu modo": "Which mode is yours",
    "Quando entras no C_A OS com a tua conta, o dispositivo regista-se aqui com um identificador próprio. Um dispositivo revogado não consegue iniciar sessão — mesmo que alguém altere ficheiros locais nesse computador. Gere os teus dispositivos depois de entrares, na": "When you sign in to C_A OS with your account, the device registers here with its own identifier. A revoked device cannot sign in — even if someone changes local files on that computer. Manage your devices after signing in, in",
    "Quem pode adicionar coisas à wiki?": "Who can add things to the wiki?",
    "Registo de acessos, bloqueio automático e aprovação de início de sessão no site.": "Sign-in log, automatic lock and sign-in approval on the site.",
    "Registo de dispositivos e revogação no C_A Shield.": "Device registration and revocation in C_A Shield.",
    "Reports de problemas nas páginas da wiki; só o admin os vê.": "Problem reports on wiki pages; only the admin sees them.",
    "Revogação imediata: revogar um dispositivo termina a sessão dele logo.": "Instant revocation: revoking a device ends its session right away.",
    "Shim assinado pela Microsoft + GRUB assinado pela Debian: a pen arranca com Secure Boot ligado (antes o firmware rejeitava-a em silêncio e abria o Windows). Sistema instalado também.": "Microsoft-signed shim + Debian-signed GRUB: the stick boots with Secure Boot on (before, the firmware silently rejected it and opened Windows). Installed system too.",
    "Site": "Site",
    "Site em páginas separadas: Conta, Aplicações e Descarregar.": "Site in separate pages: Account, Apps and Download.",
    "Site publicado em": "Site published at",
    "Só números verificáveis — sem descargas, utilizadores ou disponibilidade inventados.": "Only verifiable numbers — no invented downloads, users or availability.",
    "Só o Miguel (Cao_Atrevido). O conteúdo da wiki vive no repositório, por isso só quem tem acesso de escrita a ele a pode mudar. Se encontrares um erro, podes reportá-lo numa página da wiki — e só o admin vê os reports.": "Only Miguel (Cao_Atrevido). The wiki content lives in the repository, so only someone with write access to it can change it. If you find an error, you can report it on a wiki page — and only the admin sees the reports.",
    "Só o admin (Miguel, pelo UID) pode usar o terminal.": "Only the admin (Miguel, by UID) can use the terminal.",
    "Teclado PT por defeito com botões PT/US, perfil local genérico, Java built-in e TLauncher; 99 ícones exclusivos e 660 testes.": "PT keyboard by default with PT/US buttons, generic local profile, built-in Java and TLauncher; 99 exclusive icons and 660 tests.",
    "Terminal remoto no site, com a mesma linguagem de comandos.": "Remote terminal on the site, with the same command language.",
    "Todas documentadas, das 27.x às fases antigas": "All documented, from 27.x to the old phases",
    "Trailer do C_A OS": "C_A OS trailer",
    "Um PC 64-bit (amd64) com 2 núcleos e 2 GB de RAM no mínimo (4 núcleos/4 GB recomendado) e uma pen USB de 2 GB ou mais para arrancar a ISO. Não precisas de Python nem de desligar o Secure Boot.": "A 64-bit (amd64) PC with 2 cores and 2 GB of RAM minimum (4 cores/4 GB recommended) and a USB stick of 2 GB or more to boot the ISO. You do not need Python or to turn Secure Boot off.",
    "Um sistema Linux arrancável (baseado em Debian 13), versão 27.12.53 build 122, com ISO com Secure Boot, desktop Liquid Glass, loja de apps, conta C_A com Mensagens e o C_A Launcher 3.0.10 para Minecraft. A antiga simulação em Python foi arquivada.": "A bootable Linux system (based on Debian 13), version 27.12.53 build 122, with a Secure Boot ISO, Liquid Glass desktop, app store, C_A account with Messages and the C_A Launcher 3.0.10 for Minecraft. The old Python simulation has been archived.",
    "Uma amizade é um só documento partilhado pelos dois, que só os dois leem.": "A friendship is a single document shared by both, that only the two of them read.",
    "Versão do OS": "OS version",
    "aqui no site e no comando": "here on the site and in the command",
    "dentro do terminal do C_A OS. É a mesma wiki nos dois lados: o sistema vai buscar o conteúdo ao site, por isso está sempre atualizado ao mesmo tempo.": "inside the C_A OS terminal. It is the same wiki on both sides: the system fetches the content from the site, so it is always up to date at the same time.",
    "e o site ficou em": "and the site stayed in",
    "modelo de segurança (SECURITY.md)": "security model (SECURITY.md)",
    "no C_A OS. Envia só um ID aleatório anónimo, a versão e o mês — sem nome, sem conta, sem hardware. PCs que não ligarem não são contados, por isso o número real pode ser maior.": "in C_A OS. It sends only an anonymous random ID, the version and the month — no name, no account, no hardware. PCs that do not turn it on are not counted, so the real number may be higher.",
    "no terminal do OS: estado, premium e reports.": "in the OS terminal: status, premium and reports.",
    "no terminal e opção Idioma nas Definições.": "in the terminal and a Language option in Settings.",
    "para saberes o que está protegido — e o que não está.": "to know what is protected — and what is not.",
    "podes ligar a tua conta USC e a tua conta Pixlet. Cada conta ligada vale premium: uma conta ligada dá Premium Starter, as duas dão Premium. Os amigos do Cao_Atrevido têm Premium Plus, dado pelo Miguel. O Premium dá ainda: cor de destaque à tua escolha (no site e no ambiente de trabalho), nome colorido com selo Premium no chat e na lista de amigos, e o jogo pedra-papel-tesoura no terminal. A ligação é verificada: entras com a conta USC ou Pixlet dentro desta página, o que prova que a conta é tua — um nome escrito à mão nunca vale como prova.": "you can link your USC account and your Pixlet account. Each linked account earns premium: one linked account gives Premium Starter, both give Premium. Cao_Atrevido's friends have Premium Plus, given by Miguel. Premium also gives: an accent colour of your choice (on the site and the desktop), a coloured name with a Premium badge in chat and the friends list, and the rock-paper-scissors game in the terminal. The link is verified: you sign in with the USC or Pixlet account inside this page, which proves the account is yours — a hand-written name never counts as proof.",
    "página da wiki": "wiki page",
    "tua conta": "your account",
    "· 11 dez 2026 — Amigos": "· 11 Dec 2026 — Friends",
    "· 11 dez 2026 — Arranque em janela, C_A Shield e site": "· 11 Dec 2026 — Window-first start, C_A Shield and site",
    "· 11 dez 2026 — Contas ligadas, Premium e nova estrutura": "· 11 Dec 2026 — Linked accounts, Premium and new structure",
    "· 11 dez 2026 — Conversas no terminal": "· 11 Dec 2026 — Conversations in the terminal",
    "· 11 dez 2026 — Correção dos testes": "· 11 Dec 2026 — Test fix",
    "· 11 dez 2026 — Estatísticas no site": "· 11 Dec 2026 — Statistics on the site",
    "· 11 dez 2026 — Fim dos tokens de ativação, site no Netlify": "· 11 Dec 2026 — End of activation tokens, site on Netlify",
    "· 11 dez 2026 — Idioma por conta": "· 11 Dec 2026 — Language per account",
    "· 11 dez 2026 — Mais segurança": "· 11 Dec 2026 — More security",
    "· 11 dez 2026 — Multijogador: jogo do galo": "· 11 Dec 2026 — Multiplayer: tic-tac-toe",
    "· 11 dez 2026 — Site redesenhado": "· 11 Dec 2026 — Site redesigned",
    "· 11 dez 2026 — Terminal de administração": "· 11 Dec 2026 — Admin terminal",
    "· 11 dez 2026 — Wiki partilhada, reports e apps só depois de instalar": "· 11 Dec 2026 — Shared wiki, reports and apps only after installing",
    "· 12 dez 2026 — Premium com vantagens reais": "· 12 Dec 2026 — Premium with real perks",
    "· 17 dez 2026 — C_A AutoBuild": "· 17 Dec 2026 — C_A AutoBuild",
    "· 17 dez 2026 — Fase 7: os desenhos em papel": "· 17 Dec 2026 — Phase 7: the paper drawings",
    "· 17 dez 2026 — Fases 14–29: versão 2.7 build 29": "· 17 Dec 2026 — Phases 14–29: version 2.7 build 29",
    "· 17 dez 2026 — Grande update fases 9–13": "· 17 Dec 2026 — Big update phases 9–13",
    "· 18 dez 2026 — C_A Tools Windows e Mac, versão 3.3 build 35": "· 18 Dec 2026 — C_A Tools Windows and Mac, version 3.3 build 35",
    "· 27 nov 2026 — Primeira versão": "· 27 Nov 2026 — First version",
    "· feito pela C_A Studios": "· made by C_A Studios",
    "Ícones exclusivos": "Exclusive icons",
    "— cada uma vale premium.": "— each one earns premium.",
    "💻 PCs com C_A OS": "💻 PCs with C_A OS",
    "(32-bit, 1 núcleo, <2 GB RAM): sem updates novos do C_A OS — o sistema atual continua e patches Debian continuam": "(32-bit, 1 core, <2 GB RAM): no new C_A OS updates — the current system keeps working and Debian patches continue",
    "(89 apps)": "(89 apps)",
    "(MBR até 2 TiB)": "(MBR up to 2 TiB)",
    "(adiciona este repositório às fontes e instala o Launcher; não instala o sistema operativo inteiro — isso é a ISO, na página Descarregar).": "(adds this repository to the sources and installs the Launcher; it does not install the whole operating system — that is the ISO, on the Download page).",
    "(adiciona o repositório às fontes e instala o Launcher; não instala o SO inteiro — isso é a ISO acima). Repositório ainda sem assinatura GPG:": "(adds the repository to the sources and installs the Launcher; it does not install the whole OS — that is the ISO above). Repository still without a GPG signature:",
    "(fica guardado neste aparelho). Para voltar aqui:": "(saved on this device). To come back here:",
    "(guias, videos e ajuda por PC)": "(guides, videos and per-PC help)",
    "(id, título, descrição, ficheiro, categoria, emoji e cor). A miniatura é gerada por CSS e o player carrega o vídeo só quando alguém prime ▶.": "(id, title, description, file, category, emoji and colour). The thumbnail is generated by CSS and the player loads the video only when someone presses ▶.",
    "(menu de boot: F12/Esc/F8, conforme o PC; Secure Boot pode ficar ligado).": "(boot menu: F12/Esc/F8, depending on the PC; Secure Boot can stay on).",
    "(pesquisa e loja do ecossistema C_A)": "(C_A ecosystem search and store)",
    "(página moderna; pode precisar de browser novo)": "(modern page; may need a new browser)",
    "). Baseado em Debian, com Secure Boot: shim assinado pela Microsoft + GRUB assinado pela Debian — não precisas de desligar o Secure Boot.": "). Based on Debian, with Secure Boot: Microsoft-signed shim + Debian-signed GRUB — you do not need to turn Secure Boot off.",
    "). Qualquer site a oferecer «C_A OS» fora disto não é oficial — não descarregues de lá.": "). Any site offering “C_A OS” outside this is not official — do not download from there.",
    "). Quando for aprovada, o editor verificado passa a aparecer como": "). Once approved, the verified publisher will show as",
    ", com o identificador da aplicação — por exemplo,": ", with the app identifier — for example,",
    ", palavra-passe ou apagar alguma coisa — nunca mostres palavras-passe nem códigos.": ", a password or deleting something — never show passwords or codes.",
    ", por isso o Windows pode mostrar «O Windows protegeu o seu PC». Isto é normal em programas novos e não significa que o ficheiro seja vírus — mas também não é um aviso para ignorar de olhos fechados. A ordem certa é:": ", so Windows may show “Windows protected your PC”. This is normal for new programs and does not mean the file is a virus — but it is also not a warning to ignore blindly. The right order is:",
    ". Guia completo:": ". Full guide:",
    ". Honesto: são roteiros gerados na hora,": ". Honestly: these are scripts generated on the spot,",
    ". Linux/Mac:": ". Linux/Mac:",
    ". Se o ficheiro veio de outro sítio ou o SHA-256 não coincide, não executes. Nunca te pedimos para desligar o SmartScreen ou o antivírus.": ". If the file came from somewhere else or the SHA-256 does not match, do not run it. We never ask you to turn off SmartScreen or your antivirus.",
    "10 milhões de vídeos gravados — os vídeos reais são os da grelha em cima. Escolhe a combinação, gera o roteiro, grava e propõe em «Publicar os teus vídeos».": "10 million recorded videos — the real videos are the ones in the grid above. Pick the combination, generate the script, record it and propose it under “Publish your videos”.",
    "10.000.000 combinações de roteiro": "10,000,000 script combinations",
    "10.000.000 combinações de roteiro de vídeo": "10,000,000 video-script combinations",
    "16 GB livres no disco recomendado (8 GB mínimo)": "16 GB free on disk recommended (8 GB minimum)",
    "200 guias × 50 PCs × 10 idiomas × 5 níveis × 4 formatos × 5 durações =": "200 guides × 50 PCs × 10 languages × 5 levels × 4 formats × 5 durations =",
    "24.085 funcionalidades (scroll)": "24,085 features (scroll)",
    "3 GB livres mínimo para updates (20 GB recomendado)": "3 GB free minimum for updates (20 GB recommended)",
    ": versão, build, descrição e documentação de todas as atualizações": ": version, build, description and documentation of every update",
    "; a ligação é HTTPS e o apt verifica os hashes SHA-256 dos pacotes no índice.": "; the connection is HTTPS and apt verifies the packages' SHA-256 hashes in the index.",
    "; antes, na 27.12.51: Loja do site com pesquisa sem acentos e categorias, ligar contas USC/Pixlet corrigido e secção Ecossistema (ISO 27.12.52, com setup.exe na raiz para preparar o dual-boot a partir do Windows); antes, na 27.12.50: PixelCloud integrada (a tua nuvem de ficheiros na dock e no Explorador, pasta ~/PixelCloud offline), dock organizada estilo Mac, gestor chamado só Explorador e janela do Lixo com restaurar, QVET da clínica e Office/Solitaire da Microsoft no modo Como o Windows e arranca com Secure Boot ligado. Discos GPT e MBR/BIOS antigo instalam.": "; before that, in 27.12.51: site Store with accent-free search and categories, USC/Pixlet account linking fixed and an Ecosystem section (ISO 27.12.52, with setup.exe at the root to prepare dual-boot from Windows); before that, in 27.12.50: integrated PixelCloud (your file cloud in the dock and Explorer, ~/PixelCloud folder offline), Mac-style organised dock, file manager called just Explorer and a Trash window with restore, clinic QVET and Microsoft Office/Solitaire in Like Windows mode, and it boots with Secure Boot on. GPT and old MBR/BIOS disks install.",
    "A Loja de aplicações do C_A OS: 89 aplicações publicadas, com o comando para instalar cada uma no sistema.": "The C_A OS App Store: 89 published apps, with the command to install each one on the system.",
    "A instalação remota põe o pedido na tua conta: a aplicação aparece no C_A OS na próxima vez que ele arrancar ou sincronizar. Precisas de ter sessão iniciada aqui e no C_A OS com a mesma conta. A aplicação corre com as permissões do teu utilizador no computador — instala apenas aplicações em que confias. Sem sessão iniciada, os botões de instalação não aparecem. Um C_A OS novo não traz nenhuma aplicação da Loja instalada — só aparecem depois de as instalares. Quando uma aplicação já está instalada, o cartão diz «Já adicionada» e em que dispositivos; se tens mais do que um dispositivo, podes escolher em qual instalar — e se já estiver em todos, não há botão de instalação.": "Remote install puts the request on your account: the app appears in C_A OS the next time it starts or syncs. You need to be signed in here and in C_A OS with the same account. The app runs with your user permissions on the computer — only install apps you trust. Without signing in, the install buttons do not appear. A fresh C_A OS brings no Store app installed — they only appear after you install them. When an app is already installed, the card says “Already added” and on which devices; if you have more than one device, you can choose which one to install on — and if it is already on all of them, there is no install button.",
    "A minha conta": "My account",
    "A seguir": "Up next",
    "A wiki é mantida pelo Miguel (Cao_Atrevido) — só ele pode adicionar ou alterar páginas e vídeos. Se encontrares um erro ou informação desatualizada, reporta-o na página do guia.": "The wiki is maintained by Miguel (Cao_Atrevido) — only he can add or change pages and videos. If you find an error or outdated information, report it on the guide page.",
    "Abrir o site normal do C_A OS": "Open the normal C_A OS site",
    "Adiciona um comentário…": "Add a comment…",
    "Apagar tudo": "Erase everything",
    "Aplicações do C_A OS — Loja com 89 apps": "C_A OS Apps — Store with 89 apps",
    "Arquivo de vídeos — C_A OS": "Video archive — C_A OS",
    "Arranca pela pen": "Boot from the stick",
    "Arrancar C_A OS i386": "Start C_A OS i386",
    "Arranque só com bootlogo, sem terminal": "Bootlogo-only boot, no terminal",
    "As 89 aplicações publicadas no": "The 89 apps published in the",
    "As aplicações são pacotes públicos do repositório da Loja; cada ficheiro é verificado antes da instalação. Se ainda não tens o C_A OS, começa pela": "The apps are public packages from the Store repository; each file is verified before installation. If you do not have C_A OS yet, start on the",
    "Avisa quando é preciso": "Warn when it needs",
    "BIOS antigo (Legacy/CSM)": "old BIOS (Legacy/CSM)",
    "CPU 2 núcleos mínimo (4 recomendado) · 2 GB RAM mínimo (4 GB recomendado)": "CPU 2 cores minimum (4 recommended) · 2 GB RAM minimum (4 GB recommended)",
    "C_A OS Leve": "C_A OS Lite",
    "C_A OS Leve — descarregar e instalar": "C_A OS Lite — download and install",
    "C_A OS Linux — ISO arrancável grátis": "C_A OS Linux — free bootable ISO",
    "C_A OS VM — prime Arrancar.": "C_A OS VM — press Start.",
    "C_A OS em 12 segundos": "C_A OS in 12 seconds",
    "C_A OS em versão leve: o essencial para descarregar e instalar, para browsers antigos. Funciona sem JavaScript moderno.": "C_A OS in a lite version: the essentials to download and install, for old browsers. Works without modern JavaScript.",
    "C_A OS na VM do browser — Testar sem instalar": "C_A OS in the browser VM — Try without installing",
    "C_A OS · C_A Studios · Grátis e de código aberto.": "C_A OS · C_A Studios · Free and open source.",
    "Cada release publica um": "Each release publishes a",
    "Carregar mais": "Load more",
    "Categorias": "Categories",
    "Categorias da wiki": "Wiki categories",
    "Catálogo de guias e artigos gerados": "Catalogue of generated guides and articles",
    "Comentar": "Comment",
    "Comentários": "Comments",
    "Comentários do artigo": "Article comments",
    "Como instalar": "How to install",
    "Como instalar uma aplicação": "How to install an app",
    "Compara o resultado com a linha da ISO no": "Compare the result with the ISO line in the official",
    "Confere o SHA-256 antes de abrir.": "Check the SHA-256 before opening.",
    "Confirma a instalação quando o sistema pedir: a aplicação corre com as permissões do teu utilizador.": "Confirm the installation when the system asks: the app runs with your user permissions.",
    "Copiar sugestão": "Copy suggestion",
    "Definições → C_A Update": "Settings → C_A Update",
    "Depois de instalar": "After installing",
    "Descarrega a ISO": "Download the ISO",
    "Descarrega a ISO (botão acima) e faz": "Download the ISO (button above) and make a",
    "Descarrega o C_A OS Linux grátis: ISO arrancável, requisitos e passos para instalar ou testar o sistema.": "Download the free C_A OS Linux: bootable ISO, requirements and steps to install or try the system.",
    "Descarregar a ISO do C_A OS": "Download the C_A OS ISO",
    "Descarregar o C_A OS — ISO Linux grátis": "Download C_A OS — Free Linux ISO",
    "Disco GPT ou": "GPT disk or",
    "Downloads oficiais só aqui e nas Releases do GitHub (": "Official downloads only here and in the GitHub Releases (",
    "Duração": "Duration",
    "Ecrã inteiro": "Full screen",
    "Editor / Publisher: C_A Studios.": "Publisher: C_A Studios.",
    "Em dual-boot MBR, o menu GRUB deixa escolher o outro sistema; em GPT/UEFI, escolhe": "In MBR dual-boot, the GRUB menu lets you choose the other system; in GPT/UEFI, choose",
    "Encriptação LUKS opcional (palavra-passe no arranque)": "Optional LUKS encryption (password at boot)",
    "Entra na tua conta para reportares um problema nesta página.": "Sign in to your account to report a problem on this page.",
    "Envia a sugestão (e o vídeo) ao Miguel. Se for aprovado, ele publica e o vídeo aparece nesta grelha para toda a gente.": "Send the suggestion (and the video) to Miguel. If approved, he publishes it and the video appears in this grid for everyone.",
    "Enviar report": "Send report",
    "Escreve o título e uma frase de descrição aqui em baixo e prime": "Write the title and a one-sentence description below and press",
    "Ex.: Instalar o C_A OS no Windows, passo a passo": "E.g. Installing C_A OS on Windows, step by step",
    "Ex.: descarregar, preparar, reiniciar e instalar; aviso de admin no passo 2…": "E.g. download, prepare, reboot and install; admin warning at step 2…",
    "Ex.: o passo 2 já não funciona na versão atual…": "E.g. step 2 no longer works in the current version…",
    "Experimenta em modo live primeiro. Se gostares, instala em dual-boot ou no disco inteiro, como preferires.": "Try live mode first. If you like it, install in dual-boot or on the whole disk, as you prefer.",
    "Fase 37: boot logo + configuração inicial + desktop redondo": "Phase 37: boot logo + initial setup + round desktop",
    "Faz cópia de segurança antes de instalar.": "Make a backup before installing.",
    "Formato": "Format",
    "Gerar roteiro": "Generate script",
    "Gosto": "Like",
    "Grava a ISO numa pen USB (ex.: Rufus no Windows, balenaEtcher no Mac/Linux). A pen fica apagada.": "Write the ISO to a USB stick (e.g. Rufus on Windows, balenaEtcher on Mac/Linux). The stick gets erased.",
    "Grava numa pen": "Write it to a USB stick",
    "Grava o ecrã a fazer os passos (telemóvel ou PC), na horizontal, e diz em voz alta o que estás a carregar.": "Record the screen doing the steps (phone or PC), in landscape, and say out loud what you are tapping.",
    "Guardados só neste aparelho — ainda não são públicos.": "Kept only on this device — not public yet.",
    "Guias da wiki": "Wiki guides",
    "Histórico": "History",
    "Honesto: o repositório ainda não é assinado com chave GPG, por isso o": "Honestly: the repository is not signed with a GPG key yet, hence the",
    "ISO construída no GitHub Actions (release": "ISO built on GitHub Actions (release",
    "ISO do aparelho": "Device ISO",
    "Idioma": "Language",
    "Instala o C_A Launcher (e as apps C_A) em Debian/Ubuntu/C_A OS:": "Install the C_A Launcher (and the C_A apps) on Debian/Ubuntu/C_A OS:",
    "Instalar em 4 passos": "Install in 4 steps",
    "Instalar em 5 passos": "Install in 5 steps",
    "Instalar por APT (Debian/Ubuntu/C_A OS)": "Install via APT (Debian/Ubuntu/C_A OS)",
    "Leve": "Lite",
    "Limpar histórico": "Clear history",
    "Loja Debian: apps instaladas entram no Launchpad": "Debian store: installed apps enter the Launchpad",
    "Mais informações → Executar mesmo assim": "More info → Run anyway",
    "Mais ligações": "More links",
    "Mexer em partições tem sempre algum risco. Em dual-boot MBR, o GRUB substitui o código de arranque do MBR (as partições ficam intactas). Discos MBR não arrancam em firmware só-UEFI sem modo Legacy/CSM, nem passam de 2 TiB — nesses casos usa GPT. Se o Windows usa BitLocker, suspende-o antes e guarda a chave de recuperação.": "Touching partitions always carries some risk. In MBR dual-boot, GRUB replaces the MBR boot code (the partitions stay intact). MBR disks do not boot on UEFI-only firmware without Legacy/CSM mode, nor go beyond 2 TiB — in those cases use GPT. If Windows uses BitLocker, suspend it first and keep the recovery key.",
    "Modos de instalação": "Installation modes",
    "Nenhum vídeo corresponde à procura.": "No video matches your search.",
    "Novo na 27.12.52: PixelCloud sincroniza em segundo plano (opt-in: cao-pixelcloud entrar + ligar, conflitos guardados dos dois lados) e links diretos no ecossistema": "New in 27.12.52: PixelCloud syncs in the background (opt-in: cao-pixelcloud entrar + ligar, conflicts kept on both sides) and direct links across the ecosystem",
    "Não precisas de desligar o Secure Boot nem de instalar Python.": "You do not need to turn Secure Boot off or install Python.",
    "Não suportado/obsoleto": "Unsupported/obsolete",
    "Nível": "Level",
    "O": "The",
    "O antigo C_A OS em Python foi": "The old Python C_A OS was",
    "O aviso azul do SmartScreen, dito honestamente:": "The blue SmartScreen warning, honestly:",
    "O que está errado ou desatualizado?": "What is wrong or outdated?",
    "O que mudou →": "What changed →",
    "O que o vídeo mostra": "What the video shows",
    "O que vai mudar:": "What will change:",
    "O teu browser afinal aguenta o site normal?": "Can your browser handle the normal site after all?",
    "O teu browser parece antigo (ou escolheste esta versão), por isso mostramos uma página simples que funciona sem problemas: sem animações, sem JavaScript moderno, rápida em qualquer PC.": "Your browser looks old (or you chose this version), so we show a simple page that works without problems: no animations, no modern JavaScript, fast on any PC.",
    "O teu nome (opcional)": "Your name (optional)",
    "O vídeo (MP4 curto, idealmente < 8 MB) é guardado como texto base64 em": "The video (short MP4, ideally < 8 MB) is stored as base64 text in",
    "OS Python — arquivado": "Python OS — archived",
    "Os comentários ficam guardados só neste aparelho — ainda não são públicos nem vistos por outras pessoas. Para falar com o Miguel, usa o report num guia ou as Mensagens da app.": "Comments are kept only on this device — they are not public yet and nobody else sees them. To talk to Miguel, use the report on a guide or the app Messages.",
    "Ou": "Or",
    "Ou instala dentro do C_A OS: abre o C_A OS e entra com a tua conta. No terminal, escreve": "Or install inside C_A OS: open C_A OS and sign in with your account. In the terminal, type",
    "Ou tudo de uma vez:": "Or everything at once:",
    "PC 64-bit (amd64), UEFI": "64-bit PC (amd64), UEFI",
    "PC 64-bit, 2 GB de RAM no mínimo (4 GB recomendado), pen USB de 2 GB ou mais. Depois de instalar, o C_A Update traz a versão mais nova. Passos completos na": "64-bit PC, 2 GB of RAM minimum (4 GB recommended), USB stick of 2 GB or more. After installing, C_A Update brings the newest version. Full steps on the",
    "Para instalares a partir do site: entra com a tua conta aqui e carrega em «Instalar no meu C_A OS» na aplicação. Ela aparece no C_A OS quando ele arrancar ou sincronizar — se a instalação falhar, a aplicação mostra o erro e podes tentar novamente. Se tens mais do que um dispositivo, escolhe em qual instalar; uma aplicação já instalada mostra «Já adicionada» com os dispositivos que a têm.": "To install from the site: sign in with your account here and tap “Install on my C_A OS” on the app. It appears in C_A OS when it starts or syncs — if the installation fails, the app shows the error and you can try again. If you have more than one device, choose which one to install on; an already-installed app shows “Already added” with the devices that have it.",
    "Para o Miguel / Muse: como o vídeo entra no site": "For Miguel / Muse: how the video gets on the site",
    "Parado.": "Stopped.",
    "Parar": "Stop",
    "Partição à escolha": "Partition of your choice",
    "Pen USB de 2 GB ou mais (vai ser apagada ao gravar)": "USB stick of 2 GB or more (it will be erased when written)",
    "Por segurança, só o Miguel publica vídeos e páginas na Wiki — ninguém faz upload direto para o site. Mas podes propor o teu vídeo em 1 minuto:": "For safety, only Miguel publishes videos and pages on the Wiki — nobody uploads directly to the site. But you can propose your video in 1 minute:",
    "Procurar aplicações… (sem acentos também funciona)": "Search apps… (works without accents too)",
    "Procurar na wiki": "Search the wiki",
    "Procurar vídeos e guias…  ( / )": "Search videos and guides…  ( / )",
    "Publicar os teus vídeos": "Publish your videos",
    "Página não listada: todos os vídeos do projeto num só sítio. Prime ▶ para carregar.": "Unlisted page: all the project videos in one place. Press ▶ to load.",
    "Queres ver um tutorial teu aqui?": "Want to see a tutorial of yours here?",
    "Reinicia o PC e arranca pela pen (tecla de boot: F12, Esc, F9 ou Option no Mac Intel).": "Reboot the PC and boot from the stick (boot key: F12, Esc, F9 or Option on Intel Mac).",
    "Reinicia sem a pen.": "Reboot without the stick.",
    "Reiniciar": "Restart",
    "Relacionados": "Related",
    "Reportar problema": "Report a problem",
    "Reportar problema nesta página": "Report a problem on this page",
    "Repositório APT do C_A OS": "C_A OS APT repository",
    "Reproduzir vídeo": "Play video",
    "Requisitos": "Requirements",
    "Roteiros de vídeo gerados": "Generated video scripts",
    "Sem Rufus nem comandos: o instalador C_A descarrega a ISO, verifica o SHA-256, cria a pen USB com segurança (só pens removíveis, confirmação APAGAR, verificação por leitura) e guia o dual boot. Código em": "No Rufus, no commands: the C_A installer downloads the ISO, verifies the SHA-256, creates the USB stick safely (removable sticks only, type-to-confirm erase, read-back verification) and guides the dual boot. Code in",
    "Tema": "Topic",
    "Testa em live": "Try it live",
    "Testa em modo live ou instala no disco: dual-boot, partição à escolha ou apagar tudo.": "Try it in live mode or install to disk: dual-boot, a partition of your choice, or erase everything.",
    "Testa o C_A OS diretamente no browser, em ecrã inteiro e sem instalar nada: desktop gráfico i386 a arrancar na VM online.": "Try C_A OS directly in the browser, full screen and without installing anything: i386 graphical desktop booting in the online VM.",
    "Testar no browser": "Try in the browser",
    "Todos": "All",
    "Trailer oficial (EN)": "Official trailer (EN)",
    "Título do vídeo": "Video title",
    "Um ficheiro pequenino da": "A tiny file from the",
    "Ver vídeo": "Watch video",
    "Versão 27.12.52 · build 121": "Version 27.12.52 · build 121",
    "; antes, na 27.12.52: PixelCloud sincroniza em segundo plano (opt-in) e links diretos no ecossistema; antes, na 27.12.51: Loja do site com pesquisa sem acentos e categorias, ligar contas USC/Pixlet corrigido e secção Ecossistema (ISO 27.12.52, com setup.exe na raiz para preparar o dual-boot a partir do Windows); antes, na 27.12.50: PixelCloud integrada (a tua nuvem de ficheiros na dock e no Explorador, pasta ~/PixelCloud offline), dock organizada estilo Mac, gestor chamado só Explorador e janela do Lixo com restaurar, QVET da clínica e Office/Solitaire da Microsoft no modo Como o Windows e arranca com Secure Boot ligado. Discos GPT e MBR/BIOS antigo instalam.": "; before that, in 27.12.52: PixelCloud syncs in the background (opt-in) and direct links across the ecosystem; before that, in 27.12.51: site Store with accent-free search and categories, USC/Pixlet account linking fixed and an Ecosystem section (ISO 27.12.52, with setup.exe at the root to prepare dual-boot from Windows); before that, in 27.12.50: integrated PixelCloud (your file cloud in the dock and Explorer, ~/PixelCloud folder offline), Mac-style organised dock, file manager called just Explorer and a Trash window with restore, clinic QVET and Microsoft Office/Solitaire in Like Windows mode, and it boots with Secure Boot on. GPT and old MBR/BIOS disks install.",
    "Novo na 27.12.53: tradução completa para inglês do site, da app e do ambiente gráfico do OS (deteção automática do idioma do navegador + seletor PT/EN)": "New in 27.12.53: full English translation of the website, the app and the OS desktop (automatic browser-language detection + PT/EN selector)",
    "Versão 27.12.53 · build 122": "Version 27.12.53 · build 122",
    "ISO 27.12.63 · build 132": "ISO 27.12.63 · build 132",
 "Novo na ISO 27.12.63: novidades do ecossistema na app, Comunidade C_A, modo dono/Painel do Dono, login com Shortcut 2FA e Hall de Memórias": "New in ISO 27.12.63: ecosystem news in the app, C_A Community, owner mode/Owner Panel, Shortcut 2FA login and Hall of Memories",
    "ISO 27.12.63 build 132, cerca de 1,69 GiB · SHA-256": "ISO 27.12.63 build 132, about 1.69 GiB · SHA-256",
    "27.12.53 build 122 (Linux, base Debian 13)": "27.12.53 build 122 (Linux, Debian 13 base)",
    "Versão leve ativada.": "Lite version on.",
    "Vê as aplicações instaladas com": "See the installed apps with",
    "Vídeos e guias passo a passo — instalação, conta, arranque e resolução de problemas. A mesma wiki que o sistema mostra, atualizada ao mesmo tempo nos dois lados.": "Step-by-step videos and guides — installation, account, boot and troubleshooting. The same wiki the system shows, updated at the same time on both sides.",
    "Vídeos tutoriais": "Tutorial videos",
    "Vídeos tutoriais:": "Tutorial videos:",
    "Wiki do C_A OS": "C_A OS Wiki",
    "Wiki do C_A OS estilo YouTube: vídeos reais, 200 guias e 3.000 artigos gerados por PC, pesquisa, histórico e comentários locais.": "YouTube-style C_A OS Wiki: real videos, 200 guides and 3,000 generated per-PC articles, search, history and local comments.",
    "Wiki do C_A OS — Guias e ajuda": "C_A OS Wiki — Guides and help",
    "Windows: duplo clique no": "Windows: double-click the",
    "acima; a app web e a conta C_A continuam a funcionar.": "above; the web app and the C_A account keep working.",
    "ao lado dos ficheiros. No Windows (PowerShell, na pasta do download):": "next to the files. On Windows (PowerShell, in the download folder):",
    "arquivado": "archived",
    "com Rufus ou Ventoy (a pen é apagada).": "with Rufus or Ventoy (the stick is erased).",
    "comentários": "comments",
    "conferir o SHA-256 como está em cima;": "check the SHA-256 as above;",
    "dos teus ficheiros importantes.": "of your important files.",
    "e a lista completa com": "and the full list with",
    "e a reputação acumula entre versões até o aviso deixar de aparecer — demora semanas de instalações limpas, não é no primeiro dia, e não prometemos o contrário.": "and reputation builds across versions until the warning stops appearing — it takes weeks of clean installs, not the first day, and we do not promise otherwise.",
    "e adiciona-se uma entrada ao array": "and an entry is added to the array",
    "e já não está disponível para descarregar. O foco é o": "and is no longer available to download. The focus is the",
    "e segue as perguntas — ele mostra os discos, o sistema detetado e pede confirmação escrita antes de mexer.": "and follow the questions — it shows the disks, the detected system and asks for written confirmation before touching anything.",
    "e um sistema Linux arrancável e grátis da C_A Studios (baseado em Debian 13, dito com orgulho): desktop bonito, loja de apps, C_A Launcher para Minecraft integrado e atualizações gráficas. A ISO arranca com Secure Boot ligado.": "is a free bootable Linux system by C_A Studios (based on Debian 13, said with pride): a beautiful desktop, app store, built-in C_A Launcher for Minecraft and graphical updates. The ISO boots with Secure Boot on.",
    "e, quando estiveres pronto, corre": "and, when you are ready, run",
    "estamos a tratar da assinatura gratuita via SignPath Foundation (projetos open source; política em": "we are arranging free signing via the SignPath Foundation (open-source projects; policy in",
    "gerados por combinação de modelos revistos (não escritos/testados um a um) +": "generated by combining reviewed templates (not written/tested one by one) +",
    "no GitHub; binários nas Releases quando publicados. Não assinado: o Windows/Mac avisam na primeira abertura. Mac Apple Silicon não arranca esta ISO amd64.": "on GitHub; binaries in the Releases when published. Unsigned: Windows/Mac warn on first open. Apple Silicon Macs do not boot this amd64 ISO.",
    "no botão acima.": "with the button above.",
    "no fim de": "at the end of",
    "no firmware se preciso.": "in the firmware if needed.",
    "não": "not",
    "não têm assinatura digital reconhecida": "have no recognised digital signature",
    "oficial. Igual = ficheiro intacto. Diferente = apaga e descarrega outra vez do link oficial; nunca uses um ficheiro que falhou esta conferencia. Em Linux/Mac:": ". Same = intact file. Different = delete it and download again from the official link; never use a file that failed this check. On Linux/Mac:",
    "os programas Windows do C_A OS (setup.exe da ISO, instalador leve .bat, instaladores) ainda": "C_A OS Windows programs (the ISO setup.exe, the light .bat installer, installers) still",
    "ou": "or",
    "que descarrega a ISO oficial, verifica o SHA-256 e te guia passo a passo no Rufus (Windows) ou balenaEtcher/Ventoy (Linux/Mac). Não grava a pen nem apaga discos sozinho. Depois de instalar, abre Definições → C_A Update para ficar na versão mais recente.": "that downloads the official ISO, verifies the SHA-256 and guides you step by step through Rufus (Windows) or balenaEtcher/Ventoy (Linux/Mac). It does not write the stick or erase disks by itself. After installing, open Settings → C_A Update to stay on the latest version.",
    "que podes gerar em baixo (combinações, não vídeos gravados). Procura pelo teu PC ou tema.": "that you can generate below (combinations, not recorded videos). Search by your PC or topic.",
    "sobre HTTPS, hashes SHA-256 verificados pelo apt.": "over HTTPS, SHA-256 hashes verified by apt.",
    "só do link oficial acima;": "only from the official link above;",
    "só então, se o aviso aparecer,": "only then, if the warning appears,",
    "ver": "watch",
    "· Trailer no YouTube:": "· Trailer on YouTube:",
    "— disco inteiro para o C_A OS": "— whole disk for C_A OS",
    "— formata só essa partição": "— formats only that partition",
    "— ou a partir daqui, com o botão «Instalar no meu C_A OS» em cada aplicação. Todas são grátis: procura pelo nome (sem acentos também funciona), filtra por categoria ou ordena por nome.": "— or from here, with the “Install on my C_A OS” button on each app. They are all free: search by name (works without accents too), filter by category or sort by name.",
    "— só no espaço livre, sem tocar no Windows/Linux": "— only in free space, without touching Windows/Linux",
    "← Voltar": "← Back",
    "← Voltar ao catálogo": "← Back to the catalogue",
    "← Voltar aos guias": "← Back to the guides",
    "↗ Partilhar": "↗ Share",
    "▶ Vídeos": "▶ Videos",
    "▶ Vídeos tutoriais": "▶ Tutorial videos",
    "⬇ Descarregar ISO (amd64)": "⬇ Download ISO (amd64)",
    "⬇ Linux/Mac: instalar-ca-os.sh": "⬇ Linux/Mac: instalar-ca-os.sh",
    "⬇ Windows: instalar-ca-os.bat": "⬇ Windows: instalar-ca-os.bat",
    "＋ Publicar vídeo": "＋ Publish a video",
    "🎬 Arquivo de vídeos do C_A OS": "🎬 C_A OS video archive",
    "🎬 Publicar os teus vídeos na Wiki": "🎬 Publish your videos on the Wiki",
    "🎬 Roteiros (10M)": "🎬 Scripts (10M)",
    "🎬 Roteiros de vídeo — 10.000.000 combinações": "🎬 Video scripts — 10,000,000 combinations",
    "💻 Por PC": "💻 By PC",
    "💾 Instalação": "💾 Installation",
    "💿 Instalador leve (recomendado)": "💿 Light installer (recommended)",
    "📄 Guias": "📄 Guides",
    "📚 Catálogo gigante — 200 guias + 3.000 artigos por PC": "📚 Giant catalogue — 200 guides + 3,000 articles per PC",
    "📚 Catálogo gigante, honesto:": "📚 Giant catalogue, honestly:",
    "🔐 Confiança e verificação / Trust & verification": "🔐 Trust & verification",
    "🔐 Conta e 2FA": "🔐 Account and 2FA",
    "🕘 Histórico — continuar onde ficaste": "🕘 History — pick up where you left off",
    "🖥 Artigos (3.000)": "🖥 Articles (3,000)",
    "🛠 Problemas": "🛠 Problems",
    "🪟🍎 Instalador para Windows e Mac": "🪟🍎 Installer for Windows and Mac",
    "- clicar num nome/avatar/story/sugestao abre esse perfil (grelha de publicacoes, seguir, copiar link, partilhar) e as publicacoes vivem em #/post/": "- tapping a name/avatar/story/suggestion opens that profile (post grid, follow, copy link, share) and posts live at #/post/",
    ". Os reports precisam do índice de grupo de coleções «reports» no Firestore.": ". Reports need the “reports” collection-group index in Firestore.",
    "20 coisas + programador (cao-centro + app Centro": "20 things + programmer (cao-centro + Centro app",
    "; no terminal, cao-pixpixelgram perfil": "; in the terminal, cao-pixpixelgram perfil",
    "A Muse não guarda nenhuma chave do Firebase. Publicar continua a ser colar na tua Console, ou o workflow do GitHub com a chave guardada só como secret teu (guia no botão Workflow regras).": "Muse stores no Firebase key. Publishing is still pasting in your Console, or the GitHub workflow with the key stored only as your secret (guide in the Rules workflow button).",
    "A aguardar aprovação": "Waiting for approval",
    "A carregar…": "Loading…",
    "A ler o manifest das regras…": "Reading the rules manifest…",
    "A tua conta C_A OS: dados da conta, dispositivos, C_A Shield e contas ligadas (USC e Pixlet).": "Your C_A OS account: account data, devices, C_A Shield and linked accounts (USC and Pixlet).",
    "Acessibilidade, controlos parentais, lupa, leitor, captura.": "Accessibility, parental controls, magnifier, reader, screenshot.",
    "Amigos": "Friends",
    "Atualizações do C_A OS": "C_A OS Updates",
    "Atualizações do C_A OS — documentação completa": "C_A OS Updates — full documentation",
    "AutoBuild só para o Cao_Atrevido: propostas com gates de risco, testes e rollback.": "AutoBuild only for Cao_Atrevido: proposals with risk gates, tests and rollback.",
    "Avisos de hack": "Hack warnings",
    "Bluetooth, segundo monitor, luz noturna, 91 ícones exclusivos.": "Bluetooth, second monitor, night light, 91 exclusive icons.",
    "C_A OS — A minha conta": "C_A OS — My account",
    "C_A OS — Terminal de administração": "C_A OS — Admin terminal",
    "Calendário, notas, terminal e touchpad.": "Calendar, notes, terminal and touchpad.",
    "Catálogo de funcionalidades espalhado pelo OS (parte 2).": "Feature catalogue spread across the OS (part 2).",
    "Catálogo de funcionalidades espalhado pelo OS (parte 3).": "Feature catalogue spread across the OS (part 3).",
    "Centro de notificações": "Notification centre",
    "Clipboard histórico e modo foco.": "Clipboard history and focus mode.",
    "Cola aqui o texto atual da Console e carrega Comparar…": "Paste the current Console text here and press Compare…",
    "Comandos:": "Commands:",
    "Comparar com o repo": "Compare with the repo",
    "Comparar: cola aqui as regras que estão agora na Console": "Compare: paste here the rules currently in the Console",
    "Conta": "Account",
    "Conteúdo": "Content",
    "Copiar": "Copy",
    "Copiar em partes (telemóvel, ~9 500 caracteres cada): escolhe Firestore ou RTDB acima e depois copia parte a parte. Na Console apaga o editor antes da parte 1, cola cada parte no fim por ordem (Enter entre partes) e publica só depois da última. Erro a meio é normal: faltam partes.": "Copy in parts (phone, ~9,500 characters each): choose Firestore or RTDB above, then copy part by part. In the Console, clear the editor before part 1, paste each part at the end in order (Enter between parts) and publish only after the last one. An error midway is normal: parts are missing.",
    "Cor de destaque": "Accent colour",
    "Descarregar .txt": "Download .txt",
    "Desenho, mapa mental, cartões de estudo, tradutor offline.": "Drawing, mind map, study cards, offline translator.",
    "Desenhos do Miguel: boot Hey!, PIN, chave USB, lock screen, wallpaper torre, Atalhos/Feedback/Wiki/Mail/Messages/Encrypter/Noter.": "Miguel's drawings: Hey! boot, PIN, USB key, lock screen, tower wallpaper, Shortcuts/Feedback/Wiki/Mail/Messages/Encrypter/Noter.",
    "Desktop gráfico estilo macOS Tahoe: dock de vidro, Launchpad, Spotlight, Pixlet-Go, Lunar, loja de terceiros, Updater.": "macOS Tahoe-style graphical desktop: glass dock, Launchpad, Spotlight, Pixlet-Go, Lunar, third-party store, Updater.",
    "Dispositivos": "Devices",
    "Dual-boot em espaço livre GPT (nunca encolhe NTFS), escolher partição, LUKS2 opcional.": "Dual-boot in GPT free space (never shrinks NTFS), choose a partition, optional LUKS2.",
    "Editor de código, Git GUI, Markdown, QR.": "Code editor, Git GUI, Markdown, QR.",
    "Energia e Performance (cao-energia + app no shell).": "Energy and Performance (cao-energia + app in the shell).",
    "Entra com a conta de administrador na": "Sign in with the administrator account on the",
    "Escolhe um ficheiro acima.": "Choose a file above.",
    "Escreve help para ver os comandos…": "Type help to see the commands…",
    "Escreve um nome ou identificador…": "Type a name or identifier…",
    "Este painel não escreve no GitHub nem no Firebase por ti: prepara o texto certo, tu colas e publicas nas tuas contas. É de propósito — nenhuma página pública deve ter esse poder.": "This panel does not write to GitHub or Firebase for you: it prepares the right text, you paste and publish in your accounts. That is on purpose — no public page should have that power.",
    "Este terminal é só para o administrador do C_A OS (o Miguel). Só funciona com a sessão iniciada como admin; sem ela, mostra apenas que não está disponível. O terminal faz só o que a conta de admin já pode fazer no Console do Firebase — as regras Firestore impõem quem pode escrever premium e ler reports, e este terminal não contorna nada.": "This terminal is only for the C_A OS administrator (Miguel). It only works signed in as admin; without that, it just shows it is unavailable. The terminal only does what the admin account can already do in the Firebase Console — the Firestore rules enforce who can write premium and read reports, and this terminal bypasses nothing.",
    "Executar": "Run",
    "Explorer, Review your memories, Personalização (desenhos do Miguel).": "Explorer, Review your memories, Personalisation (Miguel's drawings).",
    "Ficheiros Pro (cao-ficheiros-pro + app no shell).": "Files Pro (cao-ficheiros-pro + app in the shell).",
    "Firewall/VPN, disco, bateria e energia.": "Firewall/VPN, disk, battery and energy.",
    "GitHub Actions — regras": "GitHub Actions — rules",
    "Grande update: 200+ funcionalidades espalhadas pelo OS.": "Big update: 200+ features spread across the OS.",
    "Impressoras CUPS com pré-visualização e confirmação.": "CUPS printers with preview and confirmation.",
    "Instalador de disco em português (UEFI+BIOS provado em QEMU).": "Disk installer in Portuguese (UEFI+BIOS proven in QEMU).",
    "Início de sessão": "Sign in",
    "Java built-in e TLauncher nao oficial, teclado PT botoes PT/US, perfil local generico. Mantem": "Built-in Java and unofficial TLauncher, PT keyboard with PT/US buttons, generic local profile. Keeps",
    "Loja Real (cao-loja-real + app no shell).": "Real Store (cao-loja-real + app in the shell).",
    "Manutencao do C_A Update: verificacao de updates mais robusta, canais de atualizacao revistos e numeracao interna de revisoes preparada. Sem mudancas visiveis para utilizadores normais. Por confirmar no PC real.": "C_A Update maintenance: more robust update checking, reviewed update channels and internal revision numbering prepared. No visible changes for normal users. To confirm on a real PC.",
    "Meteo, monitor do sistema, loja com updates.": "Weather, system monitor, store with updates.",
    "Música, imagem, cofre e Pomodoro.": "Music, image, vault and Pomodoro.",
    "Notificações (cao-notificacoes + app no shell).": "Notifications (cao-notificacoes + app in the shell).",
    "Notificações de amigos e mensagens": "Friend and message notifications",
    "Não ligado": "Not linked",
    "Os avisos vivem em": "Warnings live in",
    "Os reports vivem em": "Reports live in",
    "Otimização de jogos (perfis, GameMode/MangoHud, reversível).": "Game optimisation (profiles, GameMode/MangoHud, reversible).",
    "PDF, arquivos, fontes e apps de arranque.": "PDF, archives, fonts and startup apps.",
    "Painel de administração": "Admin panel",
    "Partilha local LAN, OCR, notas de voz.": "Local LAN sharing, OCR, voice notes.",
    "Perfil": "Profile",
    "Persistência na pen e Wi-Fi.": "Persistence on the stick and Wi-Fi.",
    "Primeira ISO arrancável com terminal C_A OS (base Debian 13).": "First bootable ISO with the C_A OS terminal (Debian 13 base).",
    "Procurar": "Search",
    "Procurar uma atualização…": "Search an update…",
    "Publicar sem colar: GitHub Actions «Publicar regras Firebase» — modo": "Publish without pasting: GitHub Actions “Publish Firebase rules” —",
    "Punição da conta": "Account punishment",
    "Registo de acessos": "Sign-in log",
    "Regras Firebase atuais (para colar no Console)": "Current Firebase rules (to paste in the Console)",
    "Regras: versão do repo vs publicada (Firestore + RTDB)": "Rules: repo version vs published (Firestore + RTDB)",
    "Reports da wiki": "Wiki reports",
    "Scanner e backup local.": "Scanner and local backup.",
    "Scanner, backup, clipboard, foco.": "Scanner, backup, clipboard, focus.",
    "Secções": "Sections",
    "Sem Premium": "No Premium",
    "Som, energia, lock, notificações, Definições estilo Win11, gravador, antivírus, patches.": "Sound, energy, lock, notifications, Win11-style Settings, recorder, antivirus, patches.",
    "Só para a conta admin, com sessão iniciada e 2FA do site. Gera workflows e mostra as regras Firebase atuais para copiares — colar é sempre nas tuas contas (GitHub / Firebase Console). Sem backdoor e sem credenciais guardadas aqui.": "Only for the admin account, signed in with site 2FA. It generates workflows and shows the current Firebase rules to copy — pasting is always in your own accounts (GitHub / Firebase Console). No backdoor and no credentials stored here.",
    "Terminal de administração": "Admin terminal",
    "Terminal indisponível.": "Terminal unavailable.",
    "Terminal remoto de administração do C_A OS — só para o admin.": "C_A OS remote admin terminal — admin only.",
    "Terminal remoto do C_A OS — a mesma linguagem de comandos do terminal de admin do sistema, a correr aqui no site com a tua sessão iniciada.": "C_A OS remote terminal — the same command language as the system admin terminal, running here on the site with your signed-in session.",
    "Todas as atualizações do C_A OS documentadas: versões 27.x e fases 1 a 52.": "All C_A OS updates documented: 27.x versions and phases 1 to 52.",
    "Todas as atualizações documentadas": "All updates documented",
    "Vídeo, livros, calculadora e conversor.": "Video, books, calculator and converter.",
    "Workflow regras (.txt)": "Rules workflow (.txt)",
    "Workflows GitHub (.txt para colar em .github/workflows/)": "GitHub workflows (.txt to paste into .github/workflows/)",
    "abre direto nesse perfil e cao-pixpixelgram link": "opens straight to that profile and cao-pixpixelgram link",
    "catalogo de 10.000.000 de apps (entradas geradas por combinacao 1000 temas x 1000 tipos x 10 variantes, rotulado honesto, cao-apps10m + app no shell).": "catalogue of 10,000,000 apps (entries generated by combination: 1000 topics x 1000 types x 10 variants, honestly labelled, cao-apps10m + app in the shell).",
    "de cada utilizador. Para esta lista funcionar, o índice de grupo de coleções «hackWarnings» tem de existir no Firestore (o Console do Firebase oferece criá-lo quando a consulta corre pela primeira vez). As regras Firestore ainda são um rascunho e precisam de ser publicadas para isto ser imposto.": "of each user. For this list to work, the “hackWarnings” collection-group index must exist in Firestore (the Firebase Console offers to create it when the query first runs). The Firestore rules are still a draft and need publishing for this to be enforced.",
    "de cada utilizador. Para esta lista funcionar, o índice de grupo de coleções «reports» tem de existir no Firestore (o Console do Firebase oferece criá-lo quando a consulta corre pela primeira vez). As regras Firestore ainda são um rascunho e precisam de ser publicadas para isto ser imposto.": "of each user. For this list to work, the “reports” collection-group index must exist in Firestore (the Firebase Console offers to create it when the query first runs). The Firestore rules are still a draft and need publishing for this to be enforced.",
    "espera a tua aprovação e confirma o hash ao vivo. A Muse prepara e valida; quem aprova és tu.": "mode waits for your approval and confirms the live hash. Muse prepares and validates; you are the one who approves.",
    "jogos e sobre polida, desenho, mapamental, cartoes, tradutor offline. jogos snake campo minado 2048 sobre.": "games and polished about, drawing, mind map, cards, offline translator. Snake, minesweeper, 2048, about games.",
    "não publica nada; modo": "mode publishes nothing;",
    "para usares este terminal.": "to use this terminal.",
    "publicar": "publish",
    "página da conta": "account page",
    "telefone por USB (cao-telefone: deteta entrada USB Android/iPhone, notificacao, ficheiros MTP/ifuse/gvfs, tether USB, login por telefone confiavel registado so com hash; app Telefone USB no shell, regra udev).": "phone over USB (cao-telefone: detects Android/iPhone USB, notification, MTP/ifuse/gvfs files, USB tether, trusted-phone login registered by hash only; USB Phone app in the shell, udev rule).",
    "validar": "validate",
    "— as novas versões 27.x e todas as fases antigas, da 52 até à 1. No OS, Definições → C_A Update mostra a versão, o build, a descrição e esta documentação, com barra de progresso e reinício no fim, estilo macOS.": "— the new 27.x versions and all the old phases, from 52 down to 1. In the OS, Settings → C_A Update shows the version, build, description and this documentation, with a progress bar and a reboot at the end, macOS-style.",
    "A criar conta…": "Creating account…",
    "A entrar…": "Signing in…",
    "A instalar…": "Installing…",
    "Aceitar": "Accept",
    "Adivinha a palavra letra a letra.": "Guess the word letter by letter.",
    "Adivinha o número": "Guess the number",
    "Adivinha o número secreto.": "Guess the secret number.",
    "Adivinha o país pelas cores da bandeira.": "Guess the country from the flag colours.",
    "Aleatório": "Random",
    "Apagar": "Delete",
    "Aprovar": "Approve",
    "Assistente de chat PAixel AI, aberto no navegador.": "PAixel AI chat assistant, opened in the browser.",
    "Bases numéricas": "Number bases",
    "Calcula gorjeta e divide a conta por pessoas.": "Calculates the tip and splits the bill between people.",
    "Calcula o índice de massa corporal.": "Calculates body mass index.",
    "Calculadora": "Calculator",
    "Calculadora com sintaxe aritmética restrita.": "Calculator with restricted arithmetic syntax.",
    "Calendário": "Calendar",
    "Calendário para veres os teus dias.": "Calendar to see your days.",
    "Calorias diárias": "Daily calories",
    "Campo minado": "Minesweeper",
    "Cancelar": "Cancel",
    "Capitais do mundo": "World capitals",
    "Cara ou coroa": "Heads or tails",
    "Cartões de estudo guardados localmente.": "Study cards kept locally.",
    "Ciclos de sono": "Sleep cycles",
    "Cobra": "Snake",
    "Codifica e descodifica Base64.": "Encodes and decodes Base64.",
    "Combustível": "Fuel",
    "Confiar": "Trust",
    "Conta criada.": "Account created.",
    "Conta palavras, caracteres e linhas de um texto.": "Counts words, characters and lines in a text.",
    "Contador de sílabas": "Syllable counter",
    "Conversor": "Converter",
    "Conversor de moedas": "Currency converter",
    "Conversor de tempo": "Time converter",
    "Conversor de unidades.": "Unit converter.",
    "Converte Celsius, Fahrenheit e Kelvin.": "Converts Celsius, Fahrenheit and Kelvin.",
    "Converte coordenadas Overworld e Nether.": "Converts Overworld and Nether coordinates.",
    "Converte entre binário, octal, decimal e hexadecimal.": "Converts between binary, octal, decimal and hexadecimal.",
    "Converte km/h, m/s e ritmo por km.": "Converts km/h, m/s and pace per km.",
    "Converte moedas com taxas offline indicativas.": "Converts currencies with indicative offline rates.",
    "Converte números romanos e árabes.": "Converts Roman and Arabic numerals.",
    "Coordenadas Nether": "Nether coordinates",
    "Cores": "Colours",
    "Cronómetro": "Stopwatch",
    "Cronómetro para medires o tempo.": "Stopwatch to measure time.",
    "Custo e consumo de uma viagem de carro.": "Cost and consumption of a car trip.",
    "Cálculos rápidos de percentagens.": "Quick percentage calculations.",
    "Código Morse": "Morse code",
    "Código de barras": "Barcode",
    "Dados": "Dice",
    "Deixar de confiar": "Stop trusting",
    "Des-revogar": "Un-revoke",
    "Desconto": "Discount",
    "Desenho": "Drawing",
    "Despesas": "Expenses",
    "Dias entre duas datas.": "Days between two dates.",
    "Diferença de datas": "Date difference",
    "Dispensar": "Dismiss",
    "Diário": "Diary",
    "Diário pessoal guardado localmente.": "Personal diary kept locally.",
    "Editor de texto e código do espaço de trabalho C_A. Edita ficheiros, não executa código.": "Text and code editor for the C_A workspace. Edits files, does not run code.",
    "Email": "Email",
    "Encantamentos Minecraft": "Minecraft enchantments",
    "Encontra os pares de cartas iguais.": "Find the matching pairs of cards.",
    "Endereço IP e nome da máquina na rede local.": "IP address and machine name on the local network.",
    "Entrar": "Sign in",
    "Equação quadrática": "Quadratic equation",
    "Erro": "Error",
    "Escolhe uma opção da tua lista.": "Picks an option from your list.",
    "Espaço em disco": "Disk space",
    "Espaço livre e usado no disco.": "Free and used disk space.",
    "Estatísticas de texto": "Text statistics",
    "Estimativa de calorias diárias (indicativa).": "Daily calorie estimate (indicative).",
    "Estimativa de sílabas de uma palavra ou frase.": "Syllable estimate for a word or sentence.",
    "Estimativa do tempo para carregar uma bateria.": "Estimate of the time to charge a battery.",
    "Evita as minas e limpa o campo.": "Avoid the mines and clear the field.",
    "Fatorial": "Factorial",
    "Fatorial e combinações de um número.": "Factorial and combinations of a number.",
    "Fechar": "Close",
    "Formata e valida JSON.": "Formats and validates JSON.",
    "Frase-passe": "Passphrase",
    "Frações": "Fractions",
    "Fusos horários": "Time zones",
    "Geometria": "Geometry",
    "Gera códigos de barras Code 39.": "Generates Code 39 barcodes.",
    "Gera frases-passe fáceis de memorizar.": "Generates easy-to-remember passphrases.",
    "Gera identificadores UUID v4.": "Generates UUID v4 identifiers.",
    "Gera números aleatórios.": "Generates random numbers.",
    "Gera palavras-passe fortes e mede a força delas.": "Generates strong passwords and measures their strength.",
    "Gerador UUID": "UUID generator",
    "Gerador de nomes": "Name generator",
    "Gorjeta e divisão": "Tip and split",
    "Guardar": "Save",
    "Guia": "Guide",
    "Guia offline de encantamentos.": "Offline enchantments guide.",
    "Guia offline de receitas de crafting.": "Offline crafting recipes guide.",
    "Hash de texto": "Text hash",
    "Hipotenusa e catetos de um triângulo retângulo.": "Hypotenuse and legs of a right triangle.",
    "Hora em várias cidades (offsets fixos).": "Time in several cities (fixed offsets).",
    "Horas de deitar para acordar em ciclos de 90 min.": "Bedtimes to wake up in 90-minute cycles.",
    "Hábitos": "Habits",
    "Idade exata": "Exact age",
    "Idade exata em anos, meses e dias.": "Exact age in years, months and days.",
    "Imagens": "Images",
    "Informações sobre o sistema onde o C_A OS corre.": "Information about the system C_A OS runs on.",
    "Instalar no meu C_A OS": "Install on my C_A OS",
    "Inverte texto e palavras.": "Reverses text and words.",
    "Inverter texto": "Reverse text",
    "JSON formatador": "JSON formatter",
    "Jogo da forca": "Hangman",
    "Jogo da memória": "Memory game",
    "Jogos": "Games",
    "Jogos offline incluídos no C_A OS.": "Offline games included in C_A OS.",
    "Junta números iguais até ao 2048.": "Join equal numbers up to 2048.",
    "Já adicionada": "Already added",
    "Lança dados de vários tamanhos.": "Rolls dice of several sizes.",
    "Lança uma moeda.": "Flips a coin.",
    "Lista de compras": "Shopping list",
    "Lista de compras guardada localmente.": "Shopping list kept locally.",
    "Lista de tarefas guardada localmente.": "Task list kept locally.",
    "MD5, SHA-1 e SHA-256 de um texto.": "MD5, SHA-1 and SHA-256 of a text.",
    "Maiúsculas e minúsculas": "Upper and lower case",
    "Mede o teu tempo de reação.": "Measures your reaction time.",
    "Metrónomo": "Metronome",
    "Metrónomo com BPM ajustável.": "Metronome with adjustable BPM.",
    "Máximo divisor comum e mínimo múltiplo comum.": "Greatest common divisor and least common multiple.",
    "Média de notas": "Grade average",
    "Média simples e ponderada de notas.": "Simple and weighted grade average.",
    "Nenhuma página corresponde à procura.": "No page matches your search.",
    "Nomes aleatórios para personagens e projetos.": "Random names for characters and projects.",
    "Notas curtas guardadas localmente.": "Short notes kept locally.",
    "Notas rápidas": "Quick notes",
    "Não foi possível carregar a wiki. Tenta recarregar a página.": "Could not load the wiki. Try reloading the page.",
    "Não foi possível pedir a instalação. Tenta novamente.": "Could not request the installation. Try again.",
    "Números primos": "Prime numbers",
    "Números romanos": "Roman numerals",
    "O clássico jogo da cobra no ambiente de trabalho.": "The classic snake game on the desktop.",
    "Orçamento mensal": "Monthly budget",
    "Palavra-passe": "Password",
    "Palavras-passe": "Passwords",
    "Paleta de cores para explorares e copiares.": "Colour palette to explore and copy.",
    "Pedido enviado.": "Request sent.",
    "Percentagens": "Percentages",
    "Perguntas rápidas de matemática.": "Quick maths questions.",
    "Piano de uma oitava com som.": "One-octave piano with sound.",
    "Pitágoras": "Pythagoras",
    "Planeia o orçamento do mês.": "Plan the month's budget.",
    "Pratica a tabuada.": "Practise the times tables.",
    "Preço final depois de um desconto.": "Final price after a discount.",
    "Pré-visualização simples de Markdown.": "Simple Markdown preview.",
    "Quantidade de água recomendada por dia.": "Recommended amount of water per day.",
    "Quiz de bandeiras": "Flag quiz",
    "Quiz de capitais de países.": "Country capitals quiz.",
    "Quiz de matemática": "Maths quiz",
    "Raízes de ax²+bx+c=0.": "Roots of ax²+bx+c=0.",
    "Receitas Minecraft": "Minecraft recipes",
    "Recusar": "Deny",
    "Regista despesas e vê o total.": "Track expenses and see the total.",
    "Regista hábitos diários e sequências.": "Track daily habits and streaks.",
    "Regra de três": "Rule of three",
    "Remover": "Remove",
    "Renomear": "Rename",
    "Resolve regras de três simples.": "Solves simple rules of three.",
    "Revogar": "Revoke",
    "Roleta de escolhas": "Choice roulette",
    "Sair": "Sign out",
    "Segundos, minutos, horas e dias.": "Seconds, minutes, hours and days.",
    "Sem sessão iniciada.": "Not signed in.",
    "Simplifica frações e mostra o decimal.": "Simplifies fractions and shows the decimal.",
    "Sistema": "System",
    "Sudoku gerado com verificação.": "Generated Sudoku with verification.",
    "Tabuada": "Times tables",
    "Tarefas": "Tasks",
    "Tela de desenho livre.": "Free drawing canvas.",
    "Temperatura": "Temperature",
    "Tempo de carga": "Charge time",
    "Tempo de viagem": "Travel time",
    "Tempo estimado por distância e velocidade.": "Estimated time from distance and speed.",
    "Temporizador": "Timer",
    "Temporizador Pomodoro para sessões de foco.": "Pomodoro timer for focus sessions.",
    "Temporizador simples com contagem decrescente.": "Simple countdown timer.",
    "Tentar novamente": "Try again",
    "Testa expressões regulares em texto.": "Tests regular expressions on text.",
    "Testa primalidade e encontra o primo seguinte.": "Tests primality and finds the next prime.",
    "Teste de reação": "Reaction test",
    "Texto binário": "Binary text",
    "Texto de exemplo em português.": "Sample text in Portuguese.",
    "Texto para binário e vice-versa.": "Text to binary and back.",
    "Traduz texto para código Morse e vice-versa.": "Translates text to Morse code and back.",
    "Transforma o caso do texto.": "Transforms the case of text.",
    "Velocidade e ritmo": "Speed and pace",
    "Ver": "View",
    "Visualizador de imagens.": "Image viewer.",
    "Água por dia": "Water per day",
    "Área e perímetro de retângulo e círculo.": "Area and perimeter of rectangle and circle.",
    "(sem nome Minecraft no perfil USC)": "(no Minecraft name in the USC profile)",
    "A carregar a tua conta…": "Loading your account…",
    "A instalar no teu C_A OS… aparece quando o sistema arrancar ou sincronizar.": "Installing on your C_A OS… it appears when the system starts or syncs.",
    "A instalação falhou": "The installation failed",
    "A nova palavra-passe e a confirmação não são iguais.": "The new password and the confirmation are not the same.",
    "A tua conta C_A OS": "Your C_A OS account",
    "Abrir o C_A Shield (aprovações, revogar, alertas)": "Open C_A Shield (approvals, revoke, alerts)",
    "Ainda não há avisos de hack.": "There are no hack warnings yet.",
    "Ainda não há reports.": "There are no reports yet.",
    "Ainda não tens perfil Pixpixelgram nesta conta. Cria-o lá com esta mesma conta — o nome pode ser diferente do @nick.": "You have no Pixpixelgram profile on this account yet. Create it there with this same account — the name can differ from your @nick.",
    "Ainda sem @nick — guarda o perfil para o criares.": "No @nick yet — save your profile to create it.",
    "Ainda sem registos — a contagem está a começar.": "No records yet — the count is just starting.",
    "Amigos C_A e pessoas com perfil Pixpixelgram": "C_A friends and people with a Pixpixelgram profile",
    "Apaga o teu perfil C_A e Pixpixelgram, @nick, diretório público, contas ligadas, definições, dispositivos e navegadores registados, e depois a conta de início de sessão. NÃO apaga: mensagens partilhadas com outras pessoas, posts do Pixpixelgram, amizades, ficheiros da PixelCloud nem registos da administração (Premium/punições) — isso as regras não deixam apagar daqui. Exporta os teus dados primeiro. Não há volta atrás.": "Deletes your C_A and Pixpixelgram profile, @nick, public directory, linked accounts, settings, registered devices and browsers, and then the sign-in account. It does NOT delete: messages shared with other people, Pixpixelgram posts, friendships, PixelCloud files or admin records (Premium/punishments) — the rules do not allow deleting those from here. Export your data first. There is no way back.",
    "Apagar a conta": "Delete the account",
    "Apagar a minha conta para sempre": "Delete my account forever",
    "Apareces na lista pública «Descobrir pessoas»": "You appear in the public “Discover people” list",
    "As palavras-passe não coincidem.": "The passwords do not match.",
    "Bloquear esconde a conversa e recusa mensagens dessa pessoa nas apps (controlo das apps, não das regras). Bloqueia-se a partir da conversa, na app.": "Blocking hides the conversation and refuses messages from that person in the apps (app control, not rules). You block from the conversation, in the app.",
    "C_A OS, site, app, Pixpixelgram e PixelCloud usam a mesma conta. Pixlet e USC são contas próprias, ligadas e verificadas.": "C_A OS, the site, the app, Pixpixelgram and PixelCloud use the same account. Pixlet and USC are their own accounts, linked and verified.",
    "Conta Pixlet ainda não ligada": "Pixlet account not linked yet",
    "Conta Pixlet ligada e verificada": "Pixlet account linked and verified",
    "Conta USC ainda não ligada": "USC account not linked yet",
    "Conta USC ligada e verificada": "USC account linked and verified",
    "Conta criada": "Account created",
    "Conta do Miguel (admin): Premium Plus, a elevação máxima.": "Miguel's account (admin): Premium Plus, the highest tier.",
    "De confiança": "Trusted",
    "Descarrega um JSON com os dados da tua conta que as regras te deixam ler: perfil, contas ligadas, associação Pixpixelgram, definições, dispositivos, registo de acessos e notificações (até 100 de cada). Não inclui palavras-passe nem as chaves da subscrição push, nem mensagens de outras pessoas.": "Downloads a JSON with the account data the rules let you read: profile, linked accounts, Pixpixelgram link, settings, devices, sign-in log and notifications (up to 100 of each). It does not include passwords or push subscription keys, nor other people's messages.",
    "Email ainda não verificado": "Email not verified yet",
    "Email de verificação enviado. Abre a tua caixa de correio e carrega na ligação.": "Verification email sent. Open your inbox and tap the link.",
    "Entra na tua conta para enviares o aviso.": "Sign in to your account to send the warning.",
    "Entra na tua conta para enviares o report.": "Sign in to your account to send the report.",
    "Enviar email de verificação": "Send verification email",
    "Escolhe primeiro uma página da wiki.": "Choose a wiki page first.",
    "Escreve APAGAR exatamente para confirmar.": "Type APAGAR exactly to confirm.",
    "Escreve APAGAR para confirmar": "Type APAGAR to confirm",
    "Esta é a conta de administração: a eliminação está desligada aqui para não apagares a conta do Miguel por engano.": "This is the admin account: deletion is turned off here so you do not delete Miguel's account by mistake.",
    "Estás aqui. O mesmo início de sessão do site, da app e do C_A OS.": "You are here. The same sign-in as the site, the app and C_A OS.",
    "Exportação descarregada.": "Export downloaded.",
    "Gestão de conta": "Account management",
    "Grátis": "Free",
    "Igual ao repo ✓ (linhas únicas comparadas).": "Same as the repo ✓ (unique lines compared).",
    "Instalar em:": "Install on:",
    "Liga as tuas contas USC e Pixlet em baixo: uma conta ligada dá Premium Starter (perfil com nome e bio), as duas dão Premium (cor de destaque à tua escolha, nome colorido com selo Premium e o jogo pedra-papel-tesoura no terminal).": "Link your USC and Pixlet accounts below: one linked account gives Premium Starter (profile with name and bio), both give Premium (accent colour of your choice, coloured name with Premium badge and the rock-paper-scissors game in the terminal).",
    "Ligar/desligar faz-se no site, em Conta → Contas ligadas.": "Linking/unlinking is done on the site, in Account → Linked accounts.",
    "Mesma conta C_A. Os ficheiros e o espaço usado veem-se na PixelCloud — aqui não mostramos um número que não podemos confirmar.": "Same C_A account. Files and used space are seen in PixelCloud — here we do not show a number we cannot confirm.",
    "Nenhum dispositivo associado a esta conta. Entra no C_A OS para registar um.": "No device linked to this account. Sign in on C_A OS to register one.",
    "Nenhum dispositivo associado ainda — entra no C_A OS para registar o primeiro.": "No device linked yet — sign in on C_A OS to register the first one.",
    "Nenhum dispositivo revogado.": "No revoked devices.",
    "Ninguém novo (só conversas que já existem)": "Nobody new (only existing conversations)",
    "Nome do dispositivo": "Device name",
    "Nova palavra-passe (mínimo 12 caracteres)": "New password (at least 12 characters)",
    "Novo dispositivo web — C_A Shield": "New web device — C_A Shield",
    "Não apareces na lista pública (predefinido)": "You do not appear in the public list (default)",
    "Não foi possível carregar os avisos de hack. Verifica as regras da Realtime Database no Console do Firebase.": "Could not load the hack warnings. Check the Realtime Database rules in the Firebase Console.",
    "Não foi possível carregar os reports. Verifica as regras da Realtime Database no Console do Firebase.": "Could not load the reports. Check the Realtime Database rules in the Firebase Console.",
    "Não foi possível copiar automaticamente — copia os comandos do bloco abaixo.": "Could not copy automatically — copy the commands from the block below.",
    "Não foi possível enviar o aviso. Tenta novamente.": "Could not send the warning. Try again.",
    "Não foi possível enviar o report. Tenta novamente.": "Could not send the report. Try again.",
    "Não tens ninguém bloqueado.": "You have nobody blocked.",
    "O UID da conta tem de ter 1 a 128 caracteres (letras, números, hífen ou sublinhado).": "The account UID must have 1 to 128 characters (letters, numbers, hyphen or underscore).",
    "Orçamento": "Budget",
    "Palavra-passe + aprovação (2FA no site/app)": "Password + approval (2FA on site/app)",
    "Palavra-passe atual (confirmação)": "Current password (confirmation)",
    "Palavra-passe com pelo menos 12 caracteres — o C_A OS e este site exigem-na ao criar a conta.": "Password with at least 12 characters — C_A OS and this site require it when creating the account.",
    "Pedido de login — C_A Shield": "Sign-in request — C_A Shield",
    "Pontos Pixlet da tua conta ligada. Carrega para abrir a conta.": "Pixlet points from your linked account. Tap to open the account.",
    "Premium Pixlet ativo até": "Pixlet premium active until",
    "Premium Plus: tudo do Premium — cor de destaque à tua escolha, nome colorido com selo Premium e o jogo pedra-papel-tesoura no terminal.": "Premium Plus: everything in Premium — accent colour of your choice, coloured name with the Premium badge and rock-paper-scissors in the terminal.",
    "Premium Starter: perfil com nome e bio. Liga também a outra conta para Premium: cor de destaque, nome colorido com selo Premium e o jogo pedra-papel-tesoura.": "Premium Starter: profile with name and bio. Link the other account too for Premium: accent colour, coloured name with Premium badge and rock-paper-scissors.",
    "Premium: tudo do Starter, mais cor de destaque à tua escolha, nome colorido com selo Premium e o jogo pedra-papel-tesoura no terminal.": "Premium: everything in Starter, plus an accent colour of your choice, a coloured name with the Premium badge and rock-paper-scissors in the terminal.",
    "Privacidade guardada — vale na app, no site e no Pixpixelgram. É aplicada pelas apps; não é uma garantia das regras do servidor.": "Privacy saved — it applies in the app, on the site and on Pixpixelgram. It is enforced by the apps; it is not a guarantee of the server rules.",
    "Qualquer dispositivo": "Any device",
    "Revoga todos os dispositivos e navegadores registados (são recusados ao entrar) e fecha esta sessão. Honesto: sem um servidor de confiança, isto não invalida sessões Firebase já abertas noutros lados — mas um navegador revogado é recusado na entrada e o C_A OS revogado não inicia sessão.": "Revokes every registered device and browser (they are refused at sign-in) and closes this session. Honestly: without a trusted server, this does not invalidate Firebase sessions already open elsewhere — but a revoked browser is refused at entry and a revoked C_A OS does not sign in.",
    "Segurança": "Security",
    "Sem premium Pixlet ativo": "No active Pixlet premium",
    "Só amigos C_A aceites": "Accepted C_A friends only",
    "Só aprovação em dispositivos de confiança": "Approval only on trusted devices",
    "Só tu geres os teus dispositivos: cada conta só vê os seus, e revogar nunca apaga a conta.": "Only you manage your devices: each account only sees its own, and revoking never deletes the account.",
    "Terminar sessão em todo o lado": "Sign out everywhere",
    "Todos os dispositivos associados podem iniciar sessão.": "Every linked device can sign in.",
    "Ver no repositório": "View in the repository",
    "Versão leve": "Lite version",
    "Versão simples e rápida, para browsers antigos ou ligações lentas": "Simple, fast version for old browsers or slow connections",
    "agora mesmo": "just now",
    "ainda não associado ao perfil C_A — ninguém vê que são da mesma pessoa": "not linked to the C_A profile yet — nobody sees they are the same person",
    "associado ao teu perfil C_A (visível para ti; o distintivo público depende das regras novas por colar)": "linked to your C_A profile (visible to you; the public badge depends on the new rules still to paste)",
    "associação desatualizada (um dos nomes mudou) — associa outra vez na app, em Perfil": "link out of date (one of the names changed) — link again in the app, in Profile",
    "de confiança": "trusted",
    "há 1 dia": "1 day ago",
    "há 1 hora": "1 hour ago",
    "há 1 minuto": "1 minute ago",
    "revogado": "revoked",
    "Último início de sessão": "Last sign-in",
    "🔐 Pedido de entrada": "🔐 Sign-in request",
    "1 minuto": "1 minute",
    "15 minutos": "15 minutes",
    "3 minutos": "3 minutes",
    "30 segundos": "30 seconds",
    "8 minutos": "8 minutes",
    "Adicionar impressora, imprimir PDF e testar.": "Add a printer, print a PDF and test.",
    "Ainda sem comentários neste aparelho (ficam só aqui, não são públicos).": "No comments on this device yet (they stay here only, not public).",
    "Antes de começar: liga o PC à corrente, guarda o trabalho aberto e faz cópia dos ficheiros importantes para fora do disco. Se o passo pedir admin/palavra-passe, é normal — mas nunca mostres a palavra-passe a ninguém nem em vídeos.": "Before starting: plug the PC in, save open work and copy important files off the disk. If a step asks for admin/password, that is normal — but never show the password to anyone or in videos.",
    "Arranque limpo, apps pesadas e limites honestos.": "Clean boot, heavy apps and honest limits.",
    "Artigo · PC": "Article · PC",
    "Barra de tarefas, Iniciar e hábitos do Windows.": "Taskbar, Start and Windows habits.",
    "Bootlogo preso, recovery e os passos por ordem.": "Stuck bootlogo, recovery and the steps in order.",
    "Botões grandes, ajuda guiada e sem terminal.": "Big buttons, guided help and no terminal.",
    "C_A OS ao lado do Windows, sem apagar o Windows.": "C_A OS next to Windows, without deleting Windows.",
    "C_A Ponte na rede local, com código e cuidado.": "C_A Ponte on the local network, with a code and care.",
    "C_A Studios · Wiki gerada": "C_A Studios · Generated Wiki",
    "Confirma a versão: Definições → C_A Update mostra a versão instalada. Muitos problemas antigos já estão corrigidos nas versões novas; atualiza primeiro se houver update (o update reinicia sozinho, por isso guarda tudo antes).": "Check the version: Settings → C_A Update shows the installed version. Many old problems are already fixed in new versions; update first if there is an update (the update reboots by itself, so save everything first).",
    "Definições → C_A Update, guardar antes do reinício.": "Settings → C_A Update, save before the reboot.",
    "Do download ao primeiro arranque, sem saltar avisos.": "From download to first boot, without skipping warnings.",
    "Ficheiros importantes fora do disco do sistema.": "Important files off the system disk.",
    "Foto do erro, versão e passos que reproduzem.": "Photo of the error, version and steps that reproduce it.",
    "Gostei": "Liked",
    "Gravar a ISO com verificação e arrancar pela pen.": "Write the ISO with verification and boot from the stick.",
    "Inglês": "English",
    "Loja C_A, Flatpak e o que cada fonte significa.": "C_A Store, Flatpak and what each source means.",
    "O instalador sem pen: preflight, espaço e reinício único.": "The no-stick installer: preflight, space and a single reboot.",
    "O que fazer quando a palavra-passe ou o 2FA falham.": "What to do when the password or 2FA fails.",
    "PIN, aprovação com 1 toque e dispositivos.": "PIN, 1-tap approval and devices.",
    "PT/US, acentos e símbolos no sítio certo.": "PT/US, accents and symbols in the right place.",
    "Perfis, mods, HUD e Turbo sem promessas de FPS.": "Profiles, mods, HUD and Turbo with no FPS promises.",
    "Português": "Portuguese",
    "Rede, palavra-passe e o que verificar primeiro.": "Network, password and what to check first.",
    "Sair do ciclo sem apagar os teus ficheiros.": "Leave the loop without deleting your files.",
    "Saída, entrada e permissões de microfone.": "Output, input and microphone permissions.",
    "Se falhar: anota a versão do C_A OS, o modelo do PC e a mensagem exata, e reporta na Wiki/app. Não apagues partições ao acaso para «tentar outra vez»: apagar a partição errada apaga o Windows e os ficheiros.": "If it fails: note the C_A OS version, the PC model and the exact message, and report it in the Wiki/app. Do not delete partitions at random to “try again”: deleting the wrong partition deletes Windows and the files.",
    "Se o Windows usar BitLocker, mexer em partições/arranque pode pedir a chave de recuperação. Confirma que a tens guardada antes de instalar em dual-boot ou sem pen — o instalador sem pen recusa BitLocker ligado de propósito.": "If Windows uses BitLocker, touching partitions/boot may ask for the recovery key. Make sure you have it saved before installing in dual-boot or without a stick — the no-stick installer refuses BitLocker on purpose.",
    "Short vertical": "Vertical Short",
    "Testa o resultado: reinicia uma vez, confirma que entra no ambiente de trabalho sem recovery/atalhos manuais, e abre a app/coisa que estavas a arranjar. Tira uma foto do ecrã se algo falhar — a foto do erro exato vale mais que dez descrições.": "Test the result: reboot once, confirm it reaches the desktop without recovery/manual shortcuts, and open the app/thing you were fixing. Take a photo of the screen if something fails — a photo of the exact error is worth more than ten descriptions.",
    "Ver o ambiente completo antes de decidir instalar.": "See the full desktop before deciding to install.",
    "Ver o que ocupa, apagar com segurança.": "See what takes space, delete safely.",
    "Ver, renomear e revogar dispositivos com sessão.": "View, rename and revoke signed-in devices.",
    "Visitante": "Visitor",
    "Wiki gerada": "Generated Wiki",
    "Word/Excel/PowerPoint/Outlook web e Solitaire oficial.": "Word/Excel/PowerPoint/Outlook web and official Solitaire.",
    "ao vivo com perguntas": "live with questions",
    "avançado": "advanced",
    "iniciante": "beginner",
    "intermédio": "intermediate",
    "para ajudar a família": "to help the family",
    "passo a passo com rato": "step by step with mouse",
    "primeira vez": "first time",
    "só ecrã e voz": "screen and voice only",
    "Instalar o C_A OS": "Installing C_A OS",
    "Descarregar a ISO, preparar a pen USB e instalar no disco, passo a passo.": "Download the ISO, prepare the USB stick and install to disk, step by step.",
    "Experimentar na VM do browser": "Try it in the browser VM",
    "Arrancar o C_A OS no browser, sem instalar nada no PC.": "Boot C_A OS in the browser, without installing anything on the PC.",
    "Entrar e aprovar o 2FA": "Sign in and approve 2FA",
    "PIN, chave USB, telemóvel e aprovação com 1 toque.": "PIN, USB key, phone and 1-tap approval.",
    "A app não entra?": "The app does not sign in?",
    "Fechar e reabrir, limpar a cache e o que verificar quando a app não entra.": "Close and reopen, clear the cache and what to check when the app does not sign in.",
    "Atualizar e destravar o Updater": "Update and unstick the Updater",
    "Definições → Updater, e como recuperar se a atualização ficar presa.": "Settings → Updater, and how to recover if the update gets stuck.",
    "Teclado sem @?": "Keyboard without @?",
    "Mudar o layout do teclado para português (PT/US) e voltar a ter o @.": "Change the keyboard layout to Portuguese (PT/US) and get @ back.",
    "Vídeo": "Video",
    "A carregar vídeo…": "Loading video…",
    "Não foi possível carregar o vídeo. Prime ▶ outra vez.": "Could not load the video. Press ▶ again.",
    "Ainda sem comentários neste aparelho. Sê o primeiro!": "No comments on this device yet. Be the first!",
    "(sem descrição)": "(no description)",
    "Escreve primeiro o título do vídeo.": "Write the video title first.",
    "Sugestão copiada! Cola-a numa mensagem para o Miguel e junta o vídeo.": "Suggestion copied! Paste it in a message to Miguel and attach the video.",
    "ontem": "yesterday"
  };
  var PATTERNS = [
    [/^Fase (\d+)$/, "Phase $1"],
    [/^Fase (\d+):/, "Phase $1:"],
    [/^Versão ([\d.]+)$/, "Version $1"],
    [/^\(build (\d+)\) — /, "(build $1) — "],
    [/^há (\d+) minutos$/, "$1 minutes ago"],
    [/^há (\d+) horas$/, "$1 hours ago"],
    [/^há (\d+) dias$/, "$1 days ago"],
    [/^Já adicionada em: (.+)\.$/, "Already added on: $1."],
    [/^Instalar em: (.+)$/, "Install on: $1"],
    [/^Última atividade: (.+) · Ativado: sim · Versão do SO: (.+)$/, "Last activity: $1 · Activated: yes · OS version: $2"],
    [/^Última atividade: (.+) · Ativado: não · Versão do SO: (.+)$/, "Last activity: $1 · Activated: no · OS version: $2"],
    [/^Última atividade: (.+)$/, "Last activity: $1"],
    [/^Não foi possível renomear: (.+)$/, "Could not rename: $1"],
    [/^Não foi possível mudar a revogação: (.+)$/, "Could not change the revocation: $1"],
    [/^Não foi possível mudar a confiança: (.+)$/, "Could not change the trust: $1"],
    [/^Remover o dispositivo "(.+)"\?$/, "Remove the device “$1”?"],
    [/^Não foi possível remover: (.+)$/, "Could not remove: $1"],
    [/^(\d+) dispositivo\(s\) revogado\(s\): não conseguem iniciar sessão no C_A OS até serem des-revogados\.$/, "$1 revoked device(s): they cannot sign in to C_A OS until un-revoked."],
    [/^(\d+) dispositivo\(s\) associado\(s\) a esta conta\.$/, "$1 device(s) linked to this account."],
    [/^(\d+) dispositivo\(s\) revogado\(s\) — não conseguem iniciar sessão até serem des-revogados\.$/, "$1 revoked device(s) — they cannot sign in until un-revoked."],
    [/^Premium Pixlet ativo até (.+)$/, "Pixlet premium active until $1"],
    [/^Não foi possível ligar a conta: (.+)$/, "Could not link the account: $1"],
    [/^Não foi possível desligar a conta: (.+)$/, "Could not unlink the account: $1"],
    [/^Não foi possível ler os dispositivos: (.+)$/, "Could not read the devices: $1"],
    [/^Início de sessão falhou: (.+)$/, "Sign-in failed: $1"],
    [/^Criação de conta falhou: (.+)$/, "Account creation failed: $1"],
    [/^Não foi possível mudar a palavra-passe: (.+)$/, "Could not change the password: $1"],
    [/^Atualizada em (.+) · Guia$/, "Updated on $1 · Guide"],
    [/^Atualizada em (.+) · Erro$/, "Updated on $1 · Error"],
    [/^(.+) quer entrar no site\. Foste tu\?$/, "$1 wants to sign in on the site. Was that you?"],
    [/^(.+) quer entrar no C_A OS\. Foste tu\?$/, "$1 wants to sign in to C_A OS. Was that you?"],
    [/^(.+) quer entrar \(desbloquear sessão\)\. Foste tu\?$/, "$1 wants to sign in (unlock session). Was that you?"],
    [/^A tua conta está suspensa: (.*)Não podes entrar no C_A OS até o admin levantar a suspensão\.$/, "Your account is suspended: $1You cannot sign in to C_A OS until the admin lifts the suspension."],
    [/^A tua conta está banida: (.*)Não podes entrar no C_A OS, os teus dispositivos foram revogados e o premium foi removido\.$/, "Your account is banned: $1You cannot sign in to C_A OS, your devices were revoked and premium was removed."],
    [/^Não foi possível carregar parte da conta: (.+)$/, "Could not load part of the account: $1"],
    [/^Não foi possível enviar: (.+)$/, "Could not send: $1"],
    [/^Não foi possível revogar tudo: (.+)$/, "Could not revoke everything: $1"],
    [/^Não foi possível mudar: (.+)$/, "Could not change: $1"],
    [/^Não foi possível guardar a privacidade: (.+)$/, "Could not save the privacy: $1"],
    [/^Exportação descarregada, mas estas partes falharam: (.+)$/, "Export downloaded, but these parts failed: $1"],
    [/^Não foi possível exportar: (.+)$/, "Could not export: $1"],
    [/^Não foi possível apagar a conta: (.+)$/, "Could not delete the account: $1"],
    [/^(.+): parte (\d+)\/(\d+) copiada\. Cola por ordem na Console \(apaga o editor antes da parte 1; publica só depois da última\)\.$/, "$1: part $2/$3 copied. Paste in order in the Console (clear the editor before part 1; publish only after the last one)."],
    [/^Repo tem (\d+) linha\(s\) que a Console não tem; Console tem (\d+) que o repo não tem\.$/, "Repo has $1 line(s) the Console does not; Console has $2 the repo does not."],
    /* Wiki catalogue (wiki-catalogo.js): composed guide/article
       titles, descriptions and generated body. Topic/context/task
       maps keep the generated combinations in English too. */
    [/^Instalar o C_A OS (no Windows|no Mac Intel|num portátil antigo|num PC de secretária|em dual-boot|sem pen USB|para a família|para a escola e o trabalho)$/, "Installing C_A OS $1"],
    [/^Preparar uma pen USB de instalação (.*)$/, "Preparing an installation USB stick $1"],
    [/^Instalar sem pen a partir do Windows (.*)$/, "Installing without a stick from Windows $1"],
    [/^Fazer dual-boot com o Windows (.*)$/, "Dual-booting with Windows $1"],
    [/^Experimentar sem instalar \(live\) (.*)$/, "Trying without installing (live) $1"],
    [/^Entrar na conta e aprovar o 2FA (.*)$/, "Signing in and approving 2FA $1"],
    [/^Recuperar o acesso à conta (.*)$/, "Recovering account access $1"],
    [/^Gerir dispositivos no C_A Shield (.*)$/, "Managing devices in C_A Shield $1"],
    [/^Atualizar o C_A OS em segurança (.*)$/, "Updating C_A OS safely $1"],
    [/^Recuperar de um ecrã preto no arranque (.*)$/, "Recovering from a black screen at boot $1"],
    [/^Arranque preso ou em ciclo de recuperação (.*)$/, "Boot stuck or in a recovery loop $1"],
    [/^Ligar o Wi-Fi e resolver sem-internet (.*)$/, "Connecting Wi-Fi and fixing no-internet $1"],
    [/^Teclado sem @ ou com layout errado (.*)$/, "Keyboard without @ or with the wrong layout $1"],
    [/^Som, microfone e chamadas (.*)$/, "Sound, microphone and calls $1"],
    [/^Imprimir e digitalizar (.*)$/, "Printing and scanning $1"],
    [/^Instalar aplicações da Loja (.*)$/, "Installing Store apps $1"],
    [/^Usar o Office e o Solitaire da Microsoft (.*)$/, "Using Microsoft Office and Solitaire $1"],
    [/^Modo Como o Windows (.*)$/, "Like Windows mode $1"],
    [/^Modo Fácil para quem está a começar (.*)$/, "Easy mode for beginners $1"],
    [/^Jogar Minecraft com o C_A Launcher (.*)$/, "Playing Minecraft with the C_A Launcher $1"],
    [/^Fazer cópias de segurança (.*)$/, "Making backups $1"],
    [/^Libertar espaço no disco (.*)$/, "Freeing disk space $1"],
    [/^Acelerar um PC antigo (.*)$/, "Speeding up an old PC $1"],
    [/^Partilhar ficheiros em casa \(Ponte\) (.*)$/, "Sharing files at home (Ponte) $1"],
    [/^Reportar um erro bem reportado (.*)$/, "Reporting a bug well $1"],
    [/ no Windows$/, " on Windows"],
    [/ no Mac Intel$/, " on an Intel Mac"],
    [/ num portátil antigo$/, " on an old laptop"],
    [/ num PC de secretária$/, " on a desktop PC"],
    [/ em dual-boot$/, " in dual-boot"],
    [/ sem pen USB$/, " without a USB stick"],
    [/ para a família$/, " for the family"],
    [/ para a escola e o trabalho$/, " for school and work"],
    [/^Instalar o C_A OS — (.+)$/, "Installing C_A OS — $1"],
    [/^Arrancar pela pen USB — (.+)$/, "Booting from the USB stick — $1"],
    [/^Entrar na BIOS\/UEFI — (.+)$/, "Entering the BIOS/UEFI — $1"],
    [/^Desligar o Secure Boot \(só se for preciso\) — (.+)$/, "Turning Secure Boot off (only if needed) — $1"],
    [/^Ativar o arranque USB — (.+)$/, "Enabling USB boot — $1"],
    [/^Fazer dual-boot com o Windows — (.+)$/, "Dual-booting with Windows — $1"],
    [/^Instalar sem pen — (.+)$/, "Installing without a stick — $1"],
    [/^Experimentar em live — (.+)$/, "Trying live — $1"],
    [/^Recuperar o arranque — (.+)$/, "Recovering boot — $1"],
    [/^Ecrã preto ao ligar — (.+)$/, "Black screen on power-on — $1"],
    [/^Não aparece a pen no boot — (.+)$/, "USB stick does not appear at boot — $1"],
    [/^A pen abre o Windows outra vez — (.+)$/, "The stick opens Windows again — $1"],
    [/^Wi-Fi não aparece — (.+)$/, "Wi-Fi does not appear — $1"],
    [/^Wi-Fi liga mas sem internet — (.+)$/, "Wi-Fi connects but no internet — $1"],
    [/^Bluetooth não emparelha — (.+)$/, "Bluetooth does not pair — $1"],
    [/^Som sem saída — (.+)$/, "Sound with no output — $1"],
    [/^Microfone sem som — (.+)$/, "Microphone with no sound — $1"],
    [/^Webcam não detetada — (.+)$/, "Webcam not detected — $1"],
    [/^Teclado sem @ — (.+)$/, "Keyboard without @ — $1"],
    [/^Touchpad não responde — (.+)$/, "Touchpad does not respond — $1"],
    [/^Rato USB não responde — (.+)$/, "USB mouse does not respond — $1"],
    [/^Ecrã com resolução errada — (.+)$/, "Screen with the wrong resolution — $1"],
    [/^Segundo monitor não detetado — (.+)$/, "Second monitor not detected — $1"],
    [/^Brilho não muda — (.+)$/, "Brightness does not change — $1"],
    [/^Suspender não acorda — (.+)$/, "Suspend does not wake — $1"],
    [/^Bateria gasta depressa — (.+)$/, "Battery drains fast — $1"],
    [/^Ventoinhas sempre no máximo — (.+)$/, "Fans always at maximum — $1"],
    [/^PC aquece a jogar — (.+)$/, "PC overheats while gaming — $1"],
    [/^Disco cheio — (.+)$/, "Disk full — $1"],
    [/^SSD não aparece no instalador — (.+)$/, "SSD does not appear in the installer — $1"],
    [/^Partição não encolhe — (.+)$/, "Partition does not shrink — $1"],
    [/^BitLocker bloqueia a instalação — (.+)$/, "BitLocker blocks the installation — $1"],
    [/^Atualização presa — (.+)$/, "Update stuck — $1"],
    [/^Updater diz que está atualizado mas não está — (.+)$/, "Updater says it is up to date but it is not — $1"],
    [/^Loja não instala apps — (.+)$/, "Store does not install apps — $1"],
    [/^Chrome\/Chromium não abre — (.+)$/, "Chrome/Chromium does not open — $1"],
    [/^Discord sem áudio na chamada — (.+)$/, "Discord with no call audio — $1"],
    [/^Minecraft não arranca — (.+)$/, "Minecraft does not start — $1"],
    [/^Launcher não guarda conta\/versão — (.+)$/, "Launcher does not keep account/version — $1"],
    [/^HUD não aparece no jogo — (.+)$/, "HUD does not appear in game — $1"],
    [/^Mods em conflito — (.+)$/, "Mods in conflict — $1"],
    [/^Impressora não imprime — (.+)$/, "Printer does not print — $1"],
    [/^Scanner não detetado — (.+)$/, "Scanner not detected — $1"],
    [/^Telemóvel ligado por USB não aparece — (.+)$/, "Phone connected by USB does not appear — $1"],
    [/^Pen USB não monta — (.+)$/, "USB stick does not mount — $1"],
    [/^Disco externo NTFS só de leitura — (.+)$/, "External NTFS disk read-only — $1"],
    [/^Conta não entra — (.+)$/, "Account does not sign in — $1"],
    [/^2FA não chega — (.+)$/, "2FA does not arrive — $1"],
    [/^Dispositivo revogado no Shield — (.+)$/, "Device revoked in Shield — $1"],
    [/^Esqueci a palavra-passe local — (.+)$/, "I forgot the local password — $1"],
    [/^Relógio com hora errada — (.+)$/, "Clock with the wrong time — $1"],
    [/^Idioma do sistema errado — (.+)$/, "Wrong system language — $1"],
    [/^Letras pequenas demais — (.+)$/, "Text too small — $1"],
    [/^Modo Como o Windows — (.+)$/, "Like Windows mode — $1"],
    [/^Modo Fácil — (.+)$/, "Easy mode — $1"],
    [/^Office da Microsoft no C_A OS — (.+)$/, "Microsoft Office on C_A OS — $1"],
    [/^Solitaire da Microsoft — (.+)$/, "Microsoft Solitaire — $1"],
    [/^Cópia de segurança antes de instalar — (.+)$/, "Backup before installing — $1"],
    [/^Apagar o C_A OS e voltar só ao Windows — (.+)$/, "Removing C_A OS and going back to Windows only — $1"],
    [/^Vender\/dar o PC com o C_A OS limpo — (.+)$/, "Selling/giving the PC with C_A OS clean — $1"],
    [/^Passos para (.+), com a tecla de boot típica e os avisos de admin\/backup\.$/, "Steps for $1, with the typical boot key and the admin/backup warnings."],
    [/^Abrir: (.+)$/, "Open: $1"],
    [/^([\d.]+) resultados · a mostrar ([\d.]+) \(200 guias \+ 3\.000 artigos gerados por combinação; carrega mais ou procura pelo teu PC\/tema\)$/, "$1 results · showing $2 (200 guides + 3,000 articles generated by combination; load more or search by your PC/topic)"],
    [/^1 resultado · a mostrar ([\d.]+) \(200 guias \+ 3\.000 artigos gerados por combinação; carrega mais ou procura pelo teu PC\/tema\)$/, "1 result · showing $1 (200 guides + 3,000 articles generated by combination; load more or search by your PC/topic)"],
    [/^📄 Guia gerado · C_A Studios · modelo revisto, gerado por combinação — não é um texto escrito nem testado só para este caso exato\.$/, "📄 Generated guide · C_A Studios · reviewed template, generated by combination — not a text written or tested just for this exact case."],
    [/^🖥 Artigo gerado por PC · C_A Studios · modelo revisto, gerado por combinação — não é um texto escrito nem testado só para este caso exato\.$/, "🖥 Generated per-PC article · C_A Studios · reviewed template, generated by combination — not a text written or tested just for this exact case."],
    [/^Para «(.+)» no (.+): segue a ordem — primeiro o caminho gráfico \(Definições\/Loja\/ajuda guiada\), só depois caminhos avançados\. O terminal fica escondido de propósito; só aparece escrevendo cao-secret-terminal na pesquisa, e só para quem sabe o que está a fazer\.$/, "For “$1” on the $2: follow the order — first the graphical path (Settings/Store/guided help), only then advanced paths. The terminal stays hidden on purpose; it only appears by typing cao-secret-terminal in search, and only for people who know what they are doing."],
    [/^Para «(.+)» (.*): segue a ordem — primeiro o caminho gráfico \(Definições\/Loja\/ajuda guiada\), só depois caminhos avançados\. O terminal fica escondido de propósito; só aparece escrevendo cao-secret-terminal na pesquisa, e só para quem sabe o que está a fazer\.$/, "For “$1” $2: follow the order — first the graphical path (Settings/Store/guided help), only then advanced paths. The terminal stays hidden on purpose; it only appears by typing cao-secret-terminal in search, and only for people who know what they are doing."],
    [/^Se envolver arrancar por pen\/BIOS neste PC: desliga por completo \(não suspender\), liga e prime logo (.+)\. Escolhe a entrada UEFI da pen, se existir\. A ISO atual já tem Secure Boot assinado \(shim Microsoft \+ GRUB Debian\), por isso em princípio não é preciso desligar o Secure Boot\.$/, "If it involves booting from a stick/BIOS on this PC: shut down completely (not suspend), power on and immediately press $1. Choose the stick's UEFI entry, if there is one. The current ISO already has signed Secure Boot (Microsoft shim + Debian GRUB), so in principle you do not need to turn Secure Boot off."],
    [/^Honesto: este (guia|artigo) faz parte do catálogo gerado da Wiki \(200 guias \+ 3\.000 artigos\)\. Os passos são os do C_A OS atual adaptados ao (.+) \(tecla de boot típica: (.+)\), mas este modelo\/contexto exato pode variar\. Se algo aqui estiver errado para o teu PC, reporta — é assim que o modelo melhora para todos\.$/, "Honestly: this generated entry is part of the Wiki generated catalogue (200 guides + 3,000 articles). The steps are those of the current C_A OS adapted to the $2 (typical boot key: $3), but this exact model/context may vary. If something here is wrong for your PC, report it — that is how the template improves for everyone."],
    [/^Honesto: este (guia|artigo) faz parte do catálogo gerado da Wiki \(200 guias \+ 3\.000 artigos\)\. Os passos são os do C_A OS atual, mas este modelo\/contexto exato pode variar\. Se algo aqui estiver errado para o teu PC, reporta — é assim que o modelo melhora para todos\.$/, "Honestly: this generated entry is part of the Wiki generated catalogue (200 guides + 3,000 articles). The steps are those of the current C_A OS, but this exact model/context may vary. If something here is wrong for your PC, report it — that is how the template improves for everyone."],
    [/^Link copiado: (.+)$/, "Link copied: $1"],
    [/^Ver vídeo: (.+)$/, "Watch video: $1"],
    [/^há (\d+) min$/, "$1 min ago"],
    [/^há (\d+) h$/, "$1 h ago"]
  ];

  function translateText(text) {
    if (current === "pt" || !text) return text;
    var exact = PHRASES[text];
    if (exact) return exact;
    // A few passes: composed wiki titles need topic + context.
    var out = text;
    for (var pass = 0; pass < 3; pass++) {
      var changed = false;
      for (var i = 0; i < PATTERNS.length; i++) {
        if (PATTERNS[i][0].test(out)) {
          var next = out.replace(PATTERNS[i][0], PATTERNS[i][1]);
          if (next !== out) { out = next; changed = true; }
        }
      }
      if (!changed) break;
    }
    return out;
  }

  var SKIP =
    "script, style, code, pre, textarea, [data-i18n], [data-i18n-placeholder], " +
    ".msg-bubble, .conversation-preview, .profile-card-name, .row-name, " +
    ".thread-title, .conversation-name, .app-terminal-log, .wiki-comment, " +
    ".help-chat-panel, .help-chat-button, .cao-lang-switch, #language-select";
  var originalText = typeof WeakMap !== "undefined" ? new WeakMap() : null;
  var originalAttrs = typeof WeakMap !== "undefined" ? new WeakMap() : null;
  var applying = false;
  var observer = null;

  function translateNode(node) {
    if (!node) return;
    if (node.nodeType === 3) {
      var parent = node.parentElement;
      if (!parent || (parent.closest && parent.closest(SKIP))) return;
      if (!originalText.has(node)) originalText.set(node, node.nodeValue);
      var original = originalText.get(node);
      var trimmed = original.trim();
      if (!trimmed) return;
      var normalized = trimmed.replace(/\s+/g, " ");
      var next =
        current === "pt" ? original : original.replace(trimmed, translateText(normalized));
      if (node.nodeValue !== next) node.nodeValue = next;
      return;
    }
    if (node.nodeType !== 1) return;
    if (node.closest && node.closest(SKIP)) return;
    ["placeholder", "title", "aria-label", "alt"].forEach(function (attr) {
      if (!node.hasAttribute || !node.hasAttribute(attr)) return;
      var stored = originalAttrs.get(node);
      if (!stored) { stored = {}; originalAttrs.set(node, stored); }
      if (!(attr in stored)) stored[attr] = node.getAttribute(attr);
      var value = current === "pt" ? stored[attr] : translateText(stored[attr]);
      if (node.getAttribute(attr) !== value) node.setAttribute(attr, value);
    });
    for (var i = 0; i < node.childNodes.length; i++) translateNode(node.childNodes[i]);
  }

  var originalTitle = null;
  var originalMetas = null;
  function translateHead() {
    if (originalTitle === null) originalTitle = document.title;
    document.title = current === "pt" ? originalTitle : translateText(originalTitle.trim());
    var metas = document.querySelectorAll(
      'meta[name="description"], meta[property="og:title"], meta[property="og:description"],' +
      ' meta[name="twitter:title"], meta[name="twitter:description"]'
    );
    if (!originalMetas) {
      originalMetas = [];
      metas.forEach(function (m) { originalMetas.push([m, m.getAttribute("content")]); });
    }
    originalMetas.forEach(function (pair) {
      var v = current === "pt" ? pair[1] : translateText(pair[1]);
      if (pair[0].getAttribute("content") !== v) pair[0].setAttribute("content", v);
    });
    var ogLocale = document.querySelector('meta[property="og:locale"]');
    if (ogLocale) ogLocale.setAttribute("content", current === "en" ? "en_GB" : "pt_PT");
  }

  /* Atualizações page: card bodies come from updates.json (the
     canonical source, also read by the OS updater). When EN is
     active, swap each version card to its *_en fields; PT
     restores the exact original HTML. Fase cards are short and
     go through the phrase dictionary instead. */
  var updatesEn = null;
  var updatesOriginals = null;
  function applyUpdatesCards() {
    var cards = document.querySelectorAll('#lista .card[id^="versao-"]');
    if (!cards.length) return;
    if (!updatesOriginals) {
      updatesOriginals = [];
      cards.forEach(function (card) {
        updatesOriginals.push({ card: card, html: card.innerHTML });
      });
    }
    if (current === "pt") {
      updatesOriginals.forEach(function (o) {
        if (o.card.innerHTML !== o.html) o.card.innerHTML = o.html;
      });
      return;
    }
    function swap() {
      if (!updatesEn || current !== "en") return;
      updatesOriginals.forEach(function (o) {
        var version = o.card.id.replace("versao-", "");
        var entry = updatesEn[version];
        if (!entry) return;
        var h2 = o.card.querySelector("h2");
        var p = o.card.querySelector("p");
        if (h2 && entry.titulo_en) {
          var small = h2.querySelector("small");
          var build = entry.build != null ? "(build " + entry.build + ") " : "";
          var subtitle = entry.titulo_en.replace(/^Version [^—-]+[—-]\s*/, "");
          h2.firstChild.nodeValue = "Version " + version + " ";
          if (small) small.textContent = build + (subtitle !== entry.titulo_en ? "— " + subtitle : "");
        }
        if (p && (entry.descricao_en || entry.texto_en)) {
          p.textContent = entry.descricao_en || entry.texto_en;
        }
      });
    }
    if (updatesEn) { swap(); return; }
    fetch("updates.json")
      .then(function (r) { return r.json(); })
      .then(function (data) {
        updatesEn = {};
        (data.atualizacoes || []).forEach(function (e) { updatesEn[e.versao] = e; });
        swap();
      })
      .catch(function () { /* offline: cards stay PT, page still works */ });
  }

  function applyPhrases() {
    if (NO_PHRASES || typeof document === "undefined" || !document.body) return;
    applying = true;
    try {
      translateHead();
      translateNode(document.body);
      applyUpdatesCards();
    } finally {
      applying = false;
      removeGuard();
    }
    if (!observer && typeof MutationObserver !== "undefined") {
      observer = new MutationObserver(function (mutations) {
        if (applying) return;
        applying = true;
        mutations.forEach(function (mutation) {
          if (mutation.type === "characterData") {
            originalText.delete(mutation.target);
            translateNode(mutation.target);
          }
          (mutation.addedNodes || []).forEach(translateNode);
        });
        applying = false;
      });
      observer.observe(document.body, { childList: true, subtree: true, characterData: true });
    }
  }

  /* Manual PT/EN selector: visible without an account on every
     page. Injected into the site nav when there is one, otherwise
     a fixed pill (app auth screen, lite, apt, vm, videos). */
  function buildSelector() {
    if (document.querySelector(".cao-lang-switch")) return;
    var wrap = document.createElement("span");
    wrap.className = "cao-lang-switch";
    wrap.setAttribute("role", "group");
    wrap.setAttribute("aria-label", "Idioma / Language");
    wrap.style.cssText =
      "display:inline-flex;gap:2px;align-items:center;border:1px solid rgba(127,127,127,.45);" +
      "border-radius:999px;padding:2px;font:600 13px system-ui,sans-serif;background:rgba(127,127,127,.12)";
    ["pt", "en"].forEach(function (code) {
      var b = document.createElement("button");
      b.type = "button";
      b.textContent = code.toUpperCase();
      b.dataset.caoLangBtn = code;
      b.setAttribute("aria-label", code === "pt" ? "Português" : "English");
      b.style.cssText =
        "border:0;border-radius:999px;padding:3px 10px;cursor:pointer;background:transparent;color:inherit;font:inherit";
      b.addEventListener("click", function () { setLanguage(code); });
      wrap.appendChild(b);
    });
    var navEl = document.querySelector(".site-nav");
    if (navEl) {
      wrap.style.marginLeft = "8px";
      navEl.appendChild(wrap);
    } else {
      wrap.style.position = "fixed";
      wrap.style.left = "12px";
      wrap.style.bottom = "12px";
      wrap.style.zIndex = "9999";
      wrap.style.background = "rgba(20,20,25,.85)";
      wrap.style.color = "#fff";
      document.body.appendChild(wrap);
    }
    paintSelector();
  }
  function paintSelector() {
    document.querySelectorAll("[data-cao-lang-btn]").forEach(function (b) {
      var on = b.dataset.caoLangBtn === current;
      b.setAttribute("aria-pressed", on ? "true" : "false");
      b.style.background = on ? "#f97316" : "transparent";
      b.style.color = on ? "#fff" : "inherit";
    });
  }

  function setLanguage(next, persist) {
    if (next !== "pt" && next !== "en") return current;
    current = next;
    if (persist !== false) {
      try { store.setItem(KEY, next); } catch (e) {}
    }
    if (typeof window !== "undefined") {
      window.CAO_LANG = next;
      if (persist !== false) window.CAO_LANG_SOURCE = "saved";
    }
    if (typeof document !== "undefined" && document.documentElement) {
      document.documentElement.lang = next === "en" ? "en" : "pt-PT";
      if (document.documentElement.dataset) document.documentElement.dataset.caoLang = next;
    }
    applyPhrases();
    paintSelector();
    if (typeof document !== "undefined" && document.dispatchEvent && typeof CustomEvent !== "undefined") {
      document.dispatchEvent(new CustomEvent("cao-language", { detail: { lang: next } }));
    }
    return current;
  }

  if (typeof window !== "undefined") {
    window.caoSetLanguage = function (next) { return setLanguage(next, true); };
    // Account preference path: apply without creating a manual
    // choice, so the account can still change it later.
    window.caoApplyLanguage = function (next) { return setLanguage(next, false); };
    window.caoTranslate = function (text) { return translateText(text); };
  }
  if (typeof document !== "undefined" && document.addEventListener) {
    var start = function () { buildSelector(); applyPhrases(); paintSelector(); };
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", start);
    } else {
      start();
    }
  }
  if (typeof module !== "undefined" && module.exports) {
    module.exports = {
      detect: detect,
      fromLocale: fromLocale,
      savedChoice: savedChoice,
      KEY: KEY,
      phrases: function () { return PHRASES; },
      patterns: function () { return PATTERNS; },
    };
  }
})();
