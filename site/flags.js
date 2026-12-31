// Feature flags + modo emergencia (27.12.60): leitura publica de
// systemFlags/current; banner honesto e botoes desligados quando
// o Miguel congela funcoes. Falha de leitura = tudo ligado (nunca
// bloquear o site por erro nosso), com aviso na consola.
import { normalizeFlags } from "./painel-dono-core.js";
async function init() {
  try {
    const [{ initializeApp, getApps }, fs, { default: cfg }] = await Promise.all([
      import("https://www.gstatic.com/firebasejs/10.12.0/firebase-app.js"),
      import("https://www.gstatic.com/firebasejs/10.12.0/firebase-firestore.js"),
      import("./firebase-config.js"),
    ]);
    const app = getApps().length ? getApps()[0] : initializeApp(cfg);
    const snap = await fs.getDoc(fs.doc(fs.getFirestore(app), "systemFlags", "current"));
    const flags = normalizeFlags(snap.exists() ? snap.data() : null);
    window.__caoFlags = flags;
    if (flags.emergencia || flags.aviso) {
      const b = document.createElement("div");
      b.setAttribute("role", "alert");
      b.style.cssText = "background:#7f1d1d;color:#fff;padding:12px;text-align:center;font-weight:600";
      b.textContent = flags.aviso || "Modo de emergencia ativo.";
      document.body.prepend(b);
    }
    const map = { downloads: "a[href*='releases/download'],[data-flag='downloads']",
      registos: "[data-flag='registos']", mensagens: "[data-flag='mensagens']",
      comunidade: "[data-flag='comunidade']", loja: "[data-flag='loja']" };
    for (const [k, sel] of Object.entries(map)) {
      if (flags[k] === false) document.querySelectorAll(sel).forEach((el) => {
        el.setAttribute("aria-disabled", "true"); el.style.opacity = ".45";
        el.addEventListener("click", (e) => e.preventDefault());
      });
    }
  } catch (e) { console.warn("flags indisponiveis", e); }
}
if (typeof document !== "undefined") init();
