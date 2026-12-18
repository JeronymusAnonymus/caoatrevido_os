/* C_A OS help chatbot.
   Local, rule-based help: questions stay in this browser tab and
   nothing is sent to a server. Answers point to the real pages,
   wiki and tutorial videos instead of inventing steps. */

const HELP_TOPICS = [
  {
    keys: ["instalar", "instalo", "instala", "instalacao", "iso", "descarregar", "download", "usb", "pen", "dual boot", "dual-boot", "install"],
    answer:
      "Para instalar: descarrega a ISO na página Descarregar, grava-a numa pen USB, arranca o computador por essa pen e segue o instalador. Faz backup primeiro e testa numa máquina virtual se puderes. O instalador permite dual-boot em espaço livre, escolher uma partição ou apagar o disco, com encriptação LUKS opcional.",
    links: [
      ["Página de download", "descarregar.html"],
      ["Vídeos tutoriais da wiki", "wiki.html"],
    ],
  },
  {
    keys: ["vm", "browser", "navegador", "experimentar", "testar online", "sem instalar", "try"],
    answer:
      "Podes experimentar sem instalar na VM do browser: abre a página VM e prime «Arrancar C_A OS i386». Demora cerca de 30–45 segundos. É uma edição leve com desktop gráfico; a ISO amd64 completa não arranca nessa VM de 32 bits.",
    links: [["Abrir a VM", "vm.html"]],
  },
  {
    keys: ["login", "entrar", "conta", "password", "palavra passe", "palavra-passe", "2fa", "aprovacao", "aprovar", "sign in"],
    answer:
      "Entra na página Conta com o teu email e palavra-passe. Se aparecer um pedido de aprovação, confirma apenas se foste tu: num dispositivo já ligado podes aprovar com um toque. Nunca partilhes a tua palavra-passe com ninguém — nem aqui no chat.",
    links: [
      ["Entrar na conta", "conta.html"],
      ["Abrir a app", "app/"],
    ],
  },
  {
    keys: ["app nao entra", "app não entra", "nao consigo entrar", "não consigo entrar", "ecra branco", "ecrã branco", "fica preso", "nao abre", "não abre"],
    answer:
      "Se a app não entra nem mostra erro: fecha-a por completo e volta a abrir, para ela apanhar a versão nova. Se continuar, abre a app no browser, recarrega a página e tenta outra vez. A wiki tem um vídeo curto chamado «A app não entra?» com estes passos.",
    links: [
      ["Abrir a app", "app/"],
      ["Vídeos tutoriais", "wiki.html"],
    ],
  },
  {
    keys: ["atualizar", "update", "updater", "preso", "dpkg", "erro atualizacao", "erro atualização"],
    answer:
      "Atualiza em Definições → Updater: ele mostra a versão, a build e a descrição antes de aplicar, com backup e rollback. Se o Updater ficar preso num erro de pacotes, vê o vídeo «Atualizar e destravar o Updater» na wiki antes de forçar seja o que for.",
    links: [["Vídeos tutoriais", "wiki.html"]],
  },
  {
    keys: ["teclado", "arroba", "@", "keyboard", "layout", "portugues", "português"],
    answer:
      "Se o @ não sai, o layout do teclado está provavelmente em US. No C_A OS vai a Definições → Hora e idioma e escolhe Português (PT). Há também um vídeo «Teclado sem @?» na wiki.",
    links: [["Vídeos tutoriais", "wiki.html"]],
  },
  {
    keys: ["apps", "aplicacoes", "aplicações", "loja", "store", "instalar app"],
    answer:
      "A Loja tem 89 aplicações. No site, na página Aplicações, usa «Instalar no meu C_A OS» com a sessão iniciada; dentro do sistema também podes instalar pela Loja. O pedido aparece no teu C_A OS quando ele sincronizar.",
    links: [["Ver aplicações", "aplicacoes.html"]],
  },
  {
    keys: ["seguranca", "segurança", "shield", "firewall", "sandbox", "inviolavel", "inviolável", "hacker", "atacado", "virus", "vírus"],
    answer:
      "A segurança assenta em várias muralhas: firewall fechada por defeito, apps em sandbox, verificações de arranque, disco encriptável com LUKS, PIN, chave USB ou telemóvel de confiança e aprovação 2FA. Honesto: nenhum sistema é 100% inviolável — o objetivo é tornar o ataque muito difícil e detetável.",
    links: [
      ["A minha conta e Shield", "conta.html"],
      ["Wiki", "wiki.html"],
    ],
  },
  {
    keys: ["premium", "plus", "starter", "usc", "pixlet", "ligar conta"],
    answer:
      "O Premium vem de ligar contas verificadas: 1 ligação USC ou Pixlet dá Starter, 2 dão Premium, e Plus é atribuído pelo admin. Liga as contas na página Conta, com a sessão iniciada.",
    links: [["Página da conta", "conta.html"]],
  },
  {
    keys: ["telemovel", "telemóvel", "phone", "android", "iphone", "login telemovel", "login telemóvel"],
    answer:
      "Ao ligares um telemóvel por USB, o C_A OS deteta-o e mostra opções de ficheiros e tethering. Podes registar o teu telemóvel como chave de entrada: depois, ligá-lo por USB abre o ecrã de bloqueio, como a chave USB. No Android desbloqueia e escolhe transferência de ficheiros; no iPhone prime «Confiar».",
    links: [["Wiki", "wiki.html"]],
  },
  {
    keys: ["video", "vídeo", "tutorial", "guia", "ajuda", "wiki", "problema", "erro"],
    answer:
      "A wiki tem guias escritos e vídeos tutoriais curtos: instalar, VM no browser, entrar e aprovar o 2FA, app que não entra, destravar o Updater e teclado sem @. Diz-me o problema com outras palavras e eu aponto-te o guia certo.",
    links: [["Abrir a wiki", "wiki.html"]],
  },
  {
    keys: ["preco", "preço", "custa", "pagar", "gratis", "grátis", "free"],
    answer:
      "O C_A OS é grátis e de código aberto. Não precisas de pagar para descarregar a ISO, usar a app ou experimentar a VM no browser.",
    links: [["Descarregar", "descarregar.html"]],
  },
  {
    keys: ["ola", "olá", "bom dia", "boa tarde", "hello", "hi"],
    answer:
      "Olá! Posso ajudar com instalar o C_A OS, experimentar na VM, entrar na conta, atualizar, teclado, apps e segurança. O que precisas?",
    links: [],
  },
];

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
  button.setAttribute("aria-label", "Abrir ajuda do C_A OS");
  button.textContent = "? Ajuda";

  const panel = document.createElement("section");
  panel.className = "help-chat-panel";
  panel.setAttribute("role", "dialog");
  panel.setAttribute("aria-modal", "false");
  panel.setAttribute("aria-label", "Chat de ajuda do C_A OS");
  panel.hidden = true;

  const header = document.createElement("div");
  header.className = "help-chat-header";
  const title = document.createElement("strong");
  title.textContent = "Ajuda C_A OS";
  const close = document.createElement("button");
  close.type = "button";
  close.className = "help-chat-close";
  close.setAttribute("aria-label", "Fechar ajuda");
  close.textContent = "×";
  header.append(title, close);

  const note = document.createElement("p");
  note.className = "help-chat-note";
  note.textContent =
    "Respostas rápidas da wiki, aqui no teu browser. Nada do que escreveres é enviado.";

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
  input.placeholder = "Escreve a tua dúvida…";
  input.setAttribute("aria-label", "A tua dúvida");
  input.autocomplete = "off";
  const send = document.createElement("button");
  send.type = "submit";
  send.textContent = "Enviar";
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
      addMessage(topic.answer, "bot", topic.links);
    } else {
      addMessage(
        "Ainda não sei responder a isso. Tenta palavras como «instalar», «VM», «login», «atualizar» ou «teclado» — ou procura na wiki, que tem guias e vídeos tutoriais.",
        "bot",
        [["Abrir a wiki", "wiki.html"]],
      );
    }
  }

  let greeted = false;
  function setOpen(open) {
    panel.hidden = !open;
    button.setAttribute("aria-expanded", String(open));
    if (open) {
      if (!greeted) {
        greeted = true;
        addMessage(
          "Olá! Sou o assistente de ajuda do C_A OS. Pergunta-me como instalar, experimentar na VM, entrar na conta ou resolver um problema.",
          "bot",
          [],
        );
      }
      input.focus();
    } else {
      button.focus();
    }
  }

  for (const suggestion of HELP_SUGGESTIONS) {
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

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", buildHelpChat);
} else {
  buildHelpChat();
}
