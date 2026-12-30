// Gestão de conta partilhada (site conta.html + app Perfil).
//
// Um só módulo para as duas superfícies, para o resumo da conta, o
// ecossistema ao vivo, a segurança, a privacidade, a exportação e a
// eliminação da conta se comportarem da mesma maneira no site e na
// app. Os hosts (site/app.js e site/app/app.js) injetam a sessão e
// as funções Firebase que já importam; este ficheiro não importa
// nada, não guarda segredos e escreve dados do utilizador só com
// textContent.
//
// Só usa superfície das regras Firestore JÁ PUBLICADAS (1435
// linhas): users/{uid}/profile/main, linkedAccounts, sync/
// pixpixelgram, devices, webDevices, settings/security,
// settings/preferences, accessLog, notifications, directory/{uid},
// nicks/{nick}, premium/{uid} (leitura) e pixgramProfiles/{uid}.
// NÃO depende de profileLinks (regras de 1472 linhas ainda por
// colar): a associação Pixpixelgram lê-se do documento privado
// sync/pixpixelgram, como a app já fazia.
//
// Honesto por desenho: não há servidor de confiança, por isso
// "terminar sessão em todo o lado" revoga dispositivos/navegadores
// (recusados ao entrar) e fecha esta sessão — não invalida tokens
// Firebase já emitidos noutros lados. A privacidade de mensagens e
// os bloqueios são aplicados pelas apps, não pelas regras.

// CONTA-GESTAO-PURE-START
export const CG_PRIVACY_VALUES = ["todos", "so-amigos", "ninguem-novo"];

export function cgNormalizePrivacy(value) {
  return CG_PRIVACY_VALUES.includes(value) ? value : "todos";
}

// Estado da associação C_A <-> Pixpixelgram a partir do documento
// privado sync/pixpixelgram e dos nomes atuais dos dois perfis.
export function cgAssociationState(input) {
  const data = input || {};
  if (!data.pixUsername) return "sem-perfil-pixpixelgram";
  if (!data.caNick) return "sem-nick-ca";
  if (!data.linked) return "nao-associado";
  if (data.savedNick === data.caNick &&
      data.savedUsername === data.pixUsername) return "associado";
  return "associacao-desatualizada";
}

export function cgSummarizeDevices(devices, webDevices) {
  const count = (list) => {
    const items = Array.isArray(list) ? list : [];
    return {
      total: items.length,
      revoked: items.filter((d) => d && d.revoked === true).length,
      trusted: items.filter(
        (d) => d && d.trusted === true && d.revoked !== true
      ).length,
    };
  };
  return { devices: count(devices), webDevices: count(webDevices) };
}

export function cgExportFilename(nick, date) {
  const safe = String(nick || "conta").replace(/[^a-z0-9_-]/gi, "") || "conta";
  const day = (date instanceof Date ? date : new Date())
    .toISOString().slice(0, 10);
  return "c-a-os-dados-" + safe + "-" + day + ".json";
}

// Converte valores Firestore (Timestamp, Date) em JSON simples e
// retira chaves que nunca devem sair numa exportação (a subscrição
// push tem chaves de cifragem; nem a pedimos, mas fica a rede).
const CG_EXPORT_DROP_KEYS = new Set([
  "endpoint", "p256dh", "auth", "privateKey", "vapidPrivateKey",
]);
export function cgSanitizeExport(value) {
  if (value === null || value === undefined) return null;
  if (value instanceof Date) return value.toISOString();
  if (typeof value === "object" &&
      typeof value.toDate === "function") {
    try { return value.toDate().toISOString(); } catch (e) { return null; }
  }
  if (Array.isArray(value)) return value.map(cgSanitizeExport);
  if (typeof value === "object") {
    const out = {};
    for (const [key, entry] of Object.entries(value)) {
      if (CG_EXPORT_DROP_KEYS.has(key)) continue;
      out[key] = cgSanitizeExport(entry);
    }
    return out;
  }
  return value;
}

// Documentos próprios que o fluxo de eliminação apaga, por ordem.
// Fora da lista de propósito (dito na interface): mensagens
// partilhadas, posts Pixpixelgram, amizades, concessão Premium,
// punições e ficheiros PixelCloud — as regras não deixam o dono
// apagar tudo isso daqui, e fingir o contrário seria mentir.
export function cgDeletePlan(uid, nick, pixUsername) {
  const plan = [
    ["users", uid, "profile", "main"],
    ["directory", uid],
    ["users", uid, "sync", "pixpixelgram"],
    ["users", uid, "settings", "security"],
    ["users", uid, "settings", "preferences"],
    ["users", uid, "settings", "push"],
    ["pixgramProfiles", uid],
  ];
  if (nick) plan.push(["nicks", nick]);
  if (pixUsername) plan.push(["pixgramUsernames", pixUsername]);
  return plan;
}

export function cgAuthModeLabel(mode, lang) {
  const labels = {
    pt: {
      password: "Palavra-passe",
      "password-approval": "Palavra-passe + aprovação (2FA no site/app)",
      "approval-only": "Só aprovação em dispositivos de confiança",
    },
    en: {
      password: "Password",
      "password-approval": "Password + approval (2FA on site/app)",
      "approval-only": "Approval only on trusted devices",
    },
  };
  const table = labels[lang === "en" ? "en" : "pt"];
  return table[mode] || table.password;
}
// CONTA-GESTAO-PURE-END

const CG_STRINGS = {
  pt: {
    title: "Gestão de conta",
    loading: "A carregar a tua conta…",
    load_error: "Não foi possível carregar parte da conta: ",
    retry: "Tentar outra vez",
    refresh: "Atualizar",
    summary: "Resumo",
    email_verified: "Email verificado",
    email_unverified: "Email ainda não verificado",
    send_verification: "Enviar email de verificação",
    verification_sent: "Email de verificação enviado. Abre a tua caixa de correio e carrega na ligação.",
    verification_error: "Não foi possível enviar: ",
    created: "Conta criada",
    last_signin: "Último início de sessão",
    listed_on: "Apareces na lista pública «Descobrir pessoas»",
    listed_off: "Não apareces na lista pública (predefinido)",
    no_nick: "Ainda sem @nick — guarda o perfil para o criares.",
    points: "pontos Pixlet",
    ecosystem: "Ecossistema — estado ao vivo",
    eco_lead: "C_A OS, site, app, Pixpixelgram e PixelCloud usam a mesma conta. Pixlet e USC são contas próprias, ligadas e verificadas.",
    ca_here: "Estás aqui. O mesmo início de sessão do site, da app e do C_A OS.",
    pix_none: "Ainda não tens perfil Pixpixelgram nesta conta. Cria-o lá com esta mesma conta — o nome pode ser diferente do @nick.",
    pix_profile: "Perfil Pixpixelgram",
    pix_associated: "associado ao teu perfil C_A (visível para ti; o distintivo público depende das regras novas por colar)",
    pix_not_associated: "ainda não associado ao perfil C_A — ninguém vê que são da mesma pessoa",
    pix_stale: "associação desatualizada (um dos nomes mudou) — associa outra vez na app, em Perfil",
    pix_manage_app: "Associar/desassociar faz-se na app, em Perfil.",
    pixlet_linked: "Conta Pixlet ligada e verificada",
    pixlet_none: "Conta Pixlet ainda não ligada",
    pixlet_premium_until: "Premium Pixlet ativo até",
    usc_linked: "Conta USC ligada e verificada",
    usc_none: "Conta USC ainda não ligada",
    link_manage_site: "Ligar/desligar faz-se no site, em Conta → Contas ligadas.",
    cloud_text: "Mesma conta C_A. Os ficheiros e o espaço usado veem-se na PixelCloud — aqui não mostramos um número que não podemos confirmar.",
    open: "Abrir",
    security: "Segurança",
    auth_mode: "Modo de entrada",
    devices_line: "Dispositivos C_A OS",
    web_line: "Navegadores (site/app)",
    revoked_word: "revogados",
    trusted_word: "de confiança",
    open_shield: "Abrir o C_A Shield (aprovações, revogar, alertas)",
    signout_everywhere: "Terminar sessão em todo o lado",
    signout_everywhere_text: "Revoga todos os dispositivos e navegadores registados (são recusados ao entrar) e fecha esta sessão. Honesto: sem um servidor de confiança, isto não invalida sessões Firebase já abertas noutros lados — mas um navegador revogado é recusado na entrada e o C_A OS revogado não inicia sessão.",
    signout_everywhere_confirm: "Revogar todos os dispositivos e navegadores e fechar esta sessão?",
    signout_everywhere_error: "Não foi possível revogar tudo: ",
    change_password: "Mudar palavra-passe",
    current_password: "Palavra-passe atual",
    new_password: "Nova palavra-passe (mínimo 12 caracteres)",
    confirm_password: "Confirmar nova palavra-passe",
    password_mismatch: "A nova palavra-passe e a confirmação não são iguais.",
    password_done: "Palavra-passe mudada.",
    password_error: "Não foi possível mudar: ",
    privacy: "Privacidade das mensagens",
    privacy_label: "Quem me pode mandar mensagens diretas novas",
    privacy_todos: "Amigos C_A e pessoas com perfil Pixpixelgram",
    privacy_amigos: "Só amigos C_A aceites",
    privacy_ninguem: "Ninguém novo (só conversas que já existem)",
    privacy_saved: "Privacidade guardada — vale na app, no site e no Pixpixelgram. É aplicada pelas apps; não é uma garantia das regras do servidor.",
    privacy_error: "Não foi possível guardar a privacidade: ",
    blocked_title: "Pessoas bloqueadas",
    blocked_none: "Não tens ninguém bloqueado.",
    unblock: "Desbloquear",
    blocked_note: "Bloquear esconde a conversa e recusa mensagens dessa pessoa nas apps (controlo das apps, não das regras). Bloqueia-se a partir da conversa, na app.",
    data: "Os teus dados",
    export_text: "Descarrega um JSON com os dados da tua conta que as regras te deixam ler: perfil, contas ligadas, associação Pixpixelgram, definições, dispositivos, registo de acessos e notificações (até 100 de cada). Não inclui palavras-passe nem as chaves da subscrição push, nem mensagens de outras pessoas.",
    export_button: "Exportar os meus dados (JSON)",
    export_done: "Exportação descarregada.",
    export_partial: "Exportação descarregada, mas estas partes falharam: ",
    export_error: "Não foi possível exportar: ",
    delete_title: "Apagar a conta",
    delete_text: "Apaga o teu perfil C_A e Pixpixelgram, @nick, diretório público, contas ligadas, definições, dispositivos e navegadores registados, e depois a conta de início de sessão. NÃO apaga: mensagens partilhadas com outras pessoas, posts do Pixpixelgram, amizades, ficheiros da PixelCloud nem registos da administração (Premium/punições) — isso as regras não deixam apagar daqui. Exporta os teus dados primeiro. Não há volta atrás.",
    delete_admin: "Esta é a conta de administração: a eliminação está desligada aqui para não apagares a conta do Miguel por engano.",
    delete_password: "Palavra-passe atual (confirmação)",
    delete_type: "Escreve APAGAR para confirmar",
    delete_button: "Apagar a minha conta para sempre",
    delete_confirm_word: "APAGAR",
    delete_wrong_word: "Escreve APAGAR exatamente para confirmar.",
    delete_working: "A apagar…",
    delete_partial: "Alguns documentos não foram apagados (",
    delete_error: "Não foi possível apagar a conta: ",
    tier: { free: "Sem Premium", starter: "Premium Starter", premium: "Premium", plus: "Premium Plus" },
  },
  en: {
    title: "Account management",
    loading: "Loading your account…",
    load_error: "Part of the account could not be loaded: ",
    retry: "Try again",
    refresh: "Refresh",
    summary: "Summary",
    email_verified: "Email verified",
    email_unverified: "Email not verified yet",
    send_verification: "Send verification email",
    verification_sent: "Verification email sent. Open your inbox and follow the link.",
    verification_error: "Could not send: ",
    created: "Account created",
    last_signin: "Last sign-in",
    listed_on: "You appear in the public “Discover people” list",
    listed_off: "You do not appear in the public list (default)",
    no_nick: "No @nick yet — save your profile to create one.",
    points: "Pixlet points",
    ecosystem: "Ecosystem — live status",
    eco_lead: "C_A OS, the site, the app, Pixpixelgram and PixelCloud use the same account. Pixlet and USC are separate accounts, linked and verified.",
    ca_here: "You are here. The same sign-in as the site, the app and C_A OS.",
    pix_none: "No Pixpixelgram profile on this account yet. Create it there with this same account — the name may differ from your @nick.",
    pix_profile: "Pixpixelgram profile",
    pix_associated: "linked to your C_A profile (visible to you; the public badge depends on the new rules still to be pasted)",
    pix_not_associated: "not linked to your C_A profile yet — nobody can see they are the same person",
    pix_stale: "link out of date (one of the names changed) — link again in the app, under Profile",
    pix_manage_app: "Linking/unlinking is done in the app, under Profile.",
    pixlet_linked: "Pixlet account linked and verified",
    pixlet_none: "Pixlet account not linked yet",
    pixlet_premium_until: "Pixlet Premium active until",
    usc_linked: "USC account linked and verified",
    usc_none: "USC account not linked yet",
    link_manage_site: "Linking/unlinking is done on the site, under Account → Linked accounts.",
    cloud_text: "Same C_A account. Files and used space are shown in PixelCloud — we do not show a number here that we cannot confirm.",
    open: "Open",
    security: "Security",
    auth_mode: "Sign-in mode",
    devices_line: "C_A OS devices",
    web_line: "Browsers (site/app)",
    revoked_word: "revoked",
    trusted_word: "trusted",
    open_shield: "Open C_A Shield (approvals, revoking, alerts)",
    signout_everywhere: "Sign out everywhere",
    signout_everywhere_text: "Revokes every registered device and browser (they are refused at sign-in) and closes this session. Honestly: without a trusted server this does not invalidate Firebase sessions already open elsewhere — but a revoked browser is refused at entry and a revoked C_A OS cannot sign in.",
    signout_everywhere_confirm: "Revoke every device and browser and close this session?",
    signout_everywhere_error: "Could not revoke everything: ",
    change_password: "Change password",
    current_password: "Current password",
    new_password: "New password (at least 12 characters)",
    confirm_password: "Confirm new password",
    password_mismatch: "The new password and its confirmation do not match.",
    password_done: "Password changed.",
    password_error: "Could not change it: ",
    privacy: "Message privacy",
    privacy_label: "Who can send me new direct messages",
    privacy_todos: "C_A friends and people with a Pixpixelgram profile",
    privacy_amigos: "Only accepted C_A friends",
    privacy_ninguem: "Nobody new (only existing conversations)",
    privacy_saved: "Privacy saved — it applies in the app, on the site and in Pixpixelgram. It is enforced by the apps, not guaranteed by the server rules.",
    privacy_error: "Could not save privacy: ",
    blocked_title: "Blocked people",
    blocked_none: "You have nobody blocked.",
    unblock: "Unblock",
    blocked_note: "Blocking hides the conversation and refuses that person's messages in the apps (an app control, not a rules guarantee). Block from the conversation, in the app.",
    data: "Your data",
    export_text: "Download a JSON with the account data the rules let you read: profile, linked accounts, Pixpixelgram link, settings, devices, access log and notifications (up to 100 each). It includes no passwords, no push subscription keys and no other people's messages.",
    export_button: "Export my data (JSON)",
    export_done: "Export downloaded.",
    export_partial: "Export downloaded, but these parts failed: ",
    export_error: "Could not export: ",
    delete_title: "Delete account",
    delete_text: "Deletes your C_A and Pixpixelgram profiles, @nick, public directory entry, linked accounts, settings, registered devices and browsers, then the sign-in account itself. It does NOT delete: messages shared with other people, Pixpixelgram posts, friendships, PixelCloud files or administration records (Premium/punishments) — the rules do not allow deleting those from here. Export your data first. There is no undo.",
    delete_admin: "This is the administration account: deletion is disabled here so Miguel's account cannot be deleted by mistake.",
    delete_password: "Current password (confirmation)",
    delete_type: "Type DELETE to confirm",
    delete_button: "Delete my account forever",
    delete_confirm_word: "DELETE",
    delete_wrong_word: "Type DELETE exactly to confirm.",
    delete_working: "Deleting…",
    delete_partial: "Some documents were not deleted (",
    delete_error: "Could not delete the account: ",
    tier: { free: "No Premium", starter: "Premium Starter", premium: "Premium", plus: "Premium Plus" },
  },
};

function cgStrings(lang) {
  return CG_STRINGS[lang === "en" ? "en" : "pt"];
}

const CG_CSS = `
.cg-wrap{display:flex;flex-direction:column;gap:14px;margin:14px 0}
.cg-card{border:1px solid rgba(128,128,128,.35);border-radius:20px;padding:16px;
 background:linear-gradient(135deg,rgba(255,255,255,.14),rgba(255,255,255,.04));
 backdrop-filter:blur(18px) saturate(1.5);-webkit-backdrop-filter:blur(18px) saturate(1.5);
 box-shadow:0 8px 28px rgba(0,0,0,.10)}
.cg-card h3{margin:0 0 8px}
.cg-head{display:flex;gap:14px;align-items:center;flex-wrap:wrap}
.cg-avatar{width:64px;height:64px;border-radius:18px;object-fit:cover;
 display:flex;align-items:center;justify-content:center;font-size:28px;font-weight:700;
 background:rgba(249,115,22,.25);border:1px solid rgba(128,128,128,.35)}
.cg-name{font-size:1.25rem;font-weight:700;margin:0}
.cg-muted{opacity:.75;font-size:.92rem}
.cg-chips{display:flex;gap:8px;flex-wrap:wrap;margin-top:8px}
.cg-chip{border:1px solid rgba(128,128,128,.4);border-radius:999px;padding:3px 10px;font-size:.85rem}
.cg-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:10px}
.cg-eco{border:1px solid rgba(128,128,128,.3);border-radius:16px;padding:12px}
.cg-eco h4{margin:0 0 6px}
.cg-eco p{margin:4px 0}
.cg-status{font-size:.92rem}
.cg-error{color:#c0392b}
.cg-actions{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}
.cg-wrap input[type="password"],.cg-wrap input[type="text"],.cg-wrap select{
 width:100%;box-sizing:border-box;margin:4px 0 10px;padding:10px;border-radius:12px;
 border:1px solid rgba(128,128,128,.45);background:rgba(255,255,255,.08);color:inherit}
.cg-danger{border-color:rgba(192,57,43,.55)}
@media (prefers-reduced-transparency:reduce){.cg-card{backdrop-filter:none;-webkit-backdrop-filter:none}}
`;

function cgEl(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

// ctx: { mode:"site"|"app", auth, db, fs, authFns, computeTier,
//        adminUid, avatarBase, urls:{pixpixelgram,pixlet,usc,cloud,siteConta},
//        getLanguage(), onOpenShield(), onSignedOut() }
// Devolve { refresh(), setUser(user) } — o host chama setUser no
// ciclo de autenticação e refresh quando o idioma muda.
export function initContaGestao(host, ctx) {
  if (!host || !ctx) return { refresh() {}, setUser() {} };
  if (!document.getElementById("conta-gestao-css")) {
    const style = document.createElement("style");
    style.id = "conta-gestao-css";
    style.textContent = CG_CSS;
    document.head.append(style);
  }
  const fs = ctx.fs;
  let user = null;
  let data = null;
  let loadErrors = [];

  const lang = () => (ctx.getLanguage && ctx.getLanguage() === "en" ? "en" : "pt");
  const S = () => cgStrings(lang());
  const fmtDate = (value) => {
    const date = value instanceof Date ? value
      : value && typeof value.toDate === "function" ? value.toDate()
      : value ? new Date(value) : null;
    return date && !Number.isNaN(date.getTime())
      ? date.toLocaleDateString(lang() === "en" ? "en-GB" : "pt-PT")
      : "—";
  };
  const docRef = (...parts) => fs.doc(ctx.db, ...parts);
  const colRef = (...parts) => fs.collection(ctx.db, ...parts);

  async function readDoc(parts) {
    const snap = await fs.getDoc(docRef(...parts));
    return snap.exists() ? snap.data() : null;
  }
  async function readCol(parts) {
    const snap = await fs.getDocs(colRef(...parts));
    return snap.docs.map((entry) => ({ id: entry.id, ...entry.data() }));
  }

  async function load() {
    if (!user) { data = null; render(); return; }
    render(); // estado de carregamento visível, nunca silencioso
    loadErrors = [];
    const uid = user.uid;
    const grab = async (label, promise, fallback) => {
      try { return await promise; }
      catch (error) { loadErrors.push(label); return fallback; }
    };
    const [profile, linked, sync, pixProfile, devices, webDevices,
           security, grant] = await Promise.all([
      grab("perfil", readDoc(["users", uid, "profile", "main"]), null),
      grab("contas ligadas", readCol(["users", uid, "linkedAccounts"]), []),
      grab("associação Pixpixelgram",
           readDoc(["users", uid, "sync", "pixpixelgram"]), null),
      grab("Pixpixelgram", readDoc(["pixgramProfiles", uid]), null),
      grab("dispositivos", readCol(["users", uid, "devices"]), []),
      grab("navegadores", readCol(["users", uid, "webDevices"]), []),
      grab("segurança", readDoc(["users", uid, "settings", "security"]), null),
      grab("Premium", readDoc(["premium", uid]), null),
    ]);
    if (!user || user.uid !== uid) return; // sessão mudou a meio
    const byId = {};
    for (const entry of linked || []) byId[entry.id] = entry;
    data = {
      profile, sync, pixProfile, devices, webDevices, security,
      usc: byId.usc || null, pixlet: byId.pixlet || null,
      tier: ctx.computeTier({
        isAdmin: uid === ctx.adminUid,
        grant,
        verifiedLinks: (byId.usc ? 1 : 0) + (byId.pixlet ? 1 : 0),
      }),
    };
    render();
  }

  function button(label, className, handler) {
    const node = cgEl("button", className || "button", label);
    node.type = "button";
    node.addEventListener("click", handler);
    return node;
  }
  function linkButton(label, href) {
    const node = cgEl("a", "button", label);
    node.href = href;
    node.target = "_blank";
    node.rel = "noopener";
    return node;
  }
  function statusLine() {
    const node = cgEl("p", "cg-status");
    node.setAttribute("role", "status");
    node.setAttribute("aria-live", "polite");
    return node;
  }

  function render() {
    host.innerHTML = "";
    if (!user) return;
    const s = S();
    const wrap = cgEl("div", "cg-wrap");
    const titleRow = cgEl("div", "cg-head");
    titleRow.append(cgEl("h3", "", s.title));
    titleRow.append(button(s.refresh, "button", () => void load()));
    wrap.append(titleRow);
    if (!data) {
      const loading = cgEl("p", "cg-muted", s.loading);
      loading.setAttribute("role", "status");
      wrap.append(loading);
      host.append(wrap);
      return;
    }
    if (loadErrors.length) {
      const error = cgEl("p", "cg-status cg-error",
        s.load_error + loadErrors.join(", ") + ".");
      error.setAttribute("role", "alert");
      wrap.append(error, button(s.retry, "button", () => void load()));
    }
    wrap.append(renderSummary(s), renderEcosystem(s), renderSecurity(s));
    // Privacidade/bloqueios: no site faltavam; na app já vivem no
    // cartão Pixpixelgram do Perfil, por isso não duplicamos.
    if (ctx.mode === "site") wrap.append(renderPrivacy(s));
    wrap.append(renderData(s));
    host.append(wrap);
  }

  function renderSummary(s) {
    const card = cgEl("section", "cg-card");
    const profile = data.profile || {};
    const head = cgEl("div", "cg-head");
    const name = profile.displayName || user.displayName ||
      (user.email || "").split("@")[0] || "C_A";
    if (profile.minecraftName && ctx.avatarBase) {
      const img = cgEl("img", "cg-avatar");
      img.alt = "";
      img.src = ctx.avatarBase +
        encodeURIComponent(profile.minecraftName) + "/64.png";
      img.addEventListener("error", () => {
        img.replaceWith(cgEl("span", "cg-avatar", name.slice(0, 1).toUpperCase()));
      }, { once: true });
      head.append(img);
    } else {
      head.append(cgEl("span", "cg-avatar", name.slice(0, 1).toUpperCase()));
    }
    const who = cgEl("div");
    who.append(cgEl("p", "cg-name", name));
    who.append(cgEl("p", "cg-muted",
      profile.nick ? "@" + profile.nick : s.no_nick));
    if (profile.bio) who.append(cgEl("p", "", profile.bio));
    head.append(who);
    card.append(cgEl("h3", "", s.summary), head);
    const chips = cgEl("div", "cg-chips");
    chips.append(cgEl("span", "cg-chip", s.tier[data.tier] || data.tier));
    if (data.pixlet && typeof data.pixlet.points === "number") {
      chips.append(cgEl("span", "cg-chip",
        "⭐ " + data.pixlet.points + " " + s.points));
    }
    chips.append(cgEl("span", "cg-chip",
      user.emailVerified ? "✓ " + s.email_verified : s.email_unverified));
    chips.append(cgEl("span", "cg-chip",
      profile.listed ? s.listed_on : s.listed_off));
    card.append(chips);
    const meta = cgEl("p", "cg-muted",
      (user.email || "") + " · " + s.created + ": " +
      fmtDate(user.metadata && user.metadata.creationTime) + " · " +
      s.last_signin + ": " +
      fmtDate(user.metadata && user.metadata.lastSignInTime));
    card.append(meta);
    if (!user.emailVerified && ctx.authFns.sendEmailVerification) {
      const status = statusLine();
      const actions = cgEl("div", "cg-actions");
      actions.append(button(s.send_verification, "button", async () => {
        try {
          await ctx.authFns.sendEmailVerification(user);
          status.textContent = s.verification_sent;
        } catch (error) {
          status.textContent = s.verification_error + (error.message || error);
          status.classList.add("cg-error");
        }
      }));
      card.append(actions, status);
    }
    return card;
  }

  function ecoCard(title, lines, href) {
    const card = cgEl("article", "cg-eco");
    card.append(cgEl("h4", "", title));
    for (const line of lines) card.append(cgEl("p", "cg-muted", line));
    if (href) {
      const actions = cgEl("div", "cg-actions");
      actions.append(linkButton(S().open, href));
      card.append(actions);
    }
    return card;
  }

  function renderEcosystem(s) {
    const card = cgEl("section", "cg-card");
    card.append(cgEl("h3", "", s.ecosystem), cgEl("p", "cg-muted", s.eco_lead));
    const grid = cgEl("div", "cg-grid");
    const profile = data.profile || {};
    grid.append(ecoCard("C_A OS · " +
      (profile.nick ? "@" + profile.nick : "C_A"), [s.ca_here], null));
    const sync = data.sync || {};
    const assoc = cgAssociationState({
      caNick: profile.nick || "",
      pixUsername: data.pixProfile ? data.pixProfile.username : "",
      linked: sync.linked === true,
      savedNick: sync.caNick || "",
      savedUsername: sync.pixUsername || "",
    });
    const pixLines = !data.pixProfile ? [s.pix_none] : [
      s.pix_profile + ": @" + data.pixProfile.username,
      assoc === "associado" ? s.pix_associated
        : assoc === "associacao-desatualizada" ? s.pix_stale
        : s.pix_not_associated,
    ];
    if (ctx.mode === "site") pixLines.push(s.pix_manage_app);
    grid.append(ecoCard("Pixpixelgram", pixLines,
      ctx.urls.pixpixelgram + (data.pixProfile
        ? "#/perfil/" + encodeURIComponent(data.pixProfile.username) : "")));
    const pixletLines = data.pixlet ? [
      s.pixlet_linked + (data.pixlet.email ? ": " + data.pixlet.email : ""),
      ...(typeof data.pixlet.points === "number"
        ? ["⭐ " + data.pixlet.points + " " + s.points] : []),
      ...(data.pixlet.premiumUntil &&
          Number(data.pixlet.premiumUntil) > Date.now()
        ? [s.pixlet_premium_until + " " + fmtDate(Number(data.pixlet.premiumUntil))]
        : []),
    ] : [s.pixlet_none];
    if (ctx.mode === "app") pixletLines.push(s.link_manage_site);
    grid.append(ecoCard("Pixlet", pixletLines, ctx.urls.pixlet));
    const uscLines = data.usc ? [
      s.usc_linked + (data.usc.minecraftName
        ? ": " + data.usc.minecraftName : ""),
    ] : [s.usc_none];
    if (ctx.mode === "app") uscLines.push(s.link_manage_site);
    grid.append(ecoCard("USC", uscLines, ctx.urls.usc));
    grid.append(ecoCard("PixelCloud", [s.cloud_text], ctx.urls.cloud));
    card.append(grid);
    return card;
  }

  async function reauth(password) {
    const credential = ctx.authFns.EmailAuthProvider.credential(
      user.email, password);
    await ctx.authFns.reauthenticateWithCredential(user, credential);
  }

  function renderSecurity(s) {
    const card = cgEl("section", "cg-card");
    card.append(cgEl("h3", "", s.security));
    const mode = (data.security && data.security.authMode) ||
      (data.security && data.security.loginApproval
        ? "password-approval" : "password");
    const counts = cgSummarizeDevices(data.devices, data.webDevices);
    card.append(cgEl("p", "", s.auth_mode + ": " +
      cgAuthModeLabel(mode, lang())));
    card.append(cgEl("p", "cg-muted",
      s.devices_line + ": " + counts.devices.total + " (" +
      counts.devices.revoked + " " + s.revoked_word + ", " +
      counts.devices.trusted + " " + s.trusted_word + ") · " +
      s.web_line + ": " + counts.webDevices.total + " (" +
      counts.webDevices.revoked + " " + s.revoked_word + ", " +
      counts.webDevices.trusted + " " + s.trusted_word + ")"));
    const status = statusLine();
    const actions = cgEl("div", "cg-actions");
    if (ctx.onOpenShield) {
      actions.append(button(s.open_shield, "button", () => ctx.onOpenShield()));
    }
    actions.append(button(s.signout_everywhere, "button", async () => {
      if (!window.confirm(s.signout_everywhere_confirm)) return;
      try {
        const uid = user.uid;
        await Promise.all([
          ...data.devices.map((d) => fs.updateDoc(
            docRef("users", uid, "devices", d.id),
            { revoked: true, trusted: false })),
          ...data.webDevices.map((d) => fs.updateDoc(
            docRef("users", uid, "webDevices", d.id),
            { revoked: true, trusted: false })),
        ]);
        await ctx.authFns.signOut(ctx.auth);
        if (ctx.onSignedOut) ctx.onSignedOut();
      } catch (error) {
        status.textContent = s.signout_everywhere_error +
          (error.message || error);
        status.classList.add("cg-error");
      }
    }));
    card.append(actions, cgEl("p", "cg-muted", s.signout_everywhere_text),
      status);
    // Mudar palavra-passe: no site já existe o formulário próprio;
    // na app faltava, por isso só aparece no modo app.
    if (ctx.mode === "app") card.append(renderPasswordForm(s));
    return card;
  }

  function passwordField(labelText, autocomplete) {
    const label = cgEl("label", "", labelText);
    const input = document.createElement("input");
    input.type = "password";
    input.autocomplete = autocomplete;
    input.required = true;
    label.append(input);
    return { label, input };
  }

  function renderPasswordForm(s) {
    const form = document.createElement("form");
    form.append(cgEl("h4", "", s.change_password));
    const current = passwordField(s.current_password, "current-password");
    const next = passwordField(s.new_password, "new-password");
    next.input.minLength = 12;
    const confirm = passwordField(s.confirm_password, "new-password");
    confirm.input.minLength = 12;
    const status = statusLine();
    const submit = cgEl("button", "button button-primary", s.change_password);
    submit.type = "submit";
    form.append(current.label, next.label, confirm.label, submit, status);
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (next.input.value !== confirm.input.value) {
        status.textContent = s.password_mismatch;
        status.classList.add("cg-error");
        return;
      }
      try {
        await reauth(current.input.value);
        await ctx.authFns.updatePassword(user, next.input.value);
        form.reset();
        status.classList.remove("cg-error");
        status.textContent = s.password_done;
      } catch (error) {
        status.textContent = s.password_error + (error.message || error);
        status.classList.add("cg-error");
      }
    });
    return form;
  }

  function renderPrivacy(s) {
    const card = cgEl("section", "cg-card");
    card.append(cgEl("h3", "", s.privacy));
    const sync = data.sync || {};
    const status = statusLine();
    const label = cgEl("label", "", s.privacy_label);
    const select = document.createElement("select");
    for (const [value, text] of [
      ["todos", s.privacy_todos],
      ["so-amigos", s.privacy_amigos],
      ["ninguem-novo", s.privacy_ninguem],
    ]) {
      const option = document.createElement("option");
      option.value = value;
      option.textContent = text;
      select.append(option);
    }
    select.value = cgNormalizePrivacy(sync.messagePrivacy);
    select.addEventListener("change", async () => {
      try {
        // Relê e funde: nunca apagar associação/bloqueios ao
        // guardar só a privacidade.
        const fresh = await readDoc(
          ["users", user.uid, "sync", "pixpixelgram"]) || {};
        await fs.setDoc(
          docRef("users", user.uid, "sync", "pixpixelgram"), {
            linked: fresh.linked === true,
            caNick: fresh.caNick || "",
            pixUsername: fresh.pixUsername || "",
            messagePrivacy: cgNormalizePrivacy(select.value),
            blocked: Array.isArray(fresh.blocked) ? fresh.blocked : [],
            updatedAt: new Date().toISOString(),
          });
        if (data.sync) data.sync.messagePrivacy = select.value;
        status.classList.remove("cg-error");
        status.textContent = s.privacy_saved;
      } catch (error) {
        status.textContent = s.privacy_error + (error.message || error);
        status.classList.add("cg-error");
      }
    });
    label.append(select);
    card.append(label, status);
    card.append(cgEl("h4", "", s.blocked_title));
    const blocked = Array.isArray(sync.blocked) ? sync.blocked : [];
    if (!blocked.length) {
      card.append(cgEl("p", "cg-muted", s.blocked_none));
    } else {
      const list = cgEl("ul");
      for (const blockedUid of blocked) {
        const item = cgEl("li");
        const nameSpan = cgEl("span", "", "…");
        item.append(nameSpan);
        // Nome legível: perfil Pixpixelgram e/ou @nick C_A.
        void (async () => {
          const [pix, prof] = await Promise.all([
            readDoc(["pixgramProfiles", blockedUid]).catch(() => null),
            readDoc(["users", blockedUid, "profile", "main"]).catch(() => null),
          ]);
          nameSpan.textContent =
            (pix && pix.username ? "@" + pix.username + " (Pixpixelgram) " : "") +
            (prof && prof.nick ? "@" + prof.nick + " (C_A)" : "") ||
            blockedUid;
        })();
        item.append(button(s.unblock, "button", async () => {
          try {
            const fresh = await readDoc(
              ["users", user.uid, "sync", "pixpixelgram"]) || {};
            const nextBlocked = (Array.isArray(fresh.blocked)
              ? fresh.blocked : []).filter((id) => id !== blockedUid);
            await fs.setDoc(
              docRef("users", user.uid, "sync", "pixpixelgram"), {
                linked: fresh.linked === true,
                caNick: fresh.caNick || "",
                pixUsername: fresh.pixUsername || "",
                messagePrivacy: cgNormalizePrivacy(fresh.messagePrivacy),
                blocked: nextBlocked,
                updatedAt: new Date().toISOString(),
              });
            if (data.sync) data.sync.blocked = nextBlocked;
            render();
          } catch (error) {
            status.textContent = s.privacy_error + (error.message || error);
            status.classList.add("cg-error");
          }
        }));
        list.append(item);
      }
      card.append(list);
    }
    card.append(cgEl("p", "cg-muted", s.blocked_note));
    return card;
  }

  function renderData(s) {
    const card = cgEl("section", "cg-card");
    card.append(cgEl("h3", "", s.data), cgEl("p", "cg-muted", s.export_text));
    const status = statusLine();
    const actions = cgEl("div", "cg-actions");
    actions.append(button(s.export_button, "button button-primary",
      async () => {
        try {
          const uid = user.uid;
          const failed = [];
          const grab = async (label, promise, fallback) => {
            try { return await promise; }
            catch (error) { failed.push(label); return fallback; }
          };
          const limited = async (parts) => {
            const snap = await fs.getDocs(fs.query(
              colRef(...parts), fs.limit(100)));
            return snap.docs.map((e) => ({ id: e.id, ...e.data() }));
          };
          const [preferences, accessLog, notifications] = await Promise.all([
            grab("preferências",
              readDoc(["users", uid, "settings", "preferences"]), null),
            grab("registo de acessos",
              limited(["users", uid, "accessLog"]), []),
            grab("notificações",
              limited(["users", uid, "notifications"]), []),
          ]);
          const payload = cgSanitizeExport({
            exportedAt: new Date().toISOString(),
            account: {
              uid, email: user.email,
              emailVerified: Boolean(user.emailVerified),
              createdAt: user.metadata && user.metadata.creationTime,
              lastSignInAt: user.metadata && user.metadata.lastSignInTime,
              tier: data.tier,
            },
            profile: data.profile,
            linkedAccounts: { usc: data.usc, pixlet: data.pixlet },
            pixpixelgram: {
              profile: data.pixProfile, association: data.sync,
            },
            settings: { preferences, security: data.security },
            devices: data.devices,
            webDevices: data.webDevices,
            accessLog, notifications,
            excluded: [
              "passwords", "push subscription keys",
              "messages shared with other people",
              "PixelCloud files (see PixelCloud)",
            ],
          });
          const blob = new Blob([JSON.stringify(payload, null, 2)],
            { type: "application/json" });
          const url = URL.createObjectURL(blob);
          const anchor = document.createElement("a");
          anchor.href = url;
          anchor.download = cgExportFilename(
            data.profile && data.profile.nick, new Date());
          document.body.append(anchor);
          anchor.click();
          anchor.remove();
          setTimeout(() => URL.revokeObjectURL(url), 5000);
          status.classList.toggle("cg-error", failed.length > 0);
          status.textContent = failed.length
            ? s.export_partial + failed.join(", ") + "."
            : s.export_done;
        } catch (error) {
          status.textContent = s.export_error + (error.message || error);
          status.classList.add("cg-error");
        }
      }));
    card.append(actions, status);
    card.append(renderDelete(s));
    return card;
  }

  function renderDelete(s) {
    const box = cgEl("div", "cg-card cg-danger");
    box.append(cgEl("h4", "", s.delete_title),
      cgEl("p", "cg-muted", s.delete_text));
    if (user.uid === ctx.adminUid) {
      box.append(cgEl("p", "cg-status", s.delete_admin));
      return box;
    }
    const form = document.createElement("form");
    const password = passwordField(s.delete_password, "current-password");
    const typeLabel = cgEl("label", "", s.delete_type);
    const typeInput = document.createElement("input");
    typeInput.type = "text";
    typeInput.autocomplete = "off";
    typeInput.required = true;
    typeLabel.append(typeInput);
    const status = statusLine();
    const submit = cgEl("button", "button button-danger", s.delete_button);
    submit.type = "submit";
    form.append(password.label, typeLabel, submit, status);
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (typeInput.value.trim() !== s.delete_confirm_word) {
        status.textContent = s.delete_wrong_word;
        status.classList.add("cg-error");
        return;
      }
      submit.disabled = true;
      status.classList.remove("cg-error");
      status.textContent = s.delete_working;
      try {
        await reauth(password.input.value);
        const uid = user.uid;
        const failed = [];
        const wipe = async (label, promise) => {
          try { await promise; }
          catch (error) { failed.push(label); }
        };
        for (const parts of cgDeletePlan(uid,
            data.profile && data.profile.nick,
            data.pixProfile && data.pixProfile.username)) {
          await wipe(parts.join("/"), fs.deleteDoc(docRef(...parts)));
        }
        for (const entry of data.devices) {
          await wipe("devices/" + entry.id,
            fs.deleteDoc(docRef("users", uid, "devices", entry.id)));
        }
        for (const entry of data.webDevices) {
          await wipe("webDevices/" + entry.id,
            fs.deleteDoc(docRef("users", uid, "webDevices", entry.id)));
        }
        for (const provider of ["usc", "pixlet"]) {
          if (data[provider]) {
            await wipe("linkedAccounts/" + provider, fs.deleteDoc(
              docRef("users", uid, "linkedAccounts", provider)));
          }
        }
        if (failed.length) {
          status.textContent = s.delete_partial + failed.join(", ") +
            "). " + s.delete_error;
          status.classList.add("cg-error");
          submit.disabled = false;
          return;
        }
        await ctx.authFns.deleteUser(user);
        if (ctx.onSignedOut) ctx.onSignedOut();
      } catch (error) {
        status.textContent = s.delete_error + (error.message || error);
        status.classList.add("cg-error");
        submit.disabled = false;
      }
    });
    box.append(form);
    return box;
  }

  return {
    setUser(nextUser) {
      user = nextUser || null;
      data = null;
      if (user) void load(); else render();
    },
    refresh() { render(); },
    reload() { if (user) void load(); },
  };
}
