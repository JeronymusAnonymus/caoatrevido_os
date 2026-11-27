$ErrorActionPreference = 'Stop'

$projectRoot = Split-Path -Parent $PSScriptRoot
$entryPoint = Join-Path $projectRoot 'main.py'
if (-not (Test-Path -LiteralPath $entryPoint)) {
    throw "Não encontrei main.py em $projectRoot"
}

$pythonw = Get-Command 'pythonw.exe' -ErrorAction SilentlyContinue
if (-not $pythonw) {
    throw 'pythonw.exe não foi encontrado no PATH. Instale o Python para Windows e marque Add Python to PATH.'
}

$startupFolder = [Environment]::GetFolderPath('Startup')
$shortcutPath = Join-Path $startupFolder 'C_A OS.lnk'
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($shortcutPath)
$shortcut.TargetPath = $pythonw.Source
$shortcut.Arguments = '"' + $entryPoint + '"'
$shortcut.WorkingDirectory = $projectRoot
$shortcut.Description = 'Abrir o shell local C_A OS ao entrar no Windows'
$shortcut.Save()

Write-Host "Inicialização configurada: $shortcutPath"