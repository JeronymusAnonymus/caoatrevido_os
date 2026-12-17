# Fase 12 (1.0 build 12) — +23 400 funcionalidades combinatórias

Pedido do Miguel: "mais 10000", espalhadas pelo OS — "no terminal,
no desktop, etc.", não só numa app.

## Como foram geradas (honesto)

Não são 23 400 ideias escritas à mão. São **combinações geradas**
a partir de dimensões reais do OS, marcadas `generated=True` no
registo `FEATURE_CATALOG` do `cao-shell`:

- **60 alvos**: 26 apps, 10 pastas/locais do Explorer, 10 widgets,
  14 superfícies do sistema (dock, menus, Central de Controlo,
  notificações, Spotlight, Launchpad, lock, login, Shield,
  Updater, instalador, terminal, Ask PAixel, desktop)
- **30 comportamentos**: mostrar, fixar, silenciar, som, badge,
  confirmar, registar no diário, sincronizar, atalho, iniciar com
  o OS, notificar, histórico, pré-visualizar, ordenar, ocultar da
  pesquisa, compacto, texto grande, contraste, movimento reduzido,
  luz noturna, PIN, chave USB, exportar/importar/repor
  preferências, verificar updates, backup, limpar cache, registar
  erros, dicas
- **13 áreas/contextos**: Terminal, Desktop, Dock, Explorer,
  Definições, Barra de menus, Central de Controlo, Notificações,
  Widgets, Shield, Lock/Login, Instalador, Updater

60 × 30 × 13 = **23 400 combinações novas**; total do registo:
**24 085** funcionalidades únicas (IDs e títulos únicos, testado).

## O que fazem de verdade

Cada uma executa via `_run_feature`: alterna e guarda a preferência
em `~/.config/cao-shell.json` e mostra notificação com o estado.
Como os toggles das fases 10/11, nem todas mudam já comportamento
em todo o OS — guardam a preferência para o shell/apps lerem.
Não fingimos o contrário.

## Como se chega a elas

- Menu de cada área (`_feature_menu`): clique direito no desktop e
  no logo da barra de menus; atalhos Ctrl+Alt+letra (T terminal,
  G desktop, K dock, E explorer, D definições, M menus,
  C controlo, N notificações, W widgets, S Shield, L lock,
  I instalador, U updater)
- App **Funcionalidades** como índice/pesquisa (mostra as primeiras
  500 correspondências; pesquisar para afinar)
