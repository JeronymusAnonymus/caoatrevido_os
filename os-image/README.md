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

Detalhes: hostname `cao-os`, fuso `Europe/Lisbon`, teclado português por defeito no gráfico (PT/US em Definições → Hora e idioma, escolha guardada),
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
> fazer o Windows pedi-la. **Secure Boot:** desde a 27.12.45 a ISO usa shim assinado pela
> Microsoft + GRUB assinado pela Debian; pode ficar ligado (ver limites).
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
- **Secure Boot:** desde a 27.12.45 a ISO arranca em BIOS e UEFI com
  Secure Boot ligado (shim Microsoft -> GRUB Debian -> kernel Debian,
  todos assinados). Não é assinatura C_A Studios; módulos fora da
  Debian podem ser recusados com Secure Boot.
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
  Pixlet-Go vêm built-in** (dock/Launchpad; Pixlet-Go é o
  browser criado em Python pelo Miguel — não é um site: o
  `cao-pixlet-go` instala/atualiza o código de MCAI14/Pixlet-Go
  num venv isolado com hashes verificados e lança `qt_browser.py`). O Google Chrome proprietário foi
  tentado no build (`.deb` oficial da Google): se o download
  funcionar na máquina de build, entra e passa a browser
  predefinido; se falhar, fica o Chromium — nunca chamamos Chrome
  ao Chromium. **Lunar Client** está na dock: no primeiro clique
  descarrega o AppImage oficial (proprietário, gratuito; jogar
  exige conta Minecraft, Java incluído pelo Lunar) para
  `~/.local/share/lunar`. **C_A Launcher** (Minecraft, C_A Studios) está
  integrado na dock/Launchpad e no comando `cao-launcher`: no primeiro
  clique instala o runtime Bun oficial (SHA-256 verificado) + clone git
  do repo `JeronymusAnonymus/C_A-Launcher` para `~/.local/share/cao/ca-launcher`
  e abre a interface local no Chromium; Java 21 já vem na imagem.
  Na sessão live sem persistência, apps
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

1. Dual-boot em discos MBR (hoje recusado).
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

## Fase 14 (1.2 build 14) — impressoras CUPS

`cao-imprimir` + **Definições → Impressoras**: estado do CUPS,
lista de impressoras, impressora predefinida, fila de trabalhos,
cancelar, página de teste e adicionar impressora (CUPS em
http://localhost:631, USB/rede IPP/AirPrint). O OS faz tarefas e
imprime os resultados se necessário — diário do AutoBuild, memórias,
relatório do sistema e resultados de testes
(`cao-imprimir resultado autobuild|memorias|relatorio|testes`) —
**sempre com pré-visualização e confirmação** antes de imprimir
(`--confirmar` só explícito; `--guardar` guarda em
`~/Documentos/impressoes/`). Sem impressora/CUPS, diz isso e guarda
cópia em vez de fingir. Pacotes: cups, cups-client, cups-filters,
printer-driver-all, avahi-daemon; serviço cups ativo no arranque,
utilizador no grupo lpadmin.

## Fase 15 (1.3 build 15) — scanner SANE

`cao-scanner` + **Definições → Scanner**: estado, listar scanners
(`scanimage -L`), scanner predefinido, digitalizar 1 página
PNG/JPG e PDF de 1+ páginas (Pillow junta as páginas), últimas
digitalizações e nota de ligação (USB, rede eSCL/AirScan via
sane-airscan, HP pode precisar de hplip — não incluído). Tudo
guardado em `~/Imagens/digitalizacoes/`, com confirmação antes de
digitalizar (`--confirmar` só explícito; resolução 75–1200 DPI,
modo cor/cinzento/preto-branco). Sem scanner/SANE, diz isso
honestamente com passos de verificação — nunca finge uma
digitalização. Pacotes: sane-utils, sane-airscan, simple-scan
(app gráfica); utilizador no grupo scanner. Não testado com
scanner real nesta VM (sem hardware) — provado com scanimage
falso nos testes/fotos.

## Fase 16 (1.4 build 16) — backup, clipboard, foco

**Backup/restore** (`cao-backup` + Definições → Backup e foco):
`criar` guarda a configuração da home (`~/.config/cao`,
`~/.config/cao-shell.json`, `~/.local/share/cao`, `.bash_profile`,
`.xinitrc`; `--com-documentos` junta Documentos/Imagens) num
`.tar.gz` com manifesto e hashes SHA-256 em `~/Backups/cao/`
(0600). `listar`, `verificar` (estrutura + hashes) e `restaurar
<ficheiro|ultimo>` com confirmação — antes de repor guarda uma
cópia de segurança da configuração atual, funde sem apagar o
resto e recusa arquivos com caminhos absolutos/`..`/links. Não é
imagem do disco nem nuvem: o ficheiro fica neste computador
(copia-o para pen/disco externo). Histórico da área de
transferência, notificações e o token do AutoBuild (cofre) nunca
entram.

**Histórico da área de transferência** (app 📋 + `cao-clipboard`):
o shell guarda os últimos 50 textos copiados em
`~/.local/share/cao/clipboard.json` (0600, dedupe sobe para o
topo); duplo clique na app volta a copiar, dá para apagar/limpar
(com confirmação) e pausar a captura. CLI: estado/listar/mostrar/
adicionar/capturar/copiar/apagar/limpar/nota (capturar/copiar via
xclip, incluído na imagem). Só texto; honestamente, não copies
palavras-passe com o histórico ligado.

**Modo Foco** (app 🎯 + `cao-foco` + Central de Controlo +
indicador 🎯 mm:ss na barra): temporizador (15/25/50 min ou sem
limite; CLI `ligar [minutos]`/`desligar`/`alternar`/`estado`)
que silencia as notificações emergentes do shell — ficam no
centro de notificações — e avisa quando termina. Estado partilhado
em `~/.config/cao/foco.json`. Limite honesto: não controla
janelas/sons próprios de apps de terceiros.

## Fase 17 (1.5 build 17) — ícones exclusivos C_A OS

Conjunto próprio de **59 ícones**, desenhados no build por
`config/make-icons.py` (Python + Pillow; nenhum PNG entra no git,
como os wallpapers) para `/usr/share/cao/icons/<id>.png` +
`manifest.json`, e copiados para o tema hicolor como `cao-<id>`.
Identidade comum: quadrado arredondado de vidro (Liquid Glass),
gradiente quente laranja/âmbar/coral (com variantes escuras para
contraste), brilho diagonal, contorno interior claro e a conta
laranja C_A no canto inferior direito. Cada app tem um glifo
próprio desenhado no gerador — nenhum emoji e nenhum ícone de
terceiros copiado (o Chromium é um globo genérico, o Lunar é uma
lua + cubo).

Cobertura: todas as apps da dock/Launchpad/desktop (incluindo
AutoBuild, só admin), as 14 categorias das Definições
(`def-sistema` … `def-update`), tipos de ficheiro do
Explorer/Ficheiros (pasta, documento, `.caonote`, `.caosys`,
`.caourl`, imagem, música, vídeo, arquivo), lixo, app genérica de
terceiros, pesquisa, notificações, som e o monograma C_A. O shell
usa-os na dock (com ampliação ao passar o rato), Launchpad,
desktop, barra de menus, títulos das janelas, cabeçalhos das apps,
barra lateral das Definições e listas do Explorer/Ficheiros
(agora Treeview com ícone por tipo). Sem os PNG (desenvolvimento),
o shell cai para os glifos de texto antigos. `CAO_ICON_DIR` muda a
pasta dos ícones (testes/fotos). Folha de contacto:
`make-icons.py <pasta> --grid grelha.png`.

## Fase 18 (1.6 build 18) — Bluetooth/áudio, 2.º monitor, luz noturna

**Bluetooth e áudio** (`cao-bluetooth` + Definições → Bluetooth e
dispositivos): wrapper do `bluetoothctl` (BlueZ) — `estado`,
`listar [emparelhados|ligados|todos]`, `procurar [segundos]`,
`emparelhar MAC` (pair + trust), `ligar MAC [--audio]`, `desligar`,
`confiar`, `esquecer` (com confirmação), `adaptador ligar|desligar`
e `audio [MAC]`, que põe uns auscultadores/altifalante Bluetooth
como saída de som predefinida no PipeWire (via `pactl
set-default-sink`, movendo o som que já está a tocar). Na GUI:
procurar, emparelhar, ligar+áudio, usar como áudio, esquecer e
ligar/desligar o adaptador, com a lista real de dispositivos.
Pacotes: bluez, libspa-0.2-bluetooth (áudio Bluetooth no PipeWire),
pulseaudio-utils (`pactl`); `bluetooth.service` ativo, utilizador no
grupo bluetooth. **Honesto:** sem adaptador/serviço diz isso e não
finge ligações; emparelhar pode pedir PIN/confirmação no outro
dispositivo; alguns adaptadores precisam de firmware proprietário
que pode não vir na imagem; microfone Bluetooth (HFP) pode baixar a
qualidade do áudio.

**Segundo monitor** (`cao-ecra` + Definições → Sistema → Ecrã):
`monitores` lista as saídas xrandr (ligadas, principal, modos);
`espelhar` (`--same-as`), `estender [--lado direita|esquerda]`
(`--right-of`/`--left-of`), `so-principal` (desliga as outras
saídas) e `modo SAÍDA RESOLUÇÃO` validado contra os modos
anunciados; `--dry-run` mostra o comando xrandr sem executar. O
arranjo fica em `~/.config/cao/ecra.json`. Na GUI: lista de
monitores + modos do monitor escolhido e botões
Espelhar/Estender/Só principal/Aplicar resolução. Com um só monitor
ligado, espelhar/estender dizem isso — não inventam ecrãs.

**Luz noturna** (`cao-ecra noite …` + mesma página Ecrã + Central
de Controlo + Spotlight): gamma quente estilo redshift via
`xrandr --gamma` por saída (xgamma como alternativa), temperatura
1800–6500 K (omissão 2700 K), `ligar [K]`/`desligar`/`alternar` e
horário automático `agendar HH:MM HH:MM` (pode cruzar a
meia-noite, ex.: 21:00–07:00); o shell chama `cao-ecra noite
aplicar` a cada minuto, por isso o horário entra/sai sozinho com a
sessão aberta. Na GUI: slider de temperatura, campos de horário e
botões Ligar agora/Desligar/Agendar horário. **Honesto:** é
X11/xrandr (Wayland não suportado), alguns drivers/monitores
ignoram gamma, o arranjo de monitores não sobrevive a desligar o
cabo/reiniciar sem reaplicar, e menos azul à noite não é uma
promessa médica de sono. Sem hardware Bluetooth/2.º monitor nesta
VM: provado com bluetoothctl/pactl/xrandr falsos nos testes/fotos.

## Fase 19 (1.7 build 19) — acessibilidade, controlos parentais, editor de captura

**Acessibilidade** (`cao-acessibilidade` + Definições →
Acessibilidade + Central de Controlo + Spotlight): **lupa** —
lente do shell que segue o ponteiro e amplia a zona à volta,
zoom 1,25×–4× (`lupa ligar|desligar|alternar|zoom`, Ctrl+Alt+Z);
**leitor de ecrã básico** — lê notificações e o nome das apps do
shell (`leitor ligar|desligar|alternar|voz|velocidade`,
Ctrl+Alt+V, `falar TEXTO`, `testar-voz`) com **espeak-ng
opcional** (pacote na imagem; sem ele, `estado`/`falar` dizem
que está mudo — nunca finge falar). Estado partilhado em
`~/.config/cao/acessibilidade.json`. **Honesto:** não lê janelas
de apps de terceiros nem substitui um leitor completo como o
Orca (que não vem na imagem); a lupa amplia píxeis X11 (zoom
alto desfocado, sem Wayland).

**Controlos parentais** (`cao-parental` + Definições → Controlos
parentais): PIN de administrador (4–8 dígitos, só hash PBKDF2,
ficheiro 0600; mudar regras pede o PIN, passado por stdin na
GUI, nunca em argv) com **limite de tempo por dia**
(`limite MINUTOS|sem`, uso contado pelo shell, aviso aos 5 min),
**horário permitido** (`horario HH:MM HH:MM|sem`, pode cruzar a
meia-noite) e **lista de apps permitidas** (`apps permitir …` /
`apps todas`; fora da lista some da dock/Launchpad/Spotlight e
`open_app` recusa; Definições/Ajuda sempre acessíveis). Tempo ou
horário esgotado mostra ecrã de bloqueio; PIN desbloqueia
15 min (`tempo-extra MINUTOS` faz o mesmo). `verificar [APP]`
devolve 0/3 com o motivo. **Honesto:** é um controlo do shell
C_A — terminal, outro utilizador ou sudo contornam; não é MDM
nem contas separadas do Debian.

**Editor de captura** (app Editor de captura + `cao-captura`):
abrir a última captura (ou capturar agora), arrastar com a
ferramenta **Desfocar** (esconder nomes/códigos antes de
partilhar), **Cortar**, **Retângulo**, **Seta** ou **Texto**,
desfazer e **Guardar cópia** `-editada.png` — o original nunca
é mexido (`--substituir` só com `--confirmar` na CLI:
`cortar|desfocar|anotar IMG --caixa X,Y,W,H …`). Motor Pillow
partilhado GUI/CLI. **Honesto:** desfocar é irreversível na
cópia, mas o original continua no disco até ser apagado.
Ícones novos exclusivos: `editor` e `def-parental` (61 no
total). Sem espeak-ng/hardware nesta VM: provado com
espeak-ng falso e imagens Pillow nos testes/fotos
(`~/workspace/linux19-photos/`).

## Fase 20 (1.8 build 20) — firewall, VPN, disco, bateria

**Firewall GUI** (`cao-firewall` + Definições → Firewall e VPN):
wrapper honesto do **ufw** — `estado` (ativo? política
predefinida? n.º de regras), `listar` (regras numeradas),
`ligar|desligar` (com confirmação; aviso SSH: permite `22/tcp`
antes de ligar ou cortas o acesso remoto), `permitir|negar
PORTA[/tcp|udp]` (ou serviço conhecido: ssh/http/https/dns/
mdns/ipp), `apagar NUMERO` e `predefinido entrada|saida
negar|permitir|rejeitar`. Na GUI: estado, lista de regras,
ligar/desligar, campo de porta com Permitir/Negar e apagar a
regra escolhida. Pacote `ufw`; o serviço fica ativo para repor
regras se o utilizador ligar a firewall, mas **não filtra nada
sozinho nem liga a firewall por omissão**. **Honesto:** filtra
sobretudo entrada; não é antivírus, não lê o tráfego e não
impede apps que corres de ligarem para fora; sem ufw/root diz
isso e não finge proteção; partilhas de rede podem precisar da
porta delas permitida.

**VPN WireGuard** (`cao-vpn` + mesma página + interruptor VPN
no Centro de Controlo): `importar FICHEIRO.conf [--nome NOME]`
valida a configuração ([Interface] com PrivateKey/Address,
[Peer] com PublicKey/AllowedIPs), guarda em
`~/.config/cao/vpn/` com permissões 0600 (pasta 0700) e **nunca
mostra a chave privada**; configurações com
PreUp/PostUp/PreDown/PostDown são **recusadas** (o wg-quick
correria esses comandos como root). `ligar|desligar|alternar
[NOME]` via `wg-quick` (pacote `wireguard-tools`), `estado`
mostra servidor, rotas, último handshake e tráfego do túnel,
`remover` apaga a configuração (recusa se estiver ligada). Na
GUI: importar .conf, lista com ●/○, ligar/desligar e remover.
**Honesto:** o C_A OS **não inclui servidor VPN nem conta**
nenhuma — precisas de um .conf de um fornecedor ou do teu
servidor; a VPN esconde o tráfego da rede local/fornecedor de
internet mas o fornecedor da VPN vê-o; não é anonimato total e
**não há kill switch prometido** (se o túnel cair, o tráfego
pode voltar a sair pela ligação normal); sem DNS na
configuração, os pedidos DNS podem sair fora do túnel (a CLI
avisa na importação).

**Analisador de disco** (app Analisador de disco + `cao-disco`):
barra de utilização do disco e o que ocupa espaço —
`estado [PASTA]`, `pastas [PASTA]` (entradas diretas por
tamanho) e `maiores [PASTA] [--limite N]` (maiores ficheiros);
na GUI, navegar por duplo clique, maiores pastas/ficheiros e
escolher outra pasta. **Só analisa, nunca apaga** (apagar é na
app Ficheiros, onde o lixo se recupera). **Honesto:** tamanhos
aparentes, symlinks não são seguidos, pastas sem permissão
ficam de fora e são contadas — a soma pode ficar abaixo do
usado do disco.

**Saúde da bateria** (`cao-bateria` + Definições → Energia e
bateria + cartão em Sistema): lê `/sys/class/power_supply` —
carga, estado, **saúde** (capacidade máxima atual ÷ capacidade
de fábrica, com Wh), ciclos de carga, tensão, potência,
temperatura e tempo estimado ao ritmo atual; veredito 80%+
boa, 60–80% desgaste, <60% fraca. **Honesto:** é uma estimativa
do firmware; nem todas as baterias expõem saúde/ciclos (quando
falta, diz "não expõe"); em desktop/máquina virtual não há
bateria para medir e o OS diz isso em vez de inventar
percentagens. Ícones novos exclusivos: `disco`, `def-firewall`
e `def-bateria` (64 no total). Sem ufw/WireGuard/bateria nesta
VM: provado com ufw/wg/wg-quick falsos com estado, árvore de
ficheiros e `/sys` falso nos testes/fotos
(`~/workspace/linux20-photos/`).

## Fase 21 (1.9 build 21) — partilha local, OCR, notas de voz

**Partilha local** (app Partilha local + `cao-partilha`): servidor
HTTP local (stdlib) para outro aparelho na **mesma rede** abrir no
browser e descarregar ficheiros de uma pasta (`~/Partilha` por
omissão, porta 8765). Protegido por **PIN de 6 dígitos gerado de
novo em cada arranque** (guardado só em ficheiro 0600 do
utilizador; nunca vai no URL nem em argv; sessão por cookie
HttpOnly). `iniciar [PASTA] [--porta N] [--pin 123456] [--receber]
[--minutos N]`, `estado`, `parar`, `listar`, `registo`, `nota`.
Só descarregar por omissão; com `--receber` o outro aparelho
também envia ficheiros (máx. 200 MB, nome limpo, **nunca
sobrescreve**). Ficheiros ocultos e ligações simbólicas nunca são
servidos e não se sai da pasta partilhada; 5 PIN errados do mesmo
aparelho bloqueiam-no por 60 s; para sozinha ao fim de 60 minutos
(por omissão). **Honesto:** é **HTTP, não HTTPS** — PIN e
ficheiros viajam em claro na rede local, por isso só em rede de
confiança, nunca em Wi-Fi público; não é nuvem nem AirDrop e não
funciona fora da rede local; se a firewall estiver ligada, a
porta pode precisar de `cao-firewall permitir 8765/tcp`.

**OCR — texto da imagem** (app OCR + `cao-ocr`): lê texto de
capturas, digitalizações e fotos com o **tesseract** e o pacote
de **português** (`tesseract-ocr`, `tesseract-ocr-por`,
`tesseract-ocr-eng` na imagem). `ler IMAGEM [--lingua
por|eng|por+eng] [--psm N] [--saida texto.txt] [--copiar]`,
`ultima` (captura mais recente em `~/Imagens`), `estado`,
`linguas`, `nota`. Na GUI: pré-visualização, língua, ler, copiar
e guardar `.txt`. Tudo local, sem nuvem. **Honesto:** texto
pequeno, desfocado, torto ou manuscrito sai com erros — conferir
sempre, sobretudo números; sem tesseract instalado diz isso e
**não inventa texto**; PDF não entra direto (exportar a página
como imagem ou digitalizar com `cao-scanner`).

**Notas de voz** (app Notas de voz + `cao-voz`): gravar pelo
microfone para `~/Notas-de-voz` — **ffmpeg/PipeWire** (`.m4a`) se
existir, senão **arecord/ALSA** (`.wav`), ambos já na imagem.
`iniciar [--nome NOME]`, `parar`, `gravar SEGUNDOS`, `listar`
(com duração via ffprobe), `reproduzir NOME|NUMERO` (ffplay/
paplay/aplay), `apagar NOME --confirmar`, `estado`, `nota`. Na
GUI: gravar/parar, lista com tamanho e duração, reproduzir
(duplo clique) e apagar com confirmação. **Honesto:** sem
microfone ou sem acesso a ele a gravação falha e o OS diz isso —
não guarda silêncio a fingir que gravou; não há transcrição
automática nem nuvem, são ficheiros de áudio do utilizador.
Ícones novos exclusivos: `partilha`, `ocr` e `voz` (67 no
total). Sem tesseract/microfone/rede local nesta VM: provado com
servidor HTTP real em localhost (PIN, download, upload,
traversal, rate-limit), tesseract/ffmpeg falsos com estado e
notas `.m4a` reais nos testes/fotos (`~/workspace/linux21-photos/`).

## Fase 22 (2.0 build 22) — calendário ICS, notas sync, temas do terminal, touchpad

**Calendário** (app Calendário + `cao-calendario`): eventos locais
(`~/.local/share/cao/calendario/eventos.json`), grelha do mês com
dias marcados, lista, adicionar/apagar. `adicionar TITULO INICIO
[FIM] [--local L] [--dia-inteiro]`, `listar`, `apagar ID
--confirmar`, `exportar/importar/sincronizar FICHEIRO.ics`,
`estado`, `nota`. Importa/exporta **iCalendar (.ics, RFC 5545
VEVENT**: UID, DTSTAMP, DTSTART/DTEND com dia inteiro e TZID
registado, SUMMARY/LOCATION/DESCRIPTION com escapes e linhas
dobradas, RRULE guardado e reexportado). **Sincronizar por
ficheiro**: o mesmo `.ics` numa pasta partilhada/USB é a ponte
entre aparelhos — importa e volta a exportar a união por UID.
**Honesto:** sem CalDAV/Google/Outlook nem sincronização em
segundo plano (corres quando queres); conflito no mesmo UID vence
o modificado mais recente; **eliminações não se propagam**;
eventos repetidos mostram só a primeira ocorrência na lista;
horas TZID são lidas como hora local (fuso registado e
reexportado), horas UTC convertem para local.

**Notas sync** (botões no Noter + `cao-notas`): exporta as notas
de `~/Documentos/Noter` (`*.txt`/`*.caonote`) num ficheiro
`.caonotas.json` (nome, conteúdo, modificado, SHA-256) e
importa/sincroniza de volta. **Importar nunca sobrescreve**: nota
nova entra, igual é ignorada, texto diferente na mesma nota fica
ao lado como `nome (conflito AAAA-MM-DD HHMM).txt`. Nomes
perigosos (`../`, ocultos, outras extensões) são ignorados.
**Honesto:** sem servidor/conta/segundo plano, eliminações não se
propagam e o ficheiro **não é encriptado** — notas em texto claro.

**Temas do terminal** (Definições → Terminal e touchpad +
`cao-terminal`): 8 temas (C_A Laranja, Noite, Matrix, Âmbar, Gelo
claro, Uva, Oceano, Papel) com pré-visualização, fonte e tamanho,
guardados em `~/.config/cao/terminal.json`; o shell lê-os ao abrir
o Terminal C_A e as janelas de comando. **Honesto:** são cores do
xterm, não um emulador novo, e não mudam janelas já abertas.

**Touchpad e gestos** (Definições → Terminal e touchpad +
`cao-touchpad`, pacote `xinput`): toque para clicar, scroll
natural, scroll de dois dedos (ou pela borda), desativar ao
escrever e velocidade, guardados em `~/.config/cao/touchpad.json`,
aplicados à sessão com `xinput set-prop` nas propriedades
**libinput** e exportáveis como bloco Xorg `InputClass`
(`gerar-xorg`, instalar com sudo em `/etc/X11/xorg.conf.d/`).
**Honesto:** gestos de 3/4 dedos (mudar de janela/área) **não são
do libinput** nem do Xorg — precisam de daemon extra
(libinput-gestures/Touchegg) que não vem na imagem; a opção
guarda só a preferência e diz isso. Sem touchpad (VM/desktop) o
estado diz que não detetou nenhum. Ícones novos exclusivos:
`calendario` e `def-terminal` (69 no total). Provado com .ics e
pacotes de notas reais, xinput falso com estado e temas nos
testes/fotos (`~/workspace/linux22-photos/`); touchpad real por
testar em hardware.

## Fase 23 (2.1 build 23) — tempo opcional, monitor, atualizações na Loja

**Tempo** (app Tempo + `cao-tempo`): previsão **real e opcional**
do **Open-Meteo** (sem chave de API nem conta) — atual
(temperatura, sensação, humidade, vento, precipitação, descrição
WMO em português) + 7 dias (mín/máx, probabilidade de chuva).
A **localização é manual**: `procurar NOME [--guardar N]` usa o
geocoding do Open-Meteo, ou `definir-local NOME LAT LON` guarda
coordenadas à mão (`~/.config/cao/tempo.json`, 0600). **Sem GPS,
sem localização por IP, nada em segundo plano** — só vai à rede
quando corres `agora`/`procurar` ou clicas Atualizar, e as
coordenadas guardadas vão nesse pedido. **Honesto offline:** sem
ligação mostra a última previsão guardada **com a hora/idade**
(pode estar desatualizada); sem cache diz que não sabe — **não
inventa tempo**. É previsão de modelo para as coordenadas, não
uma estação na tua rua. `agora --sem-rede` lê só a cache.

**Monitor do sistema** (app Monitor do sistema + `cao-monitor`):
lê `/proc` (sem pacotes novos) — **CPU total e por núcleo**
medida entre duas amostras curtas, carga 1/5/15, **RAM/swap**,
uptime e **processos** (PID, CPU%, RAM%/MB, utilizador, nome e
comando; `--ordenar cpu|memoria`, `--limite N`). A app atualiza
sozinha com a janela aberta. **Terminar processo** pede
confirmação (dois cliques / `--confirmar`) e envia **SIGTERM** —
a app pode guardar e fechar, ou ignorar; **não é kill -9**. Só
processos teus (ou root), nunca o PID 1 nem o próprio monitor.

**Centro de software** (Loja): além das apps recomendadas e de
instalar (apt), ganhou **Procurar** nos repositórios Debian e
**Verificar atualizações** — `cao-loja atualizacoes` lista o que
há para **apt** (pacotes `--upgradable`), **Flatpak** (se
instalado) e **C_A OS** (`cao-update verificar`), **sem instalar
nada**. Por omissão usa as listas apt da última atualização;
`--atualizar-listas` corre `apt-get update` primeiro (rede/sudo).
Instalar continua a ser decisão tua: Definições → C_A Update ou
`sudo apt upgrade`. Ícones novos exclusivos: `tempo` e `monitor`
(71 no total). Sem rede/hardware nesta VM: provado com servidor
Open-Meteo local falso (previsão, geocoding, offline com/sem
cache), `/proc` falso, apt/flatpak/cao-update falsos e o monitor
real da VM nos testes/fotos (`~/workspace/linux23-photos/`).

## Fase 24 (2.2 build 24) — PDF, arquivos, fontes, arranque

**PDF** (app PDF + `cao-pdf`): ver páginas como imagem
(`pdftoppm`, zoom e navegação) e o texto extraído (`pdftotext`,
pacote `poppler-utils`); editar o básico com **qpdf** — juntar
PDFs, extrair páginas (`1-3,5`), rodar páginas e anotar texto
por cima de uma página — sempre para um ficheiro novo, o
original nunca é mexido nem sobrescrito sem `--sobrescrever`.
`criar-texto` faz um PDF simples a partir de texto (stdlib).
Abrir um `.pdf` no Ficheiros/Explorer abre esta app. **Honesto:**
não edita o texto/imagens que já estão no PDF, não preenche
formulários, não assina nem põe palavra-passe (passá-la ao qpdf
em argv expô-la-ia a outros processos); PDF digitalizado sem
texto continua a ser trabalho do OCR (`cao-ocr`).

**Arquivos** (app Arquivos + `cao-arquivos`): gestor zip/tar
(`.zip`, `.tar`, `.tar.gz`/`.tgz`, `.tar.xz`, `.tar.bz2`, stdlib
— sem pacote novo) — listar conteúdo, verificar (leitura
completa/CRC), criar de ficheiros/pastas e extrair. Extrair
**recusa** caminhos absolutos/`..` (zip-slip), ligações
simbólicas/duras e dispositivos, zips encriptados e expansão
acima do limite (`--max-mb`, omissão 2048); não sobrescreve sem
`--sobrescrever` e valida tudo antes de escrever. Abrir um
`.zip`/`.tar…` no Ficheiros/Explorer abre esta app. **Honesto:**
`.7z`/`.rar` não vêm na imagem (a Loja pode instalar
p7zip/unrar) e não encripta arquivos.

**Fontes** (app Fontes + `cao-fontes`): listar/procurar fontes
do sistema e tuas via **fontconfig** (`fc-list`), pré-visualizar
o nome da família, instalar `.ttf`/`.otf`/`.ttc` para
`~/.local/share/fonts/cao` (só a tua conta, sem sudo, assinatura
do ficheiro validada, `fc-cache` a seguir) e remover só fontes
tuas, com confirmação. **Honesto:** apps já abertas podem
precisar de reiniciar para ver a fonte nova; não descarrega
fontes da internet nem verifica licenças.

**Apps de arranque** (app Apps de arranque + `cao-arranque`):
autostart XDG a sério — o `.xinitrc` corre `cao-arranque
executar` uma vez por login gráfico (antes, Openbox/shell não
liam `~/.config/autostart`). Listar (tuas + `/etc/xdg/autostart`),
adicionar nome/comando/atraso, ativar/desativar (desativar uma
do sistema cria a tua cópia com `Hidden=true`, padrão XDG, sem
tocar no sistema) e remover só as tuas. Executar respeita
`Hidden`, `X-GNOME-Autostart-enabled=false`, `TryExec`,
`OnlyShowIn`/`NotShowIn` e atraso; o `Exec` não passa por shell.
**Honesto:** correm comandos que tu configuraste, com os teus
privilégios, em cada login — só adiciona o que é de confiança;
sem sessão gráfica nada arranca sozinho. Ícones novos
exclusivos: `pdf`, `arquivos`, `fontes` e `arranque` (75 no
total). Pacotes novos: `poppler-utils`, `qpdf`, `fontconfig`.
Sem qpdf nesta VM: juntar/extrair/rodar/anotar provados com
qpdf falso (argumentos) e o resto com PDF/zip/tar/fontes/
autostart reais nos testes/fotos (`~/workspace/linux24-photos/`).

## Fase 25 (2.3 build 25) — música, imagens, cofre, pomodoro

**Música** (app Música + `cao-musica`): leitor **local** da
pasta `~/Musica` (mp3/ogg/wav/flac/m4a/opus/aac) com
**ffplay** (ffmpeg já na imagem; `ffprobe` para duração/
título/artista), procurar, tocar/pausa (SIGSTOP)/
continuar/parar/seguinte/anterior e **playlists**
guardadas em `~/.local/share/cao/musica` (baralhar/
repetir). Abrir um ficheiro de áudio no Ficheiros/
Explorer abre esta app e toca. **Honesto:** sem streaming,
sem conta, sem letras/capas; seek não está disponível com
`ffplay -nodisp`; playlists são caminhos — mover os
ficheiros deixa entradas "em falta".

**Imagens** (app Imagens + `cao-imagem`, Pillow):
visualizador com anterior/seguinte na pasta e zoom, e
edição básica — converter (png/jpg/webp/bmp/gif/tiff),
redimensionar, rodar, espelhar, cortar, brilho/contraste/
cor e cinzento. Editar escreve **sempre um ficheiro novo**
(o original nunca é mexido; saída só com `--sobrescrever`).
Abrir uma imagem no Ficheiros/Explorer abre esta app.
**Honesto:** sem camadas/pincéis; GIF animado fica só o
1.º frame; SVG não entra; EXIF não é copiado para a saída
(bom para privacidade, perdes data/local no ficheiro novo).

**Cofre** (app Cofre + `cao-cofre`): gestor de
palavras-passe **só local e encriptado** — AES-256-GCM
(`python3-cryptography`, já na imagem) com chave PBKDF2-
HMAC-SHA256 de 600 000 iterações, ficheiro 0600 em
`~/.local/share/cao/cofre`. Criar (mestra ≥10), adicionar,
listar (nunca mostra senhas), revelar, copiar (xclip),
apagar com confirmação, **gerar** senhas fortes e mudar a
mestra. A mestra e a senha da entrada nunca vão em argv
(ambiente/getpass). **Honesto:** sem nuvem nem exportação
em texto simples; esquecer a mestra = cofre fechado para
sempre, sem recuperação; copiar põe a senha na área de
transferência, que outras apps podem ler.

**Pomodoro e hábitos** (app Pomodoro e hábitos +
`cao-pomodoro`): foco/pausa/pausa longa/ciclos (25/5/15/4
por omissão), pausar/continuar/parar, histórico e
estatísticas (hoje/7 dias/total/dias seguidos) e
**hábitos** com marcar/desmarcar por dia, sequência e
semana. Estado local em `~/.local/share/cao/pomodoro`; a
fase avança pelo relógio guardado mesmo com a janela
fechada (o foco concluído fica registado). **Honesto:**
sem a app aberta não há aviso sonoro da mudança de fase;
foco interrompido não conta. Ícones novos exclusivos:
`musica-app`, `imagem-app`, `cofre` e `pomodoro` (79 no
total). Sem pacote novo (ffmpeg/Pillow/cryptography já
vinham na imagem). Provado nos testes com ffplay falso,
WAV/PNG reais, cofre real (senha errada/adulteração
recusadas) e relógio injetado; fotos em
`~/workspace/linux25-photos/`.

## Fase 26 (2.4 build 26) — vídeo, livros, calculadora, conversor

**Vídeo** (app Vídeo + `cao-video`): leitor **local** da
pasta `~/Videos` (mp4/mkv/webm/mov/avi/m4v) com **ffplay**
(ffmpeg já na imagem; `ffprobe` para duração/resolução/
codecs), procurar, ver/ecrã inteiro, começar a meio
(`--inicio SEG`), pausa (SIGSTOP)/continuar/parar e
**miniatura** PNG de um frame (ffmpeg, ficheiro novo).
Abrir um vídeo no Ficheiros/Explorer abre esta app e toca.
**Honesto:** sem streaming, sem conta e sem DRM (ficheiros
protegidos não abrem); codecs são os do ffmpeg da imagem;
durante a reprodução as setas do ffplay avançam/recuam.

**Livros** (app Livros + `cao-livro`): leitor básico de
**txt/md/epub** da pasta `~/Livros` — EPUB lido em memória
(zip+XML/HTML da stdlib, sem extrair): título/autor,
capítulos pela spine, procurar no livro, tamanho da letra
e **progresso guardado** (capítulo/linha) para retomar.
Abrir um `.epub` no Ficheiros/Explorer abre esta app.
**Honesto:** sem DRM (epub encriptado é recusado com
aviso), sem imagens/CSS do epub (só texto), sem loja nem
sincronização.

**Calculadora avançada e gráfica** (app Calculadora +
`cao-calculadora`): científica com avaliador seguro por
AST (**sem `eval`** — código arbitrário é recusado):
sin/cos/tan e inversas, log/ln, sqrt, fact, pi/e/tau,
graus ou radianos, **gráfica de f(x)** desenhada na app
(pontos do CLI), tabela de valores e histórico local.
**Honesto:** vírgula flutuante (0.1+0.2 não é exato); sem
cálculo simbólico (não resolve equações); resultados
enormes recusados.

**Conversor** (app Conversor + `cao-conversor`): unidades
com fatores de definição exatos (comprimento, massa,
volume, área, velocidade, tempo, dados KB≠KiB,
temperatura °C/°F/K) e **moeda offline**: taxas de
referência **aproximadas guardadas na app**, nunca
buscadas à rede e **não em tempo real** — a app diz a
origem de cada taxa e podes guardar a tua
(`taxa-definir`), que passa a ter prioridade. Ícones
novos exclusivos: `video-app`, `livros` e `conversor`
(82 no total). Sem pacote novo (ffmpeg/stdlib já vinham
na imagem). Provado nos testes com ffplay/ffmpeg falsos,
epub real criado no teste (DRM recusado), calculadora
segura (injeção recusada) e conversor/moeda com taxa
própria; fotos em `~/workspace/linux26-photos/`.

## Fase 27 (2.5 build 27) — código, Git, Markdown, QR

**Código** (app Código + `cao-codigo`): editor **básico**
com **realce de sintaxe** por expressões regulares
(palavras-chave, texto, comentários, números, chamadas)
para Python, JavaScript, HTML, CSS, JSON, Bash, C e
Markdown; abrir/guardar/procurar, desfazer (Ctrl+Z).
Abrir um `.py`/`.js`/`.json`/`.html`/`.css`/`.sh` no
Ficheiros/Explorer abre esta app. **Honesto:** não é um
IDE — sem autocomplete, depurador, projetos nem executar
código; o realce por regex pode falhar em casos exóticos;
binários e ficheiros >2 MB são recusados.

**Git** (app Git + `cao-git`): interface simples sobre o
**git real** da imagem (pacote `git`): estado, iniciar
repositório, adicionar (stage), **confirmar** (commit só
do preparado), registos, ramos, diferenças e identidade
**local** do repositório. **Honesto:** só local e básico —
sem push/pull/clone/merge/rebase, sem rede nem
credenciais, nada forçado; commit sem nada preparado ou
sem identidade é recusado (nunca inventa o autor).
Sincronizar com GitHub é com o git completo no Terminal.

**Markdown** (app Markdown + `cao-markdown`): editor com
**pré-visualização ao lado** (títulos, negrito/itálico,
código, listas, citações, ligações) e exportação para
**HTML autónomo e seguro**: HTML cru é escapado (scripts
nunca passam), ligações só http/https/mailto
(`javascript:` fica texto), imagens não carregam (só o
texto alternativo). Abrir um `.md` abre esta app.
**Honesto:** subconjunto básico — sem tabelas, notas de
rodapé, matemática nem extensões completas.

**QR** (app QR + `cao-qr`): **gerador próprio** em Python
puro, offline (modo byte UTF-8, correção M, versões
1–10, até **213 bytes**; texto maior é recusado, nunca
truncado) com PNG via Pillow, e **leitor de imagem** via
`zbarimg` (pacote `zbar-tools`). **Honesto:** sem câmara
ao vivo (só ficheiro de imagem); o conteúdo lido é
mostrado e **nunca aberto sozinho** — confirma links
antes de abrir. Ícones novos exclusivos: `codigo`, `git`,
`markdown` e `qr` (86 no total). Pacotes novos: `git` e
`zbar-tools`. Provado nos testes com git real (init/
add/commit/log), Markdown com script escapado e link
`javascript:` recusado, realce por tokens e QR gerado
relido por descodificador independente nas fronteiras
das versões 1–10; fotos em `~/workspace/linux27-photos/`.

## Fase 28 (2.6 build 28) — desenho, mapa mental, cartões, tradutor

**Desenho** (app Desenho + `cao-desenho`): mão livre com
cores, espessura, **borracha**, formas (linha/retângulo/
elipse), desfazer e limpar; guarda **PNG** via Pillow
(tracos JSON → PNG na CLI, telas novas, info de imagem).
**Honesto:** raster básico — sem camadas, sem vetores
editáveis, sem pressão da caneta nem filtros
profissionais.

**Mapa mental** (app Mapa mental + `cao-mapamental`):
quadro de **nós ligados** que se arrastam, adicionar/
remover, Shift+clique liga dois nós; guardado em JSON
local, exporta **SVG** (texto escapado) e esboço em
texto. **Honesto:** um utilizador, sem colaboração em
tempo real, sem imagens nos nós nem sincronização.

**Cartões** (app Cartões + `cao-cartoes`): flashcards
locais por baralho, virar cartão, **repetição espaçada
por caixas de Leitner** (acertar adia 1/2/4/7/14 dias,
falhar volta para hoje), importar TSV
(frente⇥verso) e estatísticas. **Honesto:** Leitner
simples, não é o algoritmo do Anki; sem imagens/áudio
nos cartões nem sincronização.

**Tradutor offline** (app Tradutor + `cao-tradutor`):
**dicionário PT↔EN** guardado na app (palavras e frases
comuns) + dicionário pessoal, nos dois sentidos, sem
rede; palavras desconhecidas ficam marcadas
`[palavra?]`. **Honesto:** é um dicionário básico, **não
é tradução fluente** — sem gramática, sem contexto, sem
conjugação de verbos. Ícones novos exclusivos: `desenho`,
`mapamental`, `cartoes` e `tradutor` (90 no total). Sem
pacote novo (stdlib/Pillow já vinham na imagem). Provado
nos testes com PNG de traços/formas e limites, mapa com
SVG escapado, Leitner com datas e tradutor com
desconhecida marcada e palavra pessoal; fotos em
`~/workspace/linux28-photos/`.

## Fase 29 (2.7 build 29) — jogos pequenos + Sobre polida

**Jogos** (app Jogos + `cao-minijogos`): três clássicos
locais numa janela — **Snake** (setas/WASD, pausa, botões
de direção), **Campo minado** 9×9 com 10 minas (primeiro
clique sempre seguro, clique direito põe bandeira,
revelação em cascata nas casas vazias) e **2048** 4×4
(setas/WASD, fusão clássica, peças 2/4). A lógica é pura
na CLI (`snake_passo`, `campo_tabuleiro/revelar`,
`jogo2048_mover`) e testável sem GUI; **recordes locais**
em `~/.config/cao/minijogos.json` (campo minado guarda o
melhor tempo). **Honesto:** jogos pequenos e locais —
sem multiplayer, sem contas, sem compras, sem rede.

**Sobre este C_A OS** (Definições → Sistema → Sobre):
página polida com versão/build/**canal**, base Debian
honesta, processador, memória, disco, kernel,
**arquitetura, nome do PC, utilizador e tempo ligado**,
botão **Copiar** (resumo sem palavras-passe nem dados
pessoais) e atalhos para **C_A Update** e **Jogos**.
Ícone novo exclusivo: `jogos` (91 no total). Sem pacote
novo (stdlib). Provado nos testes com passos do Snake
(comer/parede/corpo), campo minado com primeiro clique
seguro e cascata, fusões do 2048 nas 4 direções e
recordes; fotos em `~/workspace/linux29-photos/`.

## Fase 32 (3.0 build 32) - Tarefas, lembretes e saude

- `cao-tarefas`: adicionar com prioridade/prazo, listar (atrasadas
  marcadas), concluir/reabrir/remover com confirmacao, estatisticas,
  exportar Markdown. Local, sem conta nem nuvem.
- `cao-lembretes`: adicionar/listar/devidos/concluir. Sem demonio:
  nao avisa com o OS fechado, mostra os devidos ao abrir.
- `cao-saude estado`: disco, memoria, carga e uptime de /proc;
  diagnostico de leitura, nao repara nada sozinho.
- App **Tarefas e lembretes** no shell + 3 icones exclusivos novos
  (96 no total).

## Fase 31 (2.9 build 31) - C_A Tools

Pen de update limpo tipo 3uTools: `sudo cao-tools criar-pen
--iso cao-os.iso --disco /dev/sdX --versao 2.8 --modo preservar`
verifica o SHA-256 contra SHA256SUMS.txt, grava a ISO bootavel e
cria particao CAO-TOOLS com o pedido. Arrancar pela pen e
`sudo cao-tools aplicar --disco /dev/sdY` faz backup de /home
para a pen, reinstala (cao-instalar) e permite restaurar dados.
Modo limpo nao repoe dados. Confirmacao: nome exato + SIM;
recusa disco do sistema/live. Honesto: reinstalar apaga a
particao do sistema; preservar = backup + reposicao.
## Fase 30 (2.8 build 30) — Java built-in + TLauncher

**Java built-in**: a imagem traz `default-jre` (runtime gráfico,
com as libs GUI que o headless não tem — é o que o TLauncher e o
Minecraft precisam) e `default-jdk-headless` (`javac` para
compilar, sem o peso do JDK gráfico completo). Instalações
antigas ganham o Java no próximo update: o `cao-update` instala
os dois pacotes via apt se `java`/`javac` ainda faltarem (e
regenera os ícones exclusivos, 92 no total). ISO nova já o traz
de origem. A ISO fica maior (Java pesa centenas de MB).

**TLauncher** (dock/Launchpad/Spotlight + `cao-tlauncher
[abrir|estado|nota]`): launcher **não oficial de terceiros, sem
ligação a Mojang/Microsoft** — não vem na imagem; no 1.º clique
descarrega o jar do site oficial (tlauncher.org) para
`~/.local/share/tlauncher` e arranca com o Java built-in.
Aceita jar direto ou zip com o jar dentro; download que não
seja jar reconhecível é recusado com erro honesto. Usa-o com a
tua conta Minecraft licenciada — o C_A OS não contorna
autenticação nenhuma. Ícone exclusivo novo `tlauncher` (cubo
genérico + T, sem copiar o logótipo). Inclui ainda o teclado PT
por defeito com botões PT/US e o perfil local genérico
(Cao_Atrevido/ADMIN só para o Miguel).

## Fase 36 (3.4 build 36) — segurança em três muralhas

A ideia do pai do Miguel: cada OS tem uma coisa única; a nossa é
tentar chegar o mais perto possível de um sistema inviolável —
sem fingir que 100% existe. Três muralhas (`cao-seguranca` +
app **Segurança** no shell + ícone exclusivo novo, 98 no total):

1. **Firewall fechada por defeito**: `cao-seguranca.service`
   aplica no arranque (uma vez, com marcador) ufw com entrada e
   encaminhamento **negados**, saída permitida (updates/apps),
   registo ligado. Abrir portas: `cao-firewall permitir 22/tcp`.
2. **Sandbox de apps**: `cao-seguranca sandbox -- CMD` corre o
   comando em bubblewrap — sistema só de leitura, casa vazia,
   **sem rede** (`--rede` abre a pedido), ficheiros só numa
   pasta escolhida (`--pasta` leitura, `--pasta-escrita`).
   Sem bubblewrap, recusa em vez de correr sem isolamento.
3. **Arranque verificado (verificações)**: Secure Boot, TPM e
   LUKS detetados; manifesto SHA-256 de `/boot`
   (`arranque guardar`/`verificar`) deteta alterações.

**Honesto:** a ISO/GRUB continuam não assinados para Secure
Boot e nenhum sistema é inviolável; isto são três muralhas a
sério (rede, apps, arranque), não uma promessa impossível.
Pacotes novos: `bubblewrap`, `mokutil`.

## Fase 44 (4.2 build 44) — remoto entre PCs + Ethernet

**Ambiente de trabalho remoto** (`cao-remoto` + app **Remoto e
Ethernet**): no PC que partilha, `cao-remoto partilhar` gera um
PIN novo de 8 dígitos, escuta só no IP da rede local durante
30 minutos para **uma** ligação e exige **aprovação num popup
neste ecrã** quando alguém liga; a firewall só abre para a
sub-rede local enquanto a sessão vive e fecha no fim (PIN
apagado). No outro PC, `cao-remoto descobrir` encontra PCs a
partilhar por mDNS e `cao-remoto ligar IP PIN` abre o
visualizador. **Honesto:** VNC não é TLS — o tráfego dentro da
rede local não tem encriptação forte; usa só em rede de casa de
confiança, nunca pela internet nem com port-forwarding.

**Ethernet**: `cao-remoto ethernet` deteta placas de cabo
(cabo ligado?, velocidade/duplex, IP e gateway) e
`cao-remoto ethernet ligar` levanta a interface e pede IP por
DHCP. Nas Definições → Rede e Internet o Ethernet aparece com
botões para detetar/ligar, e o indicador da barra mostra
"Ethernet ●" quando há cabo. Pacotes novos: `x11vnc`,
`tigervnc-viewer`, `avahi-utils`, `iproute2` (o updater
instala-os em instalações antigas).

## Versão 27.1 (build 54) — loja Debian + Launchpad automático, jogos offline na app

Loja: `cao-loja instalar|remover|info|instaladas` (valida o nome do pacote e
diz que app entrou no Launchpad) e `cao-loja-real launchpad`. O shell lê os
`.desktop` a sério (utilizador > Flatpak > sistema; `Name[pt]`, ícone real do
tema hicolor, `TryExec`, `Hidden`/`NoDisplay`/`OnlyShowIn`, `Terminal=true`
abre no xterm, Exec por argv sem shell): instalar na loja = aparecer no
Launchpad/Spotlight com o ícone da app, remover = sair. App C_A: jogos
offline (Snake, 2048, Memória, Galo vs PC) em `site/app/jogos.js`, precache
no service worker `cao-app-v32` — jogam sem rede e sem conta, recordes só no
aparelho.

## Versão 27.0 (build 53) — novo esquema 27.x

Deixamos as fases: a partir de agora o C_A OS usa versões **27.x** (27.0, 27.1, 27.2…). O número de build continua sem saltos (52 → 53) e o updater compara versões numericamente, por isso 27.0 é mais novo que 5.0 e o aviso de update no arranque funciona igual. Esta publicação é só a renumeração (VERSION, site, docs), sem mudanças de funcionalidade.
