// Perfil + pontos logo ao entrar no site do C_A OS.
// O chip do cabecalho aparece sempre: sem sessao mostra "Entrar · Pontos";
// com sessao mostra o nome/@nick do perfil e os pontos Pixlet da conta
// ligada (users/{uid}/linkedAccounts/pixlet), confirmados no Firestore.
// Primeiro pinta da cache local (instantaneo), depois confirma na conta.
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

function mostrar(nome, pontos) {
  if (!chip || !nomeEl || !pontosEl) return;
  if (nome) {
    nomeEl.textContent = "👤 " + nome;
    chip.href = "conta.html";
    chip.title = "A tua conta C_A OS";
  }
  if (pontos !== null && pontos !== undefined) {
    pontosEl.textContent = "⭐ " + pontos + " pontos";
    chip.title =
      "Pontos Pixlet da tua conta ligada. Carrega para abrir a conta.";
  }
}

try {
  const cache = JSON.parse(localStorage.caPerfilPontos || "null");
  if (cache) mostrar(cache.nome, cache.pontos);
} catch (e) {
  /* cache ilegivel: o chip fica com Entrar/Pontos */
}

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
    if (nomeEl) nomeEl.textContent = "👤 Entrar";
    if (pontosEl) pontosEl.textContent = "⭐ Pontos";
    return;
  }
  let nome = user.displayName || (user.email || "").split("@")[0];
  let pontos = null;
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
    if (pixlet.exists()) {
      const d = pixlet.data();
      if (typeof d.points === "number") pontos = d.points;
    }
  } catch (e) {}
  mostrar(nome, pontos);
  try {
    localStorage.setItem(
      "caPerfilPontos",
      JSON.stringify({ nome, pontos })
    );
  } catch (e) {}
});
