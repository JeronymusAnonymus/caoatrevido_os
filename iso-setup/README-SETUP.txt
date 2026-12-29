C_A OS - setup.exe desta ISO / this ISO's setup.exe
====================================================

PORTUGUES
---------
O que e: abriste a ISO do C_A OS no Windows. O setup.exe prepara a
instalacao do C_A OS AO LADO do Windows (dual-boot), sem pen e sem
Rufus. O Windows nao e apagado e continua a ser o arranque por
defeito: se algo correr mal, reiniciar volta ao Windows.

Antes de tudo:
1. So usa ISO do link oficial do C_A OS e confere o SHA-256 dela
   contra o SHA256SUMS.txt da mesma pagina de download.
   No PowerShell:  Get-FileHash .\cao-os-0.1-amd64.iso
2. Copia de seguranca dos ficheiros importantes, fora deste PC.
3. Chave de recuperacao da conta Microsoft/BitLocker guardada.
4. PC ligado a corrente. Guarda o trabalho e fecha programas.
5. PROTOTIPO: primeiro numa VM ou PC de teste que possas recuperar.
   Nunca estrear no PC da clinica, do trabalho ou de um amigo.
   Ainda nao foi provado num Windows real de outra pessoa.

Como usar:
- Duplo clique em setup.exe (o Windows pede administrador: o
  preparador mexe em particoes/arranque, com verificacao e Desfazer).
- "Verificar o PC" primeiro: nao altera nada. Diz se o PC serve
  (UEFI, disco GPT, espaco, WinRE) e RECUSA se o BitLocker/
  encriptacao estiver ativo no C: - nunca suspende nem desencripta
  por ti. Nesse caso: guarda a chave e desencripta nas Definicoes,
  ou espera pela versao que trata BitLocker.
- "Preparar dual-boot": encolhe o C: com a ferramenta do Windows,
  cria a particao CAO-INSTALL, guarda copia do arranque (BCD) e
  ponto de restauro, e agenda UM arranque para o instalador.
- "Desfazer preparacao": remove a entrada de arranque e a
  CAO-INSTALL e devolve o espaco ao C:. Nao remove um C_A OS ja
  instalado.

SmartScreen (aviso azul): este setup ainda nao tem assinatura
digital reconhecida (rota gratuita SignPath em curso), por isso o
Windows pode dizer "O Windows protegeu o seu PC". Isto acontece com
programas novos sem reputacao. SO continua se a ISO veio do link
oficial e o SHA-256 confere: "Mais informacoes" -> "Executar mesmo
assim". Se veio de outro sitio, apaga e descarrega do oficial.

Alternativa sem mexer no disco: grava esta ISO numa pen (Rufus/DD)
e arranca pela pen para experimentar sem instalar.

ENGLISH
-------
What this is: you opened the C_A OS ISO in Windows. setup.exe
prepares installing C_A OS NEXT TO Windows (dual-boot), no USB
stick, no Rufus. Windows is not erased and stays the default boot:
if anything goes wrong, restarting returns to Windows.

Before anything:
1. Only use the ISO from the official C_A OS link, and check its
   SHA-256 against SHA256SUMS.txt from the same download page.
   In PowerShell:  Get-FileHash .\cao-os-0.1-amd64.iso
2. Back up important files, outside this PC.
3. Save your Microsoft account / BitLocker recovery key.
4. Plug into power. Save work and close programs.
5. PROTOTYPE: first in a VM or a test PC you can recover. Never
   first-try it on a clinic, work or a friend's PC. It has not yet
   been proven on someone else's real Windows.

How to use:
- Double-click setup.exe (Windows asks for administrator: the tool
  changes partitions/boot, with checks and Undo).
- "Check this PC" first: changes nothing. It says whether the PC
  qualifies (UEFI, GPT disk, space, WinRE) and REFUSES if BitLocker/
  device encryption is on for C: - it never suspends or decrypts for
  you. Then: save the key and decrypt in Settings, or wait for the
  version that handles BitLocker.
- "Prepare dual-boot": shrinks C: with Windows' own tool, creates
  the CAO-INSTALL partition, saves a boot (BCD) backup and a restore
  point, and schedules ONE boot into the installer.
- "Undo preparation": removes the boot entry and CAO-INSTALL and
  gives the space back to C:. It does not remove an installed C_A OS.
- The preparation window is currently in Portuguese. Its buttons:
  "Verificar o PC" = Check this PC; "Preparar e reiniciar" = Prepare
  and restart; "Desfazer preparacao" = Undo preparation. The three
  checkboxes confirm: backup made; recovery key saved; test PC
  plugged into power. All three are required before preparing.

SmartScreen (blue warning): this setup does not yet have a
recognized digital signature (free SignPath route in progress), so
Windows may say "Windows protected your PC". That happens to new
programs without reputation. ONLY continue if the ISO came from the
official link and its SHA-256 matches: "More info" -> "Run anyway".
If it came from anywhere else, delete it and get the official one.

No-disk-changes alternative: write this ISO to a USB stick
(Rufus/DD) and boot from it to try C_A OS without installing.
