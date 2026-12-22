// C_A OS Installer — Windows/macOS/Linux single binary, no dependencies.
// UI local (127.0.0.1) Liquid Glass: descarregar ISO → verificar → pen USB → dual boot.
import { platform } from "node:os";
import {
  CONFIRM_WORD, DUAL_BOOT_GUIDE, ISO_URL, checkWriteSafety, defaultIsoPath,
  downloadIso, expectedDigest, isoInfo, listDrives, sha256File, writeIsoToDrive,
} from "./core.ts";

export const VERSION = "1.0.0";
let state = { step: "pronto", pct: 0, msg: "", busy: false };

const UI = `<!doctype html><html lang="pt"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Instalar C_A OS</title>
<style>body{margin:0;font-family:system-ui;background:linear-gradient(135deg,#0b1020,#3b1d5e 55%,#b34700);color:#fff;min-height:100vh}
main{max-width:820px;margin:auto;padding:28px}.glass{background:rgba(255,255,255,.13);backdrop-filter:blur(22px) saturate(1.6);
border:1px solid rgba(255,255,255,.35);border-radius:26px;padding:24px;margin:16px 0;box-shadow:inset 0 1px 0 rgba(255,255,255,.5)}
button{background:rgba(255,255,255,.22);color:#fff;border:1px solid rgba(255,255,255,.45);border-radius:999px;
padding:12px 22px;font-size:16px;cursor:pointer}button:hover{background:rgba(255,255,255,.35)}button:disabled{opacity:.45}
.big{font-size:20px;padding:16px 34px;background:#f97316}select,input{font-size:16px;padding:10px;border-radius:12px;width:100%;margin:8px 0}
.bar{height:14px;background:rgba(0,0,0,.35);border-radius:999px;overflow:hidden}.bar i{display:block;height:100%;background:#f97316;width:0;transition:width .3s}
pre{white-space:pre-wrap;line-height:1.5}.warn{color:#ffd166}</style></head><body><main>
<h1>💿 Instalar C_A OS</h1><p>Windows · Mac Intel · Linux — descarrega a ISO oficial, verifica e cria a pen de arranque.</p>
<section class="glass"><h2>1 · ISO</h2><p id="iso">A verificar…</p>
<button id="dl">⬇ Descarregar ISO</button> <button id="verify">🔎 Verificar SHA-256</button>
<div class="bar"><i id="bar"></i></div><p id="msg"></p></section>
<section class="glass"><h2>2 · Pen USB</h2><p class="warn">⚠️ A pen escolhida é APAGADA por completo. Só pens removíveis; o disco do sistema nunca é tocado.</p>
<button id="refresh">↻ Procurar pens</button><select id="drives"></select>
<label>Escreve ${CONFIRM_WORD} para confirmar: <input id="confirm" autocomplete="off"></label>
<button id="write" class="big">✍️ Criar pen de arranque</button></section>
<section class="glass"><h2>3 · Dual boot</h2><pre>${DUAL_BOOT_GUIDE}</pre></section>
<script>
const $=id=>document.getElementById(id);
async function api(p,m="GET",b){const r=await fetch(p,{method:m,headers:{"content-type":"application/json"},body:b?JSON.stringify(b):undefined});return r.json()}
async function refresh(){const s=await api("/api/state");$("iso").textContent=s.iso.bytes?("ISO pronta: "+(s.iso.bytes/1e9).toFixed(2)+" GB em "+s.iso.path):"ISO ainda não descarregada.";
$("bar").style.width=s.pct+"%";$("msg").textContent=s.msg;document.querySelectorAll("button").forEach(b=>b.disabled=s.busy)}
async function drives(){const d=await api("/api/drives");$("drives").innerHTML=d.drives.map((x,i)=>'<option value="'+i+'">'+x.label+" — "+(x.sizeBytes/1e9).toFixed(1)+" GB"+(x.removable?"":" (não removível)")+"</option>").join("")||"<option>Sem pens encontradas</option>";window._d=d.drives}
$("dl").onclick=async()=>{await api("/api/download","POST",{})};$("verify").onclick=async()=>{await api("/api/verify","POST",{})};
$("refresh").onclick=drives;$("write").onclick=async()=>{const d=window._d?.[$("drives").value];if(!d)return alert("Escolhe uma pen.");
if(!confirm("Apagar TODA a pen "+d.label+"?"))return;await api("/api/write","POST",{drive:d,confirm:$("confirm").value})};
refresh();drives();setInterval(refresh,700);
</script></main></body></html>`;

async function job(fn: () => Promise<string>) {
  if (state.busy) return;
  state = { ...state, busy: true, pct: 0, msg: "A trabalhar…" };
  try { state.msg = await fn(); state.pct = 100; }
  catch (e: any) { state.msg = "❌ " + (e?.message ?? e); }
  state.busy = false;
}

export function startServer(port = 0) {
  return Bun.serve({
    hostname: "127.0.0.1", port,
    async fetch(req) {
      const url = new URL(req.url);
      if (url.pathname === "/") return new Response(UI, { headers: { "content-type": "text/html; charset=utf-8" } });
      if (url.pathname === "/api/state") return Response.json({ ...state, iso: isoInfo(), version: VERSION });
      if (url.pathname === "/api/drives") return Response.json({ drives: await listDrives().catch(() => []) });
      if (req.method === "POST" && url.pathname === "/api/download") {
        job(async () => {
          const dest = defaultIsoPath();
          const { bytes } = await downloadIso(dest, (pct) => { state.pct = pct; state.msg = `A descarregar… ${pct}%`; });
          return `✅ ISO descarregada (${(bytes / 1e9).toFixed(2)} GB). Agora verifica o SHA-256.`;
        });
        return Response.json({ ok: true });
      }
      if (req.method === "POST" && url.pathname === "/api/verify") {
        job(async () => {
          const iso = isoInfo();
          if (!iso.bytes) throw new Error("Descarrega a ISO primeiro.");
          const [hash, expected] = [await sha256File(iso.path, (p) => { state.pct = p; }), await expectedDigest()];
          if (expected && hash !== expected) throw new Error("SHA-256 NÃO coincide com o GitHub. Apaga e descarrega outra vez.");
          return expected ? `✅ SHA-256 confere com o GitHub: ${hash}` : `SHA-256: ${hash} (GitHub não publicou digest para comparar)`;
        });
        return Response.json({ ok: true });
      }
      if (req.method === "POST" && url.pathname === "/api/write") {
        const { drive, confirm } = await req.json();
        // Re-list and match by id: never trust a drive object from the client.
        const real = (await listDrives()).find((d) => d.id === drive?.id);
        if (!real) return Response.json({ ok: false, msg: "Pen já não encontrada." });
        const iso = isoInfo();
        const problems = checkWriteSafety(real, iso.bytes, confirm ?? "");
        if (!iso.bytes) problems.unshift("Descarrega a ISO primeiro.");
        if (problems.length) { state.msg = "❌ " + problems.join(" "); return Response.json({ ok: false, msg: state.msg }); }
        job(async () => {
          const r = await writeIsoToDrive(iso.path, real, confirm, (pct) => { state.pct = pct; state.msg = `A escrever na pen… ${pct}% (não retires a pen)`; });
          return `✅ Pen pronta e verificada por leitura (SHA-256 igual). Reinicia e escolhe a pen no menu de arranque.`;
        });
        return Response.json({ ok: true });
      }
      return new Response("404", { status: 404 });
    },
  });
}

if (import.meta.main) {
  const args = process.argv.slice(2);
  if (args.includes("--version")) console.log(`C_A OS Installer ${VERSION} (${platform()})`);
  else if (args.includes("--check")) console.log(JSON.stringify({ version: VERSION, iso: isoInfo(), isoUrl: ISO_URL }, null, 1));
  else if (args.includes("--list-usb")) console.log(JSON.stringify(await listDrives(), null, 1));
  else if (args.includes("--guia")) console.log(DUAL_BOOT_GUIDE);
  else if (args[0] === "--verify") console.log(await sha256File(args[1] ?? defaultIsoPath()));
  else {
    const server = startServer();
    const url = `http://127.0.0.1:${server.port}/`;
    console.log(`Instalar C_A OS: ${url}`);
    const opener = platform() === "win32" ? ["cmd", "/c", "start", "", url]
      : platform() === "darwin" ? ["open", url] : ["xdg-open", url];
    try { Bun.spawn(opener, { stdout: "ignore", stderr: "ignore" }); } catch {}
  }
}
