; C_A Tools - instalador Windows (NSIS, por utilizador, sem admin p/ instalar)
Unicode True
Name "C_A Tools"
OutFile "${OUTFILE}"
InstallDir "$LOCALAPPDATA\C_A Tools"
RequestExecutionLevel user
Icon "${PAYLOAD}\cao-tools.ico"
UninstallIcon "${PAYLOAD}\cao-tools.ico"

Page directory
Page instfiles
UninstPage instfiles

Section "C_A Tools"
  SetOutPath "$INSTDIR"
  File /r "${PAYLOAD}\*.*"
  CreateShortcut "$DESKTOP\C_A Tools.lnk" "$INSTDIR\python\pythonw.exe" \
    '"$INSTDIR\app\cao_tools.py"' "$INSTDIR\cao-tools.ico"
  CreateDirectory "$SMPROGRAMS\C_A Tools"
  CreateShortcut "$SMPROGRAMS\C_A Tools\C_A Tools.lnk" \
    "$INSTDIR\python\pythonw.exe" '"$INSTDIR\app\cao_tools.py"' \
    "$INSTDIR\cao-tools.ico"
  WriteUninstaller "$INSTDIR\Desinstalar.exe"
SectionEnd

Section "Uninstall"
  Delete "$DESKTOP\C_A Tools.lnk"
  RMDir /r "$SMPROGRAMS\C_A Tools"
  RMDir /r "$INSTDIR"
SectionEnd
