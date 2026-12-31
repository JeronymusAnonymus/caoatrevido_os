@echo off
rem C_A Terminal Portatil USB - Windows, sem instalar, sem autorun
cd /d "%~dp0"
where py >nul 2>nul && (py -3 cao_terminal.py %* & goto :eof)
where python >nul 2>nul && (python cao_terminal.py %* & goto :eof)
echo Python 3 nao encontrado. Instala de python.org ou mete o Python
echo embeddable oficial na pasta python\ desta pen e volta a abrir.
pause
