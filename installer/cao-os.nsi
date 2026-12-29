; Instalador Windows do C_A OS (NSIS, por utilizador, sem admin).
; Compilar com ./build-installer.sh (prepara build/payload e chama makensis).
; Interface em português; instala em %LOCALAPPDATA%\C_A OS.

Unicode True
RequestExecutionLevel user
SetCompressor /SOLID lzma

!ifndef PAYLOAD
  !define PAYLOAD "build\payload"
!endif
!ifndef OUTFILE
  !define OUTFILE "build\C_A-OS-Setup-0.1.exe"
!endif

!define APPNAME "C_A OS"
!define APPVERSION "0.1"
!define PUBLISHER "C_A Studios"
!define UNINSTKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\C_A_OS"

Name "${APPNAME} ${APPVERSION}"
OutFile "${OUTFILE}"
InstallDir "$LOCALAPPDATA\C_A OS"
InstallDirRegKey HKCU "Software\C_A OS" "InstallDir"
Icon "${PAYLOAD}\cao-os.ico"
UninstallIcon "${PAYLOAD}\cao-os.ico"

!include "MUI2.nsh"

!define MUI_ICON "${PAYLOAD}\cao-os.ico"
!define MUI_UNICON "${PAYLOAD}\cao-os.ico"
!define MUI_ABORTWARNING
!define MUI_FINISHPAGE_RUN "$INSTDIR\C_A OS.bat"
!define MUI_FINISHPAGE_RUN_TEXT "Arrancar o C_A OS agora"
!define MUI_WELCOMEPAGE_TITLE "Bem-vindo ao instalador do C_A OS"
!define MUI_WELCOMEPAGE_TEXT "Este assistente instala o C_A OS ${APPVERSION} neste computador, só para a tua conta de utilizador (não precisa de permissões de administrador).$\r$\n$\r$\nTraz tudo incluído: o sistema e o Python de que ele precisa. Não precisas de instalar mais nada.$\r$\n$\r$\nClica em Seguinte para continuar."
!define MUI_FINISHPAGE_TITLE "C_A OS instalado"
!define MUI_FINISHPAGE_TEXT "O C_A OS ${APPVERSION} ficou instalado. Encontras o atalho no ambiente de trabalho e no menu Iniciar.$\r$\n$\r$\nNa primeira abertura, cria o utilizador local e depois entra com a tua conta C_A."

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_UNPAGE_FINISH

!insertmacro MUI_LANGUAGE "Portuguese"

VIProductVersion "0.1.0.0"
VIAddVersionKey "ProductName" "${APPNAME}"
VIAddVersionKey "CompanyName" "${PUBLISHER}"
VIAddVersionKey "FileDescription" "Instalador do C_A OS para Windows"
VIAddVersionKey "FileVersion" "${APPVERSION}.0"
VIAddVersionKey "ProductVersion" "${APPVERSION}"
VIAddVersionKey "LegalCopyright" "Copyright (C) 2026 C_A Studios"
VIAddVersionKey "OriginalFilename" "C_A-OS-Setup-0.1.exe"
VIAddVersionKey "InternalName" "C_A-OS-Setup"

Section "C_A OS" SecMain
  SetOutPath "$INSTDIR"
  ; Preserva os dados do utilizador numa atualização: a pasta data\
  ; do sistema nunca é sobrescrita pelo payload (não vem incluída).
  File /r "${PAYLOAD}\*.*"
  WriteUninstaller "$INSTDIR\Desinstalar.exe"
  WriteRegStr HKCU "Software\C_A OS" "InstallDir" "$INSTDIR"
  WriteRegStr HKCU "${UNINSTKEY}" "DisplayName" "${APPNAME} ${APPVERSION}"
  WriteRegStr HKCU "${UNINSTKEY}" "DisplayVersion" "${APPVERSION}"
  WriteRegStr HKCU "${UNINSTKEY}" "Publisher" "${PUBLISHER}"
  WriteRegStr HKCU "${UNINSTKEY}" "DisplayIcon" "$INSTDIR\cao-os.ico"
  WriteRegStr HKCU "${UNINSTKEY}" "UninstallString" '"$INSTDIR\Desinstalar.exe"'
  WriteRegStr HKCU "${UNINSTKEY}" "InstallLocation" "$INSTDIR"
  WriteRegDWORD HKCU "${UNINSTKEY}" "NoModify" 1
  WriteRegDWORD HKCU "${UNINSTKEY}" "NoRepair" 1
  CreateDirectory "$SMPROGRAMS\C_A OS"
  CreateShortcut "$SMPROGRAMS\C_A OS\C_A OS.lnk" "$INSTDIR\C_A OS.bat" "" "$INSTDIR\cao-os.ico"
  CreateShortcut "$SMPROGRAMS\C_A OS\C_A OS (terminal).lnk" "$INSTDIR\C_A OS Terminal.bat" "" "$INSTDIR\cao-os.ico"
  CreateShortcut "$SMPROGRAMS\C_A OS\Desinstalar o C_A OS.lnk" "$INSTDIR\Desinstalar.exe" "" "$INSTDIR\cao-os.ico"
  CreateShortcut "$DESKTOP\C_A OS.lnk" "$INSTDIR\C_A OS.bat" "" "$INSTDIR\cao-os.ico"
SectionEnd

Section "Uninstall"
  Delete "$DESKTOP\C_A OS.lnk"
  RMDir /r "$SMPROGRAMS\C_A OS"
  ; Apaga o programa mas mantém os dados do utilizador
  ; (contas locais, definições) em app\data — dito ao utilizador.
  RMDir /r "$INSTDIR\python"
  RMDir /r "$INSTDIR\app\caoatrevido_os"
  RMDir /r "$INSTDIR\app\assets"
  RMDir /r "$INSTDIR\app\icons"
  Delete "$INSTDIR\app\main.py"
  Delete "$INSTDIR\app\firebase_config.json"
  Delete "$INSTDIR\app\admin_email.txt"
  Delete "$INSTDIR\app\bootlogo.png"
  Delete "$INSTDIR\app\requirements.txt"
  Delete "$INSTDIR\app\README.md"
  Delete "$INSTDIR\app\SECURITY.md"
  Delete "$INSTDIR\C_A OS.bat"
  Delete "$INSTDIR\C_A OS Terminal.bat"
  Delete "$INSTDIR\cao-os.ico"
  Delete "$INSTDIR\Desinstalar.exe"
  RMDir "$INSTDIR\app"
  RMDir "$INSTDIR"
  DeleteRegKey HKCU "${UNINSTKEY}"
  DeleteRegKey HKCU "Software\C_A OS"
  MessageBox MB_OK|MB_ICONINFORMATION "O C_A OS foi desinstalado.$\r$\n$\r$\nOs teus dados locais ficaram guardados em:$\r$\n$INSTDIR\app\data$\r$\nApaga essa pasta à mão se não os quiseres guardar."
SectionEnd
