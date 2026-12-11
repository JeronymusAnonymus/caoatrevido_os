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
  O botão de download aponta para o ZIP do repositório no codeload
  (`.../zip/refs/heads/main`) e as instruções dizem honestamente que
  descarrega o repositório todo (pasta `caoatrevido_os-main/` com
  `cao_atrevido_os/` lá dentro).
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
- Premium (só apresentação no site, por agora): 1 ligação verificada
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

## Limites obrigatórios

- O utilizador não quer gastar dinheiro. Não atives o plano Firebase Blaze, não cries serviços pagos e não faças deploy de Firebase Functions.
- O publicador não deve depender de GitHub CLI nem de um backend alojado.
- Nunca peças, registes, testes ou coloques o token do utilizador em ficheiros, Firebase, logs, argumentos de comandos ou mensagens. Não tentes publicar sem autorização expressa do utilizador.
- `firebase.json` e `functions/` ainda contêm o rascunho anterior de Firebase Functions. Não são usados pelo publicador atual; não os deployes. Não os apagues sem autorização explícita.
- Preserva alterações preexistentes e não relacionadas no worktree.
