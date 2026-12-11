// C_A Shield website: account, devices and security status for C_A OS.
// Firebase Web SDK v10+ via the official CDN (Auth + Firestore only).
// The Firebase project config lives in ./firebase-config.js, which is
// committed: its values are public web-app identifiers already published
// in firebase_config.json at the repo root (security is enforced by Auth
// + Firestore rules, not by hiding them), and Netlify needs the file in
// the repo to deploy the site.
// This site never shows, stores or logs passwords.
import { initializeApp } from "https://www.gstatic.com/firebasejs/10.12.0/firebase-app.js";
import {
  EmailAuthProvider,
  createUserWithEmailAndPassword,
  getAuth,
  onAuthStateChanged,
  reauthenticateWithCredential,
  signInWithEmailAndPassword,
  signOut,
  updatePassword,
} from "https://www.gstatic.com/firebasejs/10.12.0/firebase-auth.js";
import {
  collection,
  deleteDoc,
  doc,
  getFirestore,
  onSnapshot,
  updateDoc,
} from "https://www.gstatic.com/firebasejs/10.12.0/firebase-firestore.js";
import firebaseConfig from "./firebase-config.js";

const MIN_PASSWORD_LENGTH = 12;

const app = initializeApp(firebaseConfig);
const auth = getAuth(app);
const db = getFirestore(app);

const $ = (id) => document.getElementById(id);
const authSection = $("auth-section");
const appSection = $("app");
const statusEl = $("app-status");
const authErrorEl = $("auth-error");

let currentUser = null;
let devices = [];
let unsubscribeDevices = null;

function showError(element, message) {
  element.textContent = message;
  element.hidden = false;
}

function clearError(element) {
  element.textContent = "";
  element.hidden = true;
}

function formatDate(value) {
  if (!value) return "—";
  const date = value instanceof Date ? value : new Date(value);
  return Number.isNaN(date.getTime()) ? "—" : date.toLocaleString();
}

function deviceLastSeen(device) {
  const lastSeen = device.lastSeen;
  if (!lastSeen) return "—";
  if (typeof lastSeen.toDate === "function") return formatDate(lastSeen.toDate());
  return formatDate(lastSeen);
}

function switchTab(name) {
  for (const button of document.querySelectorAll(".tab-button")) {
    button.classList.toggle("active", button.dataset.tab === name);
  }
  for (const section of document.querySelectorAll(".tab")) {
    section.hidden = section.id !== `tab-${name}`;
  }
}

function renderAccount(user) {
  $("account-email").textContent = user.email || "—";
  $("account-uid").textContent = user.uid;
  $("account-created").textContent = formatDate(user.metadata.creationTime);
  $("account-last-signin").textContent = formatDate(user.metadata.lastSignInTime);
}

function renderDevices() {
  const list = $("devices-list");
  list.innerHTML = "";
  $("devices-empty").hidden = devices.length !== 0;
  for (const device of devices) {
    const item = document.createElement("li");
    item.className = "device" + (device.revoked ? " revoked" : "");

    const name = document.createElement("strong");
    name.textContent = device.name || device.id;
    item.appendChild(name);

    const details = document.createElement("p");
    details.textContent =
      `Última atividade: ${deviceLastSeen(device)} · ` +
      `Ativado: ${device.activated ? "sim" : "não"} · ` +
      `Versão do SO: ${device.osVersion || "—"}` +
      (device.revoked ? " · REVOGADO" : "");
    item.appendChild(details);

    const renameInput = document.createElement("input");
    renameInput.type = "text";
    renameInput.value = device.name || "";
    renameInput.setAttribute("aria-label", "Nome do dispositivo");
    item.appendChild(renameInput);

    const renameButton = document.createElement("button");
    renameButton.type = "button";
    renameButton.textContent = "Renomear";
    renameButton.addEventListener("click", async () => {
      const newName = renameInput.value.trim();
      if (!newName) return;
      try {
        await updateDoc(device.ref, { name: newName });
      } catch (error) {
        showError($("devices-error"), `Não foi possível renomear: ${error.message}`);
      }
    });
    item.appendChild(renameButton);

    const revokeButton = document.createElement("button");
    revokeButton.type = "button";
    revokeButton.textContent = device.revoked ? "Des-revogar" : "Revogar";
    revokeButton.addEventListener("click", async () => {
      try {
        await updateDoc(device.ref, { revoked: !device.revoked });
      } catch (error) {
        showError($("devices-error"), `Não foi possível mudar a revogação: ${error.message}`);
      }
    });
    item.appendChild(revokeButton);

    const removeButton = document.createElement("button");
    removeButton.type = "button";
    removeButton.textContent = "Remover";
    removeButton.addEventListener("click", async () => {
      if (!window.confirm(`Remover o dispositivo "${device.name || device.id}"?`)) return;
      try {
        await deleteDoc(device.ref);
      } catch (error) {
        showError($("devices-error"), `Não foi possível remover: ${error.message}`);
      }
    });
    item.appendChild(removeButton);

    list.appendChild(item);
  }
  renderShield();
}

function renderShield() {
  const revoked = devices.filter((device) => device.revoked);
  $("shield-bound").textContent = devices.length > 0 ? "sim" : "não";
  $("shield-count").textContent = String(devices.length);
  $("shield-revoked").textContent = String(revoked.length);
  $("shield-summary").textContent =
    devices.length === 0
      ? "Nenhum dispositivo associado a esta conta. Entra no C_A OS para registar um."
      : revoked.length > 0
        ? `${revoked.length} dispositivo(s) revogado(s): não conseguem iniciar sessão no C_A OS até serem des-revogados.`
        : "Todos os dispositivos associados podem iniciar sessão.";
  const list = $("shield-revoked-list");
  list.innerHTML = "";
  for (const device of revoked) {
    const item = document.createElement("li");
    item.textContent = device.name || device.id;
    list.appendChild(item);
  }
}

function watchDevices(user) {
  if (unsubscribeDevices) unsubscribeDevices();
  const devicesRef = collection(db, "users", user.uid, "devices");
  unsubscribeDevices = onSnapshot(
    devicesRef,
    (snapshot) => {
      clearError($("devices-error"));
      devices = snapshot.docs.map((docSnapshot) => ({
        id: docSnapshot.id,
        ref: docSnapshot.ref,
        ...docSnapshot.data(),
      }));
      renderDevices();
    },
    (error) => {
      showError($("devices-error"), `Não foi possível ler os dispositivos: ${error.message}`);
    },
  );
}

$("signin-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  clearError(authErrorEl);
  try {
    await signInWithEmailAndPassword(
      auth,
      $("signin-email").value.trim(),
      $("signin-password").value,
    );
  } catch (error) {
    showError(authErrorEl, `Início de sessão falhou: ${error.message}`);
  }
});

$("signup-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  clearError(authErrorEl);
  const password = $("signup-password").value;
  if (password.length < MIN_PASSWORD_LENGTH) {
    showError(authErrorEl, `A palavra-passe precisa de ter pelo menos ${MIN_PASSWORD_LENGTH} caracteres.`);
    return;
  }
  if (password !== $("signup-password-confirm").value) {
    showError(authErrorEl, "As palavras-passe não coincidem.");
    return;
  }
  try {
    await createUserWithEmailAndPassword(auth, $("signup-email").value.trim(), password);
  } catch (error) {
    showError(authErrorEl, `Criação de conta falhou: ${error.message}`);
  }
});

$("password-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const messageEl = $("password-message");
  const newPassword = $("password-new").value;
  if (newPassword.length < MIN_PASSWORD_LENGTH) {
    messageEl.textContent = `A nova palavra-passe precisa de ter pelo menos ${MIN_PASSWORD_LENGTH} caracteres.`;
    return;
  }
  if (newPassword !== $("password-new-confirm").value) {
    messageEl.textContent = "As palavras-passe não coincidem.";
    return;
  }
  try {
    const credential = EmailAuthProvider.credential(
      currentUser.email,
      $("password-current").value,
    );
    await reauthenticateWithCredential(currentUser, credential);
    await updatePassword(currentUser, newPassword);
    messageEl.textContent = "Palavra-passe alterada.";
    event.target.reset();
  } catch (error) {
    messageEl.textContent = `Não foi possível mudar a palavra-passe: ${error.message}`;
  }
});

$("signout-button").addEventListener("click", async () => {
  await signOut(auth);
});

for (const button of document.querySelectorAll(".tab-button")) {
  button.addEventListener("click", () => switchTab(button.dataset.tab));
}

onAuthStateChanged(auth, (user) => {
  currentUser = user;
  authSection.hidden = Boolean(user);
  appSection.hidden = !user;
  if (!user) {
    if (unsubscribeDevices) unsubscribeDevices();
    unsubscribeDevices = null;
    devices = [];
    statusEl.textContent = "";
    return;
  }
  renderAccount(user);
  watchDevices(user);
  statusEl.textContent = `Sessão iniciada como ${user.email}.`;
});
