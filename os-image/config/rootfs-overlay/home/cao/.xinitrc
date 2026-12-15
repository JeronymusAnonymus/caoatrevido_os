#!/bin/sh
# Sessão gráfica C_A OS: Openbox por baixo do shell do C_A
# (dock/menus/Launchpad estilo Tahoe). Sair do shell termina o X.
export LANG=pt_PT.UTF-8
xsetroot -solid "#1a0f08" 2>/dev/null || true
openbox &
exec cao-shell
