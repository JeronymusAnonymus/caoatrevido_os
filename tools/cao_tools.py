#!/usr/bin/env python3
"""C_A Tools - GUI Windows/macOS/Linux (tipo 3uTools para o C_A OS).

Pen de update limpo, chave USB de login, backup/restaurar, verificar
ISO, discos e recuperacao. Escrever numa pen apaga-a: confirmacao
escrita obrigatoria e o disco do sistema e recusado.
"""
import os
import platform
import subprocess
import sys
import threading
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cao_tools_core as core  # noqa: E402

BG, CARD, FG, MUTED, ACCENT = "#14100d", "#241c15", "#f5ede4", "#b8a894", "#ff7a1a"


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("C_A Tools")
        self.geometry("760x560")
        self.configure(bg=BG)
        tk.Label(self, text="C_A Tools", bg=BG, fg=FG,
                 font=("TkDefaultFont", 22, "bold")).pack(anchor="w", padx=16, pady=(12, 0))
        tk.Label(self, text="Update limpo, chave USB, backup e recuperacao do C_A OS",
                 bg=BG, fg=MUTED).pack(anchor="w", padx=16, pady=(0, 8))
        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=12, pady=8)
        self._tab_pen(); self._tab_chave(); self._tab_backup()
        self._tab_iso(); self._tab_discos(); self._tab_recuperacao()

    # -- helpers ------------------------------------------------------
    def _tab(self, nome):
        f = tk.Frame(self.nb, bg=BG)
        self.nb.add(f, text=nome)
        return f

    def _label(self, f, texto):
        tk.Label(f, text=texto, bg=BG, fg=FG, wraplength=680,
                 justify="left").pack(anchor="w", padx=14, pady=6)

    def _botao(self, f, texto, cmd):
        tk.Button(f, text=texto, command=cmd, bg=ACCENT, fg="white",
                  relief="flat", padx=14, pady=7).pack(anchor="w", padx=14, pady=6)

    def _entrada(self, f, rotulo, valor=""):
        tk.Label(f, text=rotulo, bg=BG, fg=MUTED).pack(anchor="w", padx=14)
        var = tk.StringVar(value=valor)
        tk.Entry(f, textvariable=var, width=72).pack(anchor="w", padx=14, pady=(0, 6))
        return var

    def _log(self, f):
        txt = tk.Text(f, height=9, bg=CARD, fg=FG, relief="flat")
        txt.pack(fill="both", expand=True, padx=14, pady=8)
        return txt

    @staticmethod
    def _escrever(txt, msg):
        txt.insert("end", str(msg) + "\n"); txt.see("end")

    def _pasta(self, var):
        d = filedialog.askdirectory()
        if d:
            var.set(d)

    # -- tabs ---------------------------------------------------------
    def _tab_pen(self):
        f = self._tab("Pen de update")
        self._label(f, "Grava a ISO do C_A OS numa pen (APAGA a pen) e junta o "
                       "pedido de update. Arranca o PC pela pen e corre "
                       "'sudo cao-tools aplicar'. Nunca escolhas o disco do "
                       "Windows/Mac - so a pen.")
        iso = self._entrada(f, "ISO do C_A OS:")
        self._botao(f, "Escolher ISO...", lambda: iso.set(
            filedialog.askopenfilename(filetypes=[("ISO", "*.iso")]) or iso.get()))
        versao = self._entrada(f, "Versao do update (ex.: 2.9):", "2.9")
        modo = tk.StringVar(value="preservar")
        for valor, rotulo in (("preservar", "Preservar dados (backup + reposicao)"),
                              ("limpo", "Limpo (apaga tudo)")):
            tk.Radiobutton(f, text=rotulo, variable=modo, value=valor,
                           bg=BG, fg=FG, selectcolor=CARD).pack(anchor="w", padx=14)
        disco = self._entrada(
            f, "Disco da pen (Windows: numero, ex. 1 | Mac: /dev/disk2 | Linux: /dev/sdb):")
        log = self._log(f)

        def gravar():
            if not iso.get() or not Path(iso.get()).exists():
                messagebox.showerror("C_A Tools", "Escolhe uma ISO valida."); return
            ok, digest, esperado = core.verificar_iso(iso.get())
            self._escrever(log, f"SHA-256: {digest}")
            if esperado and not ok:
                messagebox.showerror("C_A Tools", "Checksum NAO confere. Nao gravo."); return
            if platform.system() == "Windows" and disco.get().strip().isdigit() \
                    and int(disco.get()) == core.disco_sistema_windows():
                messagebox.showerror("C_A Tools", "Esse e o disco do Windows. Recuso."); return
            if not messagebox.askyesno("Apagar pen?",
                    f"Gravar {Path(iso.get()).name} em '{disco.get()}' apaga "
                    "TODOS os dados da pen. Continuar?"):
                return
            confirm = simpledialog.askstring(
                "Confirmar", "Escreve APAGAR para gravar a pen:")
            if confirm != "APAGAR":
                self._escrever(log, "Cancelado."); return
            threading.Thread(target=self._gravar, args=(
                iso.get(), disco.get().strip(), versao.get(), modo.get(), log),
                daemon=True).start()
        self._botao(f, "Gravar pen de update", gravar)

    def _gravar(self, iso, disco, versao, modo, log):
        try:
            if platform.system() == "Windows":
                self._escrever(log, "A gravar (precisa de administrador)...")
                with open(iso, "rb") as src, \
                        open(rf"\\.\PhysicalDrive{disco}", "wb") as dst:
                    while True:
                        chunk = src.read(1024 * 1024)
                        if not chunk:
                            break
                        dst.write(chunk)
            else:
                cmd = core.comando_gravar_pen(iso, disco)
                self._escrever(log, "Corre no terminal (pede a tua palavra-passe):\n" + cmd)
                if platform.system() == "Darwin":
                    subprocess.run(["osascript", "-e",
                                    f'do shell script "{cmd}" with administrator privileges'],
                                   check=True)
                else:
                    subprocess.run(cmd, shell=True, check=True)
            self._escrever(log, "ISO gravada. Retira e volta a inserir a pen; "
                                "depois usa 'Escrever pedido' na particao CAO-TOOLS "
                                "ou junta o pedido manualmente:")
            pedido = core.validar_pedido({"versao": versao, "modo": modo, "backup": True})
            self._escrever(log, pedido)
        except Exception as exc:
            self._escrever(log, f"Erro: {exc}\nNo Windows abre o C_A Tools como "
                                "administrador; no Mac confirma o disco em Discos.")

    def _tab_chave(self):
        f = self._tab("Chave USB login")
        self._label(f, "Cria uma pen-chave de inicio de sessao (.cao-usb-key). "
                       "Quem tiver a pen entra no C_A OS - guarda-a bem. "
                       "PIN/palavra-passe continuam como alternativa.")
        pasta = self._entrada(f, "Pasta da pen (ex.: E:\\ ou /Volumes/PEN):")
        self._botao(f, "Escolher pasta...", lambda: self._pasta(pasta))
        log = self._log(f)

        def criar():
            try:
                caminho, digest = core.criar_chave_usb(pasta.get())
                self._escrever(log, f"Chave criada: {caminho}")
                self._escrever(log, f"SHA-256 (registo): {digest}")
                self._escrever(log, "No C_A OS: Definicoes > Contas > Chave USB > "
                                    "Registar - ou segue o cartao "
                                    "cao-chave-usb-registo.txt na pen.")
            except Exception as exc:
                messagebox.showerror("C_A Tools", str(exc))
        self._botao(f, "Criar chave USB de login", criar)

    def _tab_backup(self):
        f = self._tab("Backup")
        self._label(f, "Backup de uma pasta para .tar.gz e reposicao segura "
                       "(nunca escreve fora da pasta de destino).")
        origem = self._entrada(f, "Pasta a guardar:")
        self._botao(f, "Escolher pasta...", lambda: self._pasta(origem))
        log = self._log(f)

        def backup():
            destino = filedialog.asksaveasfilename(
                defaultextension=".tar.gz", initialfile=core.BACKUP_NAME)
            if destino:
                threading.Thread(target=lambda: self._escrever(
                    log, f"Backup pronto: {core.fazer_backup(origem.get(), destino)}"),
                    daemon=True).start()

        def restaurar():
            tar = filedialog.askopenfilename(filetypes=[("Backup", "*.tar.gz")])
            destino = filedialog.askdirectory(title="Restaurar para...")
            if tar and destino:
                core.restaurar_backup(tar, destino)
                self._escrever(log, f"Restaurado para {destino}")
        self._botao(f, "Fazer backup", backup)
        self._botao(f, "Restaurar backup...", restaurar)

    def _tab_iso(self):
        f = self._tab("ISO")
        self._label(f, "Verifica o SHA-256 da ISO contra SHA256SUMS.txt. "
                       "A ISO nova constroi-se no GitHub Actions (artefacto "
                       "cao-os-iso); descarrega-a de la.")
        iso = self._entrada(f, "ISO:")
        self._botao(f, "Escolher ISO...", lambda: iso.set(
            filedialog.askopenfilename(filetypes=[("ISO", "*.iso")]) or iso.get()))
        log = self._log(f)

        def verificar():
            ok, digest, esperado = core.verificar_iso(iso.get())
            self._escrever(log, f"SHA-256: {digest}")
            self._escrever(log, "Checksum OK" if esperado and ok else
                           "Checksum NAO CONFERE" if esperado else
                           "Sem SHA256SUMS.txt - nao verificado contra fonte.")
        self._botao(f, "Verificar ISO", verificar)
        self._botao(f, "Abrir GitHub Actions (ISO)",
                    lambda: webbrowser.open(core.ISO_ACTIONS_URL))

    def _tab_discos(self):
        f = self._tab("Discos")
        self._label(f, "Discos detetados (so leitura). Confirma aqui qual e a "
                       "pen antes de gravar - nunca o disco do sistema.")
        log = self._log(f)
        self._botao(f, "Listar discos",
                    lambda: (log.delete("1.0", "end"),
                             self._escrever(log, core.info_discos())))

    def _tab_recuperacao(self):
        f = self._tab("Recuperacao")
        self._label(f, "Grava cao-recuperacao.sh numa pen/pasta: destrava um "
                       "C_A OS com updater/dpkg interrompido "
                       "(Ctrl+Alt+F3 > bash cao-recuperacao.sh).")
        pasta = self._entrada(f, "Pasta destino:")
        self._botao(f, "Escolher pasta...", lambda: self._pasta(pasta))
        log = self._log(f)
        self._botao(f, "Escrever script de recuperacao", lambda: self._escrever(
            log, f"Pronto: {core.escrever_recuperacao(pasta.get())}"))
        pedido_versao = self._entrada(f, "Ou escrever pedido de update - versao:", "2.9")
        self._botao(f, "Escrever pedido de update nesta pasta", lambda: self._escrever(
            log, core.escrever_pedido(pasta.get(), pedido_versao.get())[0]))


if __name__ == "__main__":
    App().mainloop()
