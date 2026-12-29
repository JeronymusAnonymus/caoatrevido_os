@echo off
rem C_A OS - Instalar sem pen (prototipo). Duplo clique: pede administrador
rem e abre a janela. O -ExecutionPolicy Bypass vale so para este ficheiro.
net session >nul 2>&1
if %errorlevel% neq 0 (
  powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b
)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Instalar-CA-OS.ps1"
pause
