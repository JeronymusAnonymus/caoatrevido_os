# C_A OS — imagem Linux arrancável (gráfico + terminal + persistência + Wi-Fi + instalador + som)

O C_A OS como sistema operativo de verdade: uma imagem que arranca
de pen USB ou máquina virtual e entra **direto no terminal do C_A OS**,
com login Firebase, Shield, amigos, chat e tudo o que o terminal já faz.
Desde a fase 4 arranca por omissão para um **ambiente gráfico** com
aspeto inspirado no macOS Tahoe (Liquid Glass): barra de menus,
dock de vidro centrado com ampliação ao passar o rato, Launchpad,
Spotlight (Ctrl+Espaço), centro de controlo e janelas com botões
vermelho/amarelo/verde. **Não é macOS** — é o shell do C_A OS
(`cao-shell`, Tkinter sobre Xorg+Openbox) sobre Debian.

**Base honesta:** é **Debian GNU/Linux 13** por baixo (kernel, drivers,
systemd), com a identidade e o ambiente do C_A OS por cima. Não é um
kernel escrito de raiz — é assim que quase todas as distros funcionam.

## O que acontece ao arrancar

1. GRUB com o nome "C_A OS 0.1" (BIOS e UEFI).
2. Linux arranca, rede por cabo via DHCP automática. Se a pen tiver
   partição de persistência (ver abaixo), ela é montada sozinha.
   Wi-Fi guardado também liga sozinho.
3. Autologin do utilizador `cao` na consola principal.
4. O terminal do C_A OS abre sozinho (`python3 main.py --terminal`).
5. Sair do terminal (`exit`) cai numa shell bash normal;
   escrever `cao` volta a arrancar o terminal.

Detalhes: hostname `cao-os`, fuso `Europe/Lisbon`, teclado português,
língua `pt_PT.UTF-8`. Utilizador `cao`, palavra-passe `cao`,
sudo sem palavra-passe (sessão live).

## Construir a ISO

Num PC Debian/Ubuntu:

```bash
sudo apt install debootstrap squashfs-tools grub-pc-bin grub-efi-amd64-bin xorriso mtools
cd os-image
sudo ./build.sh
```

Saída: `out/cao-os-0.1-amd64.iso`. A ISO **não entra no git**
(é grande; está no `.gitignore`).

## Testar em máquina virtual (recomendado primeiro)

```bash
qemu-system-x86_64 -m 2048 -cdrom out/cao-os-0.1-amd64.iso -boot d
```

Com rede (para o login Firebase): acrescenta
`-netdev user,id=net0 -device e1000,netdev=net0`.

## Gravar numa pen USB

> ⚠️ **Isto apaga a pen inteira.** Confirma duas vezes o dispositivo
> (`lsblk`) antes de correr. Nunca uses o disco do teu PC.

```bash
sudo dd if=out/cao-os-0.1-amd64.iso of=/dev/sdX bs=4M status=progress conv=fsync
```

Depois arranca o PC pela pen (menu de boot: F12/F8/Esc, depende do PC).

## Persistência (dados que sobrevivem a reinícios)

Sem persistência é uma sessão live limpa em cada arranque. Com uma
partição ext4 com a etiqueta **`persistence`** e um ficheiro
`persistence.conf` lá dentro, estes diretórios passam a sobreviver:

- `/home/cao` — ficheiros e definições do utilizador
- `/opt/cao-os/data` — dados locais do C_A OS (contas locais, registo
  do dispositivo no Shield, definições)
- `/etc/wpa_supplicant` — redes Wi-Fi guardadas

O resto do sistema continua a vir limpo da ISO (persistência
seletiva: atualizações previsíveis, sem guardar estado partido).
O menu GRUB tem uma entrada "sem persistencia" para arrancar limpo
mesmo com a partição presente. No login, a consola diz se a
persistência está ativa.

Layout da pen: partições da ISO híbrida no início + partição ext4
`persistence` no espaço livre restante. Para a criar depois de
gravar a ISO:

```bash
sudo ./make-persistence.sh /dev/sdX     # confirma bem o dispositivo!
```

Para máquina virtual/testes, uma imagem-ficheiro:

```bash
sudo ./make-persistence.sh --imagem persistencia.img 2G
qemu-system-x86_64 -m 2048 -cdrom out/cao-os-0.1-amd64.iso -boot d \
  -drive file=persistencia.img,format=raw,if=virtio \
  -netdev user,id=net0 -device e1000,netdev=net0
```

## Wi-Fi

```bash
cao-wifi                 # lista as redes ao alcance
cao-wifi ligar "Casa"    # pede a palavra-passe e liga
cao-wifi estado          # ligação atual
cao-wifi desligar
```

A rede fica guardada e, com persistência, liga sozinha nos
arranques seguintes. A palavra-passe em claro não fica guardada
(só a chave derivada, em ficheiro legível apenas por root).

Firmware incluído (pacotes Debian `non-free-firmware`): Intel
(`firmware-iwlwifi`), Realtek, Atheros/Qualcomm, Broadcom, MediaTek
e Marvell/Libertas. **Licença honesta:** são binários proprietários
dos fabricantes — redistribuíveis, mas sem código-fonte; é o mesmo
compromisso que o Debian faz para o hardware funcionar.

## Instalar no disco (fase 3)

Arranca pela pen/VM, sai do terminal para a shell (`exit`) e corre:

```bash
sudo cao-instalar
```

O instalador:

1. Lista os discos e **recusa** o disco de onde o C_A OS arrancou
   (pen live), o disco do sistema atual e discos com menos de 8 GB.
2. Pede o **nome exato** do disco de destino e depois `SIM`.
3. Particiona em GPT: EFI (512 MiB, FAT32) + BIOS boot (1 MiB) +
   raiz ext4 com o resto. Instala GRUB para **UEFI e BIOS**.
4. Copia o sistema live tal como está — home, dados do C_A
   (`/opt/cao-os/data`) e redes Wi-Fi guardadas migram, incluindo
   dados da persistência se ela estiver ativa.
5. `/etc/fstab` por UUID, hostname/utilizador preservados, marcador
   `/etc/cao-installed` (o login anuncia "INSTALADO no disco").

Depois reinicia sem a pen: arranca do disco direto para o terminal.
Atualizações do sistema instalado: `sudo apt update && sudo apt upgrade`
(o código do C_A em `/opt/cao-os` atualiza-se reconstruindo a ISO ou
copiando a pasta nova por cima, por agora).

> ⚠️ **Apaga o disco de destino inteiro. Não há dual-boot nesta
> fase** — se esse disco tiver Windows ou outro Linux, desaparece.
> Faz cópia do que importa e confirma o disco duas vezes.

Modo de teste (só para provas automáticas em VM; não enfraquece o
modo interativo, que continua a exigir nome exato + `SIM`):

```bash
sudo env CAO_INSTALLER_TEST=1 CAO_INSTALLER_DISK=/dev/vda \
  CAO_INSTALLER_CONFIRM=SIM cao-instalar
```

## Loja — instalar apps de terceiros (fase 4)

No gráfico: ícone **Loja** na dock (lista recomendada, instala com
um clique e mostra o progresso). No terminal:

```bash
cao-loja                      # recomendadas
cao-loja instalar firefox-esr # qualquer pacote Debian
cao-loja procurar editor      # procurar nos repositórios
cao-loja flatpak              # base Flatpak + Flathub (opcional)
```

Apps instaladas com ícone `.desktop` aparecem sozinhas no
Launchpad e no Spotlight. As apps da Loja do C_A OS (conta) vivem
no Desktop/Terminal C_A, como antes.

## Fase 5 — sistema mais completo (0.3, build 5)

- **Som:** PipeWire + WirePlumber + pipewire-pulse/alsa, volume e
  mute no centro de controlo e em Definições → Som (slider real via
  `wpctl`/`pactl`), misturador `pavucontrol` incluído. Sem placa de
  som, diz isso honestamente em vez de fingir volume.
- **Energia/sessão:** menu C_A OS (canto superior esquerdo) com
  Sobre, Definições, **Bloquear ecrã** (palavra-passe de bloqueio em
  Definições → Conta; omissão `cao`), Suspender, Reiniciar e
  Desligar (com confirmação), via `loginctl`/`systemctl`.
- **Notificações:** sino na barra com contador, centro de
  notificações e toasts. Notificações do sistema (captura, Wi-Fi,
  updates) entram sempre; as da conta C_A (amigos/mensagens)
  aparecem quando o Terminal/Desktop C_A as deixa na caixa
  partilhada `~/.cache/cao/notifications.json`.
- **Definições completas:** Aspeto (destaque, tema claro/escuro,
  papel de parede Olá/gradiente), Rede (procurar/ligar Wi-Fi em
  GUI sobre o `cao-wifi`), Som, Ecrã (resoluções `xrandr`), Conta
  (bloqueio + Terminal C_A), Updater e Sobre (versão/build/CPU/
  RAM/disco/kernel).
- **Ficheiros úteis:** procurar, nova pasta/ficheiro, renomear,
  apagar para o lixo, abrir com a app predefinida. **Captura de
  ecrã** com a tecla PrintScreen (ou botão em Ficheiros) para
  `~/Imagens`, com toast.
- **Polish:** snap de janelas às metades (arrastar ao lado ou
  Super+←/→), Alt-Tab, ponto de app em execução na dock +
  clique direito (abrir/fechar), pesquisa no Launchpad,
  Spotlight com calculadora e ações (bloquear, desligar, …).
- **Definições tipo Windows 11:** barra lateral com perfil
  (Cao_Atrevido/@cao_atrevido), pesquisa de definições e categorias
  Sistema, Bluetooth e dispositivos, Rede e Internet,
  Personalização, Aplicações, Contas, Hora e idioma,
  Acessibilidade, Privacidade e segurança e C_A Update — cartões
  ligados às ações reais (Wi-Fi, som, ecrã, tema, bloqueio…);
  o que não está implementado diz isso, sem fingir.
- **Gravador de desktop built-in:** app **Captura** (dock/Launchpad)
  e CLI `cao-gravar iniciar|parar|estado` (ffmpeg x11grab, MP4 em
  `~/Vídeos`, microfone opcional `--microfone`), indicador ● REC
  na barra de menus. Captura de ecrã na mesma app/PrintScreen.
- **C_A Shield Antivírus:** app no Launchpad/dock + CLI
  `cao-antivirus verificar|quarentena|estado`. Verificação real:
  EICAR, hashes conhecidos, heurísticas (executáveis em Downloads,
  scripts `curl|sh`, persistência, portas à escuta) e ClamAV
  (`clamscan`) incluído na imagem; deteções vão para quarentena.
  **Limites honestos:** não é proteção completa nem inviolável;
  assinaturas ClamAV podem estar desatualizadas offline
  (`sudo freshclam` com rede atualiza; o serviço automático está
  desligado para não falhar o arranque sem rede).
- **Patches no Updater:** "Atualizar" faz as duas coisas — update
  do C_A OS (repo GitHub) **e patches do sistema Debian**
  (segurança/stable, upstream, não do nosso repo). Definições →
  C_A Update mostra "Patches do sistema: N disponíveis" com lista,
  aplica com progresso e avisa se é preciso reiniciar; Flatpak
  atualiza também se estiver presente. Sem rede, diz honestamente
  que não conseguiu verificar. CLI: `cao-update patches
  verificar|aplicar`.


## Limites honestos desta fase

- **Persistência é seletiva** (só os três diretórios acima) e **não
  é encriptada**: quem tiver a pen lê os dados e as chaves Wi-Fi
  guardadas. Trata a pen como tratas o telemóvel desbloqueado.
- **Wi-Fi:** cobre os chips comuns (Intel/Realtek/Atheros/Broadcom/
  MediaTek/Marvell), mas alguns adaptadores — sobretudo USB baratos
  e modelos muito recentes — podem continuar sem driver/firmware.
  Redes empresariais (WPA2-Enterprise/802.1X) não estão no `cao-wifi`.
- **Secure Boot:** a ISO arranca em BIOS e UEFI, mas não é assinada
  para Secure Boot; em PCs com Secure Boot ativo pode ser preciso
  desligá-lo no firmware.
- **Instalador sem dual-boot nem encriptação:** apaga o disco
  inteiro; disco encriptado (LUKS) fica para depois. Secure Boot
  continua por assinar (ver acima).
- **Gráfico:** Xorg + Openbox + shell Tkinter próprio. Drivers
  genéricos do kernel (modesetting/fbdev); sem drivers
  proprietários (NVIDIA etc.), sem Wayland (som PipeWire desde a fase 5). O "vidro" é simulado (cores translúcidas), sem
  blur real do compositor.
- **Apps de terceiros:** Loja gráfica e `cao-loja` instalam
  pacotes reais dos repositórios Debian (`apt`); qualquer pacote
  Debian serve (`cao-loja procurar <texto>`). Flatpak é opcional:
  `cao-loja flatpak` instala a base + Flathub. **Chromium e
  Pixlet-Go vêm built-in** (dock/Launchpad; Pixlet-Go abre a
  Pixlet em janela de app). O Google Chrome proprietário foi
  tentado no build (`.deb` oficial da Google): se o download
  funcionar na máquina de build, entra e passa a browser
  predefinido; se falhar, fica o Chromium — nunca chamamos Chrome
  ao Chromium. **Lunar Client** está na dock: no primeiro clique
  descarrega o AppImage oficial (proprietário, gratuito; jogar
  exige conta Minecraft, Java incluído pelo Lunar) para
  `~/.local/share/lunar`. Na sessão live sem persistência, apps
  instaladas perdem-se ao desligar; com persistência/instalado
  ficam.
- **Wallpaper:** skin do Cao_Atrevido a dizer "Olá!"
  (`/usr/share/cao/wallpaper.png`), sem texto grande no desktop.
  O PNG é gerado no build por `config/make-wallpaper.py` (skin
  embutida em base64) — o repositório fica só com texto.
- **Updates a sério:** Definições → **Updater** mostra versão/build
  atual, verifica `os-image/VERSION.json` no GitHub público e, se
  houver novo, mostra **versão, build e descrição** do update.
  "Atualizar" (ou `cao-update aplicar`) descarrega o tarball do
  repo, faz backup de `/opt/cao-os` e troca atomicamente
  (falha = sistema anterior mantido). `cao-update sistema` faz
  `apt upgrade` do Debian. Sem rede, diz isso honestamente.

## Fases seguintes (ideias)

1. Dual-boot e disco encriptado (LUKS) no instalador.
2. Atualizações do C_A OS dentro da imagem/sistema instalado.
3. Wayland e blur real no gráfico; som real em hardware.
4. Assinatura Secure Boot.
