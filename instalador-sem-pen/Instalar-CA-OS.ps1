<#
C_A OS - Instalar sem pen (prototipo 0.1, EXPERIMENTAL)
=========================================================
Instala o C_A OS ao lado do Windows SEM pen USB, a partir do Windows:

  1. Verifica o PC (UEFI/GPT, BitLocker, espaco, bateria, WinRE...).
     Se alguma verificacao falhar, PARA sem alterar nada.
  2. Descarrega a ISO oficial e verifica o SHA-256 (antes de mexer
     em particoes).
  3. Encolhe o C: com a ferramenta do proprio Windows
     (Resize-Partition - o mesmo motor da Gestao de Discos).
  4. Cria uma particao FAT32 CAO-INSTALL (4 GiB) com o sistema live
     e deixa o resto do espaco livre para o C_A OS.
  5. Copia shim+GRUB assinados para a ESP (\EFI\C_AOS) e cria uma
     entrada de arranque UEFI de UMA SO VEZ (bootsequence). O Windows
     continua a ser o arranque por defeito: se algo correr mal,
     reiniciar volta ao Windows.
  6. Reinicia para o instalador live, que instala so no espaco livre
     ao lado do Windows (cao-instalar modo "lado", cao.sempen=1).

Desfazer (-Desfazer ou botao na janela): remove a entrada UEFI, os
ficheiros que criamos na ESP e a particao CAO-INSTALL, e devolve o
espaco ao C:. So remove coisas registadas no estado e verificadas
(etiqueta/UniqueId/GUID) - nunca apaga particoes "parecidas".

Regras duras (nao remover):
  - BitLocker/encriptacao ativa no C: -> RECUSA. O GRUB nao le
    volumes BitLocker e mexer em particoes pode pedir a chave de
    recuperacao. Neste prototipo nao suspendemos nem desencriptamos
    por ti.
  - Nunca formata nada excepto a particao CAO-INSTALL acabada de criar.
  - Nunca muda o arranque por defeito (so bootsequence de uma vez).
  - Nunca sobrescreve ficheiros existentes na ESP.
  - Download e hash verificados ANTES de encolher o C:.
  - Falha a meio -> tenta desfazer automaticamente e diz o que fez.

Uso:
  Instalar-CA-OS.bat              janela (duplo clique)
  powershell -File Instalar-CA-OS.ps1 -Verificar   so relatorio, nao altera
  powershell -File Instalar-CA-OS.ps1 -Desfazer    desfazer preparacao
#>
[CmdletBinding()]
param(
    [switch]$Verificar,
    [switch]$Desfazer,
    [int]$TamanhoGiB = 40,
    # Raiz de uma ISO do C_A OS ja montada (setup.exe da ISO passa isto):
    # usa live/ + EFI/debian/ locais em vez de descarregar ~1,5 GB.
    # A integridade da ISO confere-se pelo SHA-256 oficial ANTES de
    # montar; aqui validamos presenca/tamanho e hashes copia a copia.
    [string]$FonteLocal = ''
)
$ErrorActionPreference = 'Stop'
$script:Versao = '0.1-prototipo'
$script:EstadoDir = Join-Path $env:ProgramData 'C_A-OS-Instalar'
$script:EstadoFicheiro = Join-Path $script:EstadoDir 'estado.json'
$script:IsoUrl = 'https://github.com/JeronymusAnonymus/caoatrevido_os/releases/download/iso-latest/cao-os-0.1-amd64.iso'
$script:SumsUrl = 'https://github.com/JeronymusAnonymus/caoatrevido_os/releases/download/iso-latest/SHA256SUMS.txt'
$script:StagingGiB = 4
$script:MinTotalGiB = 24   # 4 staging + 20 para o C_A OS
$script:Log = $null

function Write-Log([string]$Msg) {
    $linha = "[{0}] {1}" -f (Get-Date -Format 'HH:mm:ss'), $Msg
    Write-Host $linha
    if ($script:Log) { Add-Content -LiteralPath $script:Log -Value $linha -Encoding UTF8 }
    if ($script:CaixaLog) {
        $script:CaixaLog.AppendText($linha + "`r`n")
        $script:CaixaLog.SelectionStart = $script:CaixaLog.TextLength
        $script:CaixaLog.ScrollToCaret()
        [System.Windows.Forms.Application]::DoEvents()
    }
}
function Assert-Admin {
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    $p = New-Object Security.Principal.WindowsPrincipal($id)
    if (-not $p.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        throw 'Preciso de administrador. Abre pelo Instalar-CA-OS.bat (pede elevacao) ou corre o PowerShell como administrador.'
    }
}
function Get-Estado {
    if (Test-Path -LiteralPath $script:EstadoFicheiro) {
        return Get-Content -LiteralPath $script:EstadoFicheiro -Raw | ConvertFrom-Json
    }
    return $null
}
function Save-Estado($Estado) {
    New-Item -ItemType Directory -Force -Path $script:EstadoDir | Out-Null
    $Estado | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $script:EstadoFicheiro -Encoding UTF8
}

# ---------------------------------------------------------------- preflight
function Get-Factos {
    $f = [ordered]@{}
    $f.WindowsBuild = [int](Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion').CurrentBuild
    try { $f.Firmware = (Get-ComputerInfo -Property BiosFirmwareType).BiosFirmwareType } catch { $f.Firmware = 'Desconhecido' }
    $sb = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\SecureBoot\State' -ErrorAction SilentlyContinue
    $f.SecureBoot = if ($sb -and $sb.UEFISecureBootEnabled -eq 1) { 'Ligado' } else { 'Desligado' }
    $partC = Get-Partition -DriveLetter C
    $disco = Get-Disk -Number $partC.DiskNumber
    $f.DiscoNumero = $partC.DiskNumber
    $f.DiscoModelo = $disco.FriendlyName
    $f.DiscoBus = "$($disco.BusType)"
    $f.Tabela = "$($disco.PartitionStyle)"
    $f.CTamanhoGiB = [math]::Round($partC.Size / 1GB, 1)
    $volC = Get-Volume -DriveLetter C
    $f.CLivreGiB = [math]::Round($volC.SizeRemaining / 1GB, 1)
    $sup = Get-PartitionSupportedSize -DriveLetter C
    $f.CEncolhivelGiB = [math]::Round(($partC.Size - $sup.SizeMin) / 1GB, 1)
    # BitLocker: modulo proprio; sem modulo, manage-bde.
    $f.BitLocker = 'Desconhecido'
    try {
        $bl = Get-BitLockerVolume -MountPoint 'C:' -ErrorAction Stop
        if ($bl.VolumeStatus -eq 'FullyDecrypted' -and $bl.ProtectionStatus -eq 'Off') { $f.BitLocker = 'Desligado' }
        else { $f.BitLocker = "Ativo ($($bl.VolumeStatus)/$($bl.ProtectionStatus))" }
    } catch {
        $saida = & manage-bde -status C: 2>&1 | Out-String
        if ($saida -match 'Protection Off|Prote..o Desligada|Fully Decrypted|Totalmente Desencriptado') { $f.BitLocker = 'Desligado' }
        elseif ($saida -match 'Protection On|Fully Encrypted') { $f.BitLocker = 'Ativo' }
    }
    $power = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Power' -ErrorAction SilentlyContinue
    $f.ArranqueRapido = if ($power -and $power.HiberbootEnabled -eq 1) { 'Ligado' } else { 'Desligado' }
    $f.ReinicioPendente = (Test-Path 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Component Based Servicing\RebootPending') -or
        (Test-Path 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\WindowsUpdate\Auto Update\RebootRequired')
    $bat = Get-CimInstance Win32_Battery -ErrorAction SilentlyContinue
    $f.Bateria = if (-not $bat) { 'Sem bateria (PC fixo)' }
                 elseif ($bat.BatteryStatus -eq 2) { 'Ligado a corrente' }
                 else { "So bateria ($($bat.EstimatedChargeRemaining)%)" }
    $re = & reagentc /info 2>&1 | Out-String
    $f.WinRE = if ($re -match 'Enabled|Ativado') { 'Ativo' } else { 'Desativado/desconhecido' }
    $esp = Get-Partition -DiskNumber $partC.DiskNumber | Where-Object {
        $_.GptType -eq '{c12a7328-f81f-11d2-ba4b-00a0c93ec93b}' } | Select-Object -First 1
    $f.ESP = if ($esp) { "Particao $($esp.PartitionNumber), $([math]::Round($esp.Size/1MB)) MiB" } else { 'Nao encontrada' }
    $f.EstadoAnterior = if (Get-Estado) { 'Existe preparacao anterior (usa Desfazer primeiro)' } else { 'Nenhuma' }
    return $f
}

function Test-Preflight($F, [int]$TotalGiB) {
    # Devolve lista de bloqueios. Vazia = pode avancar.
    $b = @()
    if ($F.WindowsBuild -lt 19041) { $b += "Windows demasiado antigo (build $($F.WindowsBuild)); preciso de Windows 10 2004+ ou Windows 11." }
    if ($F.Firmware -ne 'Uefi') { $b += "Firmware nao e UEFI ($($F.Firmware)). Sem pen so funciona em UEFI; usa a pen para BIOS antigo." }
    if ($F.Tabela -ne 'GPT') { $b += "Disco do Windows nao e GPT ($($F.Tabela)). Recuso mexer." }
    if ($F.DiscoBus -eq 'USB') { $b += 'O Windows esta num disco USB. Recuso.' }
    if ($F.BitLocker -ne 'Desligado') {
        $b += "BitLocker/encriptacao no C: esta '$($F.BitLocker)'. RECUSO: o arranque do C_A OS nao le volumes BitLocker e mexer em particoes pode pedir a chave de recuperacao. Guarda a chave (conta Microsoft > dispositivos), e ou desencriptas o C: (Definicoes > Privacidade e seguranca > Encriptacao do dispositivo) ou esperas pela versao que trata BitLocker. Nao suspendemos por ti neste prototipo."
    }
    if ($F.ESP -eq 'Nao encontrada') { $b += 'Nao encontrei a particao EFI (ESP) no disco do Windows. Recuso.' }
    if ($TotalGiB -lt $script:MinTotalGiB) { $b += "Tamanho pedido ${TotalGiB} GiB e pouco: minimo $($script:MinTotalGiB) GiB (4 instalador/recuperacao + 20 C_A OS)." }
    if ($F.CEncolhivelGiB -lt $TotalGiB) {
        $b += "O Windows so deixa encolher o C: em $($F.CEncolhivelGiB) GiB (ficheiros fixos no fim do disco podem limitar). Preciso de $TotalGiB GiB. Liberta espaco, desativa temporariamente a hibernacao/restauro pode ajudar, ou escolhe um tamanho menor (minimo $($script:MinTotalGiB))."
    }
    if (($F.CLivreGiB - $TotalGiB) -lt 20) { $b += "Depois de encolher, o C: ficava com menos de 20 GiB livres. Liberta espaco ou escolhe tamanho menor." }
    if ($F.ReinicioPendente) { $b += 'Ha um reinicio do Windows pendente (atualizacoes). Reinicia primeiro e volta a abrir.' }
    if ($F.Bateria -like 'So bateria*') { $b += "O PC esta so a bateria ($($F.Bateria)). Liga o carregador: mexer em particoes sem corrente e pedir problemas." }
    if ($F.WinRE -ne 'Ativo') { $b += 'O Ambiente de Recuperacao do Windows (WinRE) nao esta ativo. Sem ele, se algo correr mal ficas sem reparacao do Windows. Ativa com: reagentc /enable (como administrador) e tenta outra vez.' }
    if ($F.EstadoAnterior -ne 'Nenhuma') { $b += $F.EstadoAnterior }
    return $b
}

function Show-Relatorio($F, $Bloqueios, [int]$TotalGiB) {
    Write-Log "=== Verificacao do PC (nada foi alterado) ==="
    foreach ($k in $F.Keys) { Write-Log ("  {0,-18} {1}" -f $k, $F[$k]) }
    Write-Log "  Tamanho pedido     $TotalGiB GiB (4 CAO-INSTALL + $($TotalGiB - $script:StagingGiB) livres para o C_A OS)"
    Write-Log "  Secure Boot pode ficar ligado: o shim e assinado pela Microsoft."
    if ($Bloqueios.Count -eq 0) {
        Write-Log 'RESULTADO: este PC pode preparar a instalacao sem pen.'
    } else {
        Write-Log 'RESULTADO: NAO posso avancar neste PC:'
        foreach ($x in $Bloqueios) { Write-Log "  - $x" }
    }
}

# ---------------------------------------------------------------- download
function Get-IsoVerificada {
    $dir = Join-Path $script:EstadoDir 'download'
    New-Item -ItemType Directory -Force -Path $dir | Out-Null
    $iso = Join-Path $dir 'cao-os-0.1-amd64.iso'
    $sums = Join-Path $dir 'SHA256SUMS.txt'
    Write-Log 'A descarregar a lista de verificacao (SHA256SUMS)...'
    Invoke-WebRequest -Uri $script:SumsUrl -OutFile $sums -UseBasicParsing
    $esperado = $null
    foreach ($linha in Get-Content -LiteralPath $sums) {
        if ($linha -match '^([0-9a-fA-F]{64})\s+\*?cao-os-0\.1-amd64\.iso') { $esperado = $Matches[1].ToLower() }
    }
    if (-not $esperado) { throw 'SHA256SUMS oficial nao traz a ISO esperada. Paro sem alterar nada.' }
    if ((Test-Path -LiteralPath $iso) -and
        (Get-FileHash -LiteralPath $iso -Algorithm SHA256).Hash.ToLower() -eq $esperado) {
        Write-Log 'ISO ja descarregada e verificada. Reutilizo.'
        return $iso
    }
    Write-Log 'A descarregar o C_A OS (~1,5 GB; depende da tua net)...'
    Invoke-WebRequest -Uri $script:IsoUrl -OutFile $iso -UseBasicParsing
    $real = (Get-FileHash -LiteralPath $iso -Algorithm SHA256).Hash.ToLower()
    if ($real -ne $esperado) {
        Remove-Item -LiteralPath $iso -Force
        throw "A ISO descarregada NAO confere com o SHA-256 oficial. Apaguei-a e parei sem alterar particoes."
    }
    Write-Log "ISO verificada (SHA-256 $($real.Substring(0,12))...)."
    return $iso
}

function Expand-Payload([string]$Iso) {
    $dest = Join-Path $script:EstadoDir 'payload'
    if (Test-Path -LiteralPath $dest) { Remove-Item -LiteralPath $dest -Recurse -Force }
    New-Item -ItemType Directory -Force -Path (Join-Path $dest 'live') | Out-Null
    New-Item -ItemType Directory -Force -Path (Join-Path $dest 'efi') | Out-Null
    $img = Mount-DiskImage -ImagePath $Iso -PassThru
    try {
        $letra = ($img | Get-Volume).DriveLetter
        if (-not $letra) { throw 'Nao consegui montar a ISO para extrair o instalador.' }
        $raiz = "${letra}:\"
        foreach ($nome in 'vmlinuz','initrd.img','filesystem.squashfs') {
            $origem = Join-Path $raiz "live\$nome"
            if (-not (Test-Path -LiteralPath $origem)) { throw "ISO sem live\$nome - nao e uma ISO do C_A OS compativel. Paro." }
            Copy-Item -LiteralPath $origem -Destination (Join-Path $dest "live\$nome")
        }
        $squash = Get-Item -LiteralPath (Join-Path $dest 'live\filesystem.squashfs')
        if ($squash.Length -ge 4GB) { throw 'filesystem.squashfs >= 4 GiB nao cabe em FAT32. Paro sem alterar particoes.' }
        foreach ($nome in 'shimx64.efi','grubx64.efi','mmx64.efi') {
            $origem = Join-Path $raiz "EFI\debian\$nome"
            if (-not (Test-Path -LiteralPath $origem)) { throw "ISO sem EFI\debian\$nome (cadeia Secure Boot). Paro." }
            Copy-Item -LiteralPath $origem -Destination (Join-Path $dest "efi\$nome")
        }
    } finally {
        Dismount-DiskImage -ImagePath $Iso -ErrorAction SilentlyContinue | Out-Null
    }
    Write-Log 'Instalador extraido da ISO verificada.'
    return $dest
}

function Expand-PayloadLocal([string]$Raiz) {
    # Payload a partir da ISO montada (setup.exe). Sem rede. So aceita
    # a estrutura de uma ISO C_A OS com cadeia Secure Boot; qualquer
    # falta -> para sem alterar particoes (ainda nao mexemos em nada).
    $dest = Join-Path $script:EstadoDir 'payload'
    if (Test-Path -LiteralPath $dest) { Remove-Item -LiteralPath $dest -Recurse -Force }
    New-Item -ItemType Directory -Force -Path (Join-Path $dest 'live') | Out-Null
    New-Item -ItemType Directory -Force -Path (Join-Path $dest 'efi') | Out-Null
    foreach ($nome in 'vmlinuz','initrd.img','filesystem.squashfs') {
        $origem = Join-Path $Raiz "live\$nome"
        if (-not (Test-Path -LiteralPath $origem)) { throw "Fonte local sem live\$nome - nao e uma ISO do C_A OS compativel. Paro sem alterar nada." }
        Copy-Item -LiteralPath $origem -Destination (Join-Path $dest "live\$nome")
        $a = (Get-FileHash -LiteralPath $origem -Algorithm SHA256).Hash
        $b = (Get-FileHash -LiteralPath (Join-Path $dest "live\$nome") -Algorithm SHA256).Hash
        if ($a -ne $b) { throw "Copia local de $nome nao confere. Paro sem alterar particoes." }
    }
    $squash = Get-Item -LiteralPath (Join-Path $dest 'live\filesystem.squashfs')
    if ($squash.Length -ge 4GB) { throw 'filesystem.squashfs >= 4 GiB nao cabe em FAT32. Paro sem alterar particoes.' }
    foreach ($nome in 'shimx64.efi','grubx64.efi','mmx64.efi') {
        $origem = Join-Path $Raiz "EFI\debian\$nome"
        if (-not (Test-Path -LiteralPath $origem)) { throw "Fonte local sem EFI\debian\$nome (cadeia Secure Boot). Paro sem alterar nada." }
        Copy-Item -LiteralPath $origem -Destination (Join-Path $dest "efi\$nome")
    }
    Write-Log 'Instalador extraido da ISO local montada (sem descarregar). Confere o SHA-256 da ISO no README-SETUP.txt.'
    return $dest
}

function New-GrubCfgStaging {
    return @'
# C_A OS sem pen: menu visivel (prototipo) na particao CAO-INSTALL.
set timeout=10
set default=0
menuentry "Instalar o C_A OS ao lado do Windows" {
    linux /live/vmlinuz boot=live components cao.sempen=1 live-media=/dev/disk/by-label/CAO-INSTALL cao.mode=graphical quiet splash loglevel=0 systemd.show_status=false console=tty0
    initrd /live/initrd.img
}
menuentry "Experimentar o C_A OS sem instalar" {
    linux /live/vmlinuz boot=live components cao.sempen=1 live-media=/dev/disk/by-label/CAO-INSTALL cao.mode=graphical quiet splash loglevel=0 systemd.show_status=false console=tty0
    initrd /live/initrd.img
}
menuentry "Voltar ao Windows" {
    search --no-floppy --file --set=root /EFI/Microsoft/Boot/bootmgfw.efi
    chainloader /EFI/Microsoft/Boot/bootmgfw.efi
}
'@
}
function New-GrubCfgStub {
    return @'
# Stub na ESP: encontra a particao CAO-INSTALL e passa para o menu dela.
search --no-floppy --label --set=root CAO-INSTALL
set prefix=($root)/boot/grub
configfile /boot/grub/grub.cfg
'@
}

# ---------------------------------------------------------------- preparar
function Invoke-Preparar([int]$TotalGiB) {
    Assert-Admin
    New-Item -ItemType Directory -Force -Path $script:EstadoDir | Out-Null
    $script:Log = Join-Path $script:EstadoDir ("log-{0}.txt" -f (Get-Date -Format 'yyyyMMdd-HHmmss'))
    $factos = Get-Factos
    $bloqueios = Test-Preflight $factos $TotalGiB
    Show-Relatorio $factos $bloqueios $TotalGiB
    if ($bloqueios.Count -gt 0) { throw 'Verificacao falhou. Nada foi alterado.' }

    $estado = [ordered]@{
        versao = $script:Versao; fase = 'inicio'; criado = (Get-Date).ToString('s')
        discoNumero = $factos.DiscoNumero; totalGiB = $TotalGiB
        cTamanhoOriginalBytes = (Get-Partition -DriveLetter C).Size
        arranqueRapidoOriginal = $factos.ArranqueRapido
        stagingUniqueId = $null; stagingLetra = $null; rootUniqueId = $null
        entradaGuid = $null; espFicheirosCriados = @(); stubDebianCriado = $false
    }
    Save-Estado $estado
    try {
        if ($FonteLocal) {
            $payload = Expand-PayloadLocal $FonteLocal
        } else {
            $iso = Get-IsoVerificada
            $payload = Expand-Payload $iso
        }

        Write-Log 'A guardar copia da configuracao de arranque (BCD) e ponto de restauro...'
        & bcdedit /export (Join-Path $script:EstadoDir 'bcd-backup') | Out-Null
        try {
            Enable-ComputerRestore -Drive 'C:\' -ErrorAction Stop
            Checkpoint-Computer -Description 'Antes de instalar C_A OS sem pen' -RestorePointType 'MODIFY_SETTINGS' -ErrorAction Stop
            Write-Log 'Ponto de restauro criado.'
        } catch { Write-Log "Aviso: nao consegui criar ponto de restauro ($($_.Exception.Message)). A copia BCD ficou guardada." }

        if ($factos.ArranqueRapido -eq 'Ligado') {
            Set-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Power' -Name HiberbootEnabled -Value 0
            Write-Log 'Arranque Rapido desligado (o Desfazer repoe). Evita o Windows hibernado a bloquear discos.'
        }

        $novoC = [uint64]($estado.cTamanhoOriginalBytes - $TotalGiB * 1GB)
        Write-Log "A encolher o C: em $TotalGiB GiB com a ferramenta do Windows..."
        Resize-Partition -DriveLetter C -Size $novoC
        $estado.fase = 'c-encolhido'; Save-Estado $estado

        Write-Log 'A criar a particao CAO-INSTALL (4 GiB, FAT32)...'
        $staging = New-Partition -DiskNumber $factos.DiscoNumero -Size ($script:StagingGiB * 1GB) -AssignDriveLetter
        $estado.stagingUniqueId = $staging.UniqueId
        $estado.stagingLetra = $staging.DriveLetter
        Save-Estado $estado
        # Formata SO a particao acabada de criar, confirmada por UniqueId.
        $confirma = Get-Partition -DiskNumber $factos.DiscoNumero |
            Where-Object { $_.UniqueId -eq $estado.stagingUniqueId }
        if (-not $confirma -or $confirma.DriveLetter -eq 'C') { throw 'A particao nova nao confere. Paro e desfaco.' }
        Format-Volume -DriveLetter $staging.DriveLetter -FileSystem FAT32 -NewFileSystemLabel 'CAO-INSTALL' -Confirm:$false | Out-Null
        # Particao do C_A OS: criada aqui (Windows) SEM formatar e sem
        # letra. O instalador live formata so esta, identificada pelo
        # UniqueId GPT registado - assim o Linux nunca mexe na tabela
        # de particoes do disco onde esta a correr.
        $rootGiB = $TotalGiB - $script:StagingGiB
        Write-Log "A criar a particao do C_A OS ($rootGiB GiB, sem formatar)..."
        $root = New-Partition -DiskNumber $factos.DiscoNumero -Size ($rootGiB * 1GB)
        $estado.rootUniqueId = $root.UniqueId
        $estado.fase = 'staging-criada'; Save-Estado $estado

        $raizStaging = "$($staging.DriveLetter):\"
        New-Item -ItemType Directory -Force -Path (Join-Path $raizStaging 'live') | Out-Null
        New-Item -ItemType Directory -Force -Path (Join-Path $raizStaging 'boot\grub') | Out-Null
        foreach ($nome in 'vmlinuz','initrd.img','filesystem.squashfs') {
            Copy-Item -LiteralPath (Join-Path $payload "live\$nome") -Destination (Join-Path $raizStaging "live\$nome")
            $a = (Get-FileHash -LiteralPath (Join-Path $payload "live\$nome") -Algorithm SHA256).Hash
            $b = (Get-FileHash -LiteralPath (Join-Path $raizStaging "live\$nome") -Algorithm SHA256).Hash
            if ($a -ne $b) { throw "Copia de $nome para CAO-INSTALL nao confere. Paro e desfaco." }
        }
        New-GrubCfgStaging | Set-Content -LiteralPath (Join-Path $raizStaging 'boot\grub\grub.cfg') -Encoding ASCII
        @{ versao = $script:Versao; criado = $estado.criado; totalGiB = $TotalGiB
           rootUniqueId = $estado.rootUniqueId; stagingUniqueId = $estado.stagingUniqueId } |
            ConvertTo-Json | Set-Content -LiteralPath (Join-Path $raizStaging 'CAO-SEM-PEN.json') -Encoding UTF8
        Write-Log 'CAO-INSTALL pronta e verificada. A particao do C_A OS ficou criada sem formatar.'

        # ESP: shim+grub assinados em \EFI\C_AOS, sem sobrescrever nada.
        $letraEsp = $null
        foreach ($c in 'S','T','U','V','W','X','Y','Z') {
            if (-not (Get-PSDrive -Name $c -ErrorAction SilentlyContinue)) { $letraEsp = $c; break }
        }
        if (-not $letraEsp) { throw 'Sem letra livre para montar a ESP. Paro e desfaco.' }
        & mountvol "${letraEsp}:" /s | Out-Null
        try {
            $dirCao = "${letraEsp}:\EFI\C_AOS"
            New-Item -ItemType Directory -Force -Path $dirCao | Out-Null
            foreach ($nome in 'shimx64.efi','grubx64.efi','mmx64.efi') {
                $destino = Join-Path $dirCao $nome
                if (Test-Path -LiteralPath $destino) {
                    $a = (Get-FileHash -LiteralPath (Join-Path $payload "efi\$nome") -Algorithm SHA256).Hash
                    $b = (Get-FileHash -LiteralPath $destino -Algorithm SHA256).Hash
                    if ($a -ne $b) { throw "Ja existe $destino diferente. Nao sobrescrevo. Paro e desfaco." }
                    Write-Log "$nome ja estava na ESP e confere. Reutilizo."
                } else {
                    Copy-Item -LiteralPath (Join-Path $payload "efi\$nome") -Destination $destino
                    $estado.espFicheirosCriados += "\EFI\C_AOS\$nome"
                }
            }
            $stubCao = Join-Path $dirCao 'grub.cfg'
            if (-not (Test-Path -LiteralPath $stubCao)) {
                New-GrubCfgStub | Set-Content -LiteralPath $stubCao -Encoding ASCII
                $estado.espFicheirosCriados += '\EFI\C_AOS\grub.cfg'
            }
            # O GRUB assinado da Debian le o grub.cfg do prefixo /EFI/debian.
            $dirDebian = "${letraEsp}:\EFI\debian"
            $stubDebian = Join-Path $dirDebian 'grub.cfg'
            if (Test-Path -LiteralPath $stubDebian) {
                throw 'Ja existe \EFI\debian\grub.cfg (Linux instalado?). Nao sobrescrevo. Paro e desfaco.'
            }
            New-Item -ItemType Directory -Force -Path $dirDebian | Out-Null
            New-GrubCfgStub | Set-Content -LiteralPath $stubDebian -Encoding ASCII
            $estado.stubDebianCriado = $true
            Save-Estado $estado
        } finally {
            & mountvol "${letraEsp}:" /d | Out-Null
        }
        Write-Log 'Arranque assinado copiado para a ESP (Secure Boot pode ficar ligado).'

        # Entrada UEFI de uma so vez. O defeito continua a ser o Windows.
        $saida = & bcdedit /copy '{bootmgr}' /d 'C_A OS (instalar sem pen)' | Out-String
        if ($saida -notmatch '(\{[0-9a-fA-F-]{36}\})') { throw "Nao consegui criar a entrada UEFI: $saida" }
        $guid = $Matches[1]
        $estado.entradaGuid = $guid; Save-Estado $estado
        & bcdedit /set $guid path '\EFI\C_AOS\shimx64.efi' | Out-Null
        & bcdedit /set '{fwbootmgr}' bootsequence $guid | Out-Null
        $enum = & bcdedit /enum $guid | Out-String
        if ($enum -notmatch 'shimx64\.efi') { throw 'A entrada UEFI nao confere depois de criada. Paro e desfaco.' }
        $estado.fase = 'preparado'; Save-Estado $estado
        Write-Log 'Entrada de arranque de uma so vez criada. O Windows continua a ser o defeito.'
        Write-Log 'PRONTO. Ao reiniciar, o PC arranca uma vez para o instalador do C_A OS.'
        Write-Log 'Se nao quiseres continuar, nao reinicies: abre outra vez e carrega Desfazer.'
        return $estado
    } catch {
        Write-Log "ERRO: $($_.Exception.Message)"
        Write-Log 'A tentar desfazer automaticamente o que ja foi feito...'
        try { Invoke-Desfazer -Silencioso } catch { Write-Log "Desfazer automatico falhou: $($_.Exception.Message). Corre -Desfazer ou ve o README (recuperacao)." }
        throw
    }
}

# ---------------------------------------------------------------- desfazer
function Invoke-Desfazer([switch]$Silencioso) {
    Assert-Admin
    $estado = Get-Estado
    if (-not $estado) { Write-Log 'Nao ha preparacao registada. Nada para desfazer.'; return }
    if (-not $script:Log) {
        New-Item -ItemType Directory -Force -Path $script:EstadoDir | Out-Null
        $script:Log = Join-Path $script:EstadoDir ("log-desfazer-{0}.txt" -f (Get-Date -Format 'yyyyMMdd-HHmmss'))
    }
    Write-Log 'A desfazer a preparacao sem pen (so o que registamos e verificamos)...'
    if ($estado.entradaGuid) {
        & bcdedit /set '{fwbootmgr}' bootsequence '{bootmgr}' 2>&1 | Out-Null
        & bcdedit /delete $estado.entradaGuid /f 2>&1 | Out-Null
        Write-Log "Entrada UEFI $($estado.entradaGuid) removida."
    }
    # Ficheiros da ESP que criamos (nunca outros).
    $letraEsp = $null
    foreach ($c in 'S','T','U','V','W','X','Y','Z') {
        if (-not (Get-PSDrive -Name $c -ErrorAction SilentlyContinue)) { $letraEsp = $c; break }
    }
    if ($letraEsp) {
        & mountvol "${letraEsp}:" /s | Out-Null
        try {
            foreach ($rel in @($estado.espFicheirosCriados)) {
                $alvo = "${letraEsp}:$rel"
                if (Test-Path -LiteralPath $alvo) { Remove-Item -LiteralPath $alvo -Force }
            }
            if ($estado.stubDebianCriado) {
                $stub = "${letraEsp}:\EFI\debian\grub.cfg"
                if ((Test-Path -LiteralPath $stub) -and
                    (Get-Content -LiteralPath $stub -Raw) -match 'CAO-INSTALL') {
                    Remove-Item -LiteralPath $stub -Force
                }
            }
            $dirCao = "${letraEsp}:\EFI\C_AOS"
            if ((Test-Path -LiteralPath $dirCao) -and
                -not (Get-ChildItem -LiteralPath $dirCao -Force)) {
                Remove-Item -LiteralPath $dirCao -Force
            }
        } finally { & mountvol "${letraEsp}:" /d | Out-Null }
        Write-Log 'Ficheiros nossos removidos da ESP.'
    }
    if ($estado.stagingUniqueId) {
        $staging = Get-Partition -DiskNumber $estado.discoNumero -ErrorAction SilentlyContinue |
            Where-Object { $_.UniqueId -eq $estado.stagingUniqueId }
        if ($staging) {
            $rotulo = $null
            if ($staging.DriveLetter) { $rotulo = (Get-Volume -DriveLetter $staging.DriveLetter -ErrorAction SilentlyContinue).FileSystemLabel }
            if ($rotulo -ne 'CAO-INSTALL') {
                throw "A particao registada ja nao tem etiqueta CAO-INSTALL (tem '$rotulo'). NAO apago. Verifica a mao na Gestao de Discos."
            }
            Remove-Partition -DiskNumber $estado.discoNumero -PartitionNumber $staging.PartitionNumber -Confirm:$false
            Write-Log 'Particao CAO-INSTALL removida.'
        } else { Write-Log 'Particao CAO-INSTALL ja nao existe.' }
    }
    if ($estado.rootUniqueId) {
        $root = Get-Partition -DiskNumber $estado.discoNumero -ErrorAction SilentlyContinue |
            Where-Object { $_.UniqueId -eq $estado.rootUniqueId }
        if ($root) {
            $fs = $null
            if ($root.DriveLetter) { $fs = (Get-Volume -DriveLetter $root.DriveLetter -ErrorAction SilentlyContinue).FileSystem }
            if ($fs -and $fs -ne 'RAW') {
                Write-Log "A particao do C_A OS ja tem filesystem ($fs): o C_A OS parece instalado. NAO a removo aqui."
            } else {
                Remove-Partition -DiskNumber $estado.discoNumero -PartitionNumber $root.PartitionNumber -Confirm:$false
                Write-Log 'Particao do C_A OS (ainda vazia) removida.'
            }
        }
    }
    # Devolver espaco ao C: ate ao tamanho original, se o espaco estiver
    # livre e encostado (depois de instalar o C_A OS pode nao estar tudo).
    $sup = Get-PartitionSupportedSize -DriveLetter C
    $alvo = [uint64][math]::Min([double]$sup.SizeMax, [double]$estado.cTamanhoOriginalBytes)
    $atual = (Get-Partition -DriveLetter C).Size
    if ($alvo -gt $atual) {
        Resize-Partition -DriveLetter C -Size $alvo
        Write-Log "C: reposto para $([math]::Round($alvo/1GB,1)) GiB."
    } else {
        Write-Log 'C: ja esta no tamanho possivel/original. (Se o C_A OS ja foi instalado, o espaco dele nao e devolvido aqui - de proposito.)'
    }
    if ($estado.arranqueRapidoOriginal -eq 'Ligado') {
        Set-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Power' -Name HiberbootEnabled -Value 1
        Write-Log 'Arranque Rapido reposto.'
    }
    Remove-Item -LiteralPath $script:EstadoFicheiro -Force
    Write-Log 'Desfeito. O PC volta a estar como antes da preparacao (logs e copia BCD ficam em ProgramData\C_A-OS-Instalar).'
}

# ---------------------------------------------------------------- janela
function Show-Janela {
    Add-Type -AssemblyName System.Windows.Forms
    Add-Type -AssemblyName System.Drawing
    $form = New-Object System.Windows.Forms.Form
    $form.Text = 'Instalar o C_A OS sem pen (prototipo)'
    $form.Size = New-Object System.Drawing.Size(720, 620)
    $form.StartPosition = 'CenterScreen'

    $titulo = New-Object System.Windows.Forms.Label
    $titulo.Text = "Instalar o C_A OS ao lado do Windows, sem pen`r`nPrototipo experimental: primeiro num PC de teste. O Windows fica e continua a ser o arranque por defeito."
    $titulo.Location = New-Object System.Drawing.Point(16, 12)
    $titulo.Size = New-Object System.Drawing.Size(680, 44)
    $form.Controls.Add($titulo)

    $lblTamanho = New-Object System.Windows.Forms.Label
    $lblTamanho.Text = 'Espaco para o C_A OS (GiB):'
    $lblTamanho.Location = New-Object System.Drawing.Point(16, 64)
    $lblTamanho.Size = New-Object System.Drawing.Size(220, 24)
    $form.Controls.Add($lblTamanho)
    $num = New-Object System.Windows.Forms.NumericUpDown
    $num.Minimum = $script:MinTotalGiB; $num.Maximum = 500; $num.Value = 40
    $num.Location = New-Object System.Drawing.Point(240, 62)
    $form.Controls.Add($num)

    $checks = @()
    $textos = @(
        'Fiz copia de seguranca dos ficheiros importantes.',
        'Guardei a chave de recuperacao do BitLocker/conta Microsoft (mesmo que esteja desligado).',
        'Isto e um prototipo: vou testar num PC que posso recuperar, ligado a corrente.'
    )
    $y = 96
    foreach ($t in $textos) {
        $cb = New-Object System.Windows.Forms.CheckBox
        $cb.Text = $t; $cb.Location = New-Object System.Drawing.Point(16, $y)
        $cb.Size = New-Object System.Drawing.Size(680, 24)
        $form.Controls.Add($cb); $checks += $cb; $y += 28
    }

    $script:CaixaLog = New-Object System.Windows.Forms.TextBox
    $script:CaixaLog.Multiline = $true; $script:CaixaLog.ReadOnly = $true
    $script:CaixaLog.ScrollBars = 'Vertical'
    $script:CaixaLog.Location = New-Object System.Drawing.Point(16, 190)
    $script:CaixaLog.Size = New-Object System.Drawing.Size(680, 320)
    $form.Controls.Add($script:CaixaLog)

    $btnVerificar = New-Object System.Windows.Forms.Button
    $btnVerificar.Text = 'Verificar o PC (nao altera nada)'
    $btnVerificar.Location = New-Object System.Drawing.Point(16, 526)
    $btnVerificar.Size = New-Object System.Drawing.Size(230, 36)
    $btnVerificar.Add_Click({
        try {
            $f = Get-Factos; $b = Test-Preflight $f ([int]$num.Value)
            Show-Relatorio $f $b ([int]$num.Value)
        } catch { Write-Log "ERRO: $($_.Exception.Message)" }
    })
    $form.Controls.Add($btnVerificar)

    $btnPreparar = New-Object System.Windows.Forms.Button
    $btnPreparar.Text = 'Preparar e reiniciar'
    $btnPreparar.Location = New-Object System.Drawing.Point(262, 526)
    $btnPreparar.Size = New-Object System.Drawing.Size(200, 36)
    $btnPreparar.Add_Click({
        foreach ($cb in $checks) {
            if (-not $cb.Checked) {
                [System.Windows.Forms.MessageBox]::Show('Assinala as tres caixas primeiro (copia de seguranca, chave guardada, PC de teste).') | Out-Null
                return
            }
        }
        $r = [System.Windows.Forms.MessageBox]::Show(
            "Vou encolher o C: em $([int]$num.Value) GiB, criar a particao CAO-INSTALL e reiniciar uma vez para o instalador do C_A OS.`r`n`r`nO Windows nao e apagado e continua a ser o arranque por defeito.`r`nGuarda o trabalho e fecha os programas. Continuar?",
            'Confirmar', 'YesNo', 'Warning')
        if ($r -ne 'Yes') { return }
        try {
            Invoke-Preparar ([int]$num.Value) | Out-Null
            $r2 = [System.Windows.Forms.MessageBox]::Show('Preparado. Reiniciar agora para o instalador do C_A OS?', 'Reiniciar', 'YesNo')
            if ($r2 -eq 'Yes') { Restart-Computer -Force }
            else { Write-Log 'Nao reiniciaste. A entrada de uma vez fica ativa para o proximo reinicio; usa Desfazer para cancelar.' }
        } catch { Write-Log "ERRO: $($_.Exception.Message)" }
    })
    $form.Controls.Add($btnPreparar)

    $btnDesfazer = New-Object System.Windows.Forms.Button
    $btnDesfazer.Text = 'Desfazer preparacao'
    $btnDesfazer.Location = New-Object System.Drawing.Point(478, 526)
    $btnDesfazer.Size = New-Object System.Drawing.Size(200, 36)
    $btnDesfazer.Add_Click({
        $r = [System.Windows.Forms.MessageBox]::Show(
            'Remover a entrada de arranque, a particao CAO-INSTALL e devolver o espaco ao C:? (Nao remove um C_A OS ja instalado.)',
            'Desfazer', 'YesNo', 'Warning')
        if ($r -ne 'Yes') { return }
        try { Invoke-Desfazer } catch { Write-Log "ERRO: $($_.Exception.Message)" }
    })
    $form.Controls.Add($btnDesfazer)

    Write-Log 'Carrega "Verificar o PC" primeiro. Nada e alterado nessa verificacao.'
    [void]$form.ShowDialog()
}

# ---------------------------------------------------------------- main
if ($Verificar) {
    $f = Get-Factos
    $b = Test-Preflight $f $TamanhoGiB
    Show-Relatorio $f $b $TamanhoGiB
    if ($b.Count -gt 0) { exit 2 }
    exit 0
}
if ($Desfazer) { Invoke-Desfazer; exit 0 }
Show-Janela
