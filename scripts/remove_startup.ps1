$startupFolder = [Environment]::GetFolderPath('Startup')
$shortcutPath = Join-Path $startupFolder 'C_A OS.lnk'
if (Test-Path -LiteralPath $shortcutPath) {
    Remove-Item -LiteralPath $shortcutPath
    Write-Host 'Atalho de inicialização do C_A OS removido.'
} else {
    Write-Host 'O atalho de inicialização não existe.'
}