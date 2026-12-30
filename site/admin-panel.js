// Painel de administração legítimo: só a conta admin (Miguel),
// com a sessão Firebase já iniciada e o 2FA do site. Gera
// ficheiros .txt de workflows GitHub e mostra as regras
// Firebase atuais para copiar — colar continua a ser feito
// pelo Miguel nas contas dele (GitHub/Firebase Console).
// Sem backdoor, sem credenciais pedidas nem guardadas.
import { getApp, getApps, initializeApp } from "https://www.gstatic.com/firebasejs/10.12.0/firebase-app.js";
import { getAuth, onAuthStateChanged } from "https://www.gstatic.com/firebasejs/10.12.0/firebase-auth.js";
import {
  getFirestore, doc, getDoc, setDoc, deleteDoc, serverTimestamp,
} from "https://www.gstatic.com/firebasejs/10.12.0/firebase-firestore.js";
import firebaseConfig from "./firebase-config.js";
import { ADMIN_UID } from "./admin-terminal.js";

const app = getApps().length ? getApp() : initializeApp(firebaseConfig);
const auth = getAuth(app);
const $ = (id) => document.getElementById(id);

const WORKFLOWS = {
  "iso.yml": `name: Construir ISO do C_A OS
on:
  workflow_dispatch:
  push:
    tags: ["v*"]
permissions:
  contents: write
jobs:
  iso:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@v4
      - name: Ferramentas
        run: |
          sudo grep -rlE 'packages\\.microsoft\\.com|azure-cli' /etc/apt/sources.list.d/ 2>/dev/null | xargs -r sudo rm -f
          sudo apt-get update
          sudo apt-get install -y debootstrap squashfs-tools grub-pc-bin grub-efi-amd64-bin xorriso mtools
          sudo rm -f /etc/resolv.conf
          printf 'nameserver 1.1.1.1\\nnameserver 8.8.8.8\\n' | sudo tee /etc/resolv.conf
      - name: Construir ISO
        run: |
          cd os-image
          sudo env BUILD_DIR=/opt/cao-build bash ./build.sh
          sha256sum out/cao-os-0.1-amd64.iso | sudo tee out/SHA256SUMS.txt
      - uses: actions/upload-artifact@v4
        with:
          name: cao-os-iso
          path: |
            os-image/out/cao-os-0.1-amd64.iso
            os-image/out/SHA256SUMS.txt
          retention-days: 30
      - name: Publicar na Release (direto)
        uses: softprops/action-gh-release@v3
        with:
          tag_name: \${{ github.ref_type == 'tag' && github.ref_name || 'iso-latest' }}
          name: C_A OS ISO
          fail_on_unmatched_files: true
          files: |
            os-image/out/cao-os-0.1-amd64.iso
            os-image/out/SHA256SUMS.txt
`,
  "testes.yml": `name: Testes
on: [push, workflow_dispatch]
jobs:
  testes:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: pip install Pillow cryptography
      - name: Suite + audit
        working-directory: cao_atrevido_os
        run: |
          python -m unittest discover -s tests
          python -m caoatrevido_os.security_audit
`,
  "autobuild-trigger.yml": `name: AutoBuild
on:
  workflow_dispatch:
  schedule:
    - cron: "0 6 * * *"
  push:
    paths: ["autobuild/idea.txt"]
permissions:
  contents: write
jobs:
  autobuild:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@v4
      - name: Ideia
        run: cat autobuild/idea.txt || echo "sem ideia"
      - name: Gate (testes + audit)
        working-directory: cao_atrevido_os
        run: |
          pip install Pillow cryptography
          python -m unittest discover -s tests
          python -m caoatrevido_os.security_audit
`,
};

let currentText = "";
let currentName = "ficheiro.txt";

function show(name, text) {
  currentName = name;
  currentText = text;
  const box = $("admin-panel-text");
  if (box) box.value = text;
  const status = $("admin-panel-status");
  if (status) status.textContent = `${name} — ${text.split("\n").length} linhas. Copia ou descarrega e cola na tua conta.`;
}

async function loadRules(file, label) {
  try {
    const response = await fetch(file, { cache: "no-store" });
    if (!response.ok) throw new Error(String(response.status));
    const text = await response.text();
    show(label, text);
    renderParts(text, label);
  } catch (error) {
    const status = $("admin-panel-status");
    if (status) status.textContent = `Não consegui ler ${file} (${error.message}).`;
  }
}

// Cargo Designer/Aconselhador: atribuir/revogar por @nick.
// Resolve nicks/{nick} -> uid e escreve roles/{uid} (as regras
// exigem grantedBy = admin; sem regras novas, erro visível).
async function resolveNick() {
  const input = $("admin-role-nick");
  const nick = (input?.value || "").trim().replace(/^@/, "").toLowerCase();
  if (!/^[a-z0-9_]{3,20}$/.test(nick)) {
    throw new Error("Escreve um @nick válido (letras, números, _).");
  }
  const db = getFirestore(app);
  const snap = await getDoc(doc(db, "nicks", nick));
  if (!snap.exists() || !snap.data().uid) {
    throw new Error(`@${nick} não tem conta C_A com esse @nick. ` +
      "Ele cria a conta, escolhe o @nick, e tentas outra vez.");
  }
  return { db, nick, uid: snap.data().uid };
}

function wireRole() {
  const status = $("admin-role-status");
  const run = async (action) => {
    try {
      const { db, nick, uid } = await resolveNick();
      if (action === "show") {
        const snap = await getDoc(doc(db, "roles", uid));
        status.textContent = snap.exists() && snap.data().active
          ? `@${nick} tem o cargo Designer/Aconselhador ativo.`
          : `@${nick} não tem o cargo Designer/Aconselhador.`;
      } else if (action === "grant") {
        await setDoc(doc(db, "roles", uid), {
          role: "designer-advisor", active: true,
          grantedBy: ADMIN_UID, grantedAt: serverTimestamp(),
        });
        status.textContent =
          `Cargo Designer/Aconselhador atribuído a @${nick}. ` +
          "Ele reabre a app e vê o separador Designer.";
      } else {
        await deleteDoc(doc(db, "roles", uid));
        status.textContent =
          `Cargo revogado a @${nick}. A área de designer fecha ` +
          "na próxima abertura da app.";
      }
    } catch (error) {
      status.textContent = "Erro: " + (error.message || error) +
        " (se for permissão, cola primeiro as regras novas.)";
    }
  };
  $("admin-role-show")?.addEventListener("click", () => void run("show"));
  $("admin-role-grant")?.addEventListener("click", () => void run("grant"));
  $("admin-role-revoke")?.addEventListener("click", () => void run("revoke"));
}

function wire() {
  wireRole();
  document.querySelectorAll("[data-workflow]").forEach((button) => {
    button.addEventListener("click", () => {
      const name = button.dataset.workflow;
      if (WORKFLOWS[name]) show(name, WORKFLOWS[name]);
    });
  });
  const firestore = $("admin-panel-firestore");
  if (firestore) firestore.addEventListener("click", () => loadRules("firestore.rules", "firestore.rules.txt"));
  const rtdb = $("admin-panel-rtdb");
  if (rtdb) rtdb.addEventListener("click", () => loadRules("realtime-database.rules.json", "realtime-database.rules.txt"));
  const copy = $("admin-panel-copy");
  if (copy) copy.addEventListener("click", async () => {
    const box = $("admin-panel-text");
    if (!box || !currentText) return;
    try { await navigator.clipboard.writeText(currentText); }
    catch (error) { box.select(); document.execCommand("copy"); }
    const status = $("admin-panel-status");
    if (status) status.textContent = `${currentName} copiado.`;
  });
  const download = $("admin-panel-download");
  if (download) download.addEventListener("click", () => {
    if (!currentText) return;
    const url = URL.createObjectURL(new Blob([currentText], { type: "text/plain" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = currentName.endsWith(".txt") ? currentName : `${currentName}.txt`;
    link.click();
    URL.revokeObjectURL(url);
  });
}


// ---- Batch E: regras repo vs publicado (manifest + hash + partes) ----
async function sha256Hex(text) {
  const digest = await crypto.subtle.digest(
    "SHA-256", new TextEncoder().encode(text));
  return [...new Uint8Array(digest)]
    .map((b) => b.toString(16).padStart(2, "0")).join("");
}

// Partes seguras para o telemóvel: no máximo ~9 500 caracteres
// cada (o telemóvel corta cópias com ~20 000; 300 linhas de regras
// passavam disso). Corte em fins de linha; juntar por ordem
// reconstrói o ficheiro exato (regras/dividir_regras.py prova-o).
function splitParts(text, maxChars = 9500) {
  const parts = [];
  let current = "";
  for (const line of text.split("\n")) {
    const piece = current ? "\n" + line : line;
    if (current && current.length + piece.length > maxChars) {
      parts.push(current);
      current = line;
    } else {
      current += piece;
    }
  }
  if (current) parts.push(current);
  return parts;
}

function renderParts(text, name) {
  const holder = $("admin-regras-partes");
  if (!holder) return;
  holder.textContent = "";
  const chunks = splitParts(text);
  const total = chunks.length;
  chunks.forEach((chunk, i) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "button";
    button.textContent = `Copiar parte ${i + 1}/${total} (${chunk.length} caracteres)`;
    button.addEventListener("click", async () => {
      try { await navigator.clipboard.writeText(chunk); }
      catch (error) { show(name, chunk); }
      const status = $("admin-panel-status");
      if (status) status.textContent =
        `${name}: parte ${i + 1}/${total} copiada. Cola por ordem na Console (apaga o editor antes da parte 1; publica só depois da última).`;
    });
    holder.append(button, document.createTextNode(" "));
  });
}

async function loadRulesInfo() {
  const info = $("admin-regras-info");
  if (!info) return;
  try {
    const manifest = await (await fetch("regras-manifest.json",
      { cache: "no-store" })).json();
    const rows = [];
    for (const [key, file] of [["firestore", "firestore.rules"],
                               ["rtdb", "realtime-database.rules.json"]]) {
      const text = await (await fetch(file, { cache: "no-store" })).text();
      const hash = await sha256Hex(text);
      const pub = manifest.published[key];
      const same = hash === pub.sha256;
      const label = key === "firestore" ? "Firestore" : "RTDB";
      rows.push(`${label}: repo ${text.split("\n").length - 1} linhas · ` +
        `sha256 ${hash.slice(0, 12)}… · ` +
        (same ? `igual ao publicado (${pub.lines} linhas, ${pub.publishedAt}) ✓`
              : `DIFERENTE do publicado (${pub.lines} linhas, ${pub.publishedAt}) — ` +
                `repo por publicar: workflow (modo publicar + a tua aprovação) ` +
                `ou colar em partes na Console`));
    }
    if (manifest.automationStatus) {
      rows.push(`Automação: ${manifest.automationStatus}`);
    }
    if (manifest.safeOrder) rows.push(`Ordem segura: ${manifest.safeOrder}`);
    info.textContent = rows.join("  |  ");
  } catch (error) {
    info.textContent = `Não consegui ler o manifest das regras (${error.message}).`;
  }
}

function wireRules() {
  const workflow = $("admin-regras-workflow");
  if (workflow) workflow.addEventListener("click", () =>
    loadRules("firebase-rules-workflow.txt", "firebase-rules-workflow.txt"));
  const compare = $("admin-regras-comparar");
  if (compare) compare.addEventListener("click", () => {
    const pasted = ($("admin-regras-colado") || {}).value || "";
    const out = $("admin-regras-diff");
    if (!currentText) {
      out.textContent = "Escolhe primeiro Firestore ou RTDB acima.";
      return;
    }
    if (!pasted.trim()) {
      out.textContent = "Cola primeiro o texto atual da Console.";
      return;
    }
    const repo = new Set(currentText.split("\n").map((l) => l.trim()));
    const live = new Set(pasted.split("\n").map((l) => l.trim()));
    const added = [...repo].filter((l) => l && !live.has(l)).length;
    const removed = [...live].filter((l) => l && !repo.has(l)).length;
    out.textContent = added === 0 && removed === 0
      ? "Igual ao repo ✓ (linhas únicas comparadas)."
      : `Repo tem ${added} linha(s) que a Console não tem; Console tem ${removed} que o repo não tem.`;
  });
  loadRulesInfo();
}

// Gate admin verificado no ciclo de autenticação: o painel só é
// ligado (botões + leitura do manifest) quando a sessão é a conta
// admin; ao sair, esconde e limpa o conteúdo mostrado. Sem sessão
// admin, nada disto corre — e mesmo com sessão, publicar continua
// a ser colar/aprovar nas contas do Miguel (sem backdoor).
let panelWired = false;
function updatePanelVisibility(user) {
  const panel = $("admin-panel");
  if (!panel) return;
  const isAdmin = Boolean(user && user.uid === ADMIN_UID);
  panel.hidden = !isAdmin;
  if (isAdmin && !panelWired) {
    panelWired = true;
    wire();
    wireRules();
  }
  if (!isAdmin) {
    currentText = "";
    const box = $("admin-panel-text");
    if (box) box.value = "";
    const parts = $("admin-regras-partes");
    if (parts) parts.textContent = "";
  }
}

if ($("admin-panel")) {
  onAuthStateChanged(auth, updatePanelVisibility);
}
