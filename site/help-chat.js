/* C_A OS help chatbot.
   Local, rule-based help: questions stay in this browser tab and
   nothing is sent to a server. Answers point to the real pages,
   wiki and tutorial videos instead of inventing steps. */

const HELP_TOPICS = [
  {
    keys: ["instalar", "instalo", "instala", "instalacao", "iso", "descarregar", "download", "usb", "pen", "dual boot", "dual-boot", "install","how do i install","usb stick"],
    answer:
      "Para instalar: descarrega a ISO na página Descarregar, grava-a numa pen USB, arranca o computador por essa pen e segue o instalador. Faz backup primeiro e testa numa máquina virtual se puderes. O instalador permite dual-boot em espaço livre, escolher uma partição ou apagar o disco, com encriptação LUKS opcional.",
    links: [
      ["Página de download", "descarregar.html"],
      ["Vídeos tutoriais da wiki", "wiki.html"],
    ],
  },
  {
    keys: ["vm", "browser", "navegador", "experimentar", "testar online", "sem instalar", "try","without installing","browser vm"],
    answer:
      "Podes experimentar sem instalar na VM do browser: abre a página VM e prime «Arrancar C_A OS i386». Demora cerca de 30–45 segundos. É uma edição leve com desktop gráfico; a ISO amd64 completa não arranca nessa VM de 32 bits.",
    links: [["Abrir a VM", "vm.html"]],
  },
  {
    keys: ["login", "entrar", "conta", "password", "palavra passe", "palavra-passe", "2fa", "aprovacao", "aprovar", "sign in","account","approve"],
    answer:
      "Entra na página Conta com o teu email e palavra-passe. Se aparecer um pedido de aprovação, confirma apenas se foste tu: num dispositivo já ligado podes aprovar com um toque. Nunca partilhes a tua palavra-passe com ninguém — nem aqui no chat.",
    links: [
      ["Entrar na conta", "conta.html"],
      ["Abrir a app", "app/"],
    ],
  },
  {
    keys: ["app nao entra", "app não entra", "nao consigo entrar", "não consigo entrar", "ecra branco", "ecrã branco", "fica preso", "nao abre", "não abre","app does not","white screen","stuck"],
    answer:
      "Se a app não entra nem mostra erro: fecha-a por completo e volta a abrir, para ela apanhar a versão nova. Se continuar, abre a app no browser, recarrega a página e tenta outra vez. A wiki tem um vídeo curto chamado «A app não entra?» com estes passos.",
    links: [
      ["Abrir a app", "app/"],
      ["Vídeos tutoriais", "wiki.html"],
    ],
  },
  {
    keys: ["atualizar", "update", "updater", "preso", "dpkg", "erro atualizacao", "erro atualização","updater stuck"],
    answer:
      "Atualiza em Definições → Updater: ele mostra a versão, a build e a descrição antes de aplicar, com backup e rollback. Se o Updater ficar preso num erro de pacotes, vê o vídeo «Atualizar e destravar o Updater» na wiki antes de forçar seja o que for.",
    links: [["Vídeos tutoriais", "wiki.html"]],
  },
  {
    keys: ["teclado", "arroba", "@", "keyboard", "layout", "portugues", "português","keyboard layout"],
    answer:
      "Se o @ não sai, o layout do teclado está provavelmente em US. No C_A OS vai a Definições → Hora e idioma e escolhe Português (PT). Há também um vídeo «Teclado sem @?» na wiki.",
    links: [["Vídeos tutoriais", "wiki.html"]],
  },
  {
    keys: ["apps", "aplicacoes", "aplicações", "loja", "store", "instalar app","app store","install app"],
    answer:
      "A Loja tem 89 aplicações. No site, na página Aplicações, usa «Instalar no meu C_A OS» com a sessão iniciada; dentro do sistema também podes instalar pela Loja. O pedido aparece no teu C_A OS quando ele sincronizar.",
    links: [["Ver aplicações", "aplicacoes.html"]],
  },
  {
    keys: ["seguranca", "segurança", "shield", "firewall", "sandbox", "inviolavel", "inviolável", "hacker", "atacado", "virus", "vírus","security","safe","hacked"],
    answer:
      "A segurança assenta em várias muralhas: firewall fechada por defeito, apps em sandbox, verificações de arranque, disco encriptável com LUKS, PIN, chave USB ou telemóvel de confiança e aprovação 2FA. Honesto: nenhum sistema é 100% inviolável — o objetivo é tornar o ataque muito difícil e detetável.",
    links: [
      ["A minha conta e Shield", "conta.html"],
      ["Wiki", "wiki.html"],
    ],
  },
  {
    keys: ["premium", "plus", "starter", "usc", "pixlet", "ligar conta","link account"],
    answer:
      "O Premium vem de ligar contas verificadas: 1 ligação USC ou Pixlet dá Starter, 2 dão Premium, e Plus é atribuído pelo admin. Liga as contas na página Conta, com a sessão iniciada.",
    links: [["Página da conta", "conta.html"]],
  },
  {
    keys: ["telemovel", "telemóvel", "phone", "android", "iphone", "login telemovel", "login telemóvel","phone","usb phone"],
    answer:
      "Ao ligares um telemóvel por USB, o C_A OS deteta-o e mostra opções de ficheiros e tethering. Podes registar o teu telemóvel como chave de entrada: depois, ligá-lo por USB abre o ecrã de bloqueio, como a chave USB. No Android desbloqueia e escolhe transferência de ficheiros; no iPhone prime «Confiar».",
    links: [["Wiki", "wiki.html"]],
  },
  {
    keys: ["video", "vídeo", "tutorial", "guia", "ajuda", "wiki", "problema", "erro","guide","help","problem","error"],
    answer:
      "A wiki tem guias escritos e vídeos tutoriais curtos: instalar, VM no browser, entrar e aprovar o 2FA, app que não entra, destravar o Updater e teclado sem @. Diz-me o problema com outras palavras e eu aponto-te o guia certo.",
    links: [["Abrir a wiki", "wiki.html"]],
  },
  {
    keys: ["preco", "preço", "custa", "pagar", "gratis", "grátis", "free","price","cost","pay"],
    answer:
      "O C_A OS é grátis e de código aberto. Não precisas de pagar para descarregar a ISO, usar a app ou experimentar a VM no browser.",
    links: [["Descarregar", "descarregar.html"]],
  },
  {
    keys: ["ola", "olá", "bom dia", "boa tarde", "hello", "hi","good morning"],
    answer:
      "Olá! Posso ajudar com instalar o C_A OS, experimentar na VM, entrar na conta, atualizar, teclado, apps e segurança. O que precisas?",
    links: [],
  },
];


const HELP_TOPICS_EN = [
  { answer: "To install: download the ISO on the Download page, write it to a USB stick, boot the computer from that stick and follow the installer. Back up first and test in a virtual machine if you can. The installer allows dual-boot in free space, choosing a partition, or erasing the disk, with optional LUKS encryption.", links: [["Download page", "descarregar.html"], ["Wiki tutorial videos", "wiki.html"]] },
  { answer: "You can try it without installing in the browser VM: open the VM page and press “Start C_A OS i386”. It takes about 30–45 seconds. It is a light edition with a graphical desktop; the full amd64 ISO does not boot in that 32-bit VM.", links: [["Open the VM", "vm.html"]] },
  { answer: "Sign in on the Account page with your email and password. If an approval request appears, confirm only if it was you: on an already signed-in device you can approve with one tap. Never share your password with anyone — not even here in chat.", links: [["Sign in to your account", "conta.html"], ["Open the app", "app/"]] },
  { answer: "If the app does not sign in and shows no error: close it completely and open it again, so it picks up the new version. If it continues, open the app in the browser, reload the page and try again. The wiki has a short video called “The app does not sign in?” with these steps.", links: [["Open the app", "app/"], ["Tutorial videos", "wiki.html"]] },
  { answer: "Update in Settings → Updater: it shows the version, build and description before applying, with backup and rollback. If the Updater gets stuck on a package error, watch the “Update and unstick the Updater” video on the wiki before forcing anything.", links: [["Tutorial videos", "wiki.html"]] },
  { answer: "If @ does not come out, the keyboard layout is probably US. In C_A OS go to Settings → Time and language and choose Portuguese (PT) — or English (US) if that is your keyboard. There is also a “Keyboard without @?” video on the wiki.", links: [["Tutorial videos", "wiki.html"]] },
  { answer: "The Store has 89 apps. On the site, on the Apps page, use “Install on my C_A OS” while signed in; inside the system you can also install from the Store. The request appears on your C_A OS when it syncs.", links: [["See the apps", "aplicacoes.html"]] },
  { answer: "Security rests on several walls: firewall closed by default, apps in a sandbox, boot checks, LUKS-encryptable disk, PIN, USB key or trusted phone, and 2FA approval. Honestly: no system is 100% inviolable — the goal is to make an attack very hard and detectable.", links: [["My account and Shield", "conta.html"], ["Wiki", "wiki.html"]] },
  { answer: "Premium comes from linking verified accounts: 1 USC or Pixlet link gives Starter, 2 give Premium, and Plus is granted by the admin. Link the accounts on the Account page, signed in.", links: [["Account page", "conta.html"]] },
  { answer: "When you connect a phone by USB, C_A OS detects it and shows file and tethering options. You can register your phone as a sign-in key: then connecting it by USB opens the lock screen, like the USB key. On Android unlock and choose file transfer; on iPhone press “Trust”.", links: [["Wiki", "wiki.html"]] },
  { answer: "The wiki has written guides and short tutorial videos: installing, browser VM, signing in and approving 2FA, app that does not sign in, unsticking the Updater and keyboard without @. Tell me the problem in other words and I will point you to the right guide.", links: [["Open the wiki", "wiki.html"]] },
  { answer: "C_A OS is free and open source. You do not need to pay to download the ISO, use the app or try the browser VM.", links: [["Download", "descarregar.html"]] },
  { answer: "Hello! I can help with installing C_A OS, trying the VM, signing in, updating, keyboard, apps and security. What do you need?", links: [] },
];
const HELP_SUGGESTIONS_EN = ["How do I install C_A OS?", "Try without installing", "The app does not sign in", "Update the system", "Keyboard without @", "Is it safe?"];
const HELP_UI = {
  pt: { button: "? Ajuda", open: "Abrir ajuda do C_A OS", title: "Ajuda C_A OS", close: "Fechar ajuda", note: "Respostas rápidas da wiki, aqui no teu browser. Nada do que escreveres é enviado.", placeholder: "Escreve a tua dúvida…", label: "A tua dúvida", send: "Enviar", greet: "Olá! Sou o assistente de ajuda do C_A OS. Pergunta-me como instalar, experimentar na VM, entrar na conta ou resolver um problema.", unknown: "Ainda não sei responder a isso. Tenta palavras como «instalar», «VM», «login», «atualizar» ou «teclado» — ou procura na wiki, que tem guias e vídeos tutoriais.", wiki: "Abrir a wiki" },
  en: { button: "? Help", open: "Open C_A OS help", title: "C_A OS Help", close: "Close help", note: "Quick answers from the wiki, here in your browser. Nothing you type is sent.", placeholder: "Type your question…", label: "Your question", send: "Send", greet: "Hello! I am the C_A OS help assistant. Ask me how to install, try the VM, sign in, or fix a problem.", unknown: "I do not know how to answer that yet. Try words like “install”, “VM”, “login”, “update” or “keyboard” — or search the wiki, which has guides and tutorial videos.", wiki: "Open the wiki" },
};
function helpLang() { return window.CAO_LANG === "en" ? "en" : "pt"; }

const HELP_SUGGESTIONS = [
  "Como instalo o C_A OS?",
  "Experimentar sem instalar",
  "A app não entra",
  "Atualizar o sistema",
  "Teclado sem @",
  "É seguro?",
];

function normalizeHelpText(text) {
  return String(text || "")
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "");
}

function findHelpTopic(question) {
  const normalized = normalizeHelpText(question);
  let best = null;
  let bestScore = 0;
  for (const topic of HELP_TOPICS) {
    let score = 0;
    for (const key of topic.keys) {
      if (normalized.includes(normalizeHelpText(key))) {
        score += key.length > 3 ? 2 : 1;
      }
    }
    if (score > bestScore) {
      best = topic;
      bestScore = score;
    }
  }
  return bestScore > 0 ? best : null;
}

function buildHelpChat() {
  if (document.querySelector(".help-chat-button")) return;

  const button = document.createElement("button");
  button.type = "button";
  button.className = "help-chat-button";
  button.setAttribute("aria-haspopup", "dialog");
  button.setAttribute("aria-expanded", "false");
  const ui = HELP_UI[helpLang()];
  button.setAttribute("aria-label", ui.open);
  button.textContent = ui.button;

  const panel = document.createElement("section");
  panel.className = "help-chat-panel";
  panel.setAttribute("role", "dialog");
  panel.setAttribute("aria-modal", "false");
  panel.setAttribute("aria-label", ui.title);
  panel.hidden = true;

  const header = document.createElement("div");
  header.className = "help-chat-header";
  const title = document.createElement("strong");
  title.textContent = ui.title;
  const close = document.createElement("button");
  close.type = "button";
  close.className = "help-chat-close";
  close.setAttribute("aria-label", ui.close);
  close.textContent = "×";
  header.append(title, close);

  const note = document.createElement("p");
  note.className = "help-chat-note";
  note.textContent = ui.note;

  const messages = document.createElement("div");
  messages.className = "help-chat-messages";
  messages.setAttribute("aria-live", "polite");

  const suggestions = document.createElement("div");
  suggestions.className = "help-chat-suggestions";

  const form = document.createElement("form");
  form.className = "help-chat-form";
  const input = document.createElement("input");
  input.type = "text";
  input.name = "help-question";
  input.placeholder = ui.placeholder;
  input.setAttribute("aria-label", ui.label);
  input.autocomplete = "off";
  const send = document.createElement("button");
  send.type = "submit";
  send.textContent = ui.send;
  form.append(input, send);

  panel.append(header, note, messages, suggestions, form);
  document.body.append(button, panel);

  function addMessage(text, who, links) {
    const bubble = document.createElement("div");
    bubble.className = "help-chat-message help-chat-" + who;
    const paragraph = document.createElement("p");
    paragraph.textContent = text;
    bubble.append(paragraph);
    if (links && links.length) {
      const row = document.createElement("div");
      row.className = "help-chat-links";
      for (const [label, href] of links) {
        const link = document.createElement("a");
        link.href = href;
        link.textContent = label;
        row.append(link);
      }
      bubble.append(row);
    }
    messages.append(bubble);
    messages.scrollTop = messages.scrollHeight;
  }

  function answer(question) {
    const topic = findHelpTopic(question);
    if (topic) {
      const enTopic = HELP_TOPICS_EN[HELP_TOPICS.indexOf(topic)];
      if (helpLang() === "en" && enTopic) addMessage(enTopic.answer, "bot", enTopic.links);
      else addMessage(topic.answer, "bot", topic.links);
    } else {
      addMessage(ui.unknown, "bot", [[ui.wiki, "wiki.html"]]);
    }
  }

  let greeted = false;
  function setOpen(open) {
    panel.hidden = !open;
    button.setAttribute("aria-expanded", String(open));
    if (open) {
      if (!greeted) {
        greeted = true;
        addMessage(ui.greet, "bot", []);
      }
      input.focus();
    } else {
      button.focus();
    }
  }

  for (const suggestion of helpLang() === "en" ? HELP_SUGGESTIONS_EN : HELP_SUGGESTIONS) {
    const chip = document.createElement("button");
    chip.type = "button";
    chip.className = "help-chat-chip";
    chip.textContent = suggestion;
    chip.addEventListener("click", () => {
      addMessage(suggestion, "user", []);
      answer(suggestion);
    });
    suggestions.append(chip);
  }

  button.addEventListener("click", () => setOpen(panel.hidden));
  close.addEventListener("click", () => setOpen(false));
  panel.addEventListener("keydown", (event) => {
    if (event.key === "Escape") setOpen(false);
  });
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const question = input.value.trim();
    if (!question) return;
    input.value = "";
    addMessage(question, "user", []);
    answer(question);
  });
}

// Rebuild in the new language when the PT/EN selector switches.
document.addEventListener("cao-language", () => {
  document.querySelectorAll(".help-chat-button, .help-chat-panel").forEach((el) => el.remove());
  buildHelpChat();
});
if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", buildHelpChat);
} else {
  buildHelpChat();
}
