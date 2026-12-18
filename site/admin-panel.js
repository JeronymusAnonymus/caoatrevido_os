// Painel de administração legítimo: só a conta admin (Miguel),
// com a sessão Firebase já iniciada e o 2FA do site. Gera
// ficheiros .txt de workflows GitHub e mostra as regras
// Firebase atuais para copiar — colar continua a ser feito
// pelo Miguel nas contas dele (GitHub/Firebase Console).
// Sem backdoor, sem credenciais pedidas nem guardadas.
import { getApp, getApps, initializeApp } from "https://www.gstatic.com/firebasejs/10.12.0/firebase-app.js";
import { getAuth, onAuthStateChanged } from "https://www.gstatic.com/firebasejs/10.12.0/firebase-auth.js";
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
    show(label, await response.text());
  } catch (error) {
    const status = $("admin-panel-status");
    if (status) status.textContent = `Não consegui ler ${file} (${error.message}).`;
  }
}

function wire() {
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

const panel = $("admin-panel");
if (panel) {
  wire();
  onAuthStateChanged(auth, (user) => {
    panel.hidden = !(user && user.uid === ADMIN_UID);
  });
}
