# Instalar o C_A OS sem pen (protótipo 0.1 — EXPERIMENTAL)

Pedido do Miguel (29 dez 2026): instalar o C_A OS sem ir ao Rufus e sem
pen, como o Windows se instala a partir do Windows. Escolheu a opção B
(saltar a fase da pen de 1 clique).

> ⚠️ **Protótipo.** Primeiro num PC de teste/VM que possas recuperar,
> ligado à corrente, com cópia de segurança. Não é ainda para o PC da
> clínica, do amigo ou de pessoas normais. O Windows **não** é apagado:
> instala ao lado (dual-boot) e continua a ser o arranque por defeito.

## Como funciona

1. **Verificar** (não altera nada): UEFI, disco GPT interno, ESP,
   BitLocker, espaço encolhível do C:, bateria/corrente, reinício
   pendente, WinRE ativo. Qualquer bloqueio → para e explica.
2. **Descarregar + verificar**: ISO oficial `iso-latest` + SHA-256
   oficial, **antes** de mexer em partições. Hash errado → apaga e para.
3. **Encolher o C:** com `Resize-Partition` (o motor da Gestão de
   Discos do Windows — nunca encolhemos NTFS a partir do Linux).
4. **Partição `CAO-INSTALL`** (4 GiB, FAT32) com o sistema live
   (`live/vmlinuz`, `initrd.img`, `filesystem.squashfs`, hashes
   conferidos depois da cópia) **e a partição do C_A OS** (o resto,
   criada sem formatar e sem letra). O Linux nunca mexe na tabela de
   partições do disco onde está a correr: formata só a partição cujo
   UniqueId GPT ficou registado no `CAO-SEM-PEN.json` do meio live.
5. **ESP**: shim (assinado Microsoft) + GRUB (assinado Debian) em
   `\EFI\C_AOS`, stub em `\EFI\debian\grub.cfg` só se não existir.
   Secure Boot pode ficar ligado. Nunca sobrescreve ficheiros.
6. **Entrada UEFI de uma só vez** (`bcdedit /copy {bootmgr}` +
   `bootsequence`): o próximo reinício arranca o instalador; o
   defeito continua a ser o Windows. Se o instalador não arrancar,
   reiniciar outra vez volta ao Windows.
7. No live, `cao.sempen=1` + etiqueta `CAO-INSTALL` fazem o
   `cao-instalar` aceitar o mesmo disco **só na partição preparada**
   (Windows/ESP/`CAO-INSTALL` intocados; `apagar` recusado; sem LUKS
   neste protótipo). A `CAO-INSTALL` fica como partição de recuperação.

Layout resultante: `ESP | C: (Windows) | CAO-INSTALL 4 GiB | C_A OS`.
Remover a `CAO-INSTALL` depois devolve esses 4 GiB ao C: (estão
encostados); o espaço do C_A OS instalado não é tocado pelo Desfazer.

## BitLocker (regra dura)

Se o C: estiver encriptado/protegido, o programa **recusa**. Razões:
o GRUB não lê volumes BitLocker, e alterar partições/arranque pode
pedir a chave de recuperação no próximo arranque do Windows. Neste
protótipo não suspendemos nem desencriptamos por ti. Caminho: guardar
a chave (conta Microsoft → dispositivos), desencriptar o C: nas
Definições, ou esperar pela versão com suporte BitLocker pensado
(suspender protectores + chave confirmada + testes próprios).

## Desfazer / recuperação

- **Antes de reiniciar ou se voltares ao Windows:** botão
  *Desfazer preparação* (ou `Instalar-CA-OS.ps1 -Desfazer`). Remove só
  o que foi registado em `C:\ProgramData\C_A-OS-Instalar\estado.json`
  e verificado (GUID da entrada, ficheiros criados na ESP, partição
  com UniqueId + etiqueta `CAO-INSTALL`), devolve o espaço ao C: até
  ao tamanho original e repõe o Arranque Rápido. Logs e cópia do BCD
  ficam na mesma pasta.
- **Falha a meio da preparação:** tenta desfazer automaticamente e
  escreve no log o que fez/não fez.
- **O instalador live não arranca:** reinicia — a entrada era de uma
  só vez, o Windows volta. Depois Desfazer e mandar o log.
- **Windows pede chave de recuperação:** usa a chave guardada da conta
  Microsoft. (Com BitLocker ativo nem começamos; isto é para
  encriptação ativada depois ou firmware que mudou.)
- **Último recurso:** Ambiente de Recuperação do Windows (WinRE,
  exigido ativo na verificação) → Reparação do arranque; a cópia
  `bcd-backup` em ProgramData só deve ser importada
  (`bcdedit /import`) por quem sabe o que está a fazer — substitui a
  configuração de arranque inteira.
- A pen continua a ser o socorro universal: ISO oficial + Rufus/DD.

## O que falta para sair do protótipo

- [ ] Teste real em Windows (VM Windows + PC sacrificável): verificar,
      preparar, reiniciar, instalar, dual-boot, desfazer.
- [ ] ISO nova com o `cao-instalar` sem-pen (esta pasta + patch do
      instalador entram numa versão do OS; a ISO 27.12.45 ainda recusa
      o disco live, por isso **ainda não uses isto com a ISO atual**).
- [x] `setup.exe` na raiz da ISO (29 dez 2026, `iso-setup/`): janela
      PT/EN + avisos, abre este preparador com `-FonteLocal` (sem
      descarregar outra vez). Compilado no build da ISO; falta o
      teste num Windows real. Assinatura: rota SignPath; SmartScreen
      avisa até haver assinatura/reputação (sem self-signed).
- [ ] Suporte BitLocker pensado ou página que guie a desencriptação.
- [ ] Teste com pessoa normal, sozinha, cronometrado.

## Ficheiros

- `Instalar-CA-OS.bat` — duplo clique (pede administrador).
- `Instalar-CA-OS.ps1` — janela + `-Verificar` (só relatório) +
  `-Desfazer`. PowerShell nativo do Windows, sem Python nem instalações.
