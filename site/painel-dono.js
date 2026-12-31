import { normalizeFlags, proofFor, validAction } from "./painel-dono-core.js";
const $ = (id) => document.getElementById(id);
async function init() {
  const [{ initializeApp, getApps }, fs, { default: cfg }] = await Promise.all([
    import("https://www.gstatic.com/firebasejs/10.12.0/firebase-app.js"),
    import("https://www.gstatic.com/firebasejs/10.12.0/firebase-firestore.js"),
    import("./firebase-config.js"),
  ]);
  const app = getApps().length ? getApps()[0] : initializeApp(cfg);
  const db = fs.getFirestore(app);
  async function stats() {
    try {
      const snap = await fs.getDoc(fs.doc(db, "systemFlags", "current"));
      $("pd-stats").textContent = JSON.stringify(normalizeFlags(snap.exists() ? snap.data() : null), null, 2);
    } catch (e) { $("pd-stats").textContent = "Erro a ler estado (regras novas por colar?): " + e.message; }
  }
  stats();
  $("pd-acao").addEventListener("change", () => {
    $("pd-conf-wrap").hidden = $("pd-acao").value !== "emergencia";
  });
  $("pd-enviar").addEventListener("click", async () => {
    const estado = $("pd-estado");
    try {
      const [tipo, chave] = $("pd-acao").value.split(":");
      const acao = tipo === "emergencia"
        ? { tipo, valor: $("pd-valor").value === "false", confirmacao: $("pd-conf").value.trim() }
        : { tipo, chave, valor: $("pd-valor").value === "true" };
      if (!validAction(acao)) { estado.textContent = "Ação/confirmação inválida."; return; }
      const id = [...crypto.getRandomValues(new Uint8Array(16))]
        .map((b) => b.toString(16).padStart(2, "0")).join("");
      const prova = await proofFor($("pd-codigo").value, id, crypto.subtle);
      $("pd-codigo").value = "";
      await fs.setDoc(fs.doc(db, "ownerPanelRequests", id), {
        prova, acao, estado: "pendente", criadoEm: fs.serverTimestamp(),
      });
      estado.textContent = "Pedido enviado. Aprova na app no teu device (2FA)…";
      const unsub = fs.onSnapshot(fs.doc(db, "ownerPanelRequests", id), (s) => {
        const d = s.data(); if (!d) return;
        estado.textContent = "Estado do pedido: " + d.estado + (d.motivo ? " (" + d.motivo + ")" : "");
        if (d.estado !== "pendente") { unsub(); stats(); }
      }, (e) => { estado.textContent = "Erro: " + e.message; });
    } catch (e) { estado.textContent = "Erro visível: " + e.message; }
  });
}
init().catch((e) => { $("pd-estado").textContent = "Erro: " + e.message; });
