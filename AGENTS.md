# Handoff para as próximas IAs

## Novo fluxo de arranque — janela primeiro (2026-12-11, branch `feature/window-first-setup`)

- Depois de um início de sessão com sucesso, a janela abre o ambiente de
  trabalho automaticamente: splash (`bootlogo.png`) e depois `DesktopShell`.
  Não há comando `start os` — foi removido de `commands.py`
  (`COMMAND_DESCRIPTIONS` e `execute()`), de `cli.py` (`perform_action()` e
  `_completion_candidates()`), de `tk_terminal.py` e de `terminal_ui.py`
  (`_handle_ui_action()`), da ajuda e do wiki. A ação interna da interface
  chama-se agora `open_desktop` e é disparada por `TerminalApp.open_desktop()`
  quando `desktop_on_login=True` (modo Tkinter). No modo `--terminal` o
  desktop não abre e `start os` é um comando desconhecido.
- Primeira execução: se `LocalStore.has_accounts()` for falso, `_login()`
  chama `_setup_first_local_account()` antes do início de sessão Firebase e
  cria um utilizador local com `LocalStore.create_account()` (nome 3–32
  caracteres, palavra-passe local mínima de 8, com confirmação). A
  palavra-passe local fica apenas neste computador (PBKDF2 no SQLite) e
  nunca é mostrada nem enviada. Se já existir uma conta local, este passo
  é ignorado por completo.
- Segurança (apenas alterações de baixo risco): a criação de conta Firebase
  exige palavra-passe com pelo menos 12 caracteres e confirmação, em
  `_login()` (modo `2`) e em `_cloud_authenticate()` (`cloud.register`).
  Depois de 5 inícios de sessão Firebase falhados numa sessão, `_login()`
  para de oferecer novas tentativas imediatas e diz ao utilizador para
  aguardar e tentar mais tarde (`MAX_FAILED_FIREBASE_LOGINS = 5`,
  contador `TerminalApp._failed_firebase_logins`, reposto a zero após um
  início de sessão com sucesso). Palavras-passe nunca são impressas e são
  limpas das variáveis locais após o uso, sempre que prático.
- Tokens de ativação: REMOVIDOS (2026-12-11, branch
  `remove-activation-tokens`). A pedido do Miguel ("Forget the tokens!"),
  o sistema de 12 tokens foi apagado por completo, não migrado:
  `caoatrevido_os/access_keys.py` apagado; `collect_access_keys()`,
  `verify_access_keys()`, `provision_global_access_keys()` e o gate de
  tokens em `_activate_if_needed()` removidos; `upload/download_access_keys`
  e `_security_document_url` removidos de `firebase_client.py`;
  `--provision-access-keys` / `--key-count` removidos de `main.py`; o
  bypass de admin por `admin_email.txt` para ativação também acabou
  (`_is_admin_account` continua a existir, mas só o desktop o usa, para
  mostrar o botão do publicador da App Store). A ativação agora é só
  o registo do dispositivo no C_A Shield (ver abaixo). O documento
  antigo `systemConfig/accessKeys` continua a existir no projeto
  Firebase até o Miguel o apagar manualmente (ver `SECURITY.md`) —
  o SO e o site já não o leem nem escrevem.

## C_A Shield — registo de dispositivos e site (2026-12-11, mesma branch)

- Site em `site/` (na raiz do repositório): `index.html`, `app.js`,
  `styles.css`, `README.md`, `firestore.rules` (rascunho, NÃO
  deployado) e `firebase-config.example.js` e `firebase-config.js`.
  Sem build, sem npm; Firebase Web SDK v10+ por CDN (Auth +
  Firestore), mesmo projeto do `cao_atrevido_os/firebase_config.json`.
  A config em `site/firebase-config.js` é
  commitada de propósito: são os mesmos identificadores públicos da
  app web já publicados em `firebase_config.json`, e o Netlify precisa
  do ficheiro no repositório para o deploy. Nunca hardcodar
  palavras-passe nem tokens no site. O site mostra conta (email, UID,
  data de criação e último início de sessão dos metadados Auth),
  mudança de palavra-passe com re-autenticação, e dispositivos em
  `users/{uid}/devices/{deviceId}` com renomear, revogar
  (`revoked=true`) e remover, mais a página de estado C_A Shield.
  Nunca mostra palavras-passe.
- Registo no SO: `LocalStore.ensure_device_id()` / `get_device_id()`
  guardam um ID persistente por dispositivo em `app_state`
  (`secrets.token_urlsafe(24)`, gerado uma vez, nunca regenerado).
  `FirebaseClient.get_device()` / `upsert_device()` usam o helper
  REST existente; `upsert_device` escreve só name, lastSeen,
  activated e osVersion com update mask — nunca escreve `revoked`,
  para um dispositivo não se des-revogar a si próprio.
- Fluxo no `_login()`: depois de autenticar, `_check_device_not_revoked()`
  lê o registo do dispositivo; se `revoked=true`, faz logout do
  Firebase, guarda a flag em cache local (`device_revoked` em
  `app_state`) e recusa a sessão. Se o registo não puder ser lido,
  usa a flag em cache (um dispositivo nunca visto revogado entra —
  limitação offline conhecida, ver `SECURITY.md`). Depois,
  `_activate_if_needed(user_id)` e `_register_device(user_id)`
  (best-effort: falha de Firestore não bloqueia o login).
- Ativação server-authoritative, sem tokens: `_activate_if_needed()`
  já não confia no `activated=1` local. Confia no registo do
  dispositivo no Firestore: revoked recusa; activated ativa o
  dispositivo localmente; sem registo, ou registo com activated=false,
  o dispositivo é ativado aqui e `_register_device()` escreve
  activated=true no registo do servidor. Se o servidor não puder ser
  lido, a ativação falha fechada (erro Firebase) — o flag local nunca
  é confiado sozinho. Não há bypass de admin na ativação. Testes que
  dependiam do flag local foram atualizados para definir
  `firebase.device_record = {"activated": True, "revoked": False}` no
  fake (ver `cao_atrevido_os/tests/test_cli.py`).
- `firestore.rules` (rascunho): cada utilizador só lê/escreve os
  seus próprios `users/{userId}/devices` e `users/{userId}/sync`
  (`request.auth.uid == userId`). Não há nenhuma regra para tokens:
  o documento `systemConfig/accessKeys` foi removido das regras
  quando o sistema de tokens foi apagado. NÃO deployado.
- Site no Netlify: o site está no Netlify em
  https://caoos.netlify.app, ligado ao repositório. O `netlify.toml`
  na raiz define publish directory `site/` e nenhum build command;
  cada push para `main` republica o site automaticamente. O
  `site/firebase-config.js` é commitado (ver acima) para o deploy o
  incluir.
- Verificação (a correr de dentro de `cao_atrevido_os/`):
  `python -m caoatrevido_os.security_audit` corre 10 verificações
  locais (PASS/FAIL) + 1 SKIP de rede; os testes adversariais estão
  em `cao_atrevido_os/tests/test_security.py` e os estáticos do site
  em `cao_atrevido_os/tests/test_site.py`. O modelo de ameaças e os
  limites honestos estão em `cao_atrevido_os/SECURITY.md` — nunca
  dizer que o SO é inviolável/inquebrável. Limitações conhecidas: sem
  revogação de sessão via Admin SDK (revogar só bloqueia o próximo
  início de sessão) e bypass offline de um dispositivo nunca visto
  revogado.

## Site melhorado — página pública e Loja (2026-12-11, branch `improve-site`)

- O site em `site/` ganhou uma página pública antes do início de sessão:
  hero do C_A OS, cartões de funcionalidades, Loja com as 15 aplicações,
  secção de download (Python 3.9+, Pillow, cryptography, `python main.py`)
  e rodapé com GitHub / caoos.netlify.app / C_A Studios. O início de
  sessão continua no mesmo formulário (`auth-section`) e os botões
  "Entrar" rolam até ele.
- Depois do início de sessão há um separador novo, Aplicações, com o
  mesmo catálogo da Loja. A lista das 15 aplicações vive em `app.js`
  (`STORE_APPS`); os endereços do repositório vivem no atributo
  `data-repo` das grelhas nas páginas — o `app.js` não pode conter
  endereços web fora do CDN do Firebase, porque o `security_audit` e
  `cao_atrevido_os/tests/test_site.py` exigem que todos os URLs em
  `app.js` comecem por `https://www.gstatic.com/firebasejs/`.
- Dispositivos: tempo relativo ("há 2 horas"), caixa de procura por nome
  ou identificador e selo "Revogado" bem visível. O separador C_A Shield
  ganhou uma lista de verificação (palavra-passe ≥ 12 caracteres,
  dispositivos associados, revogados) e a nota honesta de que nenhum
  sistema é inviolável, com ligação ao `SECURITY.md`.
- Os fluxos Firebase não mudaram: mesmos caminhos Firestore, mesma regra
  de 12 caracteres, re-autenticação para mudar a palavra-passe,
  revogar/des-revogar/remover/renomear. Os ficheiros `index.html`,
  `app.js` e `styles.css` não podem conter a palavra "token" nem os
  valores públicos da config Firebase — os testes estáticos verificam
  isso. Tema novo em `styles.css`: escuro primeiro, claro por
  `prefers-color-scheme`, sem dependências.

## Reestruturação e contas ligadas (2026-12-11, branch `restructure-linked-accounts`)

- Layout novo: o site continua em `site/` na raiz; tudo o que é do SO
  mudou-se para `cao_atrevido_os/` (`main.py`, pacote
  `caoatrevido_os/`, `tests/`, `firebase_config.json`,
  `admin_email.txt`, `requirements.txt`, `RUN_THIS_FIRST.*`,
  `C_A_OS.bat` / `.command`, `SECURITY.md`, `README.md` do SO,
  `assets/`, `icons/`, `bootlogo.png`, as imagens JPEG da raiz e
  `.vscode/`). Na raiz ficam só `site/`, `netlify.toml`,
  `AGENTS.md`, `.gitignore`, `firebase.json`/`functions/` (não
  deployar, não apagar) e um `README.md` curto com o layout. A pasta
  usa underscores (`cao_atrevido_os`) porque espaços partem caminhos
  Python. Os comandos do SO correm-se de dentro de
  `cao_atrevido_os/` (`python main.py`, `python -m
  caoatrevido_os.security_audit`, `python -m unittest discover -s
  tests -v`). O `.venv` do projeto vive em `cao_atrevido_os/.venv`.
- `project_root` do `TerminalApp`/`CursesTerminal` deriva de
  `__file__` (`parents[1]` do pacote) e passou a apontar para
  `cao_atrevido_os/` automaticamente: `firebase_config.json`,
  `admin_email.txt`, `data/` e `main.py` seguem sem alterações de
  código. O atualizador (`updater.py`) precisou de mudanças: os
  caminhos da árvore/zipball do GitHub trazem o prefixo
  `cao_atrevido_os/`, que é removido antes de comparar com os
  ficheiros locais (ver `OS_FOLDER` e `_strip_os_folder`); ficheiros
  fora da pasta do SO (`site/`, `netlify.toml`) nunca são geridos por
  ele; e o `.git` é procurado também no diretório-pai (a raiz do
  repositório). Os testes do atualizador cobrem o prefixo e a
  exclusão do site.
- `cao_atrevido_os/tests/test_site.py` e
  `cao_atrevido_os/caoatrevido_os/security_audit.py` usam agora
  `OS_ROOT = parents[1]` (pasta do SO) e `REPO_ROOT = parents[2]`
  (raiz); a comparação da config do site é com
  `cao_atrevido_os/firebase_config.json`.
- Site em páginas separadas (mesmo tema, sem build): `index.html`
  (página pública), `conta.html` (início de sessão, Conta,
  Dispositivos, C_A Shield), `aplicacoes.html` (Loja) e
  `descarregar.html` (download). Um só `app.js` com guardas em todos
  os acessos a elementos (a maior parte só existe em `conta.html`).
  O botão de download copia os comandos de instalação (o
  `git clone --sparse` só descarrega a pasta do sistema
  `cao_atrevido_os/` — o código do site não vem incluído; o
  repositório continua público, por isso o código do site continua
  visível no GitHub).
- Contas ligadas (separador Conta, em `conta.html`): USC e Pixlet
  ligam-se por início de sessão verificado — a página inicializa as
  apps Firebase da USC (`usc-site-2026`, config em
  `site/usc-config.js`) e da Pixlet (`pixlet-333b1`, config em
  `site/pixlet-config.js`), copiadas do código servido pelos próprios
  sites (identificadores públicos, como a config C_A). Depois do
  início de sessão, lê `profiles/{uid}.minecraftName` (USC) ou
  `users/{uid}` (`points`, `premiumUntil`, Pixlet), guarda a ligação
  verificada em `users/{uid}/linkedAccounts/{usc|pixlet}` e fecha a
  sessão do outro projeto. O avatar Minecraft vem da API Mojang só
  para mostrar (os endereços vivem em atributos `data-*` em
  `conta.html`, nunca no `app.js` — o `app.js` só pode conter URLs do
  CDN Firebase). Uma ligação verificada prova a conta USC/Pixlet,
  NÃO a posse do nome Minecraft (a USC nunca verifica o Mojang) —
  o site diz isto explicitamente.
- Premium (só apresentação no site, na altura — as vantagens reais
  chegaram depois, ver a secção «Premium: perfil, cores e jogo
  exclusivo»): 1 ligação verificada
  dá Premium Starter, 2 dão Premium; o Premium Plus vem de um
  registo de admin ou de ser o admin. O Miguel é admin e Premium
  Plus: o UID dele está nas regras e no `app.js` só para
  apresentação. O premium que conta vive em `premium/{uid}`,
  que só o admin pode escrever (ver regras).
- `site/firestore.rules` (rascunho, NÃO deployado): validação de
  `linkedAccounts` (chaves permitidas, tipos, `verified` booleano,
  nome Minecraft `^[A-Za-z0-9_]{3,16}$`), `premium/{uid}` só de
  escrita do admin (`isAdmin()` com o UID do Miguel), leitura pelo
  dono ou admin, e `isPremiumPlus()` (admin ou registo `plus`
  ativo). Limite honesto: as regras verificam a forma da ligação,
  não provam que o segundo início de sessão aconteceu — o premium
  imposto vem sempre de `premium/{uid}`, nunca de um campo que o
  utilizador escreve no seu próprio documento.
- Por verificar com uma conta real: se uma sessão USC/Pixlet iniciada
  a partir da página C_A consegue ler `profiles/{uid}` /
  `users/{uid}` (depende das regras Firestore desses projetos, que
  não são públicas). Não testar com credenciais reais sem o Miguel.

## Prioridade imediata

1. Validar o publicador direto da App Store e a interface desktop:
   - Já passaram 17 testes direcionados de App Store, publicador e Firebase.
   - `compileall` e `git diff --check` passaram.
   - Os testes do desktop já foram executados com `cryptography` instalado:
     10 passaram, 1 saltado (imagens Tk precisam de um ecrã).
   - Segue a gestão de dependências já usada pelo projeto; não instales pacotes Python globalmente.
2. Executar a suíte completa e os testes do desktop num ambiente com as dependências do projeto. Corrige apenas regressões relacionadas com esta tarefa.
3. Se a interface passar, orientar o utilizador a fazer uma publicação manual de teste no seu próprio computador. Não recolhas nem peças que envie o token GitHub.

## Estado da App Store

- A descoberta dinâmica e instalação de aplicações publicadas já estão implementadas.
- O publicador desktop valida um ZIP `apps/<id>/...` e escreve diretamente na API do GitHub.
- O desktop pede um token GitHub mascarado em cada publicação; o token é usado em memória e não deve ser guardado pela aplicação.
- O token deve ter acesso apenas a `JeronymusAnonymus/ca-os-appstore`, com `Contents: Read and write`.
- `admin_email.txt` controla a visibilidade do botão para a conta Firebase correspondente. O email não autoriza escritas no GitHub; o token é a credencial de escrita.
- O guia do utilizador está na secção da App Store do
  `cao_atrevido_os/README.md`.

## Wiki partilhada site ↔ SO e reports (2026-12-11, branch `wiki-site-sync`)

- A wiki vive em `site/wiki.json` (páginas com `id`, `kind` — `guia`
  ou `erro` — `title`, `summary`, `body`, `updated`, `tags`) e é a
  mesma que o SO mostra no terminal. O ficheiro é gerado a partir de
  `cao_atrevido_os/caoatrevido_os/wiki.py` (`bundled_wiki_payload()`)
  — as mesmas páginas são a reserva offline do SO — por isso os dois
  lados mostram sempre o mesmo conteúdo. Se editares o conteúdo da
  wiki, edita `wiki.py` e regenera `site/wiki.json` a partir dele; o
  teste `test_site_wiki_json_matches_the_bundled_pages` em
  `cao_atrevido_os/tests/test_wiki_sync.py` falha se os dois
  divergirem.
- `site/wiki.html` lista as páginas (procura por título, resumo, texto
  e etiquetas) e mostra uma de cada vez (`?page=<id>`); vai buscar o
  `wiki.json` ao próprio site com `fetch("wiki.json")`. Todas as
  páginas têm ligação Wiki na navegação.
- O SO descarrega a wiki em `cao_atrevido_os/caoatrevido_os/wiki_sync.py`
  (`WikiSync`, modelado no `uscinfo.py`: HTTPS apenas — HTTP só para
  `127.0.0.1`/`localhost` em testes locais — limite de 256 KiB,
  timeout, validação do JSON como dados apenas, nunca executado).
  A cache vive em `data/wiki.json` (ao lado de `caoatrevido.db`) e
  sobrevive a reinícios; sem cache ou sem rede, o SO usa as páginas
  embutidas de `wiki.py`. `wiki update` atualiza (bloqueado no modo
  de segurança); o arranque tenta atualizar em silêncio com timeout
  de 3 s (`wiki_auto_refresh=True` em `main.py`) e nunca bloqueia o
  início de sessão. Uma atualização falhada nunca faz o SO falhar.
- Só o Miguel pode adicionar páginas à wiki: o JSON vive no
  repositório, por isso só quem tem escrita no repositório o pode
  mudar; a página diz isto explicitamente. Não há editor público de
  wiki. Opção futura (não construída): coleção Firestore só de
  escrita do admin com editor só para o admin.
- Reports: um utilizador com sessão iniciada reporta um problema numa
  página da wiki — desde a migração para a Realtime Database (ver a
  secção «Reports e avisos de hack na Realtime Database» mais abaixo)
  os reports novos vão para `reports/{pushId}` na RTDB; o admin lê-os
  na secção só-admin de `conta.html`. Os reports antigos continuam em
  `users/{uid}/reports/{reportId}` no Firestore, validado por
  `validReport()` nas regras, mas já não aparecem nas vistas novas.
  As regras continuam um rascunho NÃO deployado.
- pip no setup: `RUN_THIS_FIRST.ps1` atualiza o pip primeiro
  (`Start-PipUpgrade`, propósito `pip-upgrade`) e só depois instala
  os requisitos; a atualização é best-effort — qualquer que seja o
  seu código de saída, a instalação continua com o pip existente.
  O pip não está no `requirements.txt` (é o instalador), mas a
  página de download lista-o como pré-requisito junto ao Python 3.9+.
- Verificação: 169 testes OK (1 saltado, imagens Tk sem ecrã),
  `compileall`, audit 10 pass 0 fail 1 skip (rede), `git diff --check`.

## Loja: só aparecem apps instaladas + instalação remota (2026-12-11, branch `wiki-site-sync`)

- O catálogo do ambiente de trabalho (`APP_CATALOG` em
  `cao_atrevido_os/caoatrevido_os/desktop.py`) é só peças embutidas
  (ficheiros, notas, Pixlet-Go, terminal, definições, App Store,
  publicador). As 15 aplicações da Loja NÃO estão no catálogo: as
  implementações Tk embutidas (`_open_calculator`, `_open_codepode`,
  `_open_games`, `_open_calendar`, `_open_tasks`, `_open_timer`,
  `_open_pomodoro`, `_open_stopwatch`, `_open_converter`,
  `_open_colors`, `_open_text_stats`, `_open_random`,
  `_open_system_info`, `_open_image_viewer`, `_open_paixel` e os
  seus ajudantes) foram apagadas — cerca de 1000 linhas. Uma app da
  Loja só aparece no menu Iniciar / ambiente de trabalho quando está
  instalada de facto em `data/apps/store` (`_visible_app_entries()`
  acrescenta-a com `_launch_store_app`, que corre o código
  descarregado via `AppStoreManager.launch()`). Um perfil novo vê
  zero apps da Loja. O explorador de ficheiros abre ficheiros de
  código com uma mensagem a mandar instalar o CodePode na Loja.
  `calculator.py` (avaliação segura) ficou no repositório sem uso
  em produção — só o seu teste o usa.
- Instalação remota: na página da Loja (`aplicacoes.html`), um
  utilizador com sessão iniciada carrega em «Instalar no meu C_A OS»
  e o site escreve `users/{uid}/pendingInstalls/{appId}` (`appId`,
  `requestedAt`, `status: "pending"`). O SO lê a fila depois do
  início de sessão e durante a sincronização
  (`TerminalApp.process_pending_installs()` em `cli.py`, com os
  métodos REST em `firebase_client.py`: `list_pending_installs`,
  `delete_pending_install`, `mark_pending_install_failed`), instala
  pelo caminho normal da App Store (mesmas verificações) e apaga o
  pedido — ou marca-o `failed` com o erro. IDs desconhecidos são
  ignorados e o pedido é apagado; pedidos `failed` não são
  re-tentados (o utilizador tenta novamente ou descarta no site).
  Tudo best-effort: nada disto pode bloquear o início de sessão nem
  a sincronização. Sem sessão iniciada, os botões não existem na
  página (só a explicação).
- Regras (rascunho, NÃO deployado): `validPendingInstall()` e
  `match /pendingInstalls/{appId}` — só o dono lê/escreve, `appId`
  limitado às 15 apps publicadas, `status` a `pending`/`failed`.
  Sem leitura do admin: não há vista de admin para filas de
  instalação.
- Verificação: 182 testes OK (1 saltado, imagens Tk sem ecrã),
  `compileall`, audit 10 pass 0 fail 1 skip (rede), `git diff --check`,
  site servido localmente (todas as páginas HTTP 200), arranque
  real com perfil novo: `appstore installed` vazio, `appstore list`
  com as 15 disponíveis.

## Download só com a pasta do SO (2026-12-11, branch `wiki-site-sync`)

- O botão de download já NÃO aponta para o ZIP do repositório
  (codeload). O download é um `git clone --depth 1
  --filter=blob:none --sparse` seguido de `git sparse-checkout set
  cao_atrevido_os`: só a pasta do sistema é descarregada, o código
  do site (`site/`) não vem incluído. Não se usou nenhum serviço de
  download de terceiros nem se guardou um ZIP binário no repo.
  svn foi ponderado e rejeitado: não é padrão no Windows. O repo
  continua público, por isso o código do site continua visível no
  GitHub — a mudança só impede que venha dentro do download.
- `descarregar.html`: o botão é agora «Copiar comandos de
  instalação» (handler em `app.js`, `navigator.clipboard`, com
  mensagem de estado e os comandos visíveis no bloco
  `#download-commands` como fallback); se não houver `git`, o
  primeiro passo é `winget install --id Git.Git`. `index.html`:
  o botão da secção de download leva à página de Descarregar.
  A wiki (`wiki.py`, guia `instalar`, e `site/wiki.json`
  regenerado) e o README do SO ensinam o mesmo método. O README
  também já não diz que o ambiente de trabalho tem 21 apps
  embutidas: só as peças embutidas existem, as apps da Loja só
  aparecem depois de instaladas.
- Atualizador (`updater.py`): verificado, sem alterações. O
  `check()` ignora entradas fora de `cao_atrevido_os/` na árvore
  do GitHub; o `install()` por zipball (quando não há checkout
  git) só extrai entradas sob `cao_atrevido_os/` e verifica o SHA
  de cada ficheiro — o zipball vive só em memória e nenhum ficheiro
  do site chega ao disco (coberto por
  `test_zipball_update_never_writes_site_files`). O caminho git
  (`git fetch` + merge fast-forward) também só toca na árvore
  sparse, por isso um checkout sparse continua a atualizar-se.
- Verificação: 184 testes OK (1 saltado, imagens Tk sem ecrã),
  `compileall`, audit 10 pass 0 fail 1 skip (rede), `git diff --check`,
  site servido localmente (todas as páginas HTTP 200), e grep sem
  `codeload.github.com` nem `caoatrevido_os-main` fora das
  asserções de guarda em `tests/test_site.py`. NÃO foi testado o
  fluxo real do sparse checkout no Windows (sem Windows aqui) —
  os comandos seguem a documentação do git e foram revistos, mas
  vale um teste real no computador do Miguel antes de anunciar.

## Terminal de administração (2026-12-11, branch `admin-terminal`)

- O admin é o Miguel, identificado só pelo UID Firebase (nunca pelo
  email — o email pode mudar, o UID não). O UID vive em três sítios
  que têm de concordar: `cao_atrevido_os/caoatrevido_os/admin.py`
  (`ADMIN_UID`), `site/firestore.rules` (`adminUid()`) e `site/app.js`
  (`ADMIN_UID`) mais `site/admin-terminal.js`. O audit falha se
  discordarem (`_check_admin_terminal`); o UID é um identificador,
  não um segredo — as regras nomeiam-no abertamente — mas o terminal
  nunca o imprime na saída.
- No OS, o comando `admin` vive no `CommandEngine` (`commands.py`)
  com `is_admin` passado pelo `TerminalApp` (`_is_admin_uid()`,
  em `cli.py`): `admin` mostra o estado, `admin help` os comandos,
  `admin premium grant <uid> <starter|premium|plus>` atribui,
  `admin premium revoke <uid>` remove, `admin premium show <uid>`
  consulta, `admin reports` lista os reports. O motor só faz o
  parse e devolve ações `admin:...`; o `perform_action()` volta a
  verificar o UID e executa. Os comandos de admin não aparecem no
  `help`, nas sugestões nem no Tab para quem não é admin, e ficam
  bloqueados no modo de segurança (`admin` não é um comando seguro).
- Premium no cliente REST (`firebase_client.py`): `get_premium` (404
  é "sem registo"), `set_premium` (PATCH com os 4 campos que as
  regras validam: level, active, grantedBy, grantedAt),
  `delete_premium` (404 é "não havia registo", devolve bool) e
  `list_reports` / `list_hack_warnings` (GET na Realtime Database —
  `reports` / `hackWarnings` com `orderBy="createdAt"` +
  `limitToLast`, ordenados do mais recente para o mais antigo no
  cliente; a resposta é um dicionário `{pushId: {...}}`, por isso os
  parsers novos são `parse_rtdb_report` / `parse_rtdb_hack_warning`
  em `admin.py`, que devolvem a mesma forma que os parsers Firestore).
  A aplicação real é das regras: só o admin escreve `premium/{uid}`;
  só o admin lê reports e avisos de outros utilizadores (agora pelas
  regras RTDB em `site/realtime-database.rules.json`).
- No site, `admin.html` + `admin-terminal.js` (script próprio, para
  o `app.js` continuar só com URLs do CDN Firebase): a mesma
  linguagem de comandos com a sessão iniciada no browser. A página
  mostra "Terminal indisponível" sem sessão de admin; a ligação
  `#nav-admin-terminal` existe escondida (`hidden`) na navegação das
  seis páginas e o `app.js` (`updateAdminNav`) só a mostra ao admin.
  O script reutiliza a app Firebase já inicializada pelo `app.js`
  (`getApps()`/`getApp()`), imprime só com `textContent` e nunca
  mostra o UID. Os reports usam a mesma consulta de grupo de
  coleções da vista de admin em `conta.html` e precisam do índice
  «reports».
- Wiki: a página `terminal-admin` foi adicionada a `wiki.py` e o
  `site/wiki.json` regenerado a partir dela (10 páginas). Os testes
  das contagens de páginas foram atualizados em conformidade.
- Verificação: 209 testes OK (1 saltado, imagens Tk sem ecrã),
  `compileall`, audit 11 pass 0 fail 1 skip (rede), `git diff --check`,
  site servido localmente (todas as páginas HTTP 200, incluindo
  `admin.html` e `admin-terminal.js`; a página mostra "indisponível"
  por omissão e o terminal escondido). NÃO testado com sessão real de
  admin no browser nem contra o Firestore ao vivo (sem credenciais
  aqui) — os comandos foram testados com cliente Firebase simulado
  e os fluxos do site por inspeção do código e testes estáticos.

## Página principal: novidades, estado e FAQ (2026-12-11, branch `admin-terminal`)

- A página inicial (`site/index.html`) ganhou três secções, na
  mesma língua e tema: `#news` (Novidades), `#status` (Estado e
  estatísticas) e `#faq` (Perguntas frequentes, 6 perguntas em
  `<details>`).
- Novidades: registo de alterações por publicação, da mais recente
  para a mais antiga, só com factos do `git log` — hash curto e data
  de cada marco (`258757f`, `a24fa72`, `36c2220`, `3c95979`,
  `587f4f9`, `2cdb920`, `aad2593`, `41b0313`). Sem números de versão
  inventados: as entradas são commits. O teste
  `test_landing_news_status_and_faq` confirma que cada hash existe
  no `git log` (salta se o git não estiver disponível).
- Estado: só factos verificados no repositório — versão do OS 0.1,
  Python 3.9+, 15 apps na Loja, páginas da wiki contadas a partir
  de `site/wiki.json`, resultado da suíte de testes com a data da
  verificação, e o site publicado a partir do repositório (Netlify,
  a cada publicação no ramo principal). Sem contagens de downloads,
  sem utilizadores, sem uptime.
- FAQ: 6 perguntas com respostas iguais à wiki e ao README — o que
  é o C_A OS, o que é preciso para correr, como descarregar (só a
  pasta do sistema), como instalar uma app (no OS ou pelo site),
  onde está a wiki, e que só o Miguel pode adicionar à wiki.

## Idioma por conta (2026-12-11, branch `per-account-language`)

- Cada conta tem um idioma predefinido, português (`pt`, predefinido)
  ou inglês (`en`), em `users/{uid}/settings/preferences`
  (`language`, `updatedAt`). Só o dono lê/escreve — nem o admin.
  Regras: `validPreferences()` + `match /settings/preferences`
  em `site/firestore.rules` (rascunho, NÃO deployado; até publicar,
  tudo fica em português e nada bloqueia).
- OS: os textos vivem em `caoatrevido_os/caoatrevido_os/languages.py`
  (`STRINGS`, `translate()`, `normalize_language()`; um teste impõe
  que cada chave existe nas duas línguas e que os placeholders
  coincidem). O `TerminalApp` guarda `self.language` (pt até ao
  início de sessão), lê a definição depois do registo do dispositivo
  e antes da aprovação (`_load_language_setting`, best-effort) e
  volta a lê-la em cada `cloud.refresh` e em cada `language` sem
  argumentos. O `CommandEngine` recebe `language_fn` e traduz as
  suas mensagens do comando `language`. `set_language()` escreve
  via `FirebaseClient.set_language_setting()` (PATCH com os 2
  campos validados) e só com sessão Firebase ativa.
- Comando `language`: sem argumentos mostra o atual (re-lê do
  servidor); `language pt|en` muda e escreve; código inválido ou
  argumentos a mais mostram o uso sem escrever. Está em
  `SAFE_COMMANDS` (como `lock timeout`): só toca na definição do
  próprio utilizador, por isso é permitido no modo de segurança.
- Desktop (`desktop.py`): `DesktopShell.t()` lê
  `backend.language`; o cromo traduzido é o menu Iniciar, a barra,
  o centro de notificações, as Definições (incluindo a opção Idioma,
  que escreve no Firestore via `backend.set_language()` e reabre as
  Definições) e o ecrã de bloqueio (`tk_terminal.py`). Os nomes das
  apps embutidas traduzem-se em `_visible_app_entries()` via
  `_BUILTIN_APP_STRINGS`; apps da Loja mantêm o nome delas.
  As perguntas do início de sessão antes da conta ser conhecida
  continuam em português; o resto por traduzir também.
- Site: os textos vivem em `site/lang.js` (`STRINGS` pt/en,
  `applyLanguage()` com atributos `data-i18n` /
  `data-i18n-placeholder`, `document.documentElement.lang`).
  O `app.js` importa-o e aplica o idioma ao entrar (lê a
  preferência) e ao mudar no seletor da página Conta. Traduzidos:
  navegação em todas as páginas, secção de início de sessão,
  separadores, Conta, Centro de notificações, registo de acessos,
  Dispositivos, C_A Shield e secções de admin; o resto fica em
  português por agora.
- Wiki: página `idioma` em `wiki.py` (16 páginas), `site/wiki.json`
  regenerado a partir dela; o teste da contagem foi atualizado.
- Verificação: 320 testes OK (1 saltado, imagens Tk sem ecrã),
  `compileall`, audit 17 pass 0 fail 1 skip (rede), `git diff --check`,
  site servido localmente (todas as páginas HTTP 200) e `node --check`
  no `lang.js`/`app.js`/`admin-terminal.js`. NÃO testado com sessão
  real no browser nem contra o Firestore ao vivo.

## Funcionalidades sociais (2026-12-11, branch `social-features`)

- Cinco commits, um por funcionalidade, sem push nem deploy das
  regras (tudo abaixo é rascunho até o Miguel publicar as regras
  Firestore e, para o multijogador e o chat, ativar a Realtime
  Database): `e08d812` multijogador, `baae54f` estatísticas,
  `9ade076` amigos, `1271c8e` conversas no terminal, e o commit das
  apps já adicionadas + escolha de dispositivo. O trabalho partiu
  de `f7aeda6` (idioma por conta).
- Multijogador: `caoatrevido_os/caoatrevido_os/multiplayer.py`
  (jogo do galo puro) + `realtime.py` (cliente REST da Realtime
  Database, só urllib, `databaseURL` vem de `firebase_config.json`
  e nunca é inventado) + comando `multiplayer` (host/open/join/
  board/play/leave). Sessões em `games/tictactoe/{código}`; o
  código é o convite. Regras de rascunho em
  `site/realtime-database.rules.json` (ainda NÃO publicadas; a
  base de dados nem sequer existe no projeto — os dois endereços
  devolvem 404 — por isso tudo falha com «não configurada» e nada
  bloqueia). A app `games` da Loja vive no repositório
  ca-os-appstore, não aqui.
- Estatísticas: bloco `#github-stats` em `site/index.html`, lido
  ao vivo da API pública do GitHub (`data-github-api`, nunca um
  literal no `app.js`); totais pelo `Link: rel="last"`. Sem
  downloads/utilizadores/uptime — o teste da página inicial
  recusa essas palavras. Se a API falhar (quota), ficam os números
  estáticos. Novidades no `#news`: só hashes reais do `git log`,
  da mais recente para a mais antiga.
- Amigos: uma amizade é um só documento em `friendships/`
  (`{userA_userB}`, pending até o alvo aceitar); só os dois o
  leem/escrevem — nem o admin. `admin.py` tem os campos/parse/
  formato; `firebase_client.py` tem send/list/accept/delete;
  comando `friends` no terminal; secção Amigos em `conta.html`
  com duas consultas ao vivo (userA==eu, userB==eu). Regras
  `validFriendship`/`validFriendshipAccept` em `site/firestore.rules`
  (rascunho, NÃO deployado).
- Conversas: `caoatrevido_os/caoatrevido_os/chat.py` — DMs entre
  amigos (`chat/dm/{conv}/messages`) + canal geral
  (`chat/general/messages`), comando `chat geral|<uid> [mensagem]`.
  Cada mensagem é só `{from, text, createdAt}` (1–500 caracteres,
  como as regras validam) — nenhum email fica guardado; o nome
  vem da amizade (DM) ou do UID (geral). Leitura com
  `orderBy="$key"` + `limitToLast=20` (`RealtimeDatabase.get()`
  aceita `query=`); sem polling — corre `chat` outra vez para
  veres as novas. DMs exigem amizade aceite. Bloqueado no modo
  de segurança.
- Apps já adicionadas + escolha de dispositivo: o SO regista cada
  instalação em `users/{uid}/installedApps/{appId}_{deviceId}`
  (`appId`, `deviceId`, `deviceName`, `installedAt`; só o dono
  lê/escreve) e apaga o registo ao desinstalar
  (`appstore uninstall <id>`, novo em `app_store.py` +
  comando + confirmação; apaga a pasta e os dados locais da app).
  `pendingInstalls` ganhou `targetDeviceId` opcional (ausente =
  qualquer dispositivo, como antes); o SO ignora em silêncio um
  pedido dirigido a outro dispositivo e deixa-o na fila. No site
  (`aplicacoes.html`, `app.js`): «Já adicionada em: …» com os
  nomes dos dispositivos; sem dispositivos que a tenham em falta,
  não há botão; com mais de um dispositivo, um seletor escolhe o
  dispositivo (ou «Qualquer dispositivo»). `watchDevices` passou
  a correr em todas as páginas (a página de aplicações precisa
  dos dispositivos); sem regras publicadas, a leitura falha e a
  página mostra o botão como antes. Regras `validInstalledApp`
  (+ `targetDeviceId` em `validPendingInstall`) em
  `site/firestore.rules` (rascunho, NÃO deployado).
- Wiki: páginas `multijogador`, `amigos`, `conversas`,
  `aplicacoes` em `wiki.py` (20 páginas; `site/wiki.json`
  regenerado a partir dele — o teste da correspondência falha se
  divergirem). `index.html` `#status` tem os números finais
  (20 páginas da wiki, contagem de testes da verificação final).
- Verificação de cada commit: suíte completa, audit, `compileall`,
  `git diff --check`, `node --check` nos JS do site, site servido
  localmente (todas as páginas HTTP 200). Testes com clientes
  simulados (sem ecrã, sem credenciais); nada disto foi testado
  contra o Firestore/RTDB ao vivo nem com sessão real no browser.

## Reports e avisos de hack na Realtime Database (2026-12-11, branch `rtdb-reports-warnings`)

- Porquê: os reports da wiki e os avisos de hack viviam no Firestore
  em `users/{uid}/reports/{reportId}` e `users/{uid}/hackWarnings/{warningId}`,
  lidos pelo admin com consultas de grupo de coleções
  (`collectionGroup`). Essas consultas falhavam no site ao vivo porque
  o projeto tem o âmbito de grupo de coleções Desativado nos índices
  automáticos — o Miguel decidiu passar tudo para a Realtime Database,
  que não precisa de índices. As isenções de índice que ele criou no
  Console ficaram desnecessárias (não fazem mal, podem ficar).
- Layout novo na RTDB: `reports/{pushId}` com `{uid, pageId, message,
  email, createdAt}` (createdAt é uma string ISO) e
  `hackWarnings/{pushId}` com `{uid, targetUid, message, email,
  createdAt}`. O admin lê tudo, do mais recente para o mais antigo,
  com limite 20 no OS e 50 no site. O dono cria com push e apaga os
  seus; não há atualização. O OS NÃO tem caminho de envio de
  reports/avisos — só leituras de admin (`list_reports` /
  `list_hack_warnings`); o envio é só no site.
- Regras em `site/realtime-database.rules.json` (rascunho, NÃO
  publicadas — o Miguel tem de as publicar no Console, porque os nós
  `reports` e `hackWarnings` são novos): `.read` só o admin (o mesmo
  UID de `firestore.rules`/`app.js`/`admin-terminal.js`/`admin.py` —
  o audit verifica a concordância); `.write` + `.validate` em `$id`:
  criar só com sessão iniciada e `newData.child('uid').val() ==
  auth.uid`, mensagem 10–1000 caracteres, tipos string, `pageId`
  obrigatório nos reports, `targetUid` opcional nos avisos; apagar
  só o dono. Nunca usar `matches()` com argumento string nas regras
  RTDB — precisa de um literal regex (`/.../`); aqui não é preciso.
- Site: `site/firebase-config.js` ganhou `databaseURL` (igual ao de
  `cao_atrevido_os/firebase_config.json`); `app.js` e
  `admin-terminal.js` importam o SDK `firebase-database.js` v10.12.0
  (`getDatabase`, `ref`, `query as rtdbQuery`, `orderByChild`,
  `limitToLast`, `get`, `push`) e usam `getDatabase()` na app já
  inicializada. Os formulários de report/aviso fazem push para a
  RTDB; as vistas de admin leem com `orderByChild("createdAt")` +
  `limitToLast(50)` e invertem para o mais recente primeiro. O
  `collectionGroup` desapareceu dos dois ficheiros (e o `addDoc` do
  `app.js`, que já não era usado) — o teste
  `test_site_js_firestore_imports_cover_usage` cobre agora também
  os imports RTDB. A correção do `where` (62cbbb2) continua intacta.
- Firestore: os blocos `match /reports/{reportId}` e
  `match /hackWarnings/{warningId}` em `site/firestore.rules`
  CONTINUAM — só os dados antigos é que ficam legíveis por eles
  (comentários dizem «OLD DATA ONLY»). Não remover. Os dados antigos
  NÃO migram: reports/avisos já no Firestore não aparecem nas
  vistas novas. A republicação do `firestore.rules` é opcional
  (só ganhou comentários).
- Audit (`security_audit.py`): `_check_admin_terminal` verifica agora
  que o UID do admin está no `.read` de `reports`/`hackWarnings` nas
  regras RTDB; `_check_realtime_database` exige os dois nós com
  leitura de admin e escrita só criar-ou-apagar; `_check_site_files_and_rules`
  exige `getDatabase` no `app.js` e compara também `databaseURL`
  entre `site/firebase-config.js` e `firebase_config.json`.
- Wiki: páginas `terminal-admin` e `avisos-punicoes` em `wiki.py`
  atualizadas (reports/avisos na RTDB) e `site/wiki.json` regenerado
  a partir de `bundled_wiki_payload()`.
- Verificação: 439 testes OK (1 saltado, imagens Tk sem ecrã), audit
  22 pass 0 fail 1 skip (rede), `node --check` nos JS alterados,
  `git diff --check`, `compileall`, site servido localmente (páginas
  HTTP 200). NÃO testado contra o Firebase ao vivo nem com sessão
  real no browser.

## Premium: perfil, cores e jogo exclusivo (2026-12-11, branch `premium-perks`)

- Porquê: o premium era só apresentação (1 conta ligada = Starter, 2 = Premium, Miguel = Premium Plus) sem nenhuma vantagem real. O Miguel pediu para «fazer as pessoas quererem o premium» e escolheu três vantagens: temas/cores, nome colorido + selo Premium (com personalização de perfil) e um jogo exclusivo. A publicidade no site da USC é outro trabalho, separado — NÃO está neste branch.
- Quatro commits, um por peça, sem push nem deploy das regras (tudo abaixo é rascunho até o Miguel publicar o branch e republicar as regras Firestore): `6058eee` nível/paleta/perfil+regras, `95e5d9e` edição do perfil/temas/nomes coloridos, `bdc9080` jogo pedra-papel-tesoura, e o commit de docs (wiki, README, esta secção, números da página inicial). O trabalho partiu de `1d36b85` (migração RTDB dos reports/avisos).
- Nível (igual nos três sítios, com teste a falhar se divergirem): Plus é o UID do admin ou um registo `premium/{uid}` ativo de tipo `plus`; Premium é um registo ativo de tipo `premium`, ou 2 contas ligadas verificadas (USC + Pixlet); Starter é um registo ativo de tipo `starter`, ou 1 conta ligada; o resto é grátis. O SO calcula em `caoatrevido_os/caoatrevido_os/admin.py` (`compute_premium_tier`); o site em `site/premium.js` (`computeTier`); as regras em `site/firestore.rules` (`computedTier()`, com `isVerifiedLink()` e `activeGrantLevel()`). Um premium Pixlet ativo (`premiumUntil`) NÃO conta para o nível C_A — é um benefício Pixlet, e o SO não o consegue ler. Esta mudança apagou a regra antiga do site que contava o `premiumUntil` para o Premium C_A (o `premiumUntil` continua a aparecer como facto Pixlet nos detalhes da conta ligada).
- Paleta fixa de 8 cores (`laranja` predefinida, `azul`, `verde`, `roxo`, `rosa`, `vermelho`, `amarelo`, `ciano`), iguais nos dois lados: `caoatrevido_os/caoatrevido_os/themes.py` (`PALETTE`, `ansi_256_code`, `ansi_fg_for_hex`) e `site/premium.js` (`PALETTE`). A cor guarda-se como CHAVE da paleta, nunca como hex livre. O teste em `tests/test_site.py` falha se as paletas divergirem (chaves e valores).
- Perfil (`users/{uid}/profile/main`: `displayName` 1–30, `bio` 0–200, `accentColor`, `tier`, `nick` — ver a secção do @nick abaixo; o caminho antigo sem `/main` nunca nomeou um documento): qualquer pessoa com sessão iniciada pode LER um perfil — é assim que os amigos veem o nome e a cor uns dos outros — mas só o dono escreve, e `validProfile()` nas regras exige que o `tier` escrito seja o nível real do autor (`data.tier == computedTier()`), por isso ninguém escreve a si próprio um nível Premium falso. Starter tem o perfil (nome + bio); a cor e o selo são só Premium/Plus. O SO lê o nível e o perfil no início de sessão (`TerminalApp._load_premium_profile`, best-effort, nunca bloqueia o login) e volta a lê-los em cada `cloud.refresh`; o cliente REST ganhou `get_linked_accounts`, `get_profile` e `set_profile` em `firebase_client.py` (o `set_profile` escreve exatamente os 5 campos validados).
- Edição: site, na página Conta, secção Perfil (nome, bio, cores só quando o nível qualifica); terminal, comando `perfil` (mostra, `perfil nome <nome>`, `perfil bio <texto>`, `perfil cor <cor>`; está em `SAFE_COMMANDS`, como `language`); ambiente de trabalho, em Definições, na opção Cor de destaque (só Premium/Plus). Sem perfil, o nome é o início do email. A cor do ambiente de trabalho é a cor do perfil para Premium/Plus — o seletor de cor local antigo (qualquer hex, para todos) foi removido: quem não é Premium/Plus fica com o azul predefinido (`#3478f6`, NÃO laranja — o laranja é o predefinido do site; o do ambiente de trabalho continua azul). O site aplica a cor com um override `--accent` no `:root` (`applySiteAccent()` em `app.js`).
- Nomes coloridos + selo: as mensagens do chat mantêm a forma `{from, text, createdAt}` — o perfil resolve-se ao mostrar (`chat.py: format_message/format_messages` com `sender_profiles` + `color_enabled`; `admin.py: format_friendship/format_friendships` com `other_profiles`). A cor ANSI só aparece quando `_ansi_enabled()` (terminal real, não Tk — o terminal Tk desliga as cores, por isso o selo é a única cor lá). No site, a lista de amigos enriquece cada linha com o perfil do amigo (`enrichFriendRow`, com cache, best-effort). Quem não é Premium mostra a cor predefinida e nenhum selo.
- Jogo: `ppt <pedra|papel|tesoura>` no terminal, uma ronda contra o computador, com placar da sessão (`ppt` sem argumentos mostra-o). A lógica pura vive em `games.py` (`ppt_result`, `ppt_computer_choice`, `PPT_BEATS`); o placar vive na sessão (`TerminalApp._ppt_score`). Escondido como os comandos de admin: `PREMIUM_COMMAND_DESCRIPTIONS` no `CommandEngine` (parâmetro novo `is_premium`), fora da ajuda, das sugestões e do Tab para quem não é Premium/Plus; quem tenta jogar sem Premium recebe uma mensagem curta a dizer que é só para Premium e como ganhar Premium (ligar USC + Pixlet). Está em `SAFE_COMMANDS` (uma ronda local, sem escritas nem rede). Só terminal — não há app de ambiente de trabalho.
- Site: `site/premium.js` é um módulo novo só com lógica pura (sem DOM nem Firebase), por isso a suíte o corre com node e compara com o SO. O `app.js` importa `computeTier`, `PALETTE`, `DEFAULT_ACCENT_KEY` e `isValidAccentKey` dele. O detalhe do nível (`TIER_DETAIL`) e a secção «Contas ligadas e Premium» da página inicial listam as vantagens reais; o texto antigo «temas extra quando existirem» desapareceu, e o Starter já não diz «selo Premium».
- Wiki: página `premium` em `wiki.py` (21 páginas; `site/wiki.json` regenerado a partir de `bundled_wiki_payload()` — o teste da correspondência falha se divergirem). `index.html` `#status` tem os números finais (21 páginas da wiki, contagem de testes da verificação final).
- Verificação de cada commit: suíte completa, audit, `compileall`, `git diff --check`, `node --check` nos JS do site, site servido localmente (páginas HTTP 200). Testes com clientes simulados (sem ecrã, sem credenciais); nada disto foi testado contra o Firestore ao vivo nem com sessão real no browser. Para publicar, o Miguel tem de republicar o `site/firestore.rules` no Console — as regras do perfil são novas e, até lá, ler/escrever perfis é recusado e tudo fica na cor predefinida.

- Publicado (2026-12-12): o branch foi publicado como commit
  `33723dd` no `main` (snapshot push) e o site atualizou no Netlify.
  Continua a faltar republicar o `site/firestore.rules` (e o
  `site/realtime-database.rules.json`) no Console do Firebase —
  sem isso, perfis e as vistas de reports/avisos continuam
  recusados pelas regras antigas. A entrada de Novidades do
  premium na página inicial foi preparada depois, no branch
  local `repo-improvements` (ainda não publicada).

## Quatro apps novas na Loja (2026-12-12, branch `repo-improvements`)

- Porquê: o Miguel pediu mais apps na App Store («Podes adicionar
  apps à app store»). Quatro novas, 15 → 19 no total: `memory`
  (jogo da memória, pares de cartas), `passwords` (gerador de
  palavras-passe com medidor de força, módulo `secrets`, nunca
  guarda nem envia), `morse` (texto ↔ código Morse, acentos
  simplificados) e `snake` (jogo da cobra, setas/WASD, espaço
  pausa). Só biblioteca padrão, sem dependências, sem rede.
- Formato (importante para a próxima app): cada app da Loja é um
  `apps/<id>/main.py` fino que chama `run_app("<id>")` do runtime
  partilhado `runtime/caos_app_runtime.py` no repo
  `ca-os-appstore` — a janela é construída por um método builder
  no runtime e o nome da janela vive em `APP_NAMES` lá. Adicionar
  uma app exige: pasta + `manifest.json` no repo da Loja, builder
  + `APP_NAMES` no runtime, linha no catálogo do README da Loja, e
  neste repo `STORE_APPS` (site), `STORE_CATALOG` (SO) e as duas
  listas de `appId` em `site/firestore.rules`
  (`validPendingInstall`/`validInstalledApp`) — sem as regras, a
  instalação remota e o registo de instalada são recusados. O
  teste `test_store_apps_catalog_lists_all_19_apps` falha se as
  três listas divergirem.
- Os manifestos novos trazem `name`/`description` (campos
  opcionais que o instalador já suportava): assim o
  `appstore list` mostra nome e descrição certos mesmo num SO
  antigo sem as entradas novas no `STORE_CATALOG`. Os 15
  manifestos antigos não têm estes campos e usam o fallback.
- Lógica pura no runtime, testável sem ecrã (`MemoryGame`,
  `SnakeGame`, `generate_password`/`password_strength`,
  `text_to_morse`/`morse_to_text`); verificada com testes
  headless e com as 19 janelas construídas sob Xvfb (interações
  simuladas nas 4 novas). Não testado num Windows real nem com
  instalação real a partir do GitHub.
- Estado: commit no branch `repo-improvements` do repo da Loja
  (`f5c5640`) e commit neste branch com catálogo/contagens/regras.
  NADA publicado. Publicar a Loja não custa deploy Netlify (o SO
  consome via API do GitHub); as alterações do site neste repo
  vão no próximo deploy do caoos; as regras Firestore novas têm
  de ser republicadas pelo Miguel no Console (sem custo de
  créditos) para a instalação remota das apps novas funcionar.

## App instalável (PWA) em site/app/ (2026-12-13, branch `pwa-app`)

- Porquê: o Miguel pediu «uma web APP que se instala e fica
  diferente do site caoos» enquanto testava as regras publicadas.
  É uma PWA em `site/app/` (shell mobile-first em ecrã inteiro,
  barra de separadores em baixo: Início, Amigos, Apps, Perfil,
  Shield; tema escuro com o laranja C_A, `--accent` segue a cor do
  perfil Premium/Plus). Sem build, sem dependências novas.
- Mesmos dados do site, nenhuma coleção nova: `friendships/`,
  `users/{uid}/pendingInstalls`, `installedApps`, `devices`,
  `accessLog`, `loginApprovals`, `settings/security`, `profile`,
  `premium/{uid}`, `linkedAccounts` — caminhos e formas copiados de
  `site/app.js`. A config importa-se de `../firebase-config.js` e o
  nível de `../premium.js` (`computeTier`); nenhum valor de config
  é copiado. Só contam ligações com `verified == true` (como
  `computedTier()` nas regras; o site conta a presença do
  documento). URLs só do CDN Firebase; dados do utilizador só com
  `textContent` (`innerHTML` só para limpar contentores). O
  `ADMIN_UID` está copiado como em `site/app.js`/`admin-terminal.js`
  (identificador, não segredo) e um teste impõe que concorde.
- Catálogo das 19 apps duplicado em `site/app/app.js`
  (`STORE_APPS`) porque o do site não é exportado — o teste
  `test_pwa_store_catalogue_and_admin_uid_match_the_site` falha se
  os ids divergirem do `site/app.js`. Ao adicionar uma app à Loja,
  atualizar os dois catálogos (e o resto da lista na secção das
  quatro apps novas).
- Instalação: `manifest.webmanifest` (standalone, `start_url` e
  `scope` `/app/`, ícones 192/512 + maskable gerados com Pillow —
  quadrado laranja arredondado com «C_A»; há também `icon.svg`).
  Service worker `site/app/sw.js` só para `/app/` (o âmbito é a
  pasta do script; nunca toca no site): cache `cao-app-v1` da
  shell (+ `../premium.js` e `../firebase-config.js`, para arrancar
  offline), navegações network-first com fallback para a shell,
  módulos do CDN cache-first, API Firestore/Auth nunca em cache.
  Ao mudar a shell, subir a versão de `CACHE_NAME`.
- Âmbito honesto: entrada só com conta existente (criar conta é no
  site ou no sistema), ligar USC/Pixlet continua a ser no site
  (a app mostra o estado e o nível), sem chat/multijogador.
- Liquid Glass (2026-12-13, pedido do Miguel, mesmo branch): a
  barra de separadores flutua como uma pílula de vidro fosco sobre
  o conteúdo (`backdrop-filter: blur(22px) saturate(1.9)`, aresta
  especular, véu de luz diagonal, sombras em camadas, margens
  laterais + safe-area), com um indicador de destaque que desliza
  atrás do separador ativo só com CSS (`.tab-bar:has(...)` define
  `--active-index`; sem `:has()`, o separador ativo leva a sua
  própria pílula). Manchas cromáticas desfocadas derivam devagar
  atrás da shell (`body::before`) para o vidro ter luz a refratar;
  cabeçalho e cartões têm vidro mais leve (translúcidos, sem
  `backdrop-filter` nos cartões por desempenho). A cor do
  indicador segue `--accent` (cor Premium). Fallbacks:
  `prefers-reduced-transparency` (quase opaco, sem blur nem
  manchas) e `prefers-reduced-motion` (sem deriva nem deslize).
  Cache do service worker subiu para `cao-app-v2`. Um teste novo
  (`test_pwa_tab_bar_is_liquid_glass`) guarda os marcadores.
- Estado: NADA publicado e nenhuma ligação na navegação do site —
  a ligação entra no deploy em que o Miguel decidir publicar (os
  deploys Netlify estão contados). Os ícones PNG são binários: a
  rota de publicação por snapshot de texto não os leva; publicar
  por git push do computador do Miguel ou outra rota que aceite
  binários. Verificação: 7 testes novos em `PwaAppTests`
  (`tests/test_site.py`), suíte completa e audit verdes,
  `node --check` nos JS novos, site servido localmente com
  `/app/` e recursos a HTTP 200. NÃO testado: instalação real num
  telemóvel, sessão real no browser nem contra o Firebase ao vivo.

## Perfil corrigido, amigos corrigidos e @nick (2026-12-14, branch `fix-profile-friends-nick`)

- Dois bugs ao vivo corrigidos. (1) Guardar o perfil nunca funcionou:
  o documento vivia em `users/{uid}/profile` — número ímpar de
  segmentos, nomeia uma coleção e não um documento (`doc()` exige
  segmentos pares; o `match /profile` nas regras nunca casava com
  documento nenhum; o URL REST do SO endereçava a coleção). O perfil
  vive agora em `users/{uid}/profile/main` em todo o lado (site, PWA,
  SO, regras). Sem migração: nenhum perfil alguma vez foi guardado.
  (2) Adicionar amigos falhava: a pré-verificação de existência fazia
  `getDoc` em `friendships/{a}_{b}` e `{b}_{a}` e, com o documento
  inexistente, o `allow read` dereferenciava `resource.data` sobre
  `resource == null` e negava — o utilizador via o erro genérico.
  As regras dividem agora `get`/`list`: `get` permite documento
  inexistente (`resource == null`), `list` só devolve registos de
  que o leitor faz parte. Os clientes (site, PWA, SO) também toleram
  a negação das regras antigas na pré-verificação, para o pedido
  deixar de falhar mesmo antes de republicar.
- @nick (pedido do Miguel: «Em vez de UID, para o terminal admin e
  isso as pessoas procuram pelo @nick dado pelo site»): registo
  `nicks/{nick} = {uid, createdAt}`, formato `^[a-z0-9_]{3,20}$`
  (minúsculas). Regras: leitura para quem tem sessão (resolução +
  disponibilidade); `create` só para o próprio UID com o formato no
  id do documento e campos exatos; `delete` só o dono; sem `update`
  — criar sobre um documento existente conta como update nas regras
  Firestore, por isso um @nick ocupado nunca pode ser roubado nem
  sobrescrito. O perfil ganhou o campo `nick` (sempre presente, `''`
  até ser reclamado; `validProfile()` valida o formato).
- O site dá o @nick: na página Conta (e na PWA, e no `perfil` do
  terminal), quem ainda não tem um recebe um gerado do nome a mostrar
  ou do email (minúsculas, sem acentos, `_` nos inválidos), com
  sufixo numérico se estiver ocupado e nova tentativa em caso de
  corrida; reclamar cria `nicks/{nick}` e guarda o perfil (criando-o
  com valores predefinidos se não existir). Falha graciosa se as
  regras ainda não foram republicadas: tenta outra vez na visita
  seguinte e nada parte. Mudar o @nick: reclamar o novo, guardar o
  perfil, libertar o antigo (se o guardar falhar depois da reclamação,
  a pessoa fica temporariamente com os dois; o próximo guardar
  corrige). Helpers partilhados: `site/premium.js`
  (`isValidNick`/`sanitizeNickBase`/`nickCandidates`) espelhados em
  `admin.py` (`is_valid_nick`/`sanitize_nick_base`/`nick_candidates`/
  `nick_fields`/`parse_nick_document`) e nas regras — testes impõem
  o acordo (node corre os helpers do site contra os do SO).
- Procurar por @nick em todo o lado: pedidos de amizade no site, na
  PWA e no terminal (`friends add/accept/decline/remove @nick`), chat
  direto (`chat @nick`), e todos os comandos admin que levavam
  `<uid>` (site `admin-terminal.js` e SO: premium grant/revoke/show,
  punish/unpunish, accesslog, punishments) aceitam `@nick` e resolvem
  primeiro; UID cru continua a funcionar em todo o lado. Erro claro
  quando ninguém tem esse @nick. Listas de amigos (site, PWA, SO)
  mostram `(@nick)` ao lado do nome. O nível Premium não mudou e
  nenhuma regra foi enfraquecida; o UID do admin fica como está.
- Limite honesto: as regras verificam que uma reclamação nomeia o UID
  do próprio, mas o `nick` no documento do perfil só é validado em
  formato — manter perfil e registo em sincronia é trabalho dos
  clientes (todos o fazem). Sem teste contra o Firebase ao vivo.
- Estado: branch local, NADA publicado. Para publicar (com autorização
  do Miguel): push com `[skip netlify]` (créditos Netlify esgotados;
  o espelho GitHub Pages atualiza do mesmo push) e o Miguel republica
  `site/firestore.rules` no Console (Firestore Database > Rules) —
  sem isso, guardar perfil, pedidos de amizade e reclamações de @nick
  continuam recusados pelas regras antigas. As regras RTDB não mudam.

## Notificações push 2FA + alertas de dispositivo revogado (2026-12-14, branch `pwa-2fa-notifications`)

- Porquê: o Miguel pediu notificações na app do C_A para o 2FA, depois
  exigiu «Tem de aparecer na central de notificações do Telemóvel»
  (mesmo com a app fechada — notificações locais não chegam) e ainda
  «avisos de tentativa de entrada em dispositivos revogados». Sem
  servidor de push: nada de Blaze, Functions ou FCM com remetente
  pago. O desenho é Web Push serverless com chaves por utilizador.
- Como funciona: na PWA, separador Shield, cartão «Notificações de
  aprovação de login» — ativar pede permissão, gera um par de chaves
  VAPID próprio do utilizador no browser (WebCrypto ECDSA P-256),
  subscreve com `PushManager.subscribe({userVisibleOnly: true})` e
  guarda em `users/{uid}/settings/push` (endpoint, p256dh, auth,
  vapidPublicKey, vapidPrivateKey = o `d` do JWK, enabled, updatedAt).
  Regras: `validPushSettings()` + `match /settings/push`, só o dono —
  nem o admin lê a chave privada de outro. A chave vive na área do
  próprio dono e só consegue enviar pushes para a subscrição desse
  utilizador; NÃO há nenhuma chave VAPID partilhada no repositório.
  Desativar cancela a subscrição e apaga o documento; a preferência
  local (`localStorage cao-2fa-notifications`) só governa o fallback
  local. Estados honestos no cartão: navegador sem suporte, iPhone
  sem instalação no ecrã principal (push no iOS exige app instalada,
  16.4+; o Miguel tem um iPhone SE 3.ª geração), permissão bloqueada,
  ativo, por ativar.
- Remetente no OS: `caoatrevido_os/webpush.py` (novo, só a dependência
  existente `cryptography`) — JWT VAPID ES256 (aud = origem do
  endpoint, sub = https://caoos.netlify.app), payload RFC 8291
  aes128gcm (ECDH P-256 + HKDF + AES-128-GCM), TTL 300, Urgency high.
  `firebase_client.get_push_settings()` lê o documento;
  `cli._send_push_notification()` é best-effort total (nunca levanta,
  404/410 = subscrição morta, registado como estado e ignorado).
  Dispara em `_require_login_approval` logo após criar o pedido
  (título «Pedido de login — C_A Shield», tag por requestId, url
  `./#shield`).
- Alertas de dispositivo revogado: `_report_revoked_device()` no
  `cli.py` escreve `users/{uid}/securityAlerts/{id}` (type
  `revoked_device_login` | `revoked_device_session_ended`, deviceId,
  deviceName, createdAt — nunca IP nem credencial; campos em
  `admin.security_alert_fields`, cliente em
  `firebase_client.create_security_alert`) e envia push com título
  próprio e tag por dispositivo (tentativas repetidas substituem a
  notificação em vez de empilhar). Dispara na recusa de login
  (`_login`, antes do logout) e na transição de
  `maybe_check_revocation` (uma só vez, o flag `_session_revoked`
  trava repetições). Best-effort: a recusa nunca espera nem depende
  disto. Regras: `validSecurityAlert()` + `match
  /securityAlerts/{alertId}`, só o dono lê/cria/apaga (dispensar),
  sem update, sem admin.
- PWA: listener ao vivo já existia (`onSnapshot` em loginApprovals);
  ganhou deteção de chegadas (ids vistos — a primeira snapshot só
  semeia, não anuncia), banner dentro da app + selo Shield a pulsar
  (conta aprovações pendentes + alertas), notificação local só como
  fallback quando o push NÃO está ativo (senão duplicava com o evento
  push), secção «Alertas de segurança» no Shield (lista + dispensar)
  e abertura em `#shield` (hash + mensagem do service worker).
  `sw.js`: cache `cao-app-v5`, handler `push` →
  `showNotification` (é isto que cai na central de notificações) e
  `notificationclick` → focar/abrir a app no Shield. Sem botões
  aprovar/recusar na notificação: o worker não tem sessão Firebase e
  nunca escreve — decidir é dentro da app.
- Site: paridade dos alertas no separador Shield de `conta.html`
  (`watchSecurityAlerts` em `app.js`, chaves `alerts_*` pt/en em
  `lang.js`, dispensar apaga o documento). Ativar notificações é só
  na app (o site não subscreve push).
- Wiki: páginas `aprovacao-inicio-sessao` e `revogacao-imediata`
  atualizadas (central de notificações, requisito do ecrã principal
  no iPhone, desenho sem servidor, o que os alertas registam e não
  registam); `site/wiki.json` regenerado de `bundled_wiki_payload()`.
- Verificação: `tests/test_webpush.py` novo (JWT verificado com a
  chave pública, encriptação desencriptada pelo lado do recetor
  RFC 8291, cabeçalhos, 410, parsing), `PushNotificationTests` em
  `test_cli.py` (push no pedido, falha de push não bloqueia login
  aprovado, alerta+push na recusa e no fim de sessão, sem duplicar),
  marcadores PWA/regras/site/wiki em `test_site.py`. Suíte completa
  e audit verdes, `node --check`, site servido localmente.
- Estado: branch local, NADA publicado. Para publicar (com
  autorização do Miguel): push com `[skip netlify]` (o espelho GitHub
  Pages atualiza) e o Miguel republica `site/firestore.rules` no
  Console — esta revisão tem 791 linhas (a de 699 foi publicada a
  14 dez); sem isso, guardar `settings/push` e criar alertas é
  recusado pelas regras antigas e nada disto toca. O push ao vivo só
  o Miguel o pode confirmar no telemóvel dele, depois de publicar +
  regras + ativar as notificações na app instalada.

## Notificações de amigos/mensagens + terminal na app + 2FA no site (14 dez 2026, branch `friend-notifications`)

Três pedidos do Miguel no mesmo bundle, nada publicado:

- **Notificações de amigos/mensagens:** quem envia não pode fazer push
  direto (subscrição + chave VAPID privada são só do dono em
  `settings/push`), por isso deixa uma entrada determinística na
  caixa do recetor `users/{uid}/notifications/{type_fromUid}`
  (`friend_request`/`message`, preview ≤80 só em mensagens, regras:
  `fromUid == auth.uid`, id determinístico, dono lê/dispensa e marca
  `notifiedAt`). Anti-spam honesto: qualquer utilizador com sessão
  pode deixar uma entrada de cada tipo na caixa de outro, nomeando
  só a si próprio; o dono dispensa. Emissores best-effort: pedido de
  amizade no site/app/OS, DM só no OS (site/app não têm UI de DM).
  Recetor: app anuncia ao vivo (banner, badge Amigos = pedidos
  pendentes + notificações de mensagem, lista no Shield, dispensar
  apaga, toque abre Amigos/Shield); site mostra no Centro de
  notificações; o OS a correr faz poll a cada 45s e envia o push
  para o telemóvel, marcando `notifiedAt` para app/OS não tocarem
  duas vezes. Limite: push de amigos/mensagens só com o OS do
  recetor a correr; desligado, espera na caixa.
- **Terminal na app só para o Miguel:** separador Terminal visível só
  com a sessão do admin (6 separadores admin / 5 restantes, indicador
  deslizante ajustado). Comandos partilhados: `site/app/app.js`
  importa `runAdminCommand` de `../admin-terminal.js` (mesmo código
  do terminal remoto do site, paridade total incl. @nick, histórico
  ↑/↓, textContent). Esconder é apresentação; impõem a verificação
  do UID e as regras. O UID do admin nunca é impresso.
- **2FA no site + dispositivos web + avisos** (IP explicitamente
  rejeitado, nunca guardado): cada navegador regista-se em
  `users/{uid}/webDevices/{deviceId}` (nome editável, revoked,
  trusted; nasce não-confiável). Revogado = recusado logo + alerta;
  navegador novo = aviso de entrada sempre, mesmo com aprovação
  desligada; aprovação ligada + navegador não confiável = ecrã de
  espera, pedido `loginApprovals` com `source: 'site'` (OS escreve
  `'os'`, regras aceitam ausência por compatibilidade), aprovar na
  app/outra sessão marca trusted, recusar/expirar (5 min) desliga a
  sessão. Barreira na interface: a sessão Firebase existe, a conta
  fica bloqueada, regras só do dono. Recuperação: aprovar na app,
  desligar a aprovação noutra sessão/app, ou apagar
  `settings/security` no Console. Alertas novos
  `site_login_new_device`/`revoked_web_device_login`; push do
  browser via `site/webpush.js` (port WebCrypto de `webpush.py`,
  best-effort — CORS pode recusar) com fallback do poller do OS
  (alertas novos + pedidos `source: 'site'` pendentes, mesma tag).
  Listas de dispositivos web no site (Dispositivos) e na app
  (Shield) com revogar/des-revogar/confiar/renomear/remover;
  aprovações mostram origem + nome.
- `sw.js`: cache `cao-app-v7`, precache inclui `../admin-terminal.js`,
  clique abre o separador certo (`open-tab`).
- Estado: branch local, NADA publicado. Publicar só com autorização
  do Miguel, com `[skip netlify]`; depois ele republica
  `site/firestore.rules` uma única vez (contagem final no relatório
  da branch) — sem isso, notificações/dispositivos web são recusados
  pelas regras antigas e a barreira do site falha aberta.

## Mensagens na app + teste de notificação (14 dez 2026, branch `pwa-messages`)

- Separador **Mensagens** na PWA (6 separadores para todos, 7 com o
  Terminal do admin; CSS `.tab-bar` / `.admin-tabs` ajustado):
  lista de conversas com o canal geral fixo no topo + uma DM por
  amigo aceite, última mensagem ao vivo (listener RTDB
  `limitToLast(1)` por conversa), não lidas via last-read em
  localStorage por conta (`cao-messages-last-read-{uid}`; o geral
  é semeado na primeira vez para o histórico não contar como não
  lido), selo no separador = max(conversas não lidas, entradas
  `message` na caixa). Amigos volta a contar só pedidos recebidos.
- Fio: últimas 50 mensagens ao vivo (`onChildAdded` +
  `limitToLast(50)`), balões próprios à direita na cor de
  destaque, remetente com nome/@nick/selo no canal geral, hora,
  auto-scroll, caixa de envio 1–500 com contador e Enter. Mesmas
  conversas do terminal: `chat/dm/{conv}/messages` (conv = UIDs
  ordenados unidos por `_`, como `realtime.conversation_id`) e
  `chat/general/messages`; forma exata `{from, text, createdAt}`,
  sem email. DMs só com amizade aceite (verificado na app, como
  no terminal; as regras RTDB só impõem os dois participantes).
  Enviar DM deixa `notifications/message_{uid}` (preview 80)
  como o OS; abrir o fio dispensa essa entrada. Sem editar,
  apagar ou anexos. Botão «Mensagem» em cada amigo e «Abrir
  conversa» nas notificações do Shield. Push de mensagem do OS
  e banner/local apontam agora para `#mensagens`.
- **Teste de notificação** no cartão Shield (só com notificações
  ativas): «Enviar notificação de teste» envia um Web Push real
  para o próprio telemóvel via `../webpush.js` (importado pela
  app; precache no SW) com `settings/push` do dono. Resultado
  honesto na UI: aceite pelo serviço vs fallback local (CORS)
  que só prova a permissão; verificar a sério = fechar a app e
  ver a central de notificações. Rate-limit de 10 s no botão.
- Sem alterações de regras: RTDB continua com 56 linhas, Firestore
  com 943 (a republicação pendente da branch anterior cobre a
  caixa de notificações). `sw.js`: cache `cao-app-v8`.
- Estado: branch local, NADA publicado. Publicar só com
  autorização do Miguel, com `[skip netlify]`.

## Grupos + reações + escrita; regras dos lotes A–C (14 dez 2026, branch `pwa-groups`)

Pedido do Miguel: «Tudo isso», com as regras de tudo primeiro para
colar uma única vez («Não, regras de tudo»). Lote A construído;
lotes B/C constroem depois sobre estas regras sem as alterar.

- **Regras finais (colar uma vez, antes ou depois do lote A):**
  `site/realtime-database.rules.json` com **253 linhas** (eram 56; a primeira versão de 160 foi recusada pelo Console por usar `numChildren()`, que não existe nas regras RTDB — campos exatos são `hasChildren` + `.validate` por filho + `"$other": {".validate": false}`) e
  `site/firestore.rules` com **1030 linhas** (eram 943, publicadas
  pelo Miguel a 14 dez ~16:35). Cópias entregues em
  `~/workspace/realtime-database.rules.json` e
  `~/workspace/firestore-rules.txt`. É seguro colar já, antes de
  publicar o lote A: campos novos são opcionais-mas-validados
  (`minecraftName`, `listed`, `theme`; `hasOnly` inclui-os,
  `hasAll` mantém o conjunto antigo), `directory/` e
  `group_message` são caminhos/tipos novos que o código ao vivo
  não usa, presença aceita a forma nova e a legada
  `{lastSeen: string}`, e o multijogador continua compatível com
  as sessões atuais do OS (e corrige a entrada do convidado, que
  as regras antigas recusavam). Ordem preferida: colar regras →
  publicar lote A com `[skip netlify]` após autorização. Se o
  código do lote A sair antes das regras, guardar perfil/idioma
  falha (escritores novos enviam os campos novos, que o `hasOnly`
  antigo recusa) e grupos/reações/escrita são recusados.
- **Grupos (lote A, só na app):** `groups/{groupId}` =
  `{name, createdBy, createdAt, members:{uid:true}}`, nome 1–40,
  máximo **20 membros** no total (limite imposto só pelo cliente:
  as regras RTDB não conseguem contar filhos, por isso um criador
  via API pode passar dos 20 — limite honesto); mensagens em
  `chat/groups/{groupId}/messages`, forma exata
  `{from, text, createdAt}`. Descoberta por
  `userGroups/{uid}/{groupId}: true` (nunca listar grupos a
  não-membros; sequência: membro primeiro, índice depois; índices
  obsoletos são filtrados). Só o criador renomeia/adiciona/remove;
  membros podem sair; o criador não sai nem é removido (sem
  transferência nem apagar grupo). A UI só oferece amigos aceites,
  mas as regras RTDB não conseguem verificar amizades Firestore —
  um criador via API pode adicionar qualquer UID que conheça até
  ao limite; limite honesto documentado. Lista: Geral e PAixel AI
  fixos, depois grupos/DMs por atividade, com não-lidas. Terminal
  do OS continua DM/Geral (grupos no terminal = follow-up).
- **Notificações de grupo:** tipo novo `group_message`, id
  determinístico `group_message_{groupId}` por recetor, campos
  exatos base + `groupId` + `groupName`, preview ≤80; quem envia
  escreve na caixa de cada outro membro (máx. 19 escritas).
  App/site/OS (parser + push) conhecem o tipo; abrir o grupo
  dispensa a entrada; selo Mensagens conta `message` +
  `group_message`. Push continua a precisar do OS do recetor a
  correr. Anti-spam: as regras não provam que remetente e recetor
  partilham o grupo RTDB; uma entrada por grupo nomeado, dono
  dispensa.
- **Reações:** caminhos paralelos, nunca campos na mensagem —
  `chat/dm/{conv}/reactions/{msgId}/{emoji}/{uid}: true` e
  equivalentes em `chat/general/` e `chat/groups/{groupId}/`.
  Conjunto fixo ❤️ 😂 👍 😮 😢 🙏; só participantes/membros/
  sessão iniciada (Geral) leem, cada um escreve/apaga só a sua,
  a mensagem tem de existir. UI: botão ☺ + premir-e-segurar,
  contagens e destaque da própria. O terminal ignora-as (não
  estão nas mensagens).
- **Escrita:** `typing/dm/{conv}/{uid}`,
  `typing/general/{uid}`, `typing/groups/{groupId}/{uid}` =
  epoch ms; só o próprio escreve/apaga, participantes leem,
  timestamp no máximo 60 s no futuro. Cliente: throttle 2 s,
  limpa ao enviar/sair/logout, `onDisconnect().remove()`, mostra
  só entradas com menos de 4 s («nome está a escrever…», nomes
  limitados no Geral).
- **Modelo lote B (regras prontas, sem UI ainda):** presença
  `presence/{uid}` = `{online, lastSeen (ms), where:
  'app'|'os'|'site'}` exato; só o dono escreve; qualquer sessão
  iniciada lê um `presence/{uid}` individual se souber o UID, sem
  regra de leitura na raiz (não enumerável). Trade-off de
  privacidade escolhido: sem espelho de amigos no RTDB, a
  presença é visível a qualquer utilizador com sessão que conheça
  o UID; mostrar só a amigos é apresentação do cliente, não
  garantia das regras. Perfil ganha `minecraftName` (`''` ou
  `^[A-Za-z0-9_]{3,16}$`, avatar cabeça da skin; ausente = inicial
  colorida) e `listed` (bool, opt-in; ausente = false). Diretório
  opt-in `directory/{uid}` = `{nick, displayName, tier,
  minecraftName, updatedAt}` exato; sessão iniciada lê/pesquisa,
  só o dono escreve/apaga, `nick` tem de estar reclamado pelo
  mesmo UID em `nicks/{nick}`, `tier == computedTier()` (sem
  distintivo falso); sair da lista apaga o documento. Manter
  `profile.listed` e `directory/{uid}` em sincronia é trabalho do
  cliente. Escritores de perfil (site/app/OS) já enviam/preservam
  `minecraftName: ''`/`listed: false` desde o lote A.
- **Modelo lote C (regras prontas, sem UI ainda):**
  `settings/preferences` ganha `theme: 'dark'|'light'|'auto'`
  opcional (ausente = padrão da superfície; escritores do lote A
  enviam/preservam, padrão `auto`). Multijogador mantém
  `games/tictactoe/{code}` e os campos atuais do OS; opcionais
  novos `hostName`/`guestName` (≤30) e `hostNick`/`guestNick`
  (`''` ou @nick válido); `hostEmail`/`guestEmail` passam a
  opcionais para a app os omitir; campos desconhecidos recusados.
  Transições: anfitrião cria sessão à espera, convidado não-
  anfitrião entra, quem tem a vez joga e alterna, sair marca
  `finished` com `winner: ''`; identidade imutável; sem apagar.
  Leitura continua para sessão iniciada em `games/tictactoe`
  (lista de sessões abertas do OS) — trade-off: sessões podem ser
  listadas, incluindo emails das sessões criadas pelo OS atual; a
  app deve omitir emails. Inglês na app: sem impacto nas regras.
- Wiki `conversas` atualizada (grupos, permissões, limite 20,
  reações, escrita, notificações, limite do push, grupos só na
  app) e `site/wiki.json` regenerado. `sw.js`: cache
  `cao-app-v10`.
- Estado: branch local `pwa-groups`, NADA publicado. Publicar só
  com autorização do Miguel, com `[skip netlify]`; regras coladas
  uma vez cobrem A–C. Sem teste ao vivo no Firebase/telemóvel
  neste ambiente.

## Presença + foto Minecraft + diretório público (14 dez 2026, branch `batch-b-social`)

Lote B do «Tudo isso», construído sobre as regras já coladas pelo
Miguel (Firestore 1030 linhas, RTDB 253 — NÃO alteradas neste
lote; um teste impõe as contagens). `sw.js`: cache `cao-app-v11`.

- **Presença:** `presence/{uid}` = exato `{online, lastSeen (ms),
  where}`. App (`where:'app'`) e site (`where:'site'`): escreve
  ao entrar e ao voltar a ficar visível, heartbeat 30 s,
  `onDisconnect` marca offline com timestamp do servidor,
  esconder marca offline, sair escreve offline antes do
  signOut. OS (`where:'os'`): ao entrar, heartbeat no poll de
  notificações de 45 s, offline no `firebase_logout` (antes de
  perder o token); opt-out local em `app_state`
  `presence_opt_out='1'`. Leitura: listeners por UID conhecido
  (amigos aceites + membros dos meus grupos na app; amigos no
  site; `friends` no terminal lê um a um). UI: ponto verde +
  «online agora»/«visto há X» em Amigos, lista de Mensagens,
  cabeçalho DM/grupo (contagem de online), membros do grupo e
  linha do terminal. Heartbeat com mais de 120 s lê como
  offline (`parsePresence`/`parse_presence` em
  `site/premium.js`/`admin.py`, acordo imposto por teste node).
  Limites honestos (UI + wiki): qualquer sessão que saiba o UID
  lê a presença (mostrar só a amigos é filtro do cliente); um
  só registo por conta partilhado app/site/OS — última
  superfície a escrever ganha, heartbeats repõem; o toggle
  «Mostrar quando estou online» no Perfil é local ao
  telemóvel/navegador (o modelo de regras não tem campo de
  visibilidade) e desligar apaga o registo.
- **Foto de perfil:** `minecraftName` editável no Perfil da app
  e do site (conta) e `perfil minecraft <nome|->` no terminal;
  validação `^[A-Za-z0-9_]{3,16}$` ou vazio. Avatar = cabeça da
  skin pela convenção existente das contas ligadas (nome → UUID
  Mojang → imagem crafatar), endereços em `data-mojang-api`/
  `data-avatar-base` (app: `#app-shell`; site: `#linked-accounts`)
  para os `app.js` continuarem só com URLs gstatic; fallback
  inicial colorida (cor do perfil Premium ou cor determinística
  da paleta). Avatares em: amigos, lista/fios de Mensagens
  (remetente no Geral/grupos), membros do grupo, cartão Início,
  pré-visualização do Perfil e diretório. Terminal: texto
  `Minecraft: <nome>` na lista de amigos. O nome é só uma
  indicação, nunca prova de posse (dito na UI/wiki).
- **Diretório público:** toggle «Aparecer na lista pública»
  (`listed`, predefinido desligado) no Perfil da app e do site;
  `syncDirectory`/`_sync_directory` espelha o perfil em
  `directory/{uid}` = `{nick, displayName, tier, minecraftName,
  updatedAt}` (tier = nível calculado, como as regras exigem)
  ao guardar perfil, reclamar @nick e entrar (mudanças de
  nível); desligar apaga o documento de imediato. App, Amigos:
  «Descobrir pessoas» lê `directory` (limite 200), procura no
  cliente por nome/@nick/Minecraft (`filterDirectoryEntries`
  em `premium.js`), nunca lista o próprio, mostra avatar +
  selo de nível, e «Adicionar amigo» usa o mesmo fluxo de
  pedido + caixa de notificações (`sendFriendRequestTo`);
  estados já-amigos/pedido-enviado/pediu-te-amizade mostrados.
  Sem @nick reclamado, `listed` não lista ninguém até o nick
  existir (a UI diz). O site sincroniza o documento mas a
  lista «Descobrir» é só na app.
- **Wiki:** páginas `amigos` (presença + privacidade + foto +
  diretório) e `conversas` (presença/foto nas conversas)
  atualizadas; `site/wiki.json` regenerado. Estado da página
  inicial: 543 testes.
- **Verificação:** 543 testes OK (1 saltado), audit 22 pass,
  `node --check` em todos os JS, `git diff --check`, site
  servido localmente (páginas e app HTTP 200), regras intactas
  (1030/253). Sem teste ao vivo no Firebase/telemóvel neste
  ambiente (sem browser headless: previews são renders fiéis
  390×844 em `~/workspace/batch-b-previews/`).
- **Estado:** branch local `batch-b-social`, NADA publicado.
  Publicar só com autorização do Miguel, com `[skip netlify]`;
  as regras já coladas cobrem o lote — nada para colar.

## Limites obrigatórios

- O utilizador não quer gastar dinheiro. Não atives o plano Firebase Blaze, não cries serviços pagos e não faças deploy de Firebase Functions.
- O publicador não deve depender de GitHub CLI nem de um backend alojado.
- Nunca peças, registes, testes ou coloques o token do utilizador em ficheiros, Firebase, logs, argumentos de comandos ou mensagens. Não tentes publicar sem autorização expressa do utilizador.
- `firebase.json` e `functions/` ainda contêm o rascunho anterior de Firebase Functions. Não são usados pelo publicador atual; não os deployes. Não os apagues sem autorização explícita.
- Preserva alterações preexistentes e não relacionadas no worktree.

## PAixel AI nativa no chat via Puter (14 dez 2026, branch `paixel-puter`)

Pedido do Miguel: «pôr a Paixel API (Puter) diretamente no chat».
A entrada fixa da PAixel AI nas Mensagens deixou de ser só uma
ligação externa e passou a fio nativo na app.

- **Puter.js** (`puter.ai.chat(messages, {stream: true})`,
  modelo predefinido da Puter, sem parâmetro `model`): sem
  chaves, sem servidor, modelo user-pays — cada pessoa
  autentica-se com a sua conta Puter (`puter.auth.signIn()`,
  botão só aparece quando a Puter pede sessão) e cobre a sua
  utilização. O script carrega **preguiçosamente** ao abrir o
  fio (`loadPuter()` injeta a tag a partir de
  `data-puter-src` em `site/app/index.html`; o `app.js`
  continua só com URLs gstatic — teste impõe). Falha de
  carregamento/rede, sessão em falta e limites de utilização
  têm mensagens honestas em PT (`classifyPaixelError`).
- **Fio**: mesmo UI dos DMs (balões, caixa de envio 1–500),
  resposta em streaming com `textContent` (saída da IA nunca
  é HTML), «PAixel AI está a escrever…», botão Enviar vira
  **Parar** durante o streaming (a resposta parcial fica
  guardada). Prompt de sistema PT em `site/premium.js`
  (`PAIXEL_SYSTEM_PROMPT`: PAixel da Pixlet, português
  europeu, contexto C_A OS/USC/Pixlet, IA não pessoa).
  Helpers puros em `premium.js` (`sanitizePaixelHistory`,
  `buildPaixelMessages`, `paixelChunkText`,
  `classifyPaixelError`), corridos em node pela suíte.
- **Histórico só no telemóvel**: `localStorage`
  `cao-paixel-history-{uid}`, últimas 50 mensagens, botão
  «Limpar conversa»; nada PAixel é escrito no Firebase e as
  **regras não mudaram** (Firestore 1030 / RTDB 253). Painel
  no fio diz que as mensagens vão para a Puter (terceiro),
  para não partilhar dados sensíveis, e mantém «Abrir chat
  oficial» (URL em `data-paixel-url`) como ação secundária.
- `sw.js`: cache `cao-app-v12`; script/API da Puter nunca em
  cache (só rede — o fetch handler só cacheia same-origin e
  CDN Firebase; teste impõe ausência no precache).
- Wiki `conversas` atualizada (PAixel nativa, Puter,
  privacidade, user-pays) e `site/wiki.json` regenerado.
  Estado da página inicial: 544 testes.
- **Verificação:** 544 testes OK (1 saltado), audit 22 pass,
  `node --check` nos JS alterados, `git diff --check`, site
  servido localmente (app HTTP 200), regras intactas.
  **Sem teste ao vivo da Puter** neste ambiente — o Miguel
  confirma no telemóvel (incluindo o comportamento do popup
  de sessão Puter na PWA instalada, desconhecido).
- **Estado:** branch local `paixel-puter`, NADA publicado.
  Publicar só com autorização do Miguel, com `[skip netlify]`;
  nada para colar nas regras.

## Batch C — galo na app, tema claro/escuro, inglês na app (2026-12-14)

- **Estado:** branch local `batch-c-app` a partir de main
  `ade31b5`, NADA publicado. Publicar só com autorização do
  Miguel, com `[skip netlify]`; **regras intactas** (Firestore
  1030 / RTDB 253, já coladas; teste impõe as contagens).
  Último lote do «Tudo isso».
- **Jogo do galo na PWA** (`#jogo`, entrada em Ações rápidas
  do Início + cartão em Apps, sem separador novo): as MESMAS
  sessões RTDB `games/tictactoe/{code}` do terminal
  (`multiplayer.py`) — interop nos dois sentidos. Helpers
  puros em `premium.js` (`ticTacToeWinner`,
  `ticTacToeWinningLine`, `applyTicTacToeMove`,
  `parseTicTacToeSession`, `ticTacToeMarkFor`,
  `isValidTicTacToeCode`) com teste de paridade tabuleiro a
  tabuleiro contra `multiplayer.py` em node. Sessões criadas
  na app **não guardam emails** e levam
  `hostName/hostNick` (+ `guest*` ao entrar); escritas
  preservam todos os campos existentes (incl. emails do
  terminal) e mudam só os campos da transição, como as
  regras exigem. Criar (código 8 chars), entrar por código,
  lista «Jogos à espera» (query `orderByKey`+`limitToLast(50)`,
  sessões waiting + as próprias ativas; qualquer utilizador
  com sessão vê a lista — dito na UI), tabuleiro 3×3 ao vivo
  (`onValue`), vez/vitória/empate, linha vencedora destacada,
  adversário com nome/@nick/avatar, copiar código, convidar
  amigo por DM (mensagem + `leaveMessageNotification`, o
  mesmo shape de sempre), sair (finished/winner ""), e
  **Revanche = sessão nova** (uma sessão finished não
  recomeça nas regras) com convite DM ao adversário se for
  amigo aceite.
- **Tema claro/escuro** (`preferences.theme` dark/light/auto,
  já nas regras): seletor no Perfil da app e na página Conta
  do site; escreve `{language, theme, updatedAt}` preservando
  o outro campo. Aplicado antes da pintura (script inline no
  `<head>` da app e das 6 páginas do site, cache localStorage
  `cao-app-theme`/`cao-site-theme` partilhada na mesma
  origem), reconciliado com o Firestore após o login; auto
  segue `prefers-color-scheme` ao vivo. App: tokens CSS
  completos (`:root` escuro + `:root[data-theme="light"]`,
  teste impõe conjuntos iguais — shell, cartões, vidro da
  barra, bolhas, terminal, picker). Site: overrides
  `:root[data-theme=dark/light]` em `styles.css` vencem a
  media query em **todas** as páginas. Ambiente de trabalho
  do SO não muda de aspeto.
- **Inglês na app**: `site/app/app-lang.js` (novo, no
  precache do SW) — `APP_STRINGS` pt/en com paridade de
  chaves (strings novas) + `APP_PHRASES`/`APP_PATTERNS`
  (~300 frases exatas e formas com números/nomes) traduzindo
  os literais PT existentes por passagem DOM que guarda o
  original de cada nó (voltar ao PT restaura exato) e
  observa mutações; conteúdo do utilizador (bolhas, previews,
  nomes, bios, log do terminal admin) nunca é traduzido.
  Idioma de `preferences.language`, seletor no Perfil
  (sincroniza site/OS), datas `pt-PT`/`en-GB`, tempos
  relativos e presença (`presenceLabel(..., language)`)
  localizados, catálogo da Loja traduzido, e a **PAixel
  segue o idioma da UI** (`PAIXEL_SYSTEM_PROMPT_EN`,
  `buildPaixelMessages(history, language)`; PT continua o
  default). Limite honesto: frases dinâmicas fora do
  dicionário ficam em PT — o dicionário cobre as superfícies
  atuais; strings novas devem entrar nele (ou em
  `APP_STRINGS`).
- Wiki `multijogador` (galo na app + interop + revanche) e
  `idioma` → «Idioma e tema por conta» atualizadas;
  `site/wiki.json` regenerado. SW cache `cao-app-v13`
  (+ `app-lang.js` no precache). Página inicial: 547 testes.
- **Verificação:** 547 testes OK (1 saltado), audit 22 pass,
  `node --check` nos JS alterados, `git diff --check`, site
  servido localmente com curl 200, regras intactas.
  Previews 390×844 (mock) em `~/workspace/batch-c-previews/`.
  **Sem teste ao vivo** neste ambiente: o Miguel confirma no
  telemóvel (galo app↔terminal, tema auto, inglês) — depende
  das regras RTDB 253 coladas.

## Push direto de amigos (14 dez 2026, branch `friend-push`)

Pedido do Miguel («Faz a opção dos amigos com acesso»): as
mensagens de amigos tocam no telemóvel mesmo com o OS do
destinatário desligado — antes só tocavam via poller do OS
do destinatário (45s).

- **Estado:** branch local `friend-push` a partir de main
  `e310619`, NADA publicado. Publicar só com autorização do
  Miguel, com `[skip netlify]`. **Este lote MUDA as regras
  Firestore: 1030 → 1098 linhas** (cópia em
  `~/workspace/firestore-rules.txt`); RTDB intactas (253).
  **Ordem: colar as regras 1098 no Console antes de / junto
  com a publicação do código** — antes disso, o push direto
  falha em silêncio e vale o fallback (caixa + poller).
- **Regras:** `settings/push` `get` para o dono OU amigo
  aceite (`isAcceptedFriend`: documento `friendships/{a}_{b}`
  em qualquer ordem de IDs com `status == 'accepted'`) com
  `friendPush` ausente ou `true`; `list`/query e escrita/
  apagar continuam só do dono. `validPushSettings` aceita
  `friendPush` bool opcional (ausente = ligado; quem escreve
  preserva). Notificações: o remetente (`fromUid ==
  auth.uid`) pode marcar `notifiedAt` na entrada que enviou
  (diff exato), para o poller não tocar duas vezes.
- **Remetentes tocam diretamente** (best-effort, nunca
  bloqueia o envio): DM e grupo na PWA
  (`pushDirectToFriend`, `site/webpush.js`) e DM no terminal
  do OS (`_leave_notification` → `_send_push_notification`,
  `webpush.py`), mesmo título/corpo/tag/url do poller; em
  caso de aceitação marcam `notifiedAt`. Qualquer falha
  (sem subscrição, acesso negado, CORS do navegador) →
  fallback silencioso para caixa + poller. **Pedidos de
  amizade NÃO tocam diretamente** (ainda não são amigos) —
  inalterado e documentado. Reutiliza a subscrição/chaves
  existentes em `settings/push`; nenhuma subscrição nova.
- **Interruptor** «Push direto de amigos» no Perfil da app
  e do site (`friendPush` em `settings/push`, ligado por
  predefinição nas ativações existentes; ativar notificações
  preserva a escolha). Copy honesta: amigos aceites podem
  ler o «cartão de push» e em teoria enviar notificações
  falsas; remover a amizade corta o acesso de imediato;
  notificação falsa de aprovação não aprova nada (aprovar é
  na app, num pedido real). Cartão do Shield mostra o
  estado. Inglês coberto (site `lang.js`, app `app-lang.js`).
- Wiki (`aprovacao`, `amigos`, `conversas`) atualizada +
  `site/wiki.json` regenerado. SW cache `cao-app-v14`.
  Página inicial: 549 testes.
- **Verificação:** 549 testes OK (1 saltado), audit 22
  pass, `node --check` nos JS alterados, `git diff --check`,
  site servido localmente com curl 200. Previews 390×844
  (mock fiel) em `~/workspace/friend-push-previews/`.
  **Sem teste ao vivo** neste ambiente: o Miguel confirma
  (amigo envia DM com o OS dele desligado; interruptor
  desligado; amigo removido; pedido de amizade sem toque
  direto). Limite honesto: CORS pode bloquear alguns
  endpoints de push a partir do navegador — o fallback
  cobre.

## Correção do jogo do galo (2026-12-14, branch `fix-tictactoe`)

- O Miguel testou ao vivo e pediu «arranja o jogo do galo»
  (sintoma exato desconhecido; estava em viagem). Diagnóstico:
  as transições criar/entrar/jogar/sair da app e do terminal já
  batiam certo com as regras RTDB coladas (253 linhas) — simuladas
  uma a uma, todas passam `.write` + `.validate`. As causas
  prováveis eram à volta do jogo: shell mista (HTML novo +
  `app.js` antigo em cache = ecrã do jogo com botões mortos,
  como a barra de navegação nesse mesmo dia), a armadilha de
  testar sozinho com a mesma conta (as regras exigem outro UID
  para entrar; sem dica na UI parecia avariado), sem restauro
  `#jogo` após recarregar, jogos à espera abandonados a listar
  para sempre e o código do convite fora da pré-visualização de
  80 caracteres da notificação.
- Correções (sem tocar nas regras): SW `cao-app-v15` com shell
  same-origin network-first + precache com `cache: "reload"`
  (nunca HTML novo com JS antigo; offline continua da cache);
  textos de espera/entrada no próprio jogo dizem que é preciso
  outra conta; `#jogo` reconhecido no arranque e no
  `hashchange`, último código guardado em localStorage e
  reaberto ao entrar no ecrã; lista de espera com janela de
  200 e jogos `waiting` com mais de 24 h escondidos (os
  próprios sempre visíveis); convite DM curto com o código
  dentro dos 80 caracteres; guarda anti-duplo-toque no Criar;
  erros de listener já não ficam presos a sessão inteira.
- Verificação: suíte completa + audit + `node --check` (ver
  commit). NÃO publicado — publicar só com autorização do
  Miguel, com `[skip netlify]`; nada para colar nas regras.
  Se o sintoma dele era outro (ex.: erro «regras publicadas»),
  pedir o sintoma exato — as transições em si estão provadas.

## Teste de push a partir de outro dispositivo (2026-12-14, branch `remote-push-test`)

- Pedido ao vivo (21:24): o Miguel, com sessão iniciada noutro
  dispositivo, pediu «Manda uma msg de teste para ver se recebo
  push» — mas o botão «Enviar notificação de teste» do Shield
  estava escondido porque as notificações não estavam ativas
  NESSE dispositivo, embora `sendTestNotification` já enviasse
  para o endpoint guardado em `users/{uid}/settings/push` (o
  mesmo caminho entre dispositivos do push direto de amigos).
- Correção (só `site/app/app.js` + `app-lang.js`): o cartão lê
  `settings/push` antes de qualquer guarda de suporte/
  permissão (o teste remoto não precisa de nenhum dos dois);
  subscrição guardada ativa mas de outro dispositivo mostra o
  botão de teste com aviso explícito para NÃO carregar em
  «Ativar notificações» aqui a não ser que queira mesmo mudar
  as notificações para este dispositivo (isso substituiria as
  do telemóvel). O botão Ativar fica visível quando este
  navegador pode assumir — mudar é uma escolha legítima, só
  não pode acontecer por acidente ao testar; «Desativar» nunca
  aparece nesse estado (apagaria a subscrição do telemóvel).
  Navegador sem suporte / permissão bloqueada / iPhone sem
  instalar também podem testar remotamente, com copy própria.
- `sendTestNotification` já não exige `pushNotificationsActive`:
  basta uma subscrição guardada ativa; remoto vs local decide-se
  pelo endpoint guardado vs subscrição deste navegador. Limite
  de 10 s mantido (só um envio real consome o intervalo). Se o
  envio direto for recusado num teste remoto (CORS, como no
  push direto de amigos), NÃO há notificação local de reserva
  no dispositivo errado — a copy diz que foi recusado neste
  navegador e aponta para testar do próprio telemóvel ou via
  mensagem de um amigo. O fallback local fica só para o teste
  da própria subscrição deste telemóvel.
- SW cache `cao-app-v16`; página inicial: 551 testes. Regras
  intactas (Firestore 1098 / RTDB 253) — nada para colar.
- Verificação: 551 testes OK (1 saltado), audit 22 pass,
  `node --check` nos JS alterados, `git diff --check`.
  Previews 390×844 (mock) em `~/workspace/push-test-previews/`
  (ativas aqui / ativas noutro dispositivo / nenhumas).
  **Sem teste ao vivo** neste ambiente: o Miguel confirma
  (sessão noutro dispositivo → teste chega ao telemóvel;
  ativar aqui continua a substituir, como o aviso diz).
- **Estado:** branch local `remote-push-test` a partir de main
  `780a0b7`, NADA publicado. Publicar só com autorização do
  Miguel, com `[skip netlify]`; depois fechar e reabrir a app.

## Relay de push no Puter (2026-12-15, branch `push-relay`)

- Porquê: o teste remoto ao vivo (2026-12-14 22:30) provou que
  o POST direto do navegador para o serviço de push é recusado
  por CORS (Apple) — um amigo a mandar DM da app batia no mesmo
  bloqueio. O Miguel aprovou ("Sim, vamos"): relay gratuito num
  Puter Worker (`cao-push-relay.puter.work`, ficheiro único
  preparado em `~/workspace/proactivity/push-relay-puter/` —
  o Miguel publica-o na conta Puter dele; pode ainda não
  existir, e nesse caso tudo cai para os fallbacks antigos).
- Cliente em `site/webpush.js`: `sendPushViaRelay(relayUrl,
  idToken, targetUid, payload)` — POST `{targetUid, payload}`
  com `Authorization: Bearer <token Firebase>`, timeout 8 s,
  nunca lança; estados honestos `accepted` / `refused`
  (regras/toggle/serviço disseram não) / `error` (rede, relay
  em baixo ou por publicar). O URL vive em `data-push-relay`
  (`site/app/index.html` no `#app-shell`, `site/conta.html` no
  `<body>`) — nunca literal no JS (política de URLs).
- Ordem em todo o lado: **relay → envio direto do navegador →
  caixa + poller do OS do destinatário**. Ligado em
  `pushDirectToFriend` (DM + grupo, app), no botão de teste do
  Shield (app) e em `sendOwnPush` (avisos de entrada/aprovação
  do site). `notifiedAt` só com aceitação confirmada. Nunca
  bloqueia o envio da mensagem.
- Segurança igual à de antes: o worker lê `settings/push` com
  o token de quem envia e as regras atuais decidem (dono, ou
  amigo aceite com `friendPush` ligado); a chave privada só
  existe na memória do pedido no relay, nunca guardada nem
  registada. Copy do interruptor (app/site/EN), wiki
  (aprovação/conversas, `wiki.json` regenerado) dizem isto.
- SW cache `cao-app-v17`; página inicial: 552 testes. Regras
  intactas (Firestore 1098 / RTDB 253) — nada para colar.
- Verificação: 552 testes OK (1 saltado; novo `test_push_relay`
  com mock do relay em node — forma do pedido + estados),
  audit 22 pass, `node --check`, `git diff --check`, site
  servido localmente (HTTP 200). **Sem teste ao vivo**: falta o
  Miguel publicar o worker e o teste decisivo (amigo manda DM
  da app com o PC do Miguel desligado → central de
  notificações; e teste remoto do Shield chega ao telemóvel).
- **Estado:** branch local `push-relay` a partir de main
  `f1a6daa`, NADA publicado. Publicar só com autorização do
  Miguel, com `[skip netlify]`; depois fechar e reabrir a app.

## Modo de entrada «só aprovação» (2026-12-15, branch `2fa-only`)

- Pedido do Miguel: «E em vez de só pass, mete opção de 2FA only».
  Limite técnico honesto, dito na UI e na wiki: a aprovação
  sozinha não cria uma sessão Firebase nova sem um servidor de
  confiança a guardar credenciais Admin (não temos, e nunca pôr
  service-account num worker público). «Só aprovação» significa
  dispositivos de confiança retomam/desbloqueiam por aprovação;
  dispositivo novo/não confiável prova a palavra-passe uma vez
  e precisa de aprovação para passar a de confiança. A
  palavra-passe continua como recuperação (desligá-la deixaria
  a conta sem saída sem telemóvel/sessões aprovadoras).
- `settings/security` ganha `authMode` opcional
  (`password`/`password-approval`/`approval-only`);
  `loginApproval` continua e tem de concordar (false só em
  password), para clientes antigos continuarem a impor
  aprovação. Helpers puros espelhados `site/premium.js` ↔
  `admin.py` (normalize/needsApproval), paridade em node.
  Seletor no Shield da app e no Centro de notificações do site,
  PT/EN. Regras Firestore 1098 → **1110 linhas** (cópia em
  `~/workspace/firestore-rules.txt`); RTDB intactas (253).
  Miguel cola as 1110 antes/junto da publicação; antes disso,
  guardar o modo novo é recusado e o comportamento antigo fica.
- Confiança: dispositivos do OS ganham `trusted` no registo
  (upsert nunca o escreve — um dispositivo não se confia a si
  próprio); aprovar um pedido OS/desbloqueio marca trusted na
  app/site; botões Confiar/Deixar de confiar nos dispositivos
  OS e web; revogar põe `trusted:false` de imediato (site, app
  e `revoke_device` do OS/admin). Site: navegador confiável
  retoma sem espera em qualquer modo com aprovação; não
  confiável espera em password-approval e approval-only.
- Desbloqueio por aprovação (`loginApprovals` source `unlock`,
  regras aceitam): OS terminal e janela — em approval-only com
  dispositivo confiável e sessão Firebase viva, o auto-lock
  pede aprovação a outra sessão autenticada (push incluído);
  recusar/expirar/cancelar NÃO desbloqueia e cai para a
  palavra-passe local de recuperação. PWA: após 15 min de
  inatividade em approval-only, ecrã de bloqueio pede
  aprovação a outra sessão (nunca se aprova a si própria);
  «Usar palavra-passe» termina sessão para novo início.
- SW `cao-app-v17`; página inicial: 557 testes. Verificação:
  557 testes OK (1 saltado), audit 22 pass, `node --check`,
  `git diff --check`, site servido localmente. Preview em
  `~/workspace/2fa-only-previews/`. Sem teste ao vivo: Miguel
  confirma (colar regras 1110 → escolher só aprovação →
  aprovar dispositivo uma vez → lock desbloqueia por aprovação;
  recusar mantém bloqueado; revogar retira confiança).
- **Estado:** branch local `2fa-only` a partir de main
  `f1a6daa`, NADA publicado. Publicar só com autorização do
  Miguel, com `[skip netlify]`, e ele cola as regras de 1110
  linhas no Console.

## Integração 2fa-only + relay (2026-12-15, branch `2fa-only-merged`)

- Merge de `2fa-only` (`cf05e4a`) sobre main `f805e99` (relay
  publicado). SW cache final `cao-app-v18` (ambas as branches
  tinham bumpado para v17; sem mudanças de precache em nenhuma).
  Página inicial: 557 testes a passar (558 executados, 1
  saltado). Regras Firestore **1110 linhas** (cópia em
  `~/workspace/firestore-rules.txt`, Miguel cola); RTDB 253.
- Relay (ordem relay → direto → caixa/poller) e modo só
  aprovação coexistem; teste do relay atualizado para as regras
  de 1110. Publicar com `[skip netlify]` (autorização permanente
  do Miguel de 2026-12-15 para trabalhar/publicar sem pedir).

## C_A OS Linux arrancável — fase 1 terminal (2026-12-15, branch `cao-linux`)

- Miguel pediu um OS a sério e escolheu distro Linux, foco no
  terminal. `os-image/` tem a receita completa: Debian 13 minimal
  (debootstrap + live-boot), ISO híbrida BIOS+UEFI via grub-mkrescue,
  autologin do utilizador `cao` na tty1, terminal do C_A
  (`main.py --terminal` em `/opt/cao-os`) arranca sozinho; sair cai
  na shell, `cao` relança. DHCP por cabo (systemd-networkd),
  Europe/Lisbon, teclado PT, hostname `cao-os`, os-release
  "C_A OS 0.1 (baseado em Debian GNU/Linux 13)" — nunca dizer que é
  kernel próprio.
- Build: `cd os-image && sudo ./build.sh` → `out/cao-os-0.1-amd64.iso`
  (~242 MB, gitignored, nunca commitar). `BUILD_DIR` externo se a
  home não permitir chown. Atenção ao umask restritivo da máquina de
  build: o script normaliza permissões (sem isso, "no shell:
  Permission denied").
- Verificado em QEMU (sem KVM, emulação): GRUB → live-boot →
  systemd → autologin → MOTD → setup inicial do terminal → sair
  para shell `cao@cao-os`. Não verificado: lease DHCP/login
  Firebase ao vivo, UEFI real, hardware real/Wi-Fi.
- Limites fase 1: sem persistência (sessão live), sem firmware
  Wi-Fi proprietário, sem instalador, sem gráfico. Fases seguintes
  no `os-image/README.md`.
- **Estado:** branch local `cao-linux` a partir de main `f1a6daa`,
  NADA publicado. Publicar só com autorização do Miguel.

## Fake OS na app — ecrã principal só admin (2026-12-15, branch `fake-os`)

- Botão **OS** na barra de navegação da PWA, só visível na sessão
  admin (8 separadores admin / 6 restantes; indicador JS conta os
  visíveis). Abre overlay fullscreen `site/app/fake-os.js` +
  `fake-os.css`: papel de parede (5 acentos, localStorage), barra
  de estado (relógio, data, online, bateria via getBattery),
  widgets (relógio/notificações/amigos online), ícones, dock,
  gaveta de apps, menu de premir-e-segurar/clique direito, ecrã de
  bloqueio **apenas visual** (sessão continua iniciada) e janelas
  arrastáveis (touch+mouse) com minimizar/maximizar/fechar e
  botões na dock para restaurar.
- Apps da janela controlam coisas reais via contexto de `app.js`:
  Terminal/Relatórios/Utilizadores usam `runAdminCommand`
  (premium grant/revoke/show, punish/unpunish, accesslog, reports,
  warnings); Shield mostra modo/dispositivos e envia teste de
  notificação; Mensagens/Amigos dados ao vivo; Galo/PAixel abrem
  os ecrãs da app; Estatísticas lê GitHub (`data-github-api`);
  Definições muda tema/idioma/push direto; Relógio com calendário.
  Sem regras novas. SW `cao-app-v19`, wiki `fake-os` (22 páginas).

## C_A OS Linux — fase 2 persistência + Wi-Fi (2026-12-15, branch `cao-linux-2`)

- **Persistência seletiva** live-boot: entrada GRUB por omissão leva
  `persistence` (sem partição, arranca limpo como fase 1; entrada
  "sem persistencia" força limpo). Partição ext4 etiqueta
  `persistence` + `persistence.conf` (`os-image/config/`) liga só
  `/home/cao`, `/opt/cao-os/data` (contas locais, registo Shield,
  definições) e `/etc/wpa_supplicant` (redes Wi-Fi). Não encriptada —
  dito no README. `os-image/make-persistence.sh` cria a partição no
  espaço livre da pen (recusa disco principal, pede SIM) ou imagem
  `--imagem` para VM. Login anuncia persistência ativa/sem partição
  (`profile.d/cao-status.sh`).
- Armadilhas apanhadas em QEMU: live-boot cria dirs ligados como
  root → `cao-persistence-fix.service` faz chown antes do getty;
  overlay copiado com gid nogroup partia o sudo → chroot-setup faz
  chown root:root de sudoers/serviços/binários; glob de kernel no
  build.sh escolhe o mais recente (vários após apt upgrade).
- **Wi-Fi:** fontes apt ganham `contrib non-free-firmware`;
  firmware iwlwifi/realtek/atheros/brcm80211/mediatek/libertas
  (binários proprietários redistribuíveis, licença dita no README),
  `iw`/`wireless-regdb`/`rfkill`. Ajudante PT `cao-wifi`
  (lista/ligar/estado/desligar; palavra-passe não fica em claro),
  DHCP wlan via networkd, `cao-wifi-autoconnect.service` religa a
  rede guardada no arranque. ISO 242→~470 MB por causa do firmware.
- Verificado em QEMU (emulação, sem KVM): boot com imagem de
  persistência → "Persistência: ATIVA", ficheiros escritos em
  `~/prova.txt` e `/opt/cao-os/data/prova.txt`, `cao-wifi` presente
  (sem adaptador no QEMU, mensagem honesta), sudo OK,
  `systemctl --failed` vazio; segundo boot confirma sobrevivência
  (ver relatório da tarefa). Não verificado: Wi-Fi real, pen USB
  real, UEFI/Secure Boot (ISO não assinada).
- Limites: instalador continua fase 3; sem gráfico; persistência
  não encriptada; WPA2-Enterprise fora do `cao-wifi`.

## C_A OS Linux — fase 3 instalador para disco (2026-12-15, branch `cao-linux-3`)

- `cao-instalar` (PT, na sessão live): lista discos, recusa o disco
  live (`/run/live/medium`), o disco da raiz atual e discos <8 GB;
  exige nome exato do disco + `SIM`, aviso claro de perda de dados.
  GPT: ESP 512 MiB FAT32 + bios_grub 1 MiB + raiz ext4; rsync da
  raiz live (home/dados C_A/Wi-Fi/persistência migram), fstab por
  UUID, marcador `/etc/cao-installed` (login anuncia INSTALADO),
  GRUB UEFI (`--removable`) + BIOS, `update-grub`. Modo de teste
  documentado por variáveis (`CAO_INSTALLER_TEST/DISK/CONFIRM`) só
  para provas em VM; interativo nunca enfraquecido.
- Armadilhas apanhadas em QEMU: kernel fora do squashfs live
  (`mksquashfs -e boot`) → instalador copia vmlinuz/initrd de
  `/run/live/medium/live/` com nome versionado, senão o instalado
  não arranca; `grub-install`/`update-grub` vêm de `grub2-common`,
  `partprobe` de `parted` (opcional no script).
- Verificado em QEMU (emulação): ISO + disco virtio vazio 12 GB →
  instalador RC=0; boot só-disco UEFI (OVMF q35) e BIOS → autologin,
  terminal C_A, "INSTALADO no disco", ficheiro migrado presente,
  `systemctl --failed` vazio; segundo boot confirma sobrevivência.
  ISO ~397 MB (gitignored). Log da prova fora do repo.
- Limites: sem dual-boot (apaga o disco), sem LUKS, Secure Boot por
  assinar, sem gráfico. Atualizações do instalado via apt; código
  C_A em `/opt/cao-os` ainda manual. README atualizado.

## C_A OS Linux — fase 4 gráfico Tahoe + Loja + Updater (2026-12-15, branch `cao-linux-4`)

- **Gráfico por omissão:** GRUB "grafico" (cao.mode=graphical) →
  autologin tty1 → Xorg+Openbox → `cao-shell` (Tkinter próprio,
  estilo macOS Tahoe/Liquid Glass simulado: barra de menus, dock de
  vidro centrado com ampliação hover, Launchpad, Spotlight
  Ctrl+Espaço, centro de controlo, janelas traffic-light
  arrastáveis). Falha do X cai para o terminal C_A; entrada GRUB
  "terminal" intacta. Instalado no disco também arranca gráfico.
- **Wallpaper:** skin Cao_Atrevido a dizer "Olá!" (1920x1200),
  gerado no build por `os-image/config/make-wallpaper.py` (skin em
  base64, PNG fora do git para snapshot só-texto); sem texto
  grande no desktop. Armadilha: permissões 660 do overlay impediam
  leitura — build normaliza `usr/share/cao` + `python3-pil.imagetk`.
- **Apps úteis:** Chromium, Pixlet-Go (browser criado em Python pelo Miguel, nao e um site; cao-pixlet-go instala/lanca qt_browser.py),
  Lunar Client (dock; 1.º clique descarrega AppImage oficial via
  `cao-lunar`, conta Minecraft necessária), Terminal/Desktop C_A,
  Ficheiros, Notas, Loja, Calculadora, Relógio, Definições, Ajuda;
  terceiros `.desktop` aparecem no Launchpad/Spotlight.
- **Loja/terceiros:** `cao-loja` (lista/instalar/procurar/flatpak) +
  GUI na dock; apt real dos repos Debian. Google Chrome `.deb`
  oficial tentado no build (proprietário): nesta VM o download foi
  bloqueado pelo proxy e o Chromium do Debian-security também
  (403) — build avisa e continua; em rede normal entram. Nunca
  chamar Chrome ao Chromium.
- **Updater a sério:** `os-image/VERSION.json` (0.2 build 4) +
  `/etc/cao-os-release`; Definições → Updater mostra versão/build
  atual e, havendo novo, versão+build+descrição do manifesto no
  GitHub público; `cao-update verificar|aplicar|sistema` descarrega
  tarball do repo, backup `/opt/cao-os.backup`, troca atómica,
  rollback em falha; apt upgrade opcional.
- **Prova QEMU:** desktop com wallpaper/dock, Launchpad, Spotlight,
  Definições>Updater (foto Xvfb), terminal fallback GRUB, shell com
  `systemctl --failed` vazio. ISO 505 MB (397→505, Xorg/Openbox/
  fontes; browser não entrou nesta build pelo proxy). Rede
  user-net da VM sem internet → instalar figlet/update ao vivo não
  provados aqui; lógica apt/updater é a real.
- Limites: sem Wayland/som/blur real, drivers genéricos, Lunar e
  Chrome proprietários (licenças ditas no README).

## Instalador Windows .exe (2026-12-15, branch `windows-installer`)

- Miguel pediu "um exe para instalar" e depois "assina". `installer/`
  tem a receita completa: NSIS (`cao-os.nsi`, UI PT, por utilizador em
  `%LOCALAPPDATA%\C_A OS`, sem admin, atalhos desktop/menu Iniciar,
  desinstalador que mantém `app\data`) + `build-installer.sh` (Linux:
  makensis). Payload: Python 3.12.7 Windows do python-build-standalone
  (Astral, versão+SHA-256 fixos) porque o embeddable oficial do
  python.org NÃO traz tkinter; wheels win_amd64 Pillow/cryptography
  (+cffi) em `Lib/site-packages`; código só do sistema (sem site,
  sem testes). Ícone .ico de `site/app/icons/icon-512.png`.
- Assinatura: certificado **self-signed C_A Studios** (osslsigncode,
  SHA-256, válido até 2036) — chave privada FORA do repo em
  `~/workspace/cao-signing/` (nunca commitar; build script assina só
  se ela existir). Prova integridade/editor nas propriedades, mas o
  **SmartScreen continua a avisar** (sem carimbo temporal: TSA
  gratuitos inacessíveis da máquina de build). Calar o aviso = cert
  OV/EV pago + reputação — fora da regra de não gastar; passos no
  `installer/README.md`.
- Verificado em Linux: makensis compila, `file` = PE32 GUI NSIS
  self-extracting, ~20 MB, payload inspecionado (pythonw, _tkinter,
  PIL, cryptography), `osslsigncode verify` OK. NÃO testado em
  Windows real (sem Wine/Windows aqui) — confirmar num PC Windows
  antes de anunciar. Suite 559 OK (1 skipped), audit 22.
- Publicação: .exe nunca se commita (gitignored em `installer/`).
  Miguel publicou a release v0.1 com o .exe (2026-12-15, ainda sem
  testar em Windows real); branch `download-live` tira o "Em breve"
  de `descarregar.html`, mantém o aviso SmartScreen e a nota honesta
  de não testado. Wiki `instalar` atualizada + `wiki.json`
  regenerado (22 páginas).

## C_A OS Linux — fase 5 sistema mais completo (2026-12-15, branch `cao-linux-5`)

- Versão 0.3 build 5 (`os-image/VERSION.json` + `/etc/cao-os-release`
  sincronizados, teste `test_linux_image.py` impõe). Shell
  (`cao-shell`) ganhou: som PipeWire/WirePlumber/pulse/alsa +
  pavucontrol (volume/mute reais via wpctl/pactl no centro de
  controlo e Definições→Som; serviços user `--global enable` +
  start no `.xinitrc` com XDG_RUNTIME_DIR; grupo audio); menu de
  energia no logo (Sobre/Definições/Bloquear/Suspender/Reiniciar/
  Desligar com confirmação, loginctl/systemctl) e lock screen
  (hash sha256 em `~/.config/cao-shell.json`, omissão `cao`,
  definido em Definições→Conta); notificações (sino+contador,
  centro, toasts; store local + caixa partilhada
  `~/.cache/cao/notifications.json` para a conta C_A); Definições
  com sidebar Aspeto/Rede (GUI sobre cao-wifi, password via stdin)/
  Som/Ecrã (xrandr)/Conta/Updater/Sobre; Ficheiros com procurar,
  criar/renomear/apagar-para-lixo; captura PrintScreen (scrot) para
  ~/Imagens; snap metades (arrastar/Super+setas via Mod4 — `<Super-Left>`
  rebenta o Tk, apanhado em QEMU), Alt-Tab, dock com ponto de
  execução + menu clique direito, Launchpad com pesquisa, Spotlight
  calculadora+ações.
- Armadilhas: `<Super-Left>` é keysym inválido no Tk (usar Mod4) —
  o shell morria e o X caía para a consola; apt lists eram apagadas
  antes do Chromium (corrigido: só depois do browser); nesta VM o
  Chromium continua 403 no debian-security via proxy e o Chrome
  .deb bloqueado — build avisa e continua, nunca chamar Chrome ao
  Chromium. Build precisa de BUILD_DIR fora da home (chown) e com
  espaço (rootfs ~1.4 GB; /var/tmp tmpfs 2 GB chega apagando iso/).
- Prova: ISO reconstruída, boot QEMU gráfico + serial
  (`systemctl --failed` vazio), fotos em `~/workspace/linux5-photos/`
  (desktop QEMU + painéis Xvfb do shell real). Suite/audit no
  relatório da tarefa. Limites: som/Wi-Fi/bloqueio reais por provar
  em hardware; notificações da conta dependem da caixa partilhada;
  lock é do shell (não é LUKS nem substitui palavra-passe do sistema).

## Loja: +50 apps (2026-12-15, branch `store-50-apps`)

- Catálogo passa de 19 para **69 apps** nos quatro sítios em paridade:
  `STORE_APPS` (site/app.js + site/app/app.js), `STORE_CATALOG`
  (app_store.py) e as duas listas de appId em `site/firestore.rules`
  (continuam **1110 linhas** — listas mais longas nas mesmas linhas;
  Miguel cola de novo para instalações remotas das novas apps).
- Implementações no repo ca-os-appstore (runtime partilhado, builders
  Tkinter PT, lógica pura testável; smoke Xvfb 50/50 a construir).
- SW `cao-app-v20`. Contagens 19→69 no site/wiki/testes.

## C_A OS Linux — fase 6 dual-boot + partição + LUKS (2026-12-15, branch `cao-linux-6`)

- Versão 0.4 build 6. `cao-instalar` ganhou três modos (PT, nome
  exato + `SIM` sempre): **lado** (dual-boot só no espaço livre GPT,
  nunca encolhe NTFS — sem espaço explica a Gestão de Discos do
  Windows e sai sem tocar em nada; ESP existente reutilizada sem
  formatar, entrada NVRAM `C_A_OS`, GRUB com `os-prober` + entrada
  manual `bootmgfw.efi` se o os-prober falhar o Windows),
  **particao** (lista partições, formata SÓ a escolhida; recusa
  live/sistema atual/montada/ESP/bios_grub/<8 GB; vizinhas intactas)
  e **apagar** (fase 3). MBR recusado nos modos novos.
- **LUKS2 opcional** em qualquer modo: frase-passe ≥12 escrita duas
  vezes (esquecida = dados perdidos, dito no instalador/README),
  `/boot` 1 GiB + ESP não encriptados (necessário para pedir a
  passe), prompt de desbloqueio em PT (hook
  `zz-cao-crypt-pt`), `crypttab` + `cryptdevice=` no GRUB. No modo
  partição, o espaço escolhido divide-se em /boot + raiz LUKS.
  Pacotes novos: os-prober, ntfs-3g, cryptsetup,
  cryptsetup-initramfs, console-setup.
- Armadilhas apanhadas em QEMU: `/var/tmp` em falta no instalado
  fazia o `update-initramfs` falhar (mktemp) — instalador garante
  `/var/tmp` 1777 + `TMPDIR=/tmp`; sem `efivarfs` montado no chroot
  o grub-install não criava a entrada NVRAM e o firmware caía para
  PXE — instalador monta efivarfs; `mkfs.ext4` pedia confirmação
  sobre assinatura antiga ao dividir a partição escolhida —
  `mkfs.ext4 -F`.
- Prova QEMU (emulação, discos falsos): dual-boot ao lado de
  ESP+NTFS "Windows" → menu GRUB PT com C_A OS + Windows, boot do
  disco, NTFS e `bootmgfw.efi` com SHA-256 inalterados, ficheiro
  migrado presente. Fotos em `~/workspace/linux6-photos/`
  (menu GRUB dual-boot + desktop instalado).
- **Por provar em QEMU (honesto):** o modo partição + LUKS2 chegou
  a encriptar/formatar/copiar em VM, mas a prova completa (boot com
  palavra-passe errada recusada e certa a abrir, vizinhas com
  checksum inalterado) NÃO terminou — interrompida por tempo.
  Tratar LUKS/partição como não provados até essa prova correr;
  dual-boot (lado) está provado de ponta a ponta.
- Limites honestos: dual-boot só GPT/espaço livre, Secure Boot por
  assinar, LUKS só na raiz (não protege com o sistema desbloqueado
  nem com passe fraca), BitLocker deve ser suspenso antes,
  hardware real por provar.

## C_A OS Linux — fase 7 desenhos do Miguel (2026-12-17, branch `cao-linux-7`)

- Versão 0.5 build 7. A partir dos desenhos em papel do Miguel:
  splash "Hey!"/Starting, login Local Profile Tag ADMIN com PIN
  (PBKDF2, Definições→Contas), palavra-passe fallback ("Forgot?") e
  **chave USB** (segredo aleatório em `.cao-usb-key` na pen, só hash
  local; login/bloqueio deteta e entra; revogar/substituir em
  Contas; `.cao-luks-key` opcional na pen, luksAddKey manual).
  Aviso honesto na UI/README: quem tiver a pen entra; PIN/USB são
  do shell, não encriptam disco.
- Ecrã de bloqueio estilo Windows 10 antes do login (pedido
  2026-12-17): só wallpaper + horas grandes + data PT; clique/tecla
  desliza para cima → login (PIN/USB/palavra-passe); bloquear vai
  primeiro para aqui; chave USB inserida entra direto. Wallpaper
  configurável: `~/.config/cao/lock-wallpaper.png` (imagem própria;
  Definições→Personalização escolhe/repõe) > `cfg["lock_wallpaper"]`
  > imagem do Miguel predefinida (torre/cartaz C_A STUDIOS, tambem
  wallpaper predefinido do desktop com «Olá!» como segunda opcao
  em Personalizacao; enviada
  2026-12-17; JPEG base64 em `os-image/config/make-lock-wallpaper.py`,
  build gera `/usr/share/cao/lock-wallpaper.png`) > «Olá!». O login antigo é
  `login_screen_fase7`; `lock_screen` é a capa.
- Desktop: relógio grande+data, barra Ask PAixel, menus
  Ficheiro/Editar/Ver/Ajuda/Wiki/Shield/Definições, clique direito
  wallpaper, Central de Controlo com interruptores. Assistente
  C_A (intro primeira utilização + ações com moderação).
- Apps novas reais no shell: Atalhos, Feedback, Wiki, Mail,
  Mensagens, Encrypter (openssl AES-256), Noter. HACKED WARNING
  só com alerta real em `~/.cache/cao/security-alert.json`.
- Prova: fotos Xvfb do shell real + QEMU com disco USB virtual
  (ver relatório da tarefa); suite/audit no relatório.

## C_A OS Linux fase 8 — C_A AutoBuild (2026-12-17)

- Versão 0.6 build 8. Desafio do Miguel: "o OS constrói-se a si
  mesmo e vai adicionando funcionalidades ao repo", com token como
  segredo e auto-aprovação só do seguro.
- `cao-autobuild` (overlay bin) + app AutoBuild no shell: propostas
  IA (JSON importado, ex. PAixel/Puter) ou fila offline; branch
  `autobuild/<id>` em worktree sandbox; gate suite+audit; risco
  baixo (textos/wiki/temas/apps isoladas) auto-funde com limite
  diário (3); segurança/login/regras/instalador/workflows/
  eliminações = aprovação humana; diff na app; rollback por
  `git revert`; diário JSONL.
- **Só admin (pedido do Miguel: "fica só para mim, o
  Cao_Atrevido!")**: `admin_only` ON por predefinição; app
  escondida no shell (apps()/open_app/app_autobuild guardados
  por `is_admin()`) e CLI recusa não-admin (exit 3, todos os
  comandos, incluindo config). Identidade local
  `~/.config/cao/identity.json` (nick cao_atrevido ou UID admin,
  padrão UID/@nick do resto do OS); sem identidade = não-admin.
  Limite honesto: afirmação local, não prova Firebase; porta
  real = token no cofre + GitHub.
- Dry-run ON + push OFF por predefinição. Push real exige os dois
  desligados/ativados à mão + token no cofre (`secret-tool`
  serviço `cao-autobuild`; fine-grained, só repo, só Contents, com
  validade; ou secret do GitHub Actions). Token nunca em código/
  logs/chat/argv (credential helper efémero via ambiente).
- Limite honesto: classificador por caminhos, IA pode errar;
  testes + humano nas áreas sensíveis são a porta.

## Fase 9 (0.7 build 9)

Explorer (pesquisa, .caonote/.caosys/.caourl, C-A:\), Review your memories por semanas, Personalisation settings (USC/C_A/Pixlet Premium, MCRAFT PLAYER). Desenhos do Miguel 17 dez 2026, taskbar de baixo ignorada como pedido.

## Fase 10 (0.8 build 10) — grande update, 201 funcionalidades

- **Registo de funcionalidades** no `cao-shell`
  (`FEATURE_CATALOG`/`feature_catalog()`/`_run_feature`): 201
  entradas únicas executáveis na app **Funcionalidades**
  (pesquisa + duplo clique executa): abrir apps, accent/wallpaper/
  tema/texto, 50 toggles de definições guardados, atalhos, criar
  ficheiros .caonote/.caourl/.txt/.md, exportar memórias, sync de
  personalização, notificações de teste, comandos copiados, URLs,
  info do sistema, widgets e preferências. Lista completa em
  `docs/funcionalidades-fase10.md`. Contagem honesta: 201
  implementadas e ligadas ao executor; toggles guardam preferência
  em `~/.config/cao-shell.json` e os principais (notificações,
  widgets, movimento reduzido) são respeitados pelo shell já;
  os restantes ficam guardados para as apps lerem.
- **AutoBuild PAixel real**: `cao-autobuild prompt` imprime o
  prompt que pede JSON de proposta; app AutoBuild copia o prompt,
  abre a PAixel e importa a resposta JSON da área de
  transferência (`propose --stdin`). `validate_import` recusa
  caminhos absolutos/`..`/`.git`, >20 ficheiros, conteúdos
  não-texto; classificador de risco + testes + aprovação humana
  nas áreas sensíveis continuam a ser a porta. Só admin, dry-run.
- **Explorer**: botões criadores + Nota .caonote / + Link .caourl /
  + Texto .txt na pasta atual.
- **Memórias**: exportar semana atual/todas em .md/.txt/.json
  para Documentos; botão na app.
- **Personalisation**: accent clicável + exportar/importar sync
  (`Documentos/cao-personalizacao.json`, shell + personalisation).
- **Widgets desktop**: calendário do mês, tempo honesto offline
  (sem dados inventados), notas; toggles próprios.
- **Notificações**: cabeçalho com contagem por ler e ajuda.

## Fase 11 (0.9 build 11)
- 685 funcionalidades com campo `area`, alcançáveis do sítio natural
  (menus de contexto, Ctrl+Alt+letra por área, desktop/menubar
  clique direito); app Funcionalidades = índice. Teste exige ≥500 e
  todas as áreas. Commit local, não publicado sem o Miguel dizer.

## Fase 12 (1.0 build 12)
- +23 400 funcionalidades **combinatórias geradas** (60 alvos ×
  30 comportamentos × 13 áreas), total 24 085 únicas, marcadas
  `generated=True`; executáveis via `_run_feature` (toggle guardado
  + notificação), alcançáveis por área (menus Ctrl+Alt+letra,
  clique direito desktop/menubar), app Funcionalidades = índice
  (cap 500 linhas). Honesto: combinações geradas, nem todas mudam
  já comportamento em todo o OS. Ver
  `docs/funcionalidades-fase12.md`. Teste exige ≥10 000 geradas e
  ≥1 000 por área nas 13 áreas. Commit local, não publicado sem o
  Miguel dizer.

## Fase 13 (1.1 build 13) — gaming
- `cao-jogos` (estado/perfil/reverter/correr/notas) + Definições →
  Jogos: governor, swappiness, rato sem aceleração, GameMode/
  MangoHud, shader cache env, temperaturas, zram, notas Vulkan/
  Proton. Reversível com backup em ~/.config/cao/jogos-estado.json.
  Sem promessas de FPS/"melhor que outros OS". Commit local, não
  publicado sem o Miguel dizer.

## Fase 14 (1.2 build 14) — impressoras
- CUPS na imagem (cups/cups-client/cups-filters/printer-driver-all/
  avahi, cups.service enabled, cao no grupo lpadmin) + `cao-imprimir`
  (estado/listar/predefinida/fila/cancelar/teste/ficheiro/texto/
  resultado autobuild|memorias|relatorio|testes/adicionar-nota) +
  Definições → Impressoras no shell. Imprimir resultados de tarefas
  sempre com preview + confirmação; sem impressora guarda cópia em
  ~/Documentos/impressoes. Commit local, não publicado sem o Miguel
  dizer.

## Fase 15 (1.3 build 15) — scanner
- SANE na imagem (sane-utils/sane-airscan/simple-scan, cao no grupo
  scanner) + `cao-scanner` (estado/listar/predefinido/digitalizar/
  pdf/ultimas/nota) + Definições → Scanner no shell. Saída em
  ~/Imagens/digitalizacoes, confirmação antes de digitalizar, aviso
  honesto sem scanner. Sem hardware na VM: provado com scanimage
  falso. Alterações por commitar/publicar sem o Miguel dizer.

## Fase 16 (1.4 build 16) — backup + clipboard + foco
- `cao-backup` (estado/criar/listar/verificar/restaurar/nota):
  .tar.gz da config da home em ~/Backups/cao com manifesto+SHA-256,
  --com-documentos opcional; restaurar com confirmação, cópia de
  segurança prévia da config atual, merge sem apagar, recusa
  ../absolutos/links. Clipboard/notificações/token nunca entram.
- Histórico da área de transferência: app 📋 no shell (polling
  1.5s, 50 entradas, dedupe, pausável, limpar 2 cliques) +
  `cao-clipboard` (xclip na imagem) sobre o mesmo
  ~/.local/share/cao/clipboard.json (0600).
- Modo Foco: app 🎯 + `cao-foco` + Central de Controlo + indicador
  na barra; temporizador 15/25/50/sem limite em
  ~/.config/cao/foco.json; notify() silencia toasts com Foco/
  do_not_disturb (ficam no centro), aviso ao expirar. Definições →
  Backup e foco junta os três. Alterações por commitar/publicar
  sem o Miguel dizer (fases 15+16 na mesma worktree).

## Fase 17 (1.5 build 17) — ícones exclusivos
- `os-image/config/make-icons.py` desenha 59 PNG no build (Pillow,
  texto no repo): quadrado de vidro laranja/âmbar, glifo único por
  app (30, incl. AutoBuild), categoria das Definições (14,
  `def-*`), tipo de ficheiro (9) e sistema (6). Saída
  `/usr/share/cao/icons/` + `manifest.json` + hicolor `cao-<id>`.
- Shell usa os ícones na dock (ampliação por imagem), Launchpad,
  desktop, menubar, títulos/cabeçalhos, sidebar das Definições e
  Explorer/Ficheiros (Treeview com ícone por tipo); emojis
  removidos do shell, fallback = glifo de texto se faltarem PNG.
  `CAO_ICON_DIR` p/ testes/fotos. Fotos em
  `~/workspace/linux17-photos/` (icon-grid + desktop).
  Alterações por commitar/publicar sem o Miguel dizer
  (fases 15+16+17 na mesma worktree).

## Fase 18 (1.6 build 18) — Bluetooth/áudio + 2.º monitor + luz noturna
- `cao-bluetooth` (estado/listar/procurar/emparelhar/ligar
  [--audio]/desligar/confiar/esquecer/adaptador/audio/nota) sobre
  bluetoothctl/BlueZ + Definições → Bluetooth reescrito (procurar,
  emparelhar, ligar+áudio, usar como áudio, esquecer, adaptador);
  áudio = `pactl set-default-sink` no sink bluez_output + mover
  fluxos. Pacotes bluez/libspa-0.2-bluetooth/pulseaudio-utils,
  bluetooth.service enabled, cao no grupo bluetooth. Sem adaptador
  diz isso (exit 1), nunca finge ligação.
- `cao-ecra` (estado/monitores/espelhar/estender --lado
  direita|esquerda/so-principal/modo/noite/nota) sobre xrandr +
  Definições → Sistema → Ecrã expandido (monitores+modos,
  Espelhar/Estender/Só principal, resolução por saída); arranjo em
  ~/.config/cao/ecra.json, --dry-run mostra sem executar/guardar.
  Um só monitor: recusa honesta.
- Luz noturna estilo redshift: gamma quente por saída
  (xrandr --gamma, xgamma fallback), Kelvin 1800-6500 (2700
  omissão), manual ou horário auto (cruza meia-noite); shell chama
  `cao-ecra noite aplicar` a cada ~60 s no _tick; GUI com slider +
  campos HH:MM, Central de Controlo alterna, Spotlight
  bluetooth/ecra/noite. Sem hardware na VM: fakes
  bluetoothctl/pactl/xrandr nos testes/fotos
  (~/workspace/linux18-photos/). Alterações por commitar/publicar
  sem o Miguel dizer (fases 15+16+17+18 na mesma worktree).

## Fase 19 (1.7 build 19) — acessibilidade + parental + editor
- `cao-acessibilidade` (estado/lupa ligar|desligar|alternar|zoom
  1.25-4/leitor ligar|desligar|alternar|voz|velocidade/falar
  [--dry-run]/testar-voz/nota) + Definições → Acessibilidade
  expandido + Central de Controlo + Spotlight: lupa-lente do
  shell segue o ponteiro (ImageGrab X11, Ctrl+Alt+Z), leitor
  básico lê notificações/apps do shell (Ctrl+Alt+V) via
  espeak-ng **opcional** (pacote na imagem; sem ele diz mudo,
  exit 1, nunca finge; não é Orca, não lê terceiros). Estado
  ~/.config/cao/acessibilidade.json, shell poll 1 s.
- `cao-parental` (estado/definir-pin/ligar/desligar/limite/
  horario/apps permitir|todas/tempo-extra/verificar 0|3/uso/
  nota; PIN por getpass ou --pin-stdin, hash PBKDF2 200k, 0600)
  + Definições → Controlos parentais (nova categoria,
  def-parental): limite tempo/dia (shell conta 10 s/tick, aviso
  5 min), horário (cruza meia-noite), allowlist esconde da
  dock/Launchpad/Spotlight + open_app recusa (definicoes/ajuda/
  launchpad sempre), ecrã de bloqueio fullscreen com PIN =
  desbloqueio_ate +15 min. Honesto: só shell, terminal/sudo/
  outro utilizador contornam.
- Editor de captura: app `editor` (ícone cortar_anotar; 61
  ícones) + `cao-captura` (estado/listar/ultima/cortar/desfocar/
  anotar texto+seta+retângulo/nota, Pillow): arrastar
  desfocar/cortar/retângulo/seta, texto ao clicar, desfazer,
  guardar cópia -editada (original intacto; --substituir só
  --confirmar). Botão na app Captura + Spotlight.
  Alterações por commitar/publicar sem o Miguel dizer
  (fases 15-19 na mesma worktree).

## Fase 20 (1.8 build 20) — firewall + VPN + disco + bateria
- `cao-firewall` (estado/listar/ligar/desligar/permitir/negar
  PORTA[/tcp|udp]|servico/apagar NUMERO/predefinido/nota;
  wrapper ufw, sudo -n se nao-root, --confirmar nas alteracoes
  destrutivas, aviso SSH 22/tcp antes de ligar, sem ufw exit 1
  honesto) + Definicoes → Firewall e VPN (nova categoria,
  def-firewall): estado, regras, ligar/desligar, porta
  permitir/negar, apagar escolhida. Pacote ufw; servico ativo
  p/ repor regras, NAO liga firewall por omissao.
- `cao-vpn` (estado/listar/importar .conf validado 0600/0700,
  chave privada nunca impressa, recusa PreUp/PostUp/etc. por
  correrem como root/ligar/desligar/alternar [NOME] via
  wg-quick/remover/nota; handshake+transfer do wg show sem
  chaves) + mesma pagina (importar/listar/alternar/remover) +
  interruptor VPN no Centro de Controlo (alternar sem nome =
  unica/ligada; sem config abre Definicoes). Pacote
  wireguard-tools. Honesto: sem servidor/conta incluidos, sem
  kill switch prometido, aviso DNS fora do tunel.
- App `disco` Analisador de disco (icone grafico_disco) +
  `cao-disco` (estado/pastas/maiores [--limite]/nota; scan sem
  seguir symlinks, TSV bytes<TAB>caminho p/ GUI, barra do
  disco, duplo clique navega): so analisa, nunca apaga.
- `cao-bateria` (estado/saude/nota; /sys/class/power_supply,
  CAO_BATERIA_SYS p/ testes; saude energy_full/design ou
  charge, ciclos, tensao/potencia/temp, tempo estimado, sem
  serie) + Definicoes → Energia e bateria (def-bateria) +
  cartao em Sistema. Sem bateria (desktop/VM) exit 1 honesto.
- 64 icones no total. Fakes ufw/wg/wg-quick com estado +
  arvore/sys falsos nos testes/fotos (~/workspace/
  linux20-photos/). Alteracoes por commitar/publicar sem o
  Miguel dizer (fases 15-20 na mesma worktree).

## Fase 21 (1.9 build 21) — partilha local + OCR + notas de voz
- App `partilha` Partilha local (icone partilha_lan) +
  `cao-partilha` (estado/iniciar [PASTA] [--porta/--pin/
  --receber/--minutos]/parar/listar/registo/nota; servidor HTTP
  stdlib ThreadingHTTPServer, PIN 6 digitos novo por arranque em
  config 0600 ~/.local/share/cao/partilha (CAO_PARTILHA_DIR),
  nunca em URL/argv, cookie HttpOnly SameSite=Strict,
  compare_digest, 5 falhas/IP = bloqueio 60 s, ocultos e
  symlinks nunca servidos, resolver anti-traversal, upload
  multipart so com --receber max 200 MB nome limpo sem
  sobrescrever O_EXCL, auto-stop 60 min, registo de acessos).
  Honesto: HTTP nao HTTPS, so rede de confianca, firewall pode
  bloquear porta.
- App `ocr` OCR (icone ocr_texto) + `cao-ocr` (estado/linguas/
  ler IMAGEM [--lingua por|eng|por+eng] [--psm] [--saida
  [--substituir]] [--copiar xclip]/ultima/nota; tesseract
  opcional honesto exit 1 sem ele, lingua em falta recusada com
  lista, GUI pre-preenche ultima captura + preview). Pacotes
  tesseract-ocr/-por/-eng. Tudo local, manuscrito/desfocado com
  erros, PDF nao entra.
- App `voz` Notas de voz (icone microfone) + `cao-voz`
  (estado/iniciar [--nome]/parar/gravar SEG/listar TSV
  num/bytes/seg/caminho/reproduzir NOME|NUM [--dry-run]/apagar
  --confirmar/nota; ffmpeg pulse .m4a > arecord .wav, ffplay>
  paplay>aplay, ~/Notas-de-voz CAO_VOZ_PASTA, estado 0600
  CAO_VOZ_DIR, SIGINT fecha ficheiro, falha de microfone
  detetada em 0.8 s sem guardar silencio). Sem transcricao/
  nuvem.
- 67 icones no total. Spotlight +3. Testes: servidor HTTP real
  localhost, tesseract/ffmpeg/ffprobe/ffplay falsos; fotos
  linux21-photos (partilha LIGADA PIN, ocr com resultado, voz
  2 notas reais). Alteracoes por commitar/publicar sem o
  Miguel dizer (fases 15-21 na mesma worktree).

## Fase 22 (2.0 build 22) — calendário ICS, notas sync, terminal, touchpad
- Auditoria fase 23 confirmou: app Calendario + `cao-calendario`
  (.ics importar/exportar/sincronizar por UID, eliminacoes nao
  se propagam), Noter + `cao-notas` (sync sem sobrescrever,
  conflitos ao lado), temas `cao-terminal` (8 temas xterm) e
  `cao-touchpad` (libinput/xinput, gestos 3/4 dedos honestos).
  69 icones. Detalhe no README os-image; fotos linux22-photos.

## Fase 23 (2.1 build 23) — tempo opcional, monitor, Loja updates
- App `tempo` + `cao-tempo` (estado/procurar NOME [--guardar N]/
  definir-local NOME LAT LON/agora [--sem-rede]/nota; Open-Meteo
  sem chave/conta, localizacao MANUAL, sem GPS/IP, rede so a
  pedido; cache 0600 com idade, offline honesto sem inventar;
  CAO_TEMPO_DIR/API/GEOCODE p/ testes).
- App `monitor` + `cao-monitor` (estado [--json]/processos
  [--limite/--ordenar cpu|memoria] TSV/terminar PID --confirmar
  [--dry-run]/nota; /proc, CPU entre 2 amostras, RAM/swap,
  SIGTERM nunca PID1/self, CAO_PROC_DIR/INTERVALO p/ testes).
- Loja centro de software: procurar + Verificar atualizacoes;
  `cao-loja atualizacoes [--atualizar-listas]` apt/flatpak/
  cao-update verificar, so verificacao, nada instala.
- 71 icones (tempo sol_nuvem, monitor grafico_cpu). Spotlight
  +3. Sem pacote novo. Testes: Open-Meteo local falso, /proc
  falso, apt/flatpak falsos; fotos linux23-photos. Alteracoes
  por commitar/publicar sem o Miguel dizer (fases 15-23 mesma
  worktree).

## Fase 24 (2.2 build 24) — PDF, arquivos, fontes, arranque
- Auditoria fase 23 confirmou: app Tempo + `cao-tempo`
  (Open-Meteo manual/opcional, cache offline honesta), app
  Monitor + `cao-monitor` (/proc, SIGTERM confirmado) e Loja
  `cao-loja atualizacoes` (apt/flatpak/C_A OS, so verificacao);
  auditoria fase 22 (calendario/notas/terminal/touchpad) tambem
  continua nos testes. 71 icones antes desta fase.
- App `pdf` + `cao-pdf` (estado/info/texto [--pagina/--saida]/
  render PAGINA SAIDA.png [--dpi]/criar-texto/juntar/
  extrair-paginas INTERVALO/rodar GRAUS [--paginas]/anotar
  --texto [--pagina/--x/--y]/nota; Poppler p/ ver/texto, qpdf
  p/ editar, escritor PDF stdlib p/ criar-texto e carimbo;
  nunca sobrescreve entrada, saida so com --sobrescrever;
  .pdf no Ficheiros/Explorer abre a app). Honesto: nao edita
  conteudo existente, sem formularios/assinatura/palavra-passe.
- App `arquivos` + `cao-arquivos` (estado/listar/verificar/
  criar/extrair [--destino/--sobrescrever/--max-mb]/nota;
  zip/tar/tar.gz/xz/bz2 stdlib; extrair recusa zip-slip,
  ligacoes/dispositivos, zip encriptado e bomba >limite,
  valida tudo antes de escrever; criar ignora symlinks).
  .7z/.rar fora da imagem, sem encriptacao.
- App `fontes` + `cao-fontes` (estado/listar [--procurar/
  --utilizador]/instalar/remover --confirmar/atualizar-cache/
  nota; fc-list/fc-cache fontconfig, instalar p/
  ~/.local/share/fonts/cao CAO_FONTES_DIR com magia validada,
  remover so do utilizador, preview por familia no Tk).
- App `arranque` + `cao-arranque` (estado/listar/mostrar/
  adicionar NOME COMANDO [--comentario/--atraso]/ativar/
  desativar/remover --confirmar/executar [--seco/--forcar]/
  nota; XDG ~/.config/autostart + /etc/xdg/autostart,
  desativar sistema = copia Hidden=true, executar no .xinitrc
  1x/sessao com marcador runtime, TryExec/OnlyShowIn/atraso,
  Exec sem shell). CAO_ARRANQUE_* p/ testes.
- 75 icones (pdf pagina_pdf, arquivos caixa_zip, fontes
  letras_aa, arranque ligar_play). Spotlight +4. Pacotes:
  poppler-utils, qpdf, fontconfig. Testes: PDF real criado/
  lido/renderizado (Poppler da VM), qpdf falso c/ argumentos,
  zip/tar reais + zip-slip/bomba recusados, fc-list falso +
  instalar/remover fonte real, autostart real em pastas
  temporarias (executar --seco e a serio com marcador);
  fotos linux24-photos. Alteracoes por commitar/publicar sem
  o Miguel dizer (fases 15-24 mesma worktree).

## Fase 25 (2.3 build 25) — música, imagens, cofre, pomodoro
- Auditoria fase 24 confirmou: app PDF + `cao-pdf`, Arquivos
  + `cao-arquivos`, Fontes + `cao-fontes`, Apps de arranque
  + `cao-arranque` (autostart XDG no .xinitrc); auditoria
  fase 22 (calendario/notas/terminal/touchpad) tambem
  continua nos testes. 75 icones antes desta fase.
- App `musica` + `cao-musica` (estado/listar [--procurar/
  --duracoes]/info/tocar/tocar-lista [--baralhar/--repetir]/
  pausa/continuar/parar/seguinte/anterior/a-tocar/playlists/
  playlist-criar/adicionar/mostrar/remover --confirmar/nota;
  biblioteca ~/Musica CAO_MUSICA_PASTA, ffplay -nodisp
  CAO_MUSICA_FFPLAY, ffprobe duracao/tags, playlists+estado
  0600 ~/.local/share/cao/musica CAO_MUSICA_DIR, pausa
  SIGSTOP/SIGCONT). So local, sem streaming/letras/capas,
  sem seek. Audio no Ficheiros/Explorer abre e toca.
- App `imagem` + `cao-imagem` (estado/info/listar/converter/
  redimensionar/rodar/espelhar/cortar/ajustar/cinzento/nota;
  Pillow, EXIF transpose, nunca sobrescreve entrada, saida
  so --sobrescrever, JPEG achata alfa em branco). Viewer
  anterior/seguinte+zoom; editar grava *-editada.png. GIF
  1o frame, SVG fora, EXIF nao copiado. Imagem no
  Ficheiros/Explorer abre a app.
- App `cofre` + `cao-cofre` (estado/criar/listar/adicionar/
  mostrar [--revelar]/copiar xclip/apagar --confirmar/gerar/
  mudar-mestra/nota; AES-256-GCM + PBKDF2-HMAC-SHA256 600k,
  sal/nonce aleatorios, AAD cao-cofre-v1, 0700/0600
  ~/.local/share/cao/cofre CAO_COFRE_DIR, mestra >=10 via
  CAO_COFRE_SENHA/getpass nunca argv, entrada via
  CAO_COFRE_ENTRADA_SENHA). Sem nuvem/exportacao; mestra
  esquecida = sem recuperacao.
- App `pomodoro` + `cao-pomodoro` (estado/iniciar/pausar/
  continuar/parar/historico/estatisticas/habitos/
  habito-adicionar/marcar/desmarcar/remover --confirmar/
  nota; 25/5/15/4, fase por relogio guardado CAO_POMODORO_*
  p/ testes, foco concluido registado, pausa longa apos
  ultimo ciclo, habitos sequencia/semana). Sem demonio:
  aviso de fase so com app aberta.
- 79 icones (musica-app nota_play, imagem-app foto_moldura,
  cofre cofre_chave, pomodoro tomate_relogio; _app_icon_id
  mapeia musica/imagem). Spotlight +4. Sem pacote novo
  (ffmpeg/Pillow/cryptography ja na imagem). Testes: ffplay
  falso (tocar/pausa/parar/seguinte), WAV/PNG reais, cofre
  real (errada/adulterado/permissoes/gerar/mudar-mestra),
  pomodoro relogio injetado + habitos; fotos
  linux25-photos. Alteracoes por commitar/publicar sem o
  Miguel dizer (fases 15-25 mesma worktree).

## Fase 26 (2.4 build 26) — vídeo, livros, calculadora, conversor
- Auditoria fase 25 confirmou: app Música + `cao-musica`,
  Imagens + `cao-imagem`, Cofre + `cao-cofre`, Pomodoro +
  `cao-pomodoro`; auditoria fase 22 (calendario/notas/
  terminal/touchpad) tambem continua nos testes.
  79 icones antes desta fase.
- App `video` + `cao-video` (estado/listar [--procurar]/
  info/tocar [--inicio/--volume/--ecra-inteiro/--dry-run]/
  pausa/continuar/parar/a-tocar/miniatura [--segundo/
  --saida/--sobrescrever]/nota; biblioteca ~/Videos
  CAO_VIDEO_PASTA, ffplay com janela CAO_VIDEO_FFPLAY,
  ffprobe duracao/resolucao/codecs, miniatura ffmpeg
  CAO_VIDEO_FFMPEG ficheiro novo, estado 0600
  ~/.local/share/cao/video CAO_VIDEO_DIR, pausa SIGSTOP).
  So local, sem streaming/DRM. Video no Ficheiros/Explorer
  abre e toca (_video_pendente).
- App `livros` + `cao-livro` (estado/listar [--procurar]/
  info/capitulos/ler [--capitulo/--desde/--linhas/
  --retomar]/procurar/progresso [--capitulo/--linha]/nota;
  ~/Livros CAO_LIVRO_PASTA txt/md/epub, epub em memoria
  container->OPF->spine, texto sem tags/scripts, tetos
  20MB/entrada e 60MB total, progresso 0600
  ~/.local/share/cao/livros CAO_LIVRO_DIR). Sem DRM
  (encryption.xml recusado), sem imagens/CSS. .epub no
  Ficheiros/Explorer abre (_livro_pendente). GUI: estante,
  pagina papel, capitulo ant/seg, procurar, fonte A-/A+.
- Calculadora avancada: app `calculadora` refeita +
  `cao-calculadora` (estado/calcular [--graus]/grafica
  [--de/--ate/--pontos/--graus]/tabela/historico
  [--limpar]/nota; AST seguro sem eval, sin..fact,
  pi/e/tau, ^ = **, virgula decimal, historico 0600 max
  100 CAO_CALCULADORA_DIR). GUI cientifica + canvas
  grafica f(x) (pontos TSV do CLI, fora do dominio = -)
  + historico. Sem simbolico. (Spotlight calc rapido
  continua aritmetica restrita por regex.)
- App `conversor` + `cao-conversor` (estado/categorias/
  unidades/converter/moeda/taxas/taxa-definir/
  taxa-remover/nota; comprimento/massa/volume/area/
  velocidade/tempo/dados/temperatura fatores exatos;
  moeda OFFLINE: MOEDAS_REF aproximadas na app, origem
  dita em cada conversao, taxa propria 0600
  CAO_CONVERSOR_DIR tem prioridade + inversa). Nunca
  rede/tempo real — dizer sempre.
- 82 icones (video-app ecra_play, livros livro_marcador,
  conversor setas_troca; _app_icon_id mapeia video).
  Spotlight +4. Sem pacote novo (ffmpeg/stdlib).
  Testes: ffplay/ffmpeg falsos (tocar/pausa/miniatura),
  epub real (capitulos/procurar/progresso/DRM), calc
  segura+grafica+historico, conversor+moeda taxa
  propria; fotos linux26-photos. Alteracoes por
  commitar/publicar sem o Miguel dizer (fases 15-26
  mesma worktree).

## Fase 27 (2.5 build 27) — código, Git, Markdown, QR
- Auditoria fase 26 confirmou: app Vídeo + `cao-video`,
  Livros + `cao-livro`, Calculadora + `cao-calculadora`,
  Conversor + `cao-conversor`; auditoria fase 22
  (calendario/notas/terminal/touchpad) tambem continua
  nos testes. 82 icones antes desta fase.
- App `codigo` + `cao-codigo` (estado/linguagens/
  destacar TSV/ler/guardar [--sobrescrever]/procurar/
  contar/nota; realce regex Python/JS/HTML/CSS/JSON/
  Bash/C/Markdown, limite 2MB, binario recusado).
  GUI: abrir/guardar/procurar, realce via tokens do CLI
  em ficheiro temporario, undo. .py/.js/.json/.html/
  .css/.sh/.c/.txt no Ficheiros/Explorer abrem
  (_codigo_pendente). Sem IDE/autocomplete/executar.
- App `git` + `cao-git` (estado/iniciar/registos/ramos/
  diferencas [--preparadas]/adicionar [--todos]/
  confirmar/identidade local/nota; git real
  CAO_GIT_BIN, commit so do preparado, sem identidade
  ou sem stage recusado). Sem push/pull/clone/merge,
  sem rede/credenciais/forcar. Pacote novo: git.
- App `markdown` + `cao-markdown` (estado/converter
  [--saida/--sobrescrever, - = stdin]/estrutura/contar/
  nota; HTML autonomo seguro: cru escapado, links so
  http/https/mailto, imagem so alt). GUI editor +
  pre-visualizacao Tk ao lado, exportar HTML. .md abre
  (_markdown_pendente). Sem tabelas/rodape/matematica.
- App `qr` + `cao-qr` (estado/gerar --saida [--escala/
  --sobrescrever]/matriz/ler/nota; gerador PROPRIO
  Python puro byte UTF-8 EC M v1-10 max 213 bytes,
  PNG Pillow; leitor zbarimg CAO_QR_ZBAR so de imagem,
  sem camara, conteudo mostrado nunca aberto).
  Pacote novo: zbar-tools. Gerador verificado fora da
  suite com descodificador independente (zxing-cpp no
  venv linux27-venv, nao vai na imagem): fronteiras
  14/26/42/62/84/106/122/152/180/213 bytes relidas.
- 86 icones (codigo colchetes_codigo, git ramos_git,
  markdown m_seta, qr qr_modulos). Spotlight +4.
  Testes: tokens/guardar/binario, git real completo,
  markdown seguro (script/javascript), QR PNG/matriz/
  limite/leitor falso+ausente; fotos linux27-photos.
  Alteracoes por commitar/publicar sem o Miguel dizer
  (fases 15-27 mesma worktree).

## Fase 28 (2.6 build 28) — desenho, mapa mental, cartões, tradutor
- App `desenho` + `cao-desenho` (estado/novo/tracos JSON
  ->PNG/info/nota; GUI mao livre/cores/espessura/
  borracha/formas/desfazer, casa+sol de boas-vindas).
  Raster basico Pillow, sem camadas/vetores/pressao.
- App `mapamental` + `cao-mapamental` (adicionar [--pai]/
  listar/ligar/renomear/remover/texto/exportar SVG
  escapado/nota; JSON ~/.config/cao/mapamental.json
  CAO_MAPA_FICHEIRO; GUI arrastar nos, Shift+clique liga,
  exemplo C_A OS semeado se nao existir). Sem colaboracao.
- App `cartoes` + `cao-cartoes` (adicionar/listar/estudar/
  avaliar sei|naosei [--hoje]/importar TSV/estatisticas/
  remover/nota; Leitner caixas 0-5 intervalos 0/1/2/4/7/14
  dias; CAO_CARTOES_FICHEIRO; GUI virar cartao, 4 cartoes
  exemplo semeados). Nao e Anki, sem sync.
- App `tradutor` + `cao-tradutor` (traduzir [--de pt|en]/
  procurar/adicionar/listar-pessoais/nota; dicionario
  PT<->EN ~245 entradas na app, frases primeiro,
  desconhecidas [palavra?], pessoal CAO_TRADUTOR_FICHEIRO
  ganha). DICIONARIO basico offline, sem gramatica/
  contexto, nao e traducao fluente.
- 90 icones (desenho lapis_traco, mapamental nos_ligados,
  cartoes cartoes_pilha, tradutor letras_troca).
  Spotlight +4. Sem pacote novo. Testes: PNG/limites,
  mapa SVG escapado/ligacoes, Leitner datas/importar,
  tradutor desconhecida/pessoal/inverso; auditoria
  fases 27+22; fotos linux28-photos.
  Alteracoes por commitar/publicar sem o Miguel dizer
  (fases 15-28 mesma worktree).

## C_A Tools fase 31 (2.9 build 31)

- `cao-tools` pen update limpo, checksum, backup, preservar/limpo, confirmacao nome+SIM. Definições > C_A Tools.
## Teclado PT/US (2026-12-17, branch `fix-teclado-pt`)

- Sessão gráfica arranca em layout PT por defeito: `.xinitrc` lê
  `keyboard_layout` de `~/.config/cao-shell.json` (pt|us, defeito pt)
  e corre `setxkbmap`; o shell reaplica ao arrancar
  (`apply_keyboard_layout`/`keyboard_layout` em `cao-shell`).
- Definições → Hora e idioma: botões Português (PT) / Inglês (US)
  aplicam já e guardam a escolha; dica @ (PT AltGr+2, US Shift+2).
- Pacote `x11-xkb-utils` adicionado (setxkbmap faltava na imagem).
- Perfil local: nome guardado `profile_name` em cao-shell.json;
  defeito genérico "Utilizador", "Cao_Atrevido"/tag ADMIN só com
  identidade admin (`is_admin()`). Primeira utilização (assistente)
  pergunta o nome; renomear em Definições → Contas.

## Fase 30 (2.8 build 30) — Java built-in + TLauncher
- Pacotes `default-jre` (gráfico, GUI) + `default-jdk-headless`
  (javac) em packages.txt. Updater instala-os via apt se
  faltarem (instalações antigas) e regenera ícones (92).
- App `tlauncher` + `cao-tlauncher` (abrir/estado/nota):
  NÃO oficial, sem ligação Mojang/Microsoft, jar descarregado
  de tlauncher.org no 1.º clique p/ ~/.local/share/tlauncher
  (CAO_TLAUNCHER_DIR), jar direto ou zip, lixo recusado.
  Nunca dizer que é oficial nem contornar autenticação.

## Fase 40 (3.8 build 40) — updater, multi-user, multitasking
- Updater: `cao-update` sozinho so verifica (diz o comando);
  `cao-update aplicar` copia TODOS os `cao*` do overlay
  (`sync_overlay`/`overlay_commands`, sem lista fixa) e
  re-sincroniza mesmo ja na ultima versao. Instalacao com
  updater antigo: correr aplicar 2x (1a traz updater novo,
  2a re-sincroniza e traz cao-kapes/cao-utilizadores).
- Multi-user: `cao-utilizadores listar/criar/apagar/preparar`,
  novo user SEM sudo por defeito (--admin explicito), home
  700, .xinitrc proprio, Kapês isolado por conta (600/700,
  dicionario nunca no codigo). Definições > Contas cria/lista;
  seletor de utilizador no login; trocar = logout+login+startx.
  Root/sudo/disco sem encriptacao le tudo - dizer sempre.
- Multitasking: Alt+Tab overview (Tab/setas, largar Alt/Enter/
  clique ativa, Esc cancela), Ctrl+Alt+Tab overview, snap
  Super+setas metades/max/restaurar, Super+1-4 quartos,
  Super+M minimizar a serio, restaurar dock/overview/abrir app,
  foco na barra + indicadores dock (focada/aberta/minimizada).
- Testes fase40 (9) + fotos/video Xvfb. Pins de versao antigos
  atualizados p/ 3.8/40; restam falhas pre-existentes de
  icones/emoji (agenda) na suite completa.

## Fase 41 (3.9 build 41) — reboot no update, scroll, bootlogo
- `cao-update aplicar` reinicia automaticamente no fim
  (contagem 10s Ctrl+C cancela, `--sem-reiniciar` nao reinicia;
  patches falhados NAO reiniciam). Backup/rollback mantidos.
- Scroll roda do rato: dispatcher global unico em cao-shell
  (`_wheel_dispatch`, Button-4/5+MouseWheel, Listbox/Text nao
  roubados) + `_scrollable`; janela generica de TODAS as apps,
  Definições (conteudo+categorias) e Launchpad rolam.
- Bootlogo sempre: Plymouth tema cao com imagem bootlogo.png
  no meio + UMA linha canto inferior direito (mensagem ou
  palavra-passe LUKS com bolinhas, callbacks password/question);
  GRUB quiet splash loglevel=3 (ISO e instalador - faltava no
  instalado); plymouth-quit override, .xinitrc fecha com
  --retain-splash, .bash_profile sem echo sobre o splash.
  Updater sincroniza tema/override/profile e corre
  ensure_boot_splash (GRUB+plymouthd.conf+initramfs+update-grub)
  para instalacoes antigas ganharem isto no update+reinicio.
  Hardware real: confirmar no OptiPlex apos update.

## Fase 42 (4.0 build 42) — apps externas na dock
- Janelas X de fora do shell (Minecraft/Lunar/Chromium/xterm)
  seguidas via EWMH/libX11 ctypes em cao-shell (`_X11`,
  `_ext_windows`, `_ext_action`; sem WM cai XQueryTree):
  `_NET_CLIENT_LIST`/`_NET_ACTIVE_WINDOW`/`_NET_WM_STATE_HIDDEN`,
  exclui janelas proprias/desktop/dock/skip-taskbar.
- Dock: icone+nome+indicador (focada/aberta/minimizada) por app
  externa a correr, poll 1s; clique restaura/foca
  (`_NET_ACTIVE_WINDOW`+map/raise/focus), menu direito
  restaurar/minimizar/fechar. Alt+Tab/overview incluem
  `extwin:<xid>`; Super+M minimiza a externa ativa.
- wmctrl/xdotool nos pacotes da ISO como fallback de ativacao;
  o caminho principal nao precisa deles (update chega sem apt).

## Fase 44 (4.2 build 44) — remoto entre PCs + Ethernet
- `cao-remoto estado|ethernet [ligar]|partilhar|parar|descobrir|
  ligar IP [PIN]|nota` + app Remoto e Ethernet no shell.
- Partilhar: x11vnc so no IP local, PIN novo 8 digitos por
  sessao (rfbauth 600, PIN nao fica no estado), aprovacao
  obrigatoria `-accept popup:60` neste ecra, `-once -noshared`,
  30 min, firewall ufw aberta so p/ sub-rede local (5900/tcp +
  5353/udp mDNS) e fechada no fim pelo supervisor `_anfitriao`
  (apaga PIN/estado). Descoberta mDNS `_cao-remoto._tcp`
  (avahi-publish-service/avahi-browse). Cliente tigervnc-viewer,
  destino recusado fora de IP privado/.local.
- Ethernet: /sys/class/net sem lo/Wi-Fi/virtuais (device+type=1),
  cabo (carrier), velocidade/duplex, IP/gateway; `ethernet
  ligar` ip link up + networkctl reconfigure (DHCP networkd
  20-dhcp.network). Definições > Rede e Internet mostra Ethernet
  + botoes Detetar/Ligar DHCP/Remoto; indicador barra Ethernet
  com cabo tem prioridade.
- Pacotes x11vnc/tigervnc-viewer/avahi-utils/iproute2 na imagem;
  updater `ensure_remote_packages` instala-os em instalacoes
  antigas e exige cao-remoto no sync. Icone exclusivo `remoto`.
- Honesto: VNC nao e TLS (trafego sem encriptacao forte na LAN);
  so rede de casa de confianca, nunca internet/port-forwarding.
  Hardware real (OptiPlex + outro PC) por confirmar apos update.

## Fase 47 — 20 coisas + programador + layouts (2026-12-20)
- `cao-centro` + app Centro Fase 47 (4.5 build 47): recuperacao, snapshots, loja visual, widgets, clipboard, captura, LAN manual, backup, voz, gestos, areas, calendario .ics, mail .eml, browser favoritos, FPS, Minecraft, temas locais, delta por hashes, diagnostico sem serie/MAC, escola/familia PIN hash.
- Modo programador opt-in `--confirmar` com snapshot antes; canal dev opt-in (branch dev, fallback main), rollback por snapshot, desligar volta a stable. Conta developer.test e so conceito: login Firebase normal, nenhuma credencial no codigo/disco, sem bypass.
- Layouts: cartoes arredondados, espacamento consistente, conteudo afastado das curvas/recortes, wraplength; fotos em ~/workspace/fase47-photos/.
