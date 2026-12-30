// Área de designer da app C_A OS (27.12.55): só para quem tem o
// cargo Designer/Aconselhador (roles/{uid}, escrito só pelo
// Miguel/admin) e para o Miguel rever. Propostas privadas entre
// designer e Miguel em designFeedback — nunca públicas, texto
// sempre com textContent, sem poderes admin/owner/Kapês/
// AutoBuild. Sem Storage pago: texto + cores + link https
// opcional (imagem só por link, dito na interface). Com as
// regras antigas publicadas a coleção ainda não existe: a área
// fica escondida/erro visível até o Miguel colar as regras novas.
export const ROLE_DESIGNER = "designer-advisor";
export const DESIGN_CATEGORIES = [
  "tema", "wallpaper", "icones", "dock", "bloqueio",
  "launcher", "site-app", "outro",
];
export const DESIGN_STATUSES = [
  "pendente", "aceite", "recusada", "implementada",
];

const STRINGS = {
  pt: {
    title: "Designer/Aconselhador",
    lead: "Propõe design ao Miguel: tema Liquid Glass, wallpaper, ícones, dock, ecrã de bloqueio, Launcher ou site/app. As propostas são privadas entre ti e o Miguel.",
    noImage: "Sem envio de imagens (não há Storage pago): descreve, junta as cores e, se quiseres, um link https para a imagem.",
    formTitle: "Nova proposta",
    titleLabel: "Título",
    categoryLabel: "Categoria",
    textLabel: "O conselho (10 a 1000 caracteres)",
    colorsLabel: "Cores sugeridas (toca para copiar o hex)",
    linkLabel: "Link https opcional (imagem/referência)",
    preview: "Pré-visualização Liquid Glass",
    previewDark: "Prévia escura",
    previewLight: "Prévia clara",
    send: "Enviar proposta ao Miguel",
    sending: "A enviar…",
    sent: "Proposta enviada. O Miguel vê-a na caixa de entrada dele.",
    sendError: "Não consegui enviar (as regras novas podem ainda não estar publicadas): ",
    invalid: "Confere: título 3-80 caracteres, conselho 10-1000, link https válido ou vazio.",
    mine: "As tuas propostas",
    inbox: "Caixa de entrada do Miguel",
    empty: "Ainda nenhuma proposta.",
    loadError: "Não consegui ler as propostas: ",
    reply: "Resposta curta do Miguel",
    replyPlaceholder: "Resposta para o designer…",
    saveReply: "Guardar estado e resposta",
    saved: "Guardado.",
    tools: "Ferramentas rápidas",
    toolsNote: "Paleta de destaque Premium e temas de ícones do OS (Vidro líquido, Neon, Mono, Pastel, Original) — toca numa cor para copiar.",
    copied: "Hex copiado: ",
    status: { pendente: "Pendente", aceite: "Aceite",
              recusada: "Recusada", implementada: "Implementada" },
    category: { tema: "Tema / Liquid Glass", wallpaper: "Wallpaper",
      icones: "Ícones", dock: "Dock", bloqueio: "Ecrã de bloqueio",
      launcher: "Launcher", "site-app": "Site/App", outro: "Outro" },
  },
  en: {
    title: "Designer/Advisor",
    lead: "Propose design to Miguel: Liquid Glass theme, wallpaper, icons, dock, lock screen, Launcher or site/app. Proposals are private between you and Miguel.",
    noImage: "No image uploads (no paid Storage): describe it, add the colours and, if you like, an https link to the image.",
    formTitle: "New proposal",
    titleLabel: "Title",
    categoryLabel: "Category",
    textLabel: "The advice (10 to 1000 characters)",
    colorsLabel: "Suggested colours (tap to copy the hex)",
    linkLabel: "Optional https link (image/reference)",
    preview: "Liquid Glass preview",
    previewDark: "Dark preview",
    previewLight: "Light preview",
    send: "Send proposal to Miguel",
    sending: "Sending…",
    sent: "Proposal sent. Miguel sees it in his inbox.",
    sendError: "Could not send (the new rules may not be published yet): ",
    invalid: "Check: title 3-80 characters, advice 10-1000, valid https link or empty.",
    mine: "Your proposals",
    inbox: "Miguel's inbox",
    empty: "No proposals yet.",
    loadError: "Could not read proposals: ",
    reply: "Miguel's short reply",
    replyPlaceholder: "Reply for the designer…",
    saveReply: "Save status and reply",
    saved: "Saved.",
    tools: "Quick tools",
    toolsNote: "Premium accent palette and OS icon themes (Liquid Glass, Neon, Mono, Pastel, Original) — tap a colour to copy it.",
    copied: "Hex copied: ",
    status: { pendente: "Pending", aceite: "Accepted",
              recusada: "Declined", implementada: "Implemented" },
    category: { tema: "Theme / Liquid Glass", wallpaper: "Wallpaper",
      icones: "Icons", dock: "Dock", bloqueio: "Lock screen",
      launcher: "Launcher", "site-app": "Site/App", outro: "Other" },
  },
};

export function designerAccess(roleDoc, isAdmin) {
  if (isAdmin) return true;
  return Boolean(roleDoc && roleDoc.active === true &&
    roleDoc.role === ROLE_DESIGNER);
}

export function validProposal(input) {
  const data = input || {};
  const title = String(data.title || "").trim();
  const text = String(data.text || "").trim();
  const link = String(data.link || "").trim();
  const colors = String(data.colors || "").trim();
  return title.length >= 3 && title.length <= 80 &&
    text.length >= 10 && text.length <= 1000 &&
    DESIGN_CATEGORIES.includes(data.category) &&
    colors.length <= 80 &&
    /^#[0-9a-fA-F]{6}(,#[0-9a-fA-F]{6}){0,4}$/.test(colors) &&
    (link === "" || (link.length <= 300 &&
      link.startsWith("https://")));
}

export function proposalPayload(input, user, nick, serverTimestamp) {
  return {
    fromUid: user.uid,
    fromNick: String(nick || "").slice(0, 20),
    title: String(input.title || "").trim().slice(0, 80),
    category: input.category,
    text: String(input.text || "").trim().slice(0, 1000),
    colors: String(input.colors || "").trim().slice(0, 80),
    link: String(input.link || "").trim().slice(0, 300),
    status: "pendente",
    reply: "",
    createdAt: serverTimestamp(),
  };
}

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

export function initDesigner(host, tabButton, ctx) {
  if (!host) return { setUser() {} };
  const fs = ctx.fs;
  let user = null;
  let nick = "";
  let access = false;
  let proposals = [];

  const S = () => STRINGS[ctx.getLanguage() === "en" ? "en" : "pt"];
  const isAdmin = () => Boolean(user && user.uid === ctx.adminUid);

  async function setUser(nextUser, nextNick) {
    user = nextUser || null;
    nick = nextNick || "";
    access = false;
    proposals = [];
    if (tabButton) tabButton.hidden = true;
    host.textContent = "";
    if (!user) return;
    if (isAdmin()) {
      access = true;
    } else {
      try {
        const snap = await fs.getDoc(fs.doc(ctx.db, "roles", user.uid));
        access = designerAccess(
          snap.exists() ? snap.data() : null, false);
      } catch (error) {
        access = false; // regras antigas: área ainda não existe
      }
    }
    if (tabButton) tabButton.hidden = !access;
    if (access) {
      render();
      void load();
    }
  }

  async function load() {
    if (!access || !user) return;
    try {
      const base = fs.collection(ctx.db, "designFeedback");
      const q = isAdmin()
        ? fs.query(base, fs.orderBy("createdAt", "desc"), fs.limit(50))
        : fs.query(base, fs.where("fromUid", "==", user.uid),
                   fs.limit(50));
      const snap = await fs.getDocs(q);
      proposals = snap.docs.map((entry) => ({ id: entry.id, ...entry.data() }));
      proposals.sort((a, b) =>
        String(b.createdAt?.toDate?.() || "").localeCompare(
          String(a.createdAt?.toDate?.() || "")));
    } catch (error) {
      proposals = [];
      const status = host.querySelector(".designer-status");
      if (status) status.textContent = S().loadError + (error.message || error);
      return;
    }
    renderList();
  }

  function render() {
    const s = S();
    host.textContent = "";
    host.append(el("h2", "screen-title", s.title));
    const lead = el("article", "card");
    lead.append(el("p", "muted", s.lead), el("p", "muted small", s.noImage));
    host.append(lead);

    // Ferramentas: paleta Premium + copiar hex.
    const tools = el("article", "card");
    tools.append(el("h3", "", s.tools), el("p", "muted small", s.toolsNote));
    const palette = el("div", "designer-palette");
    for (const hex of Object.values(ctx.palette || {})) {
      const chip = el("button", "designer-chip", hex);
      chip.type = "button";
      chip.style.background = hex;
      chip.addEventListener("click", async () => {
        try { await navigator.clipboard.writeText(hex); } catch (e) {}
        statusLine.textContent = s.copied + hex;
      });
      palette.append(chip);
    }
    tools.append(palette);
    host.append(tools);

    // Formulário + prévia ao vivo.
    const form = el("article", "card");
    form.append(el("h3", "", s.formTitle));
    const title = el("input"); title.maxLength = 80;
    const category = el("select");
    for (const key of DESIGN_CATEGORIES) {
      const option = el("option", "", s.category[key]);
      option.value = key;
      category.append(option);
    }
    const text = el("textarea"); text.maxLength = 1000; text.rows = 4;
    const link = el("input"); link.maxLength = 300;
    link.placeholder = "https://…";
    const colorInputs = ["#ff6b2c", "#3478f6", "#8b5cf6"].map((value) => {
      const input = el("input");
      input.type = "color";
      input.value = value;
      return input;
    });
    const preview = el("div", "designer-preview");
    const previewTitle = el("p", "designer-preview-title", s.preview);
    const previewText = el("p", "muted small", "");
    preview.append(previewTitle, previewText);
    let dark = true;
    const themeButton = el("button", "button", s.previewLight);
    themeButton.type = "button";
    const paint = () => {
      const [a, b, c] = colorInputs.map((input) => input.value);
      preview.style.background =
        `linear-gradient(135deg, ${a}, ${b} 55%, ${c})`;
      preview.classList.toggle("designer-preview-light", !dark);
      previewTitle.textContent = title.value.trim() || s.preview;
      previewText.textContent =
        (s.category[category.value] || "") + " · " +
        colorInputs.map((input) => input.value).join(" ");
      themeButton.textContent = dark ? s.previewLight : s.previewDark;
    };
    themeButton.addEventListener("click", () => { dark = !dark; paint(); });
    for (const input of [title, category, ...colorInputs]) {
      input.addEventListener("input", paint);
      input.addEventListener("change", paint);
    }
    const statusLine = el("p", "muted small designer-status");
    statusLine.setAttribute("role", "status");
    const send = el("button", "button button-primary button-big", s.send);
    send.type = "button";
    send.addEventListener("click", async () => {
      const input = {
        title: title.value, category: category.value,
        text: text.value, link: link.value,
        colors: colorInputs.map((entry) => entry.value).join(","),
      };
      if (!validProposal(input)) {
        statusLine.textContent = s.invalid;
        return;
      }
      send.disabled = true;
      statusLine.textContent = s.sending;
      try {
        await fs.addDoc(fs.collection(ctx.db, "designFeedback"),
          proposalPayload(input, user, nick, fs.serverTimestamp));
        statusLine.textContent = s.sent;
        title.value = ""; text.value = ""; link.value = "";
        paint();
        await load();
      } catch (error) {
        statusLine.textContent = s.sendError + (error.message || error);
      } finally {
        send.disabled = false;
      }
    });
    const field = (label, input) => {
      const wrap = el("label", "designer-field");
      wrap.append(el("span", "", label), input);
      return wrap;
    };
    const colorsRow = el("div", "designer-colors");
    colorsRow.append(...colorInputs);
    form.append(field(s.titleLabel, title),
      field(s.categoryLabel, category), field(s.textLabel, text),
      field(s.colorsLabel, colorsRow), field(s.linkLabel, link),
      preview, themeButton, send, statusLine);
    host.append(form);

    const listCard = el("article", "card");
    listCard.append(el("h3", "", isAdmin() ? s.inbox : s.mine));
    const list = el("div", "designer-list");
    listCard.append(list);
    host.append(listCard);
    paint();
    renderList();
  }

  function renderList() {
    const list = host.querySelector(".designer-list");
    if (!list) return;
    const s = S();
    list.textContent = "";
    if (!proposals.length) {
      list.append(el("p", "muted small", s.empty));
      return;
    }
    for (const proposal of proposals) {
      const card = el("article", "designer-proposal");
      const head = el("p", "designer-proposal-head",
        (proposal.title || "—") + " · " +
        (s.category[proposal.category] || proposal.category || "") +
        " · " + (s.status[proposal.status] || proposal.status || ""));
      card.append(head);
      if (isAdmin() && proposal.fromNick) {
        card.append(el("p", "muted small", "@" + proposal.fromNick));
      }
      card.append(el("p", "", proposal.text || ""));
      if (proposal.colors) {
        const row = el("div", "designer-palette");
        for (const hex of String(proposal.colors).split(",")) {
          if (!/^#[0-9a-fA-F]{6}$/.test(hex.trim())) continue;
          const chip = el("span", "designer-chip", hex.trim());
          chip.style.background = hex.trim();
          row.append(chip);
        }
        card.append(row);
      }
      if (proposal.link && String(proposal.link).startsWith("https://")) {
        const anchor = el("a", "", proposal.link);
        anchor.href = proposal.link;
        anchor.target = "_blank";
        anchor.rel = "noopener noreferrer";
        card.append(anchor);
      }
      if (proposal.reply) {
        card.append(el("p", "muted small", s.reply + ": " + proposal.reply));
      }
      if (isAdmin()) {
        const select = el("select");
        for (const key of DESIGN_STATUSES) {
          const option = el("option", "", s.status[key]);
          option.value = key;
          option.selected = proposal.status === key;
          select.append(option);
        }
        const reply = el("input");
        reply.maxLength = 500;
        reply.placeholder = s.replyPlaceholder;
        reply.value = proposal.reply || "";
        const save = el("button", "button", s.saveReply);
        save.type = "button";
        const line = el("p", "muted small");
        save.addEventListener("click", async () => {
          try {
            await fs.updateDoc(
              fs.doc(ctx.db, "designFeedback", proposal.id),
              { status: select.value, reply: reply.value.slice(0, 500),
                updatedAt: fs.serverTimestamp() });
            line.textContent = s.saved;
            await load();
          } catch (error) {
            line.textContent = s.loadError + (error.message || error);
          }
        });
        card.append(select, reply, save, line);
      }
      list.append(card);
    }
  }

  return { setUser };
}
