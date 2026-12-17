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

## Instalar no disco (fases 3 + 6: dual-boot, partição à escolha, encriptação)

Arranca pela pen/VM, sai do terminal para a shell (`exit`) e corre:

```bash
sudo cao-instalar
```

O instalador lista os discos, **recusa** o disco de onde o C_A OS
arrancou (pen live), o disco do sistema atual e discos com menos de
8 GB, deteta o sistema existente (Windows pela ESP/NTFS, Linux pelo
`/etc/os-release`) e pede o **nome exato** do disco. Depois escolhes
um de três modos:

1. **Instalar ao lado de [sistema] (dual-boot)** — usa só o **espaço
   livre não particionado** (mínimo 8 GiB; 16+ GiB recomendado). As
   partições existentes **nunca são tocadas nem formatadas**; a ESP
   existente é reutilizada (entrada GRUB própria `C_A_OS` na NVRAM,
   sem substituir o bootloader do Windows) e o menu GRUB mostra os
   dois sistemas (`os-prober`; se ele falhar o Windows, o instalador
   adiciona uma entrada manual para `bootmgfw.efi`). Sem espaço
   livre, o instalador **não encolhe o Windows por ti** — explica
   como libertar espaço na Gestão de Discos do Windows (Diminuir
   Volume) e sai sem alterar nada.
2. **Escolher partição** — lista todas as partições (tamanho,
   filesystem, etiqueta) e instalas numa à escolha: **só essa é
   formatada**, as vizinhas ficam intactas. Recusa a partição do
   meio live, a do sistema atual, partições montadas, a ESP, a
   `bios_grub` e partições com menos de 8 GB. Exige o nome exato da
   partição + `SIM`. Reutiliza a ESP existente (nunca a formata).
3. **Apagar o disco inteiro** — GPT novo: EFI 512 MiB + BIOS boot
   1 MiB + raiz com o resto, GRUB UEFI+BIOS (comportamento fase 3).

Em qualquer modo podes **encriptar a raiz com LUKS2** (opcional):
palavra-passe de desbloqueio (mínimo 12 caracteres, escrita duas
vezes) pedida em cada arranque, em português. Com encriptação há
uma partição `/boot` separada de 1 GiB **não encriptada** (kernel +
initrd) e a ESP também não é encriptada — é o que permite arrancar
e pedir a palavra-passe; os teus dados e o sistema ficam na raiz
encriptada. No modo partição, o espaço da partição escolhida é
dividido em `/boot` + raiz LUKS (só esse espaço muda).

> ⚠️ **Antes de dual-boot/partição: faz cópia de segurança.** Mexer
> em partições tem sempre algum risco (falha de energia, disco a
> morrer). Se o Windows usa **BitLocker**, suspende-o primeiro
> (Definições → Privacidade e segurança → Encriptação do
> dispositivo) e guarda a chave de recuperação — o dual-boot pode
> fazer o Windows pedi-la. **Secure Boot:** a ISO/GRUB não são
> assinados; em PCs com Secure Boot ativo pode ser preciso
> desligá-lo no firmware (ver limites).
>
> ⚠️ **Encriptação:** se esqueceres a palavra-passe de desbloqueio,
> os dados perdem-se para sempre. Não há recuperação nem porta dos
> fundos. Guarda-a bem e mantém cópias de segurança. Opcional:
> chave-ficheiro numa pen como segunda chave —
> `sudo cryptsetup luksAddKey /dev/sdXN /media/pen/chave.bin`
> (quem tiver a pen abre o disco; trata-a como uma chave de casa).

A cópia do sistema live migra home, dados do C_A (`/opt/cao-os/data`)
e redes Wi-Fi guardadas (incluindo persistência ativa). `/etc/fstab`
por UUID, marcador `/etc/cao-installed`. Depois reinicia sem a pen.
Atualizações: `sudo apt update && sudo apt upgrade`.

Modo de teste (só para provas automáticas em VM; não enfraquece o
modo interativo, que continua a exigir nome exato + `SIM` +
palavra-passe duas vezes):

```bash
sudo env CAO_INSTALLER_TEST=1 CAO_INSTALLER_DISK=/dev/vda \
  CAO_INSTALLER_CONFIRM=SIM CAO_INSTALLER_MODE=lado cao-instalar
# modos: lado | particao (CAO_INSTALLER_PART=/dev/vda3) | apagar
# encriptação: CAO_INSTALLER_ENCRYPT=1 CAO_INSTALLER_PASSPHRASE=...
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
- **Dual-boot/encriptação (fase 6):** o dual-boot foi provado em
  máquina virtual de ponta a ponta (menu GRUB com os dois sistemas,
  partição do Windows intacta); o modo partição + LUKS2 ainda **não
  foi provado de ponta a ponta** em VM — usa com cópia de segurança.
  Dual-boot só em espaço livre
  GPT (nunca encolhe NTFS nem toca em partições existentes; MBR é
  recusado) e LUKS2 só na raiz (`/boot` e ESP não encriptados, por
  necessidade de arranque). Encriptação protege os dados com o PC
  desligado — **não é inviolável**: com o sistema desbloqueado, ou
  com a palavra-passe fraca/adivinhada, não protege nada. Secure
  Boot continua por assinar (ver acima).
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
- **Wallpaper do desktop:** predefinido é a imagem do Miguel
  (torre/cartaz C_A STUDIOS, a mesma do ecrã de bloqueio);
  segunda opção em Definições → Personalização é a skin do
  Cao_Atrevido a dizer "Olá!" (`/usr/share/cao/wallpaper.png`),
  e há ainda gradiente. Os PNG são gerados no build por
  `config/make-lock-wallpaper.py` / `config/make-wallpaper.py`
  (imagens embutidas em base64) — o repositório fica só texto.
- **Updates a sério:** Definições → **Updater** mostra versão/build
  atual, verifica `os-image/VERSION.json` no GitHub público e, se
  houver novo, mostra **versão, build e descrição** do update.
  "Atualizar" (ou `cao-update aplicar`) descarrega o tarball do
  repo, faz backup de `/opt/cao-os` e troca atomicamente
  (falha = sistema anterior mantido). `cao-update sistema` faz
  `apt upgrade` do Debian. Sem rede, diz isso honestamente.

## Fases seguintes (ideias)

1. Assinatura Secure Boot e dual-boot em discos MBR (hoje recusado).
2. Atualizações do C_A OS dentro da imagem/sistema instalado.
3. Wayland e blur real no gráfico; som real em hardware.
4. Hibernação com LUKS e desbloqueio por chave-ficheiro no instalador.

## Fase 7 — os desenhos do Miguel (0.5 build 7)

- **Arranque "Hey!"**: splash com a skin e "Starting…", depois
  login ou desktop.
- **Ecrã de bloqueio (estilo Windows 10)**: antes do login, só
  wallpaper com horas grandes e data em português; clique ou
  qualquer tecla desliza o ecrã para cima e mostra o login.
  Bloquear vai primeiro para aqui. A imagem é configurável em
  Definições → Personalização → «Wallpaper do ecrã de bloqueio»
  (fica em `~/.config/cao/lock-wallpaper.png`; sem imagem própria
  usa a imagem predefinida do Miguel — colina verde, Cao_Atrevido
  a acenar e cartaz «C_A STUDIOS — The power in my hands!»,
  gerada no build a partir de `config/make-lock-wallpaper.py`,
  JPEG em base64 para o repo ficar só texto). Com a chave USB inserida, entra direto
  sem passar pelo login.
- **Login Local Profile**: Tag ADMIN, Cao_Atrevido, **PIN**
  (4–8 dígitos, hash PBKDF2 em `~/.config/cao-shell.json`),
  palavra-passe como alternativa ("Forgot?") e **chave USB**:
  em Definições → Contas regista uma pen (ficheiro `.cao-usb-key`
  com segredo aleatório; no sistema fica só o hash). Inserir a pen
  no ecrã de login/bloqueio entra sozinho. **Quem tiver a pen
  entra** — guarda-a bem e revoga em Contas se a perderes.
  PIN/palavra-passe continuam sempre como alternativa. A pen
  também recebe um `.cao-luks-key` opcional para disco encriptado
  (adicioná-lo ao LUKS é manual: `cryptsetup luksAddKey`).
- **Desktop dos desenhos**: relógio grande + data, barra
  "Ask PAixel…", menus Ficheiro/Editar/Ver/Ajuda/Wiki/Shield/
  Definições, clique direito → "Choose a new wallpaper…".
- **Assistente C_A**: "HELLO. You can call me C_A…" na primeira
  utilização e no Launchpad; ações rápidas com moderação
  (energia/apagar pedem confirmação).
- **Apps novas**: Atalhos, Feedback (Reports guardados em
  ~/Documentos), Wiki dedicada, Mail, Mensagens dedicada,
  Encrypter (AES-256 local via openssl) e Noter (notas em
  ~/Documentos/Noter).
- **HACKED WARNING**: ecrã do Shield só aparece com alerta real
  (`~/.cache/cao/security-alert.json`, ex.: dispositivo revogado);
  nunca é um susto fingido.
- Limites honestos: PIN/chave USB protegem o ecrã de login deste
  ambiente gráfico — não encriptam o disco (para isso, LUKS na
  instalação) nem substituem a palavra-passe do sistema.

## Fase 8 — C_A AutoBuild (0.6 build 8)

O OS propõe melhorias a si mesmo, com rede de segurança:

- **Só para o admin (Miguel, @cao_atrevido)**: com `admin_only`
  ligado (predefinição), a app nem aparece no shell (dock,
  Launchpad, Spotlight) e a CLI recusa quem não for o admin
  (UID admin ou @nick, mesmo padrão do resto do C_A OS). A
  identidade local vive em `~/.config/cao/identity.json`
  (`{"nick": "cao_atrevido"}` ou `{"uid": ...}`); sem ela, o
  AutoBuild não existe para o utilizador. Limite honesto: é uma
  afirmação local, não prova Firebase — a porta real é o token
  no cofre + GitHub.
- **App AutoBuild** no desktop + CLI `cao-autobuild`
  (`status|ideas|propose|list|show|approve|reject|rollback|journal|config`).
- Propostas da IA (PAixel/Puter, importadas como JSON
  `{title, files, deletions}`) ou da **fila offline** de ideias.
  Cada proposta vive numa **branch própria** `autobuild/<id>` num
  worktree sandbox — nunca direto na main.
- **Gate obrigatório**: suite de testes + audit têm de passar;
  se falharem, a proposta fica marcada e não entra.
- **Aprovação automática só para risco baixo** (textos/wiki/temas/
  apps novas isoladas) com testes verdes, até ao **limite diário**
  (predefinição 3). Segurança, login, regras Firebase, instalador,
  workflows e **qualquer eliminação** exigem aprovação humana.
- **Diff visível** na app antes de aprovar; **rollback** de 1 clique
  (`git revert` do merge); **diário** de tudo em
  `~/.local/share/cao/autobuild/journal.jsonl`.
- **Dry-run ligado por predefinição** e push desligado: nada vai
  para o GitHub sem (1) desligar o dry-run, (2) ativar o push e
  (3) token no cofre do sistema (`secret-tool`, serviço
  `cao-autobuild`). Token recomendado: fine-grained, só o repo
  `caoatrevido_os`, só permissão Contents, com data de validade —
  ou como secret do GitHub Actions para CI. Nunca no código,
  nunca em logs, nunca por chat.
- Limite honesto: nenhuma IA acerta sempre e o classificador é por
  caminhos — testes + aprovação humana nas áreas sensíveis são a
  porta. Auto-aprovação é conveniência, não garantia.

## Fase 9 (0.7 build 9) — desenhos do Miguel, parte 2

- **Explorer**: sidebar C-A OS (C-A:\), Users, Applications,
  minecraft, lunar-client; pesquisa recursiva com "N results
  found!"; `.caonote` abre no Noter, `.caourl` abre o URL https,
  `.caosys` mostra o conteúdo e nunca executa.
- **Review your memories**: notas, imagens, diário do AutoBuild e
  memórias guardadas, agrupadas por semana (Week N); guardar nova
  memória em `~/.local/share/cao/memories.json`.
- **Personalisation settings**: cartões USC/C_A/Pixlet Premium
  (estado local honesto, conta verdadeira no site/app), badge
  "You're an official MCRAFT PLAYER!" com nome Minecraft, "The BEST".

## Fase 10 (0.8 build 10) — grande update

201 funcionalidades executáveis na app **Funcionalidades**
(lista em `docs/funcionalidades-fase10.md`), AutoBuild com
propostas da PAixel via JSON validado (prompt + importar da área
de transferência, só admin, dry-run), criadores .caonote/.caourl
no Explorer, exportação de memórias por semana, sync de
personalização (accent/wallpaper), widgets de desktop
(calendário, tempo offline honesto, notas) e centro de
notificações com contagem por ler.

## Fase 11 (0.9 build 11) — 500+ funcionalidades espalhadas

685 funcionalidades únicas distribuídas pelo OS (não só numa app):
Definições, Explorer, desktop (clique direito), dock, barra de menus,
Central de Controlo, notificações, terminal, atalhos (Ctrl+Alt+letra
por área), widgets, lock/login, instalador, updater, Shield e apps.
A app **Funcionalidades** fica como índice/pesquisa. Contagem honesta:
toggles guardam preferência; ações executam de verdade via `_run_feature`.

## Fase 12 (1.0 build 12) — +23 400 funcionalidades combinatórias

60 alvos reais × 30 comportamentos × 13 áreas (terminal, desktop,
dock, explorer, definições, menus, Central de Controlo,
notificações, widgets, Shield, lock/login, instalador, updater)
= 23 400 combinações geradas e marcadas `generated`, executáveis
via `_run_feature` (preferência guardada + notificação), alcançáveis
do menu/atalho de cada área. Total: 24 085. Detalhe honesto em
`docs/funcionalidades-fase12.md`.

## Fase 13 (1.1 build 13) — otimização para jogos

`cao-jogos` + **Definições → Jogos**: perfis equilibrado/desempenho/
competitivo reversíveis (`cao-jogos reverter` repõe governor,
swappiness e rato anteriores), governor CPU performance, swappiness
baixo, rato sem aceleração (mira consistente), GameMode + MangoHud
incluídos, shader cache maior via `~/.config/cao/jogos.env`,
`cao-jogos correr <jogo>` lança com gamemoderun/MangoHud,
`cao-jogos estado` mostra temperaturas/zram/Vulkan, `cao-jogos
notas` explica Vulkan/Proton/compositor/escalonador/rede/térmica.
Pacotes: gamemode, mangohud, mesa-vulkan-drivers, vulkan-tools,
zram-tools. **Honesto:** nenhum ajuste garante FPS acima de outros
OS; depende de hardware, drivers e jogo (anti-cheat pode bloquear
Linux). Medir com MangoHud no hardware real é a única prova.
