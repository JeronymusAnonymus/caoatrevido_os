// Lado do device do Miguel (27.12.60): so a conta admin ve isto.
// Gera/guarda o codigo rotativo NESTE device (localStorage), mostra
// so com sessao admin desbloqueada, avisa por notificacao SEM o
// codigo no texto, verifica pedidos do painel sem conta, conta
// tentativas (2/dia) e so executa flags/auditoria apos aprovacao
// 2FA dele aqui. Designer/outras contas: nada aparece.
import { applyAction, codeExpired, dayKey, evaluateRequest, generateCode, normalizeFlags }
  from "../painel-dono-core.js";
const ADMIN_UID = "MMfPDwIF21Y7ikGsvHZ43meDVOI2";
const KEY = "cao-owner-panel-code";
async function init() {
  const [{ getApps, initializeApp }, authMod, fs, { default: cfg }] = await Promise.all([
    import("https://www.gstatic.com/firebasejs/10.12.0/firebase-app.js"),
    import("https://www.gstatic.com/firebasejs/10.12.0/firebase-auth.js"),
    import("https://www.gstatic.com/firebasejs/10.12.0/firebase-firestore.js"),
    import("../firebase-config.js"),
  ]);
  const app = getApps().length ? getApps()[0] : initializeApp(cfg);
  const db = fs.getFirestore(app);
  let unsubRequests = null;
  authMod.onAuthStateChanged(authMod.getAuth(app), (user) => {
    if (unsubRequests) { unsubRequests(); unsubRequests = null; }
    document.getElementById("painel-dono-app")?.remove();
    if (!user || user.uid !== ADMIN_UID) return;
    let stored = null;
    try { stored = JSON.parse(localStorage.getItem(KEY) || "null"); } catch {}
    if (!stored || codeExpired(stored.emitidoEm, Date.now())) {
      stored = { codigo: generateCode((n) => crypto.getRandomValues(new Uint8Array(n))),
                 emitidoEm: Date.now() };
      localStorage.setItem(KEY, JSON.stringify(stored));
      if ("Notification" in window && Notification.permission === "granted")
        new Notification("C_A OS: codigo novo do Painel do Dono disponivel na app.");
    }
    const sec = document.createElement("section");
    sec.id = "painel-dono-app"; sec.className = "admin-panel";
    const h = document.createElement("h3"); h.textContent = "Painel do Dono — codigo rotativo";
    const p = document.createElement("p");
    p.textContent = "Codigo atual (so neste device): " + stored.codigo +
      " · roda a cada 3 dias · max 2 tentativas/dia";
    const list = document.createElement("div");
    const status = document.createElement("p"); status.setAttribute("role", "status");
    sec.append(h, p, list, status); document.body.append(sec);
    const stateRef = fs.doc(db, "users", user.uid, "settings", "ownerPanel");
    unsubRequests = fs.onSnapshot(fs.query(fs.collection(db, "ownerPanelRequests"),
      fs.where("estado", "==", "pendente")), async (snap) => {
      list.textContent = "";
      for (const docSnap of snap.docs) {
        const req = { id: docSnap.id, ...docSnap.data() };
        const row = document.createElement("p");
        row.textContent = "Pedido: " + JSON.stringify(req.acao) + " ";
        const ok = document.createElement("button"); ok.textContent = "Aprovar 2FA e executar";
        const no = document.createElement("button"); no.textContent = "Recusar";
        ok.onclick = async () => {
          ok.disabled = true; no.disabled = true;
          try {
            // Rele codigo atual e pedido fresco: nunca decidir com
            // closure velha nem aprovar/recusar duas vezes.
            try { stored = JSON.parse(localStorage.getItem(KEY) || "null") || stored; } catch {}
            const fresh = await fs.getDoc(docSnap.ref);
            if (!fresh.exists() || fresh.data().estado !== "pendente") {
              status.textContent = "Pedido ja decidido."; return;
            }
            const reqNow = { id: fresh.id, ...fresh.data() };
            reqNow.criadoEmMs = reqNow.criadoEm && reqNow.criadoEm.toMillis
              ? reqNow.criadoEm.toMillis() : 0;
            const st = (await fs.getDoc(stateRef)).data() || {};
            const ev = await evaluateRequest({ request: reqNow, code: stored.codigo,
              issuedAtMs: stored.emitidoEm, state: st, nowMs: Date.now(), subtle: crypto.subtle });
            if (!ev.ok) {
              if (ev.contaTentativa) await fs.setDoc(stateRef,
                { dia: dayKey(Date.now()), tentativas: (st.dia === dayKey(Date.now()) ? st.tentativas || 0 : 0) + 1 });
              await fs.updateDoc(docSnap.ref, { estado: "recusado", motivo: ev.motivo });
              status.textContent = "Recusado: " + ev.motivo; return;
            }
            const cur = await fs.getDoc(fs.doc(db, "systemFlags", "current"));
            const next = applyAction(cur.exists() ? cur.data() : null, reqNow.acao);
            await fs.setDoc(fs.doc(db, "systemFlags", "current"),
              { ...next, atualizadoEm: fs.serverTimestamp() });
            await fs.addDoc(fs.collection(db, "ownerPanelAudit"),
              { acao: reqNow.acao, pedido: reqNow.id, em: fs.serverTimestamp() });
            await fs.updateDoc(docSnap.ref, { estado: "executado" });
            status.textContent = "Executado e auditado.";
          } catch (e) { status.textContent = "Erro: " + e.message; ok.disabled = false; no.disabled = false; }
        };
        no.onclick = () => fs.updateDoc(docSnap.ref, { estado: "recusado", motivo: "2fa-negado" });
        row.append(ok, no); list.append(row);
      }
    }, (e) => { status.textContent = "Erro pedidos (regras por colar?): " + e.message; });
  });
}
init().catch(() => {});
