// C_A OS Installer core — download ISO, verify SHA-256, list USB, write safely.
import { createHash } from "node:crypto";
import { createReadStream, createWriteStream, existsSync, statSync } from "node:fs";
import { open } from "node:fs/promises";
import { homedir, platform } from "node:os";
import { join } from "node:path";

export const ISO_URL =
  "https://github.com/JeronymusAnonymus/caoatrevido_os/releases/download/iso-latest/cao-os-0.1-amd64.iso";
export const RELEASE_API =
  "https://api.github.com/repos/JeronymusAnonymus/caoatrevido_os/releases/tags/iso-latest";
export const CONFIRM_WORD = "APAGAR";

export interface Drive {
  id: string;        // raw device path to write
  label: string;     // human name/model
  sizeBytes: number;
  removable: boolean;
  system: boolean;   // holds the running OS — never write
}

export function defaultIsoPath(): string {
  return join(homedir(), "Downloads", "cao-os-0.1-amd64.iso");
}

export async function sha256File(path: string, onProgress?: (pct: number) => void): Promise<string> {
  const total = statSync(path).size;
  const hash = createHash("sha256");
  let done = 0;
  for await (const chunk of createReadStream(path, { highWaterMark: 4 << 20 })) {
    hash.update(chunk as Buffer);
    done += (chunk as Buffer).length;
    onProgress?.(total ? Math.round((done / total) * 100) : 100);
  }
  return hash.digest("hex");
}

/** Expected digest from the GitHub release API, when GitHub provides one. */
export async function expectedDigest(fetchFn: typeof fetch = fetch): Promise<string | null> {
  try {
    const r = await fetchFn(RELEASE_API, { headers: { accept: "application/vnd.github+json" } });
    if (!r.ok) return null;
    const d: any = await r.json();
    const asset = (d.assets ?? []).find((a: any) => a.name === "cao-os-0.1-amd64.iso");
    const digest = asset?.digest as string | undefined;
    return digest?.startsWith("sha256:") ? digest.slice(7).toLowerCase() : null;
  } catch {
    return null;
  }
}

export async function downloadIso(
  dest: string,
  onProgress: (pct: number, bytes: number, total: number) => void,
  fetchFn: typeof fetch = fetch,
): Promise<{ bytes: number }> {
  const r = await fetchFn(ISO_URL, { redirect: "follow" });
  if (!r.ok || !r.body) throw new Error(`Download falhou (HTTP ${r.status}). Verifica a ligação.`);
  const total = Number(r.headers.get("content-length") ?? 0);
  const out = createWriteStream(dest);
  let bytes = 0;
  const reader = r.body.getReader();
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    bytes += value.length;
    if (!out.write(value)) await new Promise((res) => out.once("drain", res));
    onProgress(total ? Math.round((bytes / total) * 100) : 0, bytes, total);
  }
  await new Promise<void>((res, rej) => out.end((e?: Error) => (e ? rej(e) : res())));
  if (total && bytes !== total) throw new Error(`Download incompleto: ${bytes}/${total} bytes. Tenta outra vez.`);
  return { bytes };
}

async function run(cmd: string[]): Promise<string> {
  const p = Bun.spawn(cmd, { stdout: "pipe", stderr: "pipe" });
  const text = await new Response(p.stdout).text();
  await p.exited;
  return text;
}

export async function listDrives(): Promise<Drive[]> {
  const os = platform();
  if (os === "win32") {
    const ps =
      "Get-CimInstance Win32_DiskDrive | Select-Object Index,Model,Size,InterfaceType,MediaType | ConvertTo-Json -Compress";
    const raw = await run(["powershell", "-NoProfile", "-Command", ps]);
    const rows = JSON.parse(raw || "[]");
    const list = Array.isArray(rows) ? rows : [rows];
    return list.map((d: any) => ({
      id: `\\\\.\\PhysicalDrive${d.Index}`,
      label: `${d.Model ?? "Disco"} (Disco ${d.Index})`,
      sizeBytes: Number(d.Size ?? 0),
      removable: /USB/i.test(d.InterfaceType ?? "") || /Removable/i.test(d.MediaType ?? ""),
      system: Number(d.Index) === 0,
    }));
  }
  if (os === "darwin") {
    const raw = await run(["diskutil", "list", "-plist", "external", "physical"]);
    const ids = [...raw.matchAll(/<string>(disk\d+)<\/string>/g)].map((m) => m[1]);
    const drives: Drive[] = [];
    for (const id of [...new Set(ids)]) {
      const info = await run(["diskutil", "info", "-plist", id]);
      const size = Number(info.match(/<key>TotalSize<\/key>\s*<integer>(\d+)<\/integer>/)?.[1] ?? 0);
      const name = info.match(/<key>MediaName<\/key>\s*<string>([^<]*)<\/string>/)?.[1] ?? id;
      drives.push({ id: `/dev/r${id}`, label: `${name} (${id})`, sizeBytes: size, removable: true, system: false });
    }
    return drives;
  }
  const raw = await run(["lsblk", "-J", "-b", "-o", "NAME,SIZE,TYPE,RM,MODEL,MOUNTPOINT"]);
  const devs = JSON.parse(raw || "{}").blockdevices ?? [];
  return devs
    .filter((d: any) => d.type === "disk")
    .map((d: any) => ({
      id: `/dev/${d.name}`,
      label: `${(d.model ?? d.name).trim()} (${d.name})`,
      sizeBytes: Number(d.size ?? 0),
      removable: d.rm === true || d.rm === 1,
      system: d.mountpoint === "/" || (d.children ?? []).some((c: any) => c.mountpoint === "/"),
    }));
}

/** Safety gate — every rule must pass before a single byte is written. */
export function checkWriteSafety(drive: Drive, isoBytes: number, confirm: string): string[] {
  const problems: string[] = [];
  if (drive.system) problems.push("Este é o disco do sistema — nunca é escrito.");
  if (!drive.removable) problems.push("Só escrevo em pens USB / discos externos removíveis.");
  if (drive.sizeBytes < isoBytes) problems.push("A pen é mais pequena que a ISO.");
  if (drive.sizeBytes > 512 * 1024 ** 3) problems.push("Disco demasiado grande para ser uma pen (>512 GB) — recusado por segurança.");
  if (confirm !== CONFIRM_WORD) problems.push(`Escreve ${CONFIRM_WORD} para confirmar que a pen pode ser apagada.`);
  return problems;
}

export async function writeIsoToDrive(
  isoPath: string,
  drive: Drive,
  confirm: string,
  onProgress: (pct: number) => void,
): Promise<{ written: number; readbackSha256: string; isoSha256: string }> {
  const isoBytes = statSync(isoPath).size;
  const problems = checkWriteSafety(drive, isoBytes, confirm);
  if (problems.length) throw new Error(problems.join(" "));
  const os = platform();
  if (os === "darwin") await run(["diskutil", "unmountDisk", drive.id.replace("/dev/r", "/dev/")]);
  const src = await open(isoPath, "r");
  const dst = await open(drive.id, "r+");
  const buf = Buffer.alloc(4 << 20);
  let offset = 0;
  try {
    for (;;) {
      const { bytesRead } = await src.read(buf, 0, buf.length, offset);
      if (!bytesRead) break;
      await dst.write(buf, 0, bytesRead, offset);
      offset += bytesRead;
      onProgress(Math.round((offset / isoBytes) * 100));
    }
    await dst.sync().catch(() => {});
  } finally {
    await src.close();
    await dst.close();
  }
  // Read back exactly the ISO length and compare hashes.
  const hash = createHash("sha256");
  const dev = await open(drive.id, "r");
  let read = 0;
  try {
    while (read < isoBytes) {
      const want = Math.min(buf.length, isoBytes - read);
      const { bytesRead } = await dev.read(buf, 0, want, read);
      if (!bytesRead) break;
      hash.update(buf.subarray(0, bytesRead));
      read += bytesRead;
    }
  } finally {
    await dev.close();
  }
  const readbackSha256 = hash.digest("hex");
  const isoSha256 = await sha256File(isoPath);
  if (readbackSha256 !== isoSha256)
    throw new Error("A verificação da pen falhou (hash diferente). Não uses esta pen — tenta outra.");
  return { written: offset, readbackSha256, isoSha256 };
}

export function isoInfo(path = defaultIsoPath()) {
  return existsSync(path) ? { path, bytes: statSync(path).size } : { path, bytes: 0 };
}

export const DUAL_BOOT_GUIDE = `
DUAL BOOT — guia honesto
1) Backup primeiro. E guarda a chave do BitLocker (Windows) antes de mexer em partições.
2) Windows: Gestão de Discos → Reduzir volume (liberta espaço; o instalador nunca encolhe NTFS).
   Desliga o Arranque Rápido (Fast Startup). Secure Boot: desliga na BIOS/UEFI (a ISO não é assinada).
3) Mac Intel: mantém Option (⌥) ao ligar e escolhe a pen. Mac Apple Silicon (M1+): esta ISO amd64
   NÃO arranca — usa um PC Intel/AMD ou máquina virtual.
4) Menu de arranque: F12/F8/Esc/F9 conforme a marca (Dell F12, HP Esc/F9, Lenovo F12, Asus Esc/F8).
5) No instalador C_A: escolhe "ao lado do sistema atual / espaço livre" para dual boot (GPT ou MBR),
   ou apagar o disco só se tiveres a certeza. Confirma sempre o disco pelo tamanho/modelo.
6) Depois: o GRUB mostra C_A OS e o outro sistema. Se o Windows atualizar e esconder o GRUB,
   volta ao menu de arranque da BIOS e escolhe a entrada do C_A OS.`.trim();
