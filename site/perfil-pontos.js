// Perfil + pontos logo ao entrar no site do C_A OS.
// O chip do cabecalho aparece sempre: sem sessao mostra
// "Entrar · Pontos" ("Sign in · Points" em ingles); com sessao
// mostra o nome/@nick do perfil e os pontos Pixlet da conta
// ligada (users/{uid}/linkedAccounts/pixlet), confirmados no
// Firestore. Sem conta Pixlet ligada, o chip diz para a ligar em
// vez de fingir pontos; se a leitura falhar, o estado fica
// desconhecido e o chip nao inventa um numero.
// Primeiro pinta da cache local (instantaneo), depois confirma
// na conta. O idioma segue a escolha PT/EN do site (cao-lang.js:
// escolha manual > locale do navegador, pt* = PT, resto = EN).
import { getApp, initializeApp } from "https://www.gstatic.com/firebasejs/10.12.0/firebase-app.js";
import {
  getAuth,
  onAuthStateChanged,
} from "https://www.gstatic.com/firebasejs/10.12.0/firebase-auth.js";
import {
  doc,
  getDoc,
  getFirestore,
} from "https://www.gstatic.com/firebasejs/10.12.0/firebase-firestore.js";
import firebaseConfig from "./firebase-config.js";

const chip = document.getElementById("perfil-pontos");
const nomeEl = document.getElementById("perfil-nome");
const pontosEl = document.getElementById("perfil-pontos-valor");

const TEXTOS = {
  pt: {
    entrar: "Entrar",
    pontos: "Pontos",
    pontosValor: (pontos) => pontos + " pontos",
    ligarPixlet: "Ligar Pixlet",
    tituloConta: "A tua conta C_A OS — uma conta Pixel para o ecossistema",
    tituloPontos:
      "Pontos Pixlet da tua conta ligada. Carrega para abrir a conta.",
    tituloLigar:
      "Ainda não ligaste a conta Pixlet. Carrega para a ligar na conta e veres os pontos e o Premium.",
  },
  en: {
    entrar: "Sign in",
    pontos: "Points",
    pontosValor: (pontos) => pontos + " points",
    ligarPixlet: "Link Pixlet",
    tituloConta: "Your C_A OS account — one Pixel account for the ecosystem",
    tituloPontos:
      "Pixlet points from your linked account. Click to open your account.",
    tituloLigar:
      "You have not linked your Pixlet account yet. Click to link it in your account and see your points and Premium.",
  },
};

function idioma() {
  if (window.CAO_LANG === "en" || window.CAO_LANG === "pt") {
    return window.CAO_LANG;
  }
  try {
    const guardado = localStorage.getItem("cao-app-language");
    if (guardado === "en" || guardado === "pt") return guardado;
  } catch (e) {}
  const locale = (navigator.language || "").toLowerCase();
  return locale.startsWith("pt") ? "pt" : "en";
}

// estado: { nome, pontos, ligado } — ligado true = conta Pixlet
// ligada e confirmada; false = confirmado que nao esta ligada;
// null = ainda nao confirmado (cache antiga ou leitura falhou).
let estado = null;

function mostrar() {
  if (!chip || !nomeEl || !pontosEl) return;
  const t = TEXTOS[idioma()];
  if (!estado || !estado.nome) {
    nomeEl.textContent = "👤 " + t.entrar;
    pontosEl.textContent = "⭐ " + t.pontos;
    chip.title = t.tituloConta;
    return;
  }
  nomeEl.textContent = "👤 " + estado.nome;
  chip.href = "conta.html";
  if (estado.ligado === true &&
      estado.pontos !== null && estado.pontos !== undefined) {
    pontosEl.textContent = "⭐ " + t.pontosValor(estado.pontos);
    chip.title = t.tituloPontos;
  } else if (estado.ligado === false) {
    pontosEl.textContent = "⭐ " + t.ligarPixlet;
    chip.href = "conta.html#link-pixlet";
    chip.title = t.tituloLigar;
  } else {
    pontosEl.textContent = "⭐ " + t.pontos;
    chip.title = t.tituloConta;
  }
}

try {
  const cache = JSON.parse(localStorage.caPerfilPontos || "null");
  if (cache && cache.nome) {
    estado = {
      nome: cache.nome,
      pontos: cache.pontos ?? null,
      ligado: typeof cache.ligado === "boolean" ? cache.ligado : null,
    };
  }
} catch (e) {
  /* cache ilegivel: o chip fica com Entrar/Pontos */
}
mostrar();
document.addEventListener("cao-language", () => mostrar());

// Mesma app predefinida do app.js: so assim a sessao guardada e a mesma.
let app;
try {
  app = getApp();
} catch (e) {
  app = initializeApp(firebaseConfig);
}
const auth = getAuth(app);
const db = getFirestore(app);

onAuthStateChanged(auth, async (user) => {
  if (!user) {
    try {
      localStorage.removeItem("caPerfilPontos");
    } catch (e) {}
    estado = null;
    mostrar();
    return;
  }
  let nome = user.displayName || (user.email || "").split("@")[0];
  let pontos = null;
  let ligado = null;
  try {
    const perfil = await getDoc(doc(db, "users", user.uid, "profile", "main"));
    if (perfil.exists()) {
      const d = perfil.data();
      if (d.nick) nome = "@" + d.nick;
      else if (d.displayName) nome = d.displayName;
    }
  } catch (e) {}
  try {
    const pixlet = await getDoc(
      doc(db, "users", user.uid, "linkedAccounts", "pixlet")
    );
    ligado = pixlet.exists();
    if (ligado) {
      const d = pixlet.data();
      if (typeof d.points === "number") pontos = d.points;
    }
  } catch (e) {
    ligado = null; // desconhecido: nao fingir "nao ligado"
  }
  estado = { nome, pontos, ligado };
  mostrar();
  try {
    localStorage.setItem("caPerfilPontos", JSON.stringify(estado));
  } catch (e) {}
});
