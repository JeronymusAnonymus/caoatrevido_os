// Zona ADMIN da app C_A (27.12.67): tudo do dono num so sitio,
// so para o Miguel (@cao_atrevido, UID admin). Painel do Dono
// (codigo rotativo), flags/emergencia/anuncio, stats, reports e
// avisos hack, revogar @nick, profile investigate @nick, caixa
// Designer, AutoBuild, devices Shield e atalhos de comandos.
//
// Seguranca honesta: esconder o separador e apresentacao; quem
// impoe e a verificacao do UID aqui + as regras Firestore/RTDB
// (admin-only nas colecoes usadas). Designer/outras contas nao
// veem nada e as regras recusam-lhes as leituras/escritas.
// Kapês nao entra aqui. Acoes de escrita ficam auditadas em
// ownerPanelAudit. Investigate nunca pune automaticamente.
import {
  FLAG_KEYS, SITE_KEYS, SITE_NAMES, applyAction, codeExpired, normalizeFlags,
} from "../painel-dono-core.js";

export const OWNER_CODE_KEY = "cao-owner-panel-code";
export const ADMIN_COMMANDS = [
  "cao-dono emergencia on|off",
  "cao-dono manutencao <site|todos> on|off",
  "cao-dono anuncio <texto>",
  "cao-dono flags [registos|mensagens|downloads|comunidade|loja on|off]",
  "cao-dono stats",
  "cao-dono revogar @nick",
  "cao-dono profile investigate @nick",
  "cao-elevated temporary C_A start build",
  "cao-conta entrar",
];

export function adminAccess(user, adminUid) {
  return Boolean(user && adminUid && user.uid === adminUid);
}

export function normalizeNick(arg) {
  const nick = String(arg || "").trim().replace(/^@/, "").toLowerCase();
  return /^[a-z0-9_]{3,20}$/.test(nick) ? nick : "";
}

export function riskLevel(points) {
  return points >= 60 ? "alto" : points >= 30 ? "medio" : "baixo";
}

// Fila 2FA RTDB ownerApprovals: o Terminal USB (login e
// cao-dono), o login do site e o Shortcut escrevem aqui, mas a
// app nunca lia a fila — so o Shortcut via os pedidos (bug
// 31 dez 2026: terminal a espera de 2FA invisivel na app).
// Puro/testavel: pendentes nao expirados, mais recentes primeiro.
export function pendingApprovals(val, now, excludeIds) {
  const skip = excludeIds instanceof Set ? excludeIds : new Set();
  return Object.entries(val || {})
    .map(([id, v]) => ({ id, ...(v || {}) }))
    .filter((e) => e.status === "pending" && !skip.has(e.id)
      && Number(e.expiresAt) > now)
    .sort((a, b) => Number(b.createdAt || 0) - Number(a.createdAt || 0));
}

// Decisao completa preservando os campos congelados que as
// regras RTDB exigem (kind/title/summaryPt/contentHash/
// createdAt/expiresAt iguais); so status/decision/decidedAt mudam.
export function decideApproval(entry, decision, now) {
  if (!entry || entry.status !== "pending") return null;
  if (decision !== "approve" && decision !== "reject") return null;
  if (!(Number(entry.expiresAt) > now)) return null;
  return {
    kind: entry.kind, title: entry.title, summaryPt: entry.summaryPt,
    contentHash: entry.contentHash, status: "decided",
    createdAt: entry.createdAt, expiresAt: entry.expiresAt,
    decision, decidedAt: now,
  };
}

// Mesmas regras locais do cao-dono profile investigate (OS):
// puro/testavel, devolve pontos 0-100 + evidencias. Nunca decide
// punicao; quem decide e o Miguel.
export function investigateScore(data, lang = "pt") {
  const en = lang === "en";
  const d = data || {};
  let points = 0;
  const evidence = [];
  const devices = Array.isArray(d.devices) ? d.devices : [];
  const revoked = devices.filter((x) => x && x.revoked === true).length;
  if (revoked) {
    points += Math.min(30, revoked * 15);
    evidence.push(en ? `${revoked} revoked device(s)`
      : `${revoked} device(s) revogado(s)`);
  }
  if (devices.length >= 6) {
    points += 15;
    evidence.push(en ? `${devices.length} registered devices (many)`
      : `${devices.length} devices registados (muitos)`);
  }
  const log = Array.isArray(d.accessLog) ? d.accessLog : [];
  if (log.length >= 20) {
    points += 15;
    evidence.push(en ? `${log.length} access entries (high activity)`
      : `${log.length} acessos registados (atividade alta)`);
  }
  const methods = [...new Set(log.map((e) => String(e?.method || ""))
    .filter(Boolean))];
  if (methods.length >= 3) {
    points += 10;
    evidence.push((en ? "varied sign-in methods: " : "metodos de entrada variados: ")
      + methods.sort().join(", "));
  }
  if (d.punishment) {
    points += 35;
    evidence.push((en ? "existing punishment: " : "punicao existente: ")
      + String(d.punishment.type || "?"));
  }
  if (!d.profile) {
    points += 10;
    evidence.push(en ? "no public profile filled in"
      : "sem perfil publico preenchido");
  }
  if (d.role) {
    evidence.push((en ? "role: " : "cargo: ")
      + String(d.role.role || "?")
      + (en ? " (no owner powers)" : " (sem poderes de dono)"));
  }
  return { points: Math.min(100, points), evidence };
}

const STRINGS = {
  pt: {
    title: "Zona ADMIN", lead: "Tudo do dono num só sítio. Só tu vês isto; as regras recusam o resto. Ações ficam auditadas.",
    refresh: "Atualizar tudo", loading: "A carregar…", error: "Erro: ",
    panel: "Painel do Dono", code: "Código rotativo atual (só neste device): ",
    codeNone: "Código ainda não gerado neste device — abre a app com a tua sessão e ele aparece na secção do Painel do Dono.",
    codeExpired: "Código expirado — fecha e reabre a app para rodar.",
    codeNote: "Roda a cada 3 dias · máx. 2 tentativas/dia · aprovar pedidos continua na secção do Painel do Dono nesta app (2FA).",
    pendingPanel: "Pedidos do painel pendentes: ", openPanel: "Abrir painel sem conta",
    approvals: "Pedidos 2FA (terminal / login / Shortcut)", approvalsNote: "Pedidos pendentes da fila ownerApprovals em tempo real. Aprova ou recusa aqui ou no Shortcut — a primeira decisão ganha. Pedidos criados por esta app (manutenção) não aparecem aqui: esses aprovam-se no Shortcut.", approvalsEmpty: "Sem pedidos 2FA pendentes.", approvalsExpires: "expira em ",
    flags: "Flags / emergência / anúncio", emergency: "Modo emergência",
    emergencyOn: "ATIVAR emergência", emergencyOff: "Desativar emergência",
    emergencyConfirm: "Escreve EMERGENCIA para confirmar",
    announcement: "Anúncio (banner, máx. 280; vazio limpa)", save: "Guardar",
    maintenance: "Manutenção — sites próprios C_A",
    maintenanceNote: "Fecha só os teus sites com página honesta de manutenção. Reversível. Cada mudança pede EMERGENCIA + aprovação 2FA no Shortcut. Nunca sites de terceiros.",
    maintenanceAllOn: "Manutenção em TODOS os meus sites", maintenanceAllOff: "Levantar manutenção de todos",
    maintenanceOn: "Fechar (manutenção)", maintenanceOff: "Reabrir",
    maintenanceWait: "Aprova no Shortcut (2FA)…", maintenanceDenied: "Não aprovado no 2FA — nada mudou.",
    saved: "Guardado e auditado.", flagNames: { registos: "Registos", mensagens: "Mensagens", downloads: "Downloads", comunidade: "Comunidade", loja: "Loja" },
    stats: "Estatísticas", accounts: "Contas com @nick", punishments: "Punições",
    audit: "Auditoria painel", reports: "Reports wiki", warnings: "Avisos hack",
    designerPending: "Propostas Designer pendentes", autobuildPending: "AutoBuild a aguardar",
    reportsTitle: "Reports e avisos hack (recentes)", empty: "Nada aqui.",
    revoke: "Revogar devices de @nick", investigate: "Investigar perfil @nick",
    nickPlaceholder: "@nick", revokeBtn: "Revogar devices/browsers",
    investigateBtn: "Investigar anomalias", notFound: "Não encontrei esse @nick.",
    revokeSelf: "Recusado: não revogas a tua própria conta aqui.",
    revoked: (n, total) => `@${n}: ${total} device(s)/browser(s) revogados.`,
    risk: { alto: "ALTO", medio: "MÉDIO", baixo: "baixo" },
    investigation: (n, level, points) => `Investigação @${n}: risco ${level} (${points}/100)`,
    noAnomaly: "nenhuma anomalia nas regras locais",
    suggestHigh: "Sugestão: rever e, se confirmares abuso, reportar/punir manualmente. Nada foi feito automaticamente.",
    suggestLow: "Sugestão: sem ação; monitorizar se houver reports novos.",
    designer: "Caixa Designer", autobuild: "AutoBuild", shield: "Devices Shield (os teus)",
    openDesigner: "Abrir área Designer", openMessages: "Abrir Mensagens",
    openShield: "Abrir Shield", openTerminal: "Abrir Terminal admin",
    approve: "Aprovar", reject: "Recusar", decided: "Decisão guardada.",
    commands: "Atalhos de comandos (toca para copiar)", copied: "Copiado: ",
    deviceRevoked: "revogado", deviceActive: "ativo",
    reply: "Resposta curta", saveReply: "Guardar estado e resposta",
  },
  en: {
    title: "ADMIN Zone", lead: "Everything owner-only in one place. Only you see this; the rules refuse everyone else. Actions are audited.",
    refresh: "Refresh all", loading: "Loading…", error: "Error: ",
    panel: "Owner Panel", code: "Current rotating code (this device only): ",
    codeNone: "No code generated on this device yet — open the app signed in and it appears in the Owner Panel section.",
    codeExpired: "Code expired — close and reopen the app to rotate it.",
    codeNote: "Rotates every 3 days · max 2 attempts/day · approving requests stays in the Owner Panel section of this app (2FA).",
    pendingPanel: "Pending panel requests: ", openPanel: "Open no-account panel",
    approvals: "2FA requests (terminal / login / Shortcut)", approvalsNote: "Pending ownerApprovals queue requests in real time. Approve or reject here or in the Shortcut — first decision wins. Requests created by this app (maintenance) do not show here: those are approved in the Shortcut.", approvalsEmpty: "No pending 2FA requests.", approvalsExpires: "expires in ",
    flags: "Flags / emergency / announcement", emergency: "Emergency mode",
    emergencyOn: "ENABLE emergency", emergencyOff: "Disable emergency",
    emergencyConfirm: "Type EMERGENCIA to confirm",
    announcement: "Announcement (banner, max 280; empty clears)", save: "Save",
    maintenance: "Maintenance — own C_A sites",
    maintenanceNote: "Closes only your own sites with an honest maintenance page. Reversible. Every change needs EMERGENCIA + 2FA approval in the Shortcut. Never third-party sites.",
    maintenanceAllOn: "Maintenance on ALL my sites", maintenanceAllOff: "Lift maintenance everywhere",
    maintenanceOn: "Close (maintenance)", maintenanceOff: "Reopen",
    maintenanceWait: "Approve in the Shortcut (2FA)…", maintenanceDenied: "Not approved in 2FA — nothing changed.",
    saved: "Saved and audited.", flagNames: { registos: "Sign-ups", mensagens: "Messages", downloads: "Downloads", comunidade: "Community", loja: "Store" },
    stats: "Statistics", accounts: "Accounts with @nick", punishments: "Punishments",
    audit: "Panel audit", reports: "Wiki reports", warnings: "Hack warnings",
    designerPending: "Pending Designer proposals", autobuildPending: "AutoBuild waiting",
    reportsTitle: "Reports and hack warnings (recent)", empty: "Nothing here.",
    revoke: "Revoke devices of @nick", investigate: "Investigate profile @nick",
    nickPlaceholder: "@nick", revokeBtn: "Revoke devices/browsers",
    investigateBtn: "Investigate anomalies", notFound: "Could not find that @nick.",
    revokeSelf: "Refused: you cannot revoke your own account here.",
    revoked: (n, total) => `@${n}: ${total} device(s)/browser(s) revoked.`,
    risk: { alto: "HIGH", medio: "MEDIUM", baixo: "low" },
    investigation: (n, level, points) => `Investigation @${n}: ${level} risk (${points}/100)`,
    noAnomaly: "no anomalies under the local rules",
    suggestHigh: "Suggestion: review and, if you confirm abuse, report/punish manually. Nothing was done automatically.",
    suggestLow: "Suggestion: no action; monitor for new reports.",
    designer: "Designer inbox", autobuild: "AutoBuild", shield: "Shield devices (yours)",
    openDesigner: "Open Designer area", openMessages: "Open Messages",
    openShield: "Open Shield", openTerminal: "Open admin Terminal",
    approve: "Approve", reject: "Reject", decided: "Decision saved.",
    commands: "Command shortcuts (tap to copy)", copied: "Copied: ",
    deviceRevoked: "revoked", deviceActive: "active",
    reply: "Short reply", saveReply: "Save status and reply",
  },
};

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text != null) node.textContent = text;
  return node;
}

export function initAdminZone(root, deps) {
  const { db, rtdb, fs, rt, adminUid, getLanguage, onOpenTab } = deps;
  let user = null;
  const ownApprovalIds = new Set();
  let unsubApprovals = null;
  const S = () => STRINGS[getLanguage?.() === "en" ? "en" : "pt"];
  const lang = () => (getLanguage?.() === "en" ? "en" : "pt");

  async function audit(acao) {
    try {
      await fs.addDoc(fs.collection(db, "ownerPanelAudit"),
        { acao, origem: "zona-admin-app", em: fs.serverTimestamp() });
    } catch { /* auditoria best-effort; a acao ja aconteceu */ }
  }

  async function countDocs(path) {
    const snap = await fs.getDocs(fs.query(fs.collection(db, ...path),
      fs.limit(1000)));
    return snap.size >= 1000 ? "1000+" : String(snap.size);
  }

  async function rtdbRecent(node, max = 20) {
    const snap = await rt.get(rt.query(rt.ref(rtdb, node),
      rt.orderByChild("createdAt"), rt.limitToLast(max)));
    const val = snap.val() || {};
    return Object.entries(val)
      .map(([id, v]) => ({ id, ...(v || {}) }))
      .sort((a, b) => String(b.createdAt || "").localeCompare(
        String(a.createdAt || "")));
  }

  function section(title) {
    const card = el("article", "card admin-zone-card");
    card.append(el("h3", "section-title", title));
    const body = el("div");
    const status = el("p", "muted small");
    status.setAttribute("role", "status");
    card.append(body, status);
    return { card, body, status };
  }

  function loadApprovals(sec) {
    const s = S();
    sec.body.textContent = "";
    sec.body.append(el("p", "muted small", s.approvalsNote));
    const list = el("div");
    sec.body.append(list);
    if (typeof rt.onValue !== "function" || typeof rt.set !== "function") {
      sec.status.textContent = s.error + "RTDB onValue/set em falta";
      return;
    }
    if (unsubApprovals) { unsubApprovals(); unsubApprovals = null; }
    unsubApprovals = rt.onValue(rt.ref(rtdb, "ownerApprovals"), (snap) => {
      const pending = pendingApprovals(snap.val(), Date.now(), ownApprovalIds);
      list.textContent = "";
      if (!pending.length) {
        list.append(el("p", "muted", s.approvalsEmpty));
        return;
      }
      for (const entry of pending) {
        const row = el("div", "admin-zone-item");
        const mins = Math.max(1, Math.round(
          (Number(entry.expiresAt) - Date.now()) / 60000));
        row.append(el("p", "", String(entry.title || entry.kind || "?")));
        row.append(el("p", "muted small",
          String(entry.summaryPt || "") + " · " + s.approvalsExpires
          + mins + " min"));
        for (const [label, decision] of [[s.approve, "approve"],
                                         [s.reject, "reject"]]) {
          const btn = el("button", "button", label);
          btn.type = "button";
          btn.addEventListener("click", async () => {
            const decided = decideApproval(entry, decision, Date.now());
            if (!decided) { sec.status.textContent = s.approvalsEmpty; return; }
            row.querySelectorAll("button").forEach((b) => { b.disabled = true; });
            try {
              await rt.set(rt.ref(rtdb, "ownerApprovals/" + entry.id), decided);
              await audit({ tipo: "owner-approval", id: entry.id,
                            kind: entry.kind, decision });
              sec.status.textContent = s.decided;
            } catch (e) {
              row.querySelectorAll("button").forEach((b) => { b.disabled = false; });
              sec.status.textContent = s.error + e.message;
            }
          });
          row.append(btn);
        }
        list.append(row);
      }
    }, (e) => { sec.status.textContent = s.error + e.message; });
  }

  async function loadPanel(sec) {
    const s = S();
    sec.body.textContent = "";
    let stored = null;
    try { stored = JSON.parse(localStorage.getItem(OWNER_CODE_KEY) || "null"); }
    catch { stored = null; }
    const p = el("p");
    if (!stored?.codigo) p.textContent = s.codeNone;
    else if (codeExpired(stored.emitidoEm, Date.now())) p.textContent = s.codeExpired;
    else p.textContent = s.code + stored.codigo;
    sec.body.append(p, el("p", "muted small", s.codeNote));
    try {
      const snap = await fs.getDocs(fs.query(
        fs.collection(db, "ownerPanelRequests"),
        fs.where("estado", "==", "pendente"), fs.limit(50)));
      sec.body.append(el("p", "", s.pendingPanel + snap.size));
    } catch (e) { sec.status.textContent = s.error + e.message; }
    const a = el("a", "button", s.openPanel);
    a.href = "../painel-dono.html";
    sec.body.append(a);
  }

  async function writeFlags(next, acao, sec) {
    const clean = normalizeFlags(next);
    await fs.setDoc(fs.doc(db, "systemFlags", "current"), {
      registos: clean.registos, mensagens: clean.mensagens,
      downloads: clean.downloads, comunidade: clean.comunidade,
      loja: clean.loja, emergencia: clean.emergencia,
      manutencao: clean.manutencao, sites: clean.sites,
      aviso: clean.aviso, atualizadoEm: fs.serverTimestamp(),
    });
    await audit(acao);
    sec.status.textContent = S().saved;
  }

  async function loadFlags(sec) {
    const s = S();
    sec.body.textContent = "";
    const snap = await fs.getDoc(fs.doc(db, "systemFlags", "current"));
    const flags = normalizeFlags(snap.exists() ? snap.data() : null);
    for (const key of FLAG_KEYS) {
      const row = el("label", "admin-zone-row");
      const input = el("input");
      input.type = "checkbox"; input.checked = flags[key] !== false;
      input.addEventListener("change", async () => {
        try {
          const cur = await fs.getDoc(fs.doc(db, "systemFlags", "current"));
          await writeFlags(applyAction(cur.exists() ? cur.data() : null,
            { tipo: "flag", chave: key, valor: input.checked }),
            { tipo: "flag", chave: key, valor: input.checked }, sec);
        } catch (e) { sec.status.textContent = s.error + e.message; }
      });
      row.append(input, el("span", "", s.flagNames[key]));
      sec.body.append(row);
    }
    const emRow = el("div", "admin-zone-row");
    emRow.append(el("span", "", `${s.emergency}: ${flags.emergencia ? "ON" : "off"}`));
    const confirm = el("input");
    confirm.placeholder = s.emergencyConfirm;
    confirm.autocomplete = "off";
    const emBtn = el("button", "button",
      flags.emergencia ? s.emergencyOff : s.emergencyOn);
    emBtn.type = "button";
    emBtn.addEventListener("click", async () => {
      if (confirm.value.trim() !== "EMERGENCIA") {
        sec.status.textContent = s.emergencyConfirm; return;
      }
      try {
        const cur = await fs.getDoc(fs.doc(db, "systemFlags", "current"));
        await writeFlags(applyAction(cur.exists() ? cur.data() : null,
          { tipo: "emergencia", valor: !flags.emergencia,
            confirmacao: "EMERGENCIA" }),
          { tipo: "emergencia", valor: !flags.emergencia }, sec);
        await loadFlags(sec);
      } catch (e) { sec.status.textContent = s.error + e.message; }
    });
    emRow.append(confirm, emBtn);
    sec.body.append(emRow);
    const aviso = el("input");
    aviso.maxLength = 280; aviso.value = flags.aviso || "";
    aviso.placeholder = s.announcement;
    const saveBtn = el("button", "button", s.save);
    saveBtn.type = "button";
    saveBtn.addEventListener("click", async () => {
      try {
        const cur = await fs.getDoc(fs.doc(db, "systemFlags", "current"));
        const next = normalizeFlags(cur.exists() ? cur.data() : null);
        next.aviso = aviso.value.trim().slice(0, 280);
        await writeFlags(next, { tipo: "anuncio", aviso: next.aviso }, sec);
      } catch (e) { sec.status.textContent = s.error + e.message; }
    });
    const avisoRow = el("div", "admin-zone-row");
    avisoRow.append(aviso, saveBtn);
    sec.body.append(avisoRow);
  }

  async function request2FA(title, summary) {
    const now = Date.now();
    const id = "admin-" + Math.random().toString(36).slice(2, 12)
      + now.toString(36);
    const hashBuf = await crypto.subtle.digest("SHA-256",
      new TextEncoder().encode(title + ":" + now + ":" + id));
    const contentHash = [...new Uint8Array(hashBuf)]
      .map((b) => b.toString(16).padStart(2, "0")).join("");
    ownApprovalIds.add(id);
    await rt.set(rt.ref(rtdb, "ownerApprovals/" + id), {
      kind: "painel_dono", title: title.slice(0, 80),
      summaryPt: summary.slice(0, 240), contentHash,
      status: "pending", createdAt: now, expiresAt: now + 600000,
    });
    for (let waited = 0; waited < 300; waited += 3) {
      const snap = await rt.get(rt.ref(rtdb, "ownerApprovals/" + id));
      const cur = snap.val();
      if (cur && cur.status === "decided") return cur.decision === "approve";
      await new Promise((r) => setTimeout(r, 3000));
    }
    return false;
  }

  async function loadMaintenance(sec) {
    const s = S();
    sec.body.textContent = "";
    sec.body.append(el("p", "muted small", s.maintenanceNote));
    const snap = await fs.getDoc(fs.doc(db, "systemFlags", "current"));
    const flags = normalizeFlags(snap.exists() ? snap.data() : null);
    const confirm = el("input");
    confirm.placeholder = s.emergencyConfirm; confirm.autocomplete = "off";
    sec.body.append(confirm);
    async function change(acao, label) {
      if (confirm.value.trim() !== "EMERGENCIA") {
        sec.status.textContent = s.emergencyConfirm; return;
      }
      sec.status.textContent = s.maintenanceWait;
      if (!await request2FA("Manutencao — " + label, label)) {
        sec.status.textContent = s.maintenanceDenied; return;
      }
      const cur = await fs.getDoc(fs.doc(db, "systemFlags", "current"));
      await writeFlags(applyAction(cur.exists() ? cur.data() : null, acao),
        acao, sec);
      await loadMaintenance(sec);
    }
    for (const key of SITE_KEYS) {
      const on = flags.sites[key] === true;
      const row = el("div", "admin-zone-row");
      row.append(el("span", "", `${SITE_NAMES[key]}: ${on ? "MANUTENCAO" : "aberto"}`));
      const btn = el("button", "button", on ? s.maintenanceOff : s.maintenanceOn);
      btn.type = "button";
      btn.addEventListener("click", () => change(
        { tipo: "manutencao", site: key, valor: !on, confirmacao: "EMERGENCIA" },
        `${SITE_NAMES[key]} manutencao ${!on ? "on" : "off"}`)
        .catch((e) => { sec.status.textContent = s.error + e.message; }));
      row.append(btn); sec.body.append(row);
    }
    const allRow = el("div", "admin-zone-row");
    const allBtn = el("button", "button",
      flags.manutencao ? s.maintenanceAllOff : s.maintenanceAllOn);
    allBtn.type = "button";
    allBtn.addEventListener("click", () => change(
      { tipo: "manutencao-todos", valor: !flags.manutencao, confirmacao: "EMERGENCIA" },
      `todos os sites proprios manutencao ${!flags.manutencao ? "on" : "off"}`)
      .catch((e) => { sec.status.textContent = s.error + e.message; }));
    allRow.append(allBtn); sec.body.append(allRow);
  }

  async function loadStats(sec) {
    const s = S();
    sec.body.textContent = s.loading;
    const rows = [];
    const add = async (label, fn) => {
      try { rows.push([label, await fn()]); }
      catch { rows.push([label, "?"]); }
    };
    await add(s.accounts, () => countDocs(["nicks"]));
    await add(s.punishments, () => countDocs(["punishments"]));
    await add(s.audit, () => countDocs(["ownerPanelAudit"]));
    await add(s.designerPending, async () => String((await fs.getDocs(
      fs.query(fs.collection(db, "designFeedback"),
        fs.where("status", "==", "pendente"), fs.limit(100)))).size));
    await add(s.autobuildPending, async () => {
      const snap = await fs.getDocs(fs.query(
        fs.collection(db, "users", user.uid, "autobuildMessages"),
        fs.orderBy("createdAt", "desc"), fs.limit(50)));
      return String(snap.docs.filter((d) => {
        const m = d.data();
        return m.kind === "autorizacao" && (!m.status || m.status === "pendente");
      }).length);
    });
    await add(s.reports, async () => String((await rtdbRecent("reports", 100)).length));
    await add(s.warnings, async () => String((await rtdbRecent("hackWarnings", 100)).length));
    sec.body.textContent = "";
    const grid = el("div", "admin-zone-stats");
    for (const [label, value] of rows) {
      const cell = el("div", "admin-zone-stat");
      cell.append(el("strong", "", value), el("span", "muted small", label));
      grid.append(cell);
    }
    sec.body.append(grid);
  }

  async function loadReports(sec) {
    const s = S();
    sec.body.textContent = s.loading;
    try {
      const [reports, warnings] = await Promise.all([
        rtdbRecent("reports"), rtdbRecent("hackWarnings")]);
      sec.body.textContent = "";
      const list = el("ul", "row-list");
      for (const r of reports) {
        list.append(el("li", "", `📄 ${r.pageId || "?"} · ${r.message || ""}`));
      }
      for (const w of warnings) {
        list.append(el("li", "", `⚠️ ${w.message || ""}`));
      }
      sec.body.append(list.children.length ? list : el("p", "muted", s.empty));
    } catch (e) { sec.body.textContent = ""; sec.status.textContent = s.error + e.message; }
  }

  async function resolveNick(raw) {
    const nick = normalizeNick(raw);
    if (!nick) return { nick: "", uid: "" };
    const snap = await fs.getDoc(fs.doc(db, "nicks", nick));
    return { nick, uid: snap.exists() ? String(snap.data().uid || "") : "" };
  }

  function nickTool(sec, buttonLabel, run) {
    const s = S();
    const row = el("div", "admin-zone-row");
    const input = el("input");
    input.placeholder = s.nickPlaceholder;
    input.autocomplete = "off"; input.autocapitalize = "none";
    const btn = el("button", "button", buttonLabel);
    btn.type = "button";
    const out = el("div");
    btn.addEventListener("click", async () => {
      out.textContent = s.loading;
      try { await run(input.value, out, sec); }
      catch (e) { out.textContent = s.error + e.message; }
    });
    row.append(input, btn);
    sec.body.append(row, out);
  }

  async function loadTools(sec) {
    const s = S();
    sec.body.textContent = "";
    nickTool(sec, s.revokeBtn, async (raw, out) => {
      const { nick, uid } = await resolveNick(raw);
      if (!uid) { out.textContent = s.notFound; return; }
      if (uid === adminUid) { out.textContent = s.revokeSelf; return; }
      let total = 0;
      for (const coll of ["devices", "webDevices"]) {
        const snap = await fs.getDocs(
          fs.collection(db, "users", uid, coll));
        for (const d of snap.docs) {
          if (d.data().revoked !== true) {
            await fs.updateDoc(d.ref, { revoked: true });
            total += 1;
          }
        }
      }
      await audit({ tipo: "revogar", nick, devices: total });
      out.textContent = s.revoked(nick, total);
    });
    nickTool(sec, s.investigateBtn, async (raw, out) => {
      const { nick, uid } = await resolveNick(raw);
      if (!uid) { out.textContent = s.notFound; return; }
      const get = async (...path) => {
        const snap = await fs.getDoc(fs.doc(db, ...path));
        return snap.exists() ? snap.data() : null;
      };
      const list = async (...path) => (await fs.getDocs(
        fs.collection(db, ...path))).docs.map((d) => d.data());
      const data = {
        profile: await get("users", uid, "profile", "main"),
        devices: [...await list("users", uid, "devices"),
          ...await list("users", uid, "webDevices")],
        accessLog: await list("users", uid, "accessLog"),
        punishment: await get("punishments", uid),
        premium: await get("premium", uid),
        role: await get("roles", uid),
      };
      const { points, evidence } = investigateScore(data, lang());
      const level = riskLevel(points);
      out.textContent = "";
      out.append(
        el("p", "", s.investigation(nick, s.risk[level], points)),
        el("p", "muted small", evidence.length
          ? evidence.join("; ") : s.noAnomaly),
        el("p", "muted small", points >= 30 ? s.suggestHigh : s.suggestLow),
      );
      await audit({ tipo: "profile-investigate", nick, pontos: points });
    });
  }

  async function loadDesigner(sec) {
    const s = S();
    sec.body.textContent = s.loading;
    try {
      const snap = await fs.getDocs(fs.query(
        fs.collection(db, "designFeedback"),
        fs.orderBy("createdAt", "desc"), fs.limit(20)));
      sec.body.textContent = "";
      if (!snap.size) sec.body.append(el("p", "muted", s.empty));
      for (const d of snap.docs) {
        const p = d.data();
        const row = el("div", "admin-zone-item");
        row.append(el("p", "", `${p.title || "?"} · @${p.fromNick || "?"} · ${p.status || "?"}`),
          el("p", "muted small", String(p.text || "").slice(0, 300)));
        const select = el("select");
        for (const st of ["pendente", "aceite", "recusada", "implementada"]) {
          const opt = el("option", "", st);
          opt.value = st; opt.selected = p.status === st;
          select.append(opt);
        }
        const reply = el("input");
        reply.placeholder = s.reply; reply.maxLength = 500;
        reply.value = p.reply || "";
        const btn = el("button", "button", s.saveReply);
        btn.type = "button";
        btn.addEventListener("click", async () => {
          try {
            await fs.updateDoc(d.ref, { status: select.value,
              reply: reply.value.slice(0, 500),
              updatedAt: fs.serverTimestamp() });
            await audit({ tipo: "designer", proposta: d.id, status: select.value });
            sec.status.textContent = s.saved;
          } catch (e) { sec.status.textContent = s.error + e.message; }
        });
        row.append(select, reply, btn);
        sec.body.append(row);
      }
    } catch (e) { sec.body.textContent = ""; sec.status.textContent = s.error + e.message; }
    const open = el("button", "button", s.openDesigner);
    open.type = "button";
    open.addEventListener("click", () => onOpenTab?.("designer"));
    sec.body.append(open);
  }

  async function loadAutobuild(sec) {
    const s = S();
    sec.body.textContent = s.loading;
    try {
      const snap = await fs.getDocs(fs.query(
        fs.collection(db, "users", user.uid, "autobuildMessages"),
        fs.orderBy("createdAt", "desc"), fs.limit(30)));
      const pending = snap.docs.filter((d) => {
        const m = d.data();
        return m.kind === "autorizacao" && (!m.status || m.status === "pendente");
      });
      sec.body.textContent = "";
      if (!pending.length) sec.body.append(el("p", "muted", s.empty));
      for (const d of pending) {
        const row = el("div", "admin-zone-item");
        row.append(el("p", "", String(d.data().text || "").slice(0, 400)));
        for (const [label, status] of [[s.approve, "aprovado"], [s.reject, "recusado"]]) {
          const btn = el("button", "button", label);
          btn.type = "button";
          btn.addEventListener("click", async () => {
            try {
              await fs.updateDoc(d.ref,
                { status, decidedAt: fs.serverTimestamp() });
              await audit({ tipo: "autobuild", id: d.id, status });
              sec.status.textContent = s.decided;
              await loadAutobuild(sec);
            } catch (e) { sec.status.textContent = s.error + e.message; }
          });
          row.append(btn);
        }
        sec.body.append(row);
      }
    } catch (e) { sec.body.textContent = ""; sec.status.textContent = s.error + e.message; }
    const open = el("button", "button", s.openMessages);
    open.type = "button";
    open.addEventListener("click", () => onOpenTab?.("mensagens"));
    sec.body.append(open);
  }

  async function loadShield(sec) {
    const s = S();
    sec.body.textContent = s.loading;
    try {
      const list = el("ul", "row-list");
      for (const coll of ["devices", "webDevices"]) {
        const snap = await fs.getDocs(
          fs.collection(db, "users", user.uid, coll));
        for (const d of snap.docs) {
          const v = d.data();
          list.append(el("li", "",
            `${v.name || v.deviceName || d.id} · ${v.revoked ? s.deviceRevoked : s.deviceActive}`));
        }
      }
      sec.body.textContent = "";
      sec.body.append(list.children.length ? list : el("p", "muted", s.empty));
    } catch (e) { sec.body.textContent = ""; sec.status.textContent = s.error + e.message; }
    const open = el("button", "button", s.openShield);
    open.type = "button";
    open.addEventListener("click", () => onOpenTab?.("shield"));
    sec.body.append(open);
  }

  function loadCommands(sec) {
    const s = S();
    sec.body.textContent = "";
    for (const cmd of ADMIN_COMMANDS) {
      const btn = el("button", "button admin-zone-cmd", cmd);
      btn.type = "button";
      btn.addEventListener("click", async () => {
        try {
          await navigator.clipboard.writeText(cmd);
          sec.status.textContent = s.copied + cmd;
        } catch { sec.status.textContent = cmd; }
      });
      sec.body.append(btn);
    }
    const open = el("button", "button", s.openTerminal);
    open.type = "button";
    open.addEventListener("click", () => onOpenTab?.("terminal"));
    sec.body.append(open);
  }

  async function render() {
    if (!root) return;
    root.textContent = "";
    if (unsubApprovals) { unsubApprovals(); unsubApprovals = null; }
    if (!adminAccess(user, adminUid)) return;
    const s = S();
    root.append(el("h2", "screen-title", s.title),
      el("p", "muted small", s.lead));
    const refresh = el("button", "button button-primary", s.refresh);
    refresh.type = "button";
    refresh.addEventListener("click", () => void render());
    root.append(refresh);
    const sections = [
      [s.approvals, loadApprovals], [s.panel, loadPanel],
      [s.flags, loadFlags],
      [s.maintenance, loadMaintenance], [s.stats, loadStats],
      [s.reportsTitle, loadReports],
      [`${s.revoke} · ${s.investigate}`, loadTools],
      [s.designer, loadDesigner], [s.autobuild, loadAutobuild],
      [s.shield, loadShield], [s.commands, loadCommands],
    ];
    for (const [title, load] of sections) {
      const sec = section(title);
      root.append(sec.card);
      Promise.resolve(load(sec)).catch((e) => {
        sec.status.textContent = s.error + (e?.message || e);
      });
    }
  }

  return {
    setUser(nextUser) {
      user = nextUser || null;
      void render();
    },
    refresh: render,
  };
}
