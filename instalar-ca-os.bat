@echo off
setlocal EnableExtensions EnableDelayedExpansion
title Instalar C_A OS

rem Instalar C_A OS - instalador leve para Windows.
rem Descarrega a ISO oficial, verifica o SHA-256 e guia o Rufus passo a passo.
rem Nao grava a pen nem apaga discos: quem grava es tu, no Rufus, com os
rem avisos todos. Nao pede administrador para descarregar.

set "ISO_NOME=cao-os-0.1-amd64.iso"
set "ISO_URL=https://github.com/JeronymusAnonymus/caoatrevido_os/releases/download/iso-latest/cao-os-0.1-amd64.iso"
set "SHA_URL=https://github.com/JeronymusAnonymus/caoatrevido_os/releases/download/iso-latest/SHA256SUMS.txt"
set "RUFUS_URL=https://rufus.ie/"
set "DESTINO=%USERPROFILE%\Downloads\C_A-OS"
set "ISO_PATH=%DESTINO%\%ISO_NOME%"
set "PARCIAL=%ISO_PATH%.part"
set "SUMS=%DESTINO%\SHA256SUMS.txt"

if /I "%~1"=="--guia" goto guia
if /I "%~1"=="--ajuda" goto ajuda
if /I "%~1"=="-h" goto ajuda

echo ============================================================
echo   Instalar C_A OS - instalador leve
echo ============================================================
echo.
echo Vou descarregar a ISO oficial (cerca de 1,5 GB), verificar
echo o SHA-256 e depois guiar-te no Rufus passo a passo.
echo.
echo Destino: %DESTINO%
echo.
pause

where curl.exe >nul 2>nul
if errorlevel 1 (
  echo ERRO: nao encontrei o curl.exe do Windows.
  echo Atualiza o Windows ou descarrega a ISO manualmente:
  echo %ISO_URL%
  goto fim_erro
)

if not exist "%DESTINO%" mkdir "%DESTINO%"
if errorlevel 1 (
  echo ERRO: nao consegui criar a pasta %DESTINO%
  goto fim_erro
)

echo A obter a lista oficial de SHA-256...
curl.exe -L --fail --progress-bar -o "%SUMS%.tmp" "%SHA_URL%"
if errorlevel 1 (
  echo ERRO: nao consegui descarregar o SHA256SUMS.txt oficial.
  echo Verifica a ligacao a Internet e tenta outra vez.
  goto fim_erro
)
move /Y "%SUMS%.tmp" "%SUMS%" >nul

set "ESPERADO="
for /f "usebackq tokens=1,2" %%A in ("%SUMS%") do (
  if /I "%%B"=="%ISO_NOME%" set "ESPERADO=%%A"
  if /I "%%B"=="*%ISO_NOME%" set "ESPERADO=%%A"
)
if not defined ESPERADO (
  echo ERRO: o SHA256SUMS.txt oficial nao traz hash para %ISO_NOME%.
  echo Nao vou usar uma ISO sem verificacao.
  goto fim_erro
)

if exist "%ISO_PATH%" (
  echo Ja existe uma ISO. A verificar o SHA-256...
  call :hash_iso "%ISO_PATH%"
  if /I "!HASH_ATUAL!"=="%ESPERADO%" (
    echo OK: a ISO que ja tinhas esta completa e verificada.
    goto iso_pronta
  )
  echo A ISO existente nao confere. Vou descarregar outra vez;
  echo a antiga so e substituida depois de a nova passar na verificacao.
)

echo A descarregar a ISO oficial...
echo %ISO_URL%
if exist "%PARCIAL%" del /Q "%PARCIAL%"
curl.exe -L --fail --progress-bar -o "%PARCIAL%" "%ISO_URL%"
if errorlevel 1 (
  echo ERRO: o download da ISO falhou ou ficou incompleto.
  echo Verifica a ligacao e o espaco livre, depois corre outra vez.
  goto fim_erro
)

echo A verificar o SHA-256 da ISO descarregada...
call :hash_iso "%PARCIAL%"
if /I not "!HASH_ATUAL!"=="%ESPERADO%" (
  move /Y "%PARCIAL%" "%ISO_PATH%.invalida" >nul
  echo ERRO: SHA-256 nao coincide.
  echo Esperado: %ESPERADO%
  echo Obtido:   !HASH_ATUAL!
  echo Guardei o ficheiro como %ISO_PATH%.invalida - nao o uses.
  goto fim_erro
)

move /Y "%PARCIAL%" "%ISO_PATH%" >nul
if errorlevel 1 (
  echo ERRO: nao consegui guardar a ISO em %ISO_PATH%
  goto fim_erro
)

:iso_pronta
echo.
echo OK: ISO descarregada e verificada.
echo ISO: %ISO_PATH%
echo SHA-256: %ESPERADO%
echo.
echo Nota honesta: a ISO da Release pode ser mais antiga que a
echo versao mais recente do C_A OS. Depois de instalar, abre
echo Definicoes ^> C_A Update para trazer a versao nova.
echo.
pause
goto guia

:hash_iso
set "HASH_ATUAL="
for /f "skip=1 tokens=1" %%H in ('certutil -hashfile "%~1" SHA256') do (
  if not defined HASH_ATUAL set "HASH_ATUAL=%%H"
)
exit /b 0

:ajuda
echo Instalar C_A OS (Windows)
echo.
echo Duplo clique neste ficheiro, ou:
echo   instalar-ca-os.bat            descarrega, verifica e mostra o guia
echo   instalar-ca-os.bat --guia     so mostra o passo a passo do Rufus
echo.
echo O script nao grava a pen nem apaga discos.
pause
exit /b 0

:guia
echo.
echo ============================================================
echo   PASSO A PASSO - Rufus e arranque pela pen
echo ============================================================
echo.
echo ANTES DE COMECAR
echo   - Faz copia de seguranca dos ficheiros importantes.
echo   - A pen USB (2 GB ou mais) vai ser APAGADA por completo.
echo   - Se usas BitLocker, guarda a chave de recuperacao.
echo   - ISO a usar: %ISO_PATH%
echo.
set /p ABRIR_RUFUS=Queres abrir o site oficial do Rufus agora? [S/N]
if /I "%ABRIR_RUFUS%"=="S" start "" "%RUFUS_URL%"
echo.
echo 1) GRAVAR A PEN COM O RUFUS
echo    a^) Descarrega o Rufus apenas de %RUFUS_URL%
echo    b^) Liga a pen USB e abre o Rufus. Aceita o pedido de
echo       administrador do Windows.
echo    c^) Em "Device", escolhe SO a pen. Confirma modelo e tamanho
echo       para nao apagares outro disco.
echo    d^) Em "Boot selection", deixa "Disk or ISO image" e
echo       carrega no botao SELECT.
echo    e^) Escolhe esta ISO:
echo       %ISO_PATH%
pause
echo.
echo    f^) PC moderno UEFI:
echo         Partition scheme = GPT
echo         Target system    = UEFI (non CSM)
echo       PC antigo BIOS/Legacy:
echo         Partition scheme = MBR
echo         Target system    = BIOS (or UEFI-CSM)
echo    g^) Deixa o resto como o Rufus sugere e carrega START.
echo    h^) Se perguntar "ISO Image" ou "DD Image", escolhe DD Image.
echo    i^) Aceita o aviso de que a pen vai ser apagada.
echo    j^) Espera ate o Rufus dizer READY. Nao retires a pen a meio.
pause
echo.
echo 2) ARRANCAR PELA PEN
echo    a^) Desliga o PC, mantem a pen ligada e volta a ligar.
echo    b^) Carrega repetidamente a tecla do menu de arranque:
echo       Dell/Lenovo F12 - HP Esc ou F9 - Asus Esc ou F8 - Acer F12
echo    c^) Escolhe a entrada USB/UEFI da pen.
echo    d^) Secure Boot pode ficar ligado (ISO assinada via
echo       shim Debian/Microsoft). Se a pen abrir o Windows,
echo       escolhe a entrada UEFI da pen no menu de arranque.
pause
echo.
echo 3) TESTAR E INSTALAR
echo    a^) Primeiro testa em modo live, sem instalar.
echo    b^) Quando estiveres pronto, abre o instalador do C_A OS
echo       e segue as perguntas. Confirma sempre o disco pelo
echo       modelo e tamanho.
echo    c^) Dual boot: escolhe o espaco livre / ao lado do sistema
echo       atual. Apagar tudo: so com copia de seguranca e certeza.
echo    d^) No fim, reinicia e retira a pen quando o PC o pedir.
echo.
echo 4) DEPOIS DE INSTALAR
echo    Abre Definicoes ^> C_A Update e atualiza para a versao nova.
echo.
set /p ABRIR_PASTA=Queres abrir a pasta onde esta a ISO? [S/N]
if /I "%ABRIR_PASTA%"=="S" explorer /select,"%ISO_PATH%"
echo.
echo Pronto. Boa instalacao!
pause
exit /b 0

:fim_erro
echo.
echo O instalador parou sem gravar nada. Corrige o problema acima
echo e corre outra vez - se a ISO ja estiver completa, ele aproveita-a.
pause
exit /b 1
