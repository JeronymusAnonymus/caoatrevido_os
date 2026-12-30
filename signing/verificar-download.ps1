<#
.SYNOPSIS
  Confere o SHA-256 de um download oficial do C_A OS antes de abrir.

.DESCRIPTION
  Uso (PowerShell, na pasta onde descarregaste):
    .\verificar-download.ps1 .\cao-os-0.1-amd64.iso
    .\verificar-download.ps1 .\setup.exe -Sums .\SHA256SUMS.txt

  Sem -Sums, procura SHA256SUMS.txt / SHA256SUMS-setup.txt ao lado
  do ficheiro. Compara e diz OK ou NAO USES. Nao descarrega nada,
  nao executa nada, nao pede administrador e nao mexe em
  ExecutionPolicy: se o Windows bloquear este .ps1 por vir da
  Internet (Mark-of-the-Web), usa antes o comando manual da pagina
  de download:  Get-FileHash .\ficheiro -Algorithm SHA256
  e compara com o SHA256SUMS.txt oficial. Nunca desligues o
  SmartScreen/antivirus para correr isto.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true, Position = 0)]
    [string]$Ficheiro,
    [string]$Sums
)

$ErrorActionPreference = 'Stop'

if (-not (Test-Path -LiteralPath $Ficheiro -PathType Leaf)) {
    Write-Host "ERRO: nao encontrei $Ficheiro" -ForegroundColor Red
    exit 1
}
$item = Get-Item -LiteralPath $Ficheiro

if (-not $Sums) {
    foreach ($nome in 'SHA256SUMS.txt', 'SHA256SUMS-setup.txt') {
        $candidato = Join-Path $item.DirectoryName $nome
        if (Test-Path -LiteralPath $candidato -PathType Leaf) {
            $Sums = $candidato
            break
        }
    }
}
if (-not $Sums -or -not (Test-Path -LiteralPath $Sums -PathType Leaf)) {
    Write-Host 'ERRO: falta o SHA256SUMS.txt oficial ao lado do ficheiro.' -ForegroundColor Red
    Write-Host 'Descarrega-o da mesma pagina oficial (Release iso-latest no GitHub)'
    Write-Host 'e volta a correr. Sem conferir, nao executes o download.'
    exit 1
}

$esperado = $null
foreach ($linha in Get-Content -LiteralPath $Sums) {
    if ($linha -match '^\s*([0-9a-fA-F]{64})\s+\*?(.+?)\s*$') {
        if ($Matches[2] -eq $item.Name) { $esperado = $Matches[1].ToLower() }
    }
}
if (-not $esperado) {
    Write-Host "ERRO: o $Sums nao traz hash para $($item.Name)." -ForegroundColor Red
    Write-Host 'Pode ser de outra versao. Nao uses o ficheiro sem conferir.'
    exit 1
}

$real = (Get-FileHash -LiteralPath $item.FullName -Algorithm SHA256).Hash.ToLower()
Write-Host "Ficheiro : $($item.Name)"
Write-Host "Esperado : $esperado"
Write-Host "Obtido   : $real"
if ($real -eq $esperado) {
    Write-Host 'OK: SHA-256 coincide. Veio intacto da fonte oficial.' -ForegroundColor Green
    Write-Host 'Se o SmartScreen avisar (ainda nao temos assinatura reconhecida),'
    Write-Host 'e so depois desta conferencia: Mais informacoes -> Executar mesmo assim.'
    exit 0
} else {
    Write-Host 'NAO USES: SHA-256 nao coincide. Apaga e descarrega outra vez' -ForegroundColor Red
    Write-Host 'so do link oficial. Nunca executes um ficheiro que falhou aqui.'
    exit 2
}
