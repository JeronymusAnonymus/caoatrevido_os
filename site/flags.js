// Feature flags + modo emergencia (27.12.60): leitura publica de
// systemFlags/current; banner honesto e botoes desligados quando
// o Miguel congela funcoes. Falha de leitura = tudo ligado (nunca
// bloquear o site por erro nosso), com aviso na consola.
import { normalizeFlags } from "./painel-dono-core.js";
// Manutencao (fix 31 dez): script no <head> de todas as paginas
// publicas; esconde o corpo ate confirmar (max 2,5s, falha = mostra,
// nunca bloquear por erro nosso). App/painel/admin isentos p/ o Miguel.
const __path = location.pathname;
const __exempt = __path.includes("/app/") || __path.includes("painel-dono")
  || __path.includes("admin");
let __gate = null;
if (!__exempt && typeof document !== "undefined") {
  __gate = document.createElement("style");
  __gate.textContent = "body{visibility:hidden!important}";
  document.head.append(__gate);
  setTimeout(() => { __gate?.remove(); __gate = null; }, 2500);
}
function __reveal() { __gate?.remove(); __gate = null; }
async function init() {
  try {
    const [{ initializeApp, getApps }, fs, { default: cfg }] = await Promise.all([
      import("https://www.gstatic.com/firebasejs/10.12.0/firebase-app.js"),
      import("https://www.gstatic.com/firebasejs/10.12.0/firebase-firestore.js"),
      import("./firebase-config.js"),
    ]);
    const app = getApps().length ? getApps()[0] : initializeApp(cfg);
    const snap = await fs.getDocFromServer(fs.doc(fs.getFirestore(app), "systemFlags", "current"));
    const flags = normalizeFlags(snap.exists() ? snap.data() : null);
    window.__caoFlags = flags;
    // Modo manutencao (27.12.68): site proprio fechado pelo Miguel
    // com pagina honesta e reversivel. App (/app/), painel e admin
    // ficam acessiveis para ele desligar. Nunca terceiros.
    if ((flags.sites?.caos || flags.manutencao) && !__exempt) {
      const o = document.createElement("div");
      o.setAttribute("role", "alert");
      o.style.cssText = "position:fixed;inset:0;z-index:99999;background:#0b1020;color:#fff;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:12px;text-align:center;padding:24px;font-family:system-ui";
      const h = document.createElement("h1"); h.textContent = "C_A OS em manutencao";
      const p = document.createElement("p");
      p.textContent = flags.aviso || "Estamos a fazer manutencao. Voltamos ja.";
      const a = document.createElement("a");
      a.href = "app/"; a.textContent = "Sou o Miguel — abrir a app (ADMIN)";
      a.style.color = "#7dd3fc";
      o.append(h, p, a);
      document.body.replaceChildren(o); // substitui o conteudo, nao tapa
      document.title = "C_A OS em manutencao";
      __reveal();
      return;
    }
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
    __reveal();
  } catch (e) { __reveal(); console.warn("flags indisponiveis", e); }
}
if (typeof document !== "undefined") init();
