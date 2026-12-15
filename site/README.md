# C_A OS — website

O site do C_A OS: apresentação pública, conta, dispositivos, loja de
aplicações, contas ligadas e estado de segurança. São páginas
estáticas, sem passo de build e sem npm: HTML + CSS + JavaScript, com
o Firebase Web SDK v10+ carregado por CDN (Auth + Firestore apenas),
no mesmo projeto Firebase do `cao_atrevido_os/firebase_config.json`.

O site nunca mostra palavras-passe. A conta, os dispositivos, o
C_A Shield e as contas ligadas ficam atrás do início de sessão
Firebase com email e palavra-passe (mínimo de 12 caracteres, como no
SO). Não há sistema de tokens de ativação: a ativação é por
dispositivo, no C_A Shield (ver abaixo).

## Páginas

- **`index.html` — Início.** Página pública sem início de sessão:
  apresentação do C_A OS com cartões de funcionalidades, a Loja de
  aplicações, a secção de download, a explicação do C_A Shield, as
  contas ligadas e Premium, e ainda Novidades (registo de alterações
  por publicação no GitHub), Estado e estatísticas (só factos
  verificados no repositório) e Perguntas frequentes.
- **`conta.html` — Conta.** Início de sessão e, depois de entrares,
  os separadores Conta, Dispositivos e C_A Shield.
- **`aplicacoes.html` — Aplicações.** A Loja de 19 aplicações, com o
  comando para instalar cada uma dentro do C_A OS.
- **`wiki.html` — Wiki.** Guias de utilização e erros do C_A OS, a
  mesma wiki que o sistema mostra no terminal, com procura e um
  formulário para reportar problemas em cada página.
- **`descarregar.html` — Descarregar.** O botão de download do C_A
  OS e os passos de instalação.
- **`admin.html` — Terminal de administração (só admin).** Um
  terminal remoto com a mesma linguagem de comandos do terminal de
  admin do sistema (`help`, `whoami`, `status`, `premium grant /
  revoke / show`, `reports`, `clear`). Só funciona com a sessão
  iniciada como admin (UID do Miguel); sem ela, a página mostra
  apenas que o terminal não está disponível, e a ligação na
  navegação fica escondida. A lógica vive em `admin-terminal.js`.

O cabeçalho e o rodapé são os mesmos nas seis páginas. Um só
`app.js` serve todas as páginas: cada acesso a elementos da página
tem guardas, porque a maior parte deles só existe em `conta.html`.

## O que faz

### Página pública (sem início de sessão)

- **Apresentação:** o que é o C_A OS — uma simulação de ambiente de
  trabalho em Python (Tkinter) da C_A Studios — com cartões de
  funcionalidades (ambiente em janela, primeira execução, C_A Shield,
  Loja de aplicações, sincronização na nuvem, terminal e comandos).
- **Loja de aplicações:** as 19 aplicações publicadas no repositório
  `JeronymusAnonymus/ca-os-appstore` — `codepode`, `calculator`,
  `games`, `calendar`, `tasks`, `timer`, `stopwatch`, `converter`,
  `colors`, `text_stats`, `random`, `system`, `images`, `pomodoro`,
  `paixel`, `memory`, `passwords`, `morse` e `snake` — cada uma com descrição e o comando para instalar dentro
  do C_A OS (`appstore install <id>`), mais a ligação à pasta da
  aplicação no repositório. A lista está em `app.js` (`STORE_APPS`);
  os endereços do repositório vivem no atributo `data-repo` das
  grelhas nas páginas, para o `app.js` só carregar scripts do CDN
  do Firebase (ver `cao_atrevido_os/tests/test_site.py` e o
  `security_audit`). Um C_A OS novo não traz nenhuma aplicação da
  Loja instalada: só aparecem no menu Iniciar e no ambiente de
  trabalho depois de instaladas — as versões embutidas no ambiente
  de trabalho foram removidas, e as aplicações só existem como
  downloads da Loja (ver `cao_atrevido_os/caoatrevido_os/desktop.py`,
  `_visible_app_entries()`).
- **Instalação remota:** com sessão iniciada, cada aplicação tem o
  botão «Instalar no meu C_A OS». O botão escreve um pedido em
  `users/{uid}/pendingInstalls/{appId}` (`appId`, `requestedAt`,
  `status: "pending"`); o C_A OS lê a fila depois do início de
  sessão e durante a sincronização, instala a aplicação pelo caminho
  normal da App Store (com as mesmas verificações de ficheiros e
  hashes) e apaga o pedido quando consegue instalar — ou marca-o
  como `failed` com o erro, e a página mostra a falha com botões
  para tentar novamente ou descartar. A página mostra o estado de
  cada pedido («A instalar no teu C_A OS…» enquanto está pendente).
  Sem sessão iniciada, os botões não aparecem e a página explica
  que é preciso entrar com a conta. A página diz honestamente que o
  pedido fica na conta, que a aplicação aparece no próximo arranque
  ou sincronização, e que é preciso a mesma conta no site e no SO.
- **Descarregar:** o botão copia os comandos de instalação (o
  `git clone --sparse` só descarrega a pasta do sistema
  `cao_atrevido_os/` — o código do site não vem incluído); a página
  explica os passos depois de descarregar (`cd cao_atrevido_os`,
  instalar dependências, `python main.py`). O repositório continua
  a ser público, por isso o código do site continua visível no
  GitHub — só deixa de vir dentro do download.
- **C_A Shield:** uma explicação curta da segurança por dispositivo,
  com linguagem honesta — nenhum sistema é inviolável — e ligação ao
  `SECURITY.md` do repositório.

### Depois do início de sessão (conta.html)

- **Conta:** mostra email, UID, data de criação da conta e último início
  de sessão (dos metadados do utilizador Auth). Permite mudar a
  palavra-passe (com re-autenticação: pede a palavra-passe atual) e sair.
- **Premium:** o nível Premium atual — sem Premium, Premium Starter
  (1 conta ligada), Premium (2 contas ligadas) ou Premium Plus (registo
  de admin ou conta do Miguel, o admin). O nível é calculado da mesma
  maneira no SO, no site (`premium.js`, `computeTier`) e nas regras do
  Firestore (`computedTier()`); um premium Pixlet ativo não conta para
  o nível C_A. O nível dá vantagens reais: o Starter tem o perfil (nome
  e bio, editados na secção Perfil); o Premium e o Premium Plus têm
  ainda cor de destaque à tua escolha (uma de 8 cores fixas), nome
  colorido com selo Premium no chat e na lista de amigos, e o jogo
  pedra-papel-tesoura no terminal do SO. O perfil vive em
  `users/{uid}/profile/main` e qualquer utilizador com sessão iniciada
  pode lê-lo; só o dono o escreve, e as regras recusam um nível que
  não seja o nível real do autor. O perfil guarda também o @nick: o
  site atribui um a quem ainda não tem (gerado do nome ou do email,
  único no registo `nicks/{nick}`), mostra-o na secção Perfil e deixa
  mudá-lo; é pelo @nick que as pessoas se encontram (pedidos de
  amizade, terminal admin, chat), sem partilhar o UID. O premium que
  conta vive em registos `premium/{uid}` que só o admin pode escrever
  (ver Regras do Firestore).
- **Contas ligadas:** liga a conta USC e a conta Pixlet por início de
  sessão verificado. A página inicializa as apps Firebase da USC
  (projeto `usc-site-2026`, config em `usc-config.js`) e da Pixlet
  (projeto `pixlet-333b1`, config em `pixlet-config.js`) — configs
  copiadas do código servido pelos próprios sites, identificadores
  públicos como a config C_A. Entras com o email e a palavra-passe
  dessa conta aqui dentro; a página lê o teu perfil USC
  (`profiles/{uid}` → `minecraftName`) ou Pixlet (`users/{uid}` →
  pontos e `premiumUntil`), guarda a ligação verificada em
  `users/{uid}/linkedAccounts/{usc|pixlet}` e fecha a sessão do outro
  projeto. Cada ligação mostra o selo "Ligado — verificado" e pode
  ser desligada. O avatar Minecraft vem da API Mojang só para mostrar
  (os endereços vivem em atributos `data-*` em `conta.html`, nunca no
  `app.js`). Uma ligação verificada prova a conta USC/Pixlet — não
  prova que o nome Minecraft é teu, porque a USC nunca verifica o
  Mojang; o site diz isto explicitamente.
- **Dispositivos:** lista os dispositivos registados em
  `users/{uid}/devices/{deviceId}` no Firestore — nome, última atividade
  (em tempo relativo, por exemplo "há 2 horas", com a data completa ao
  passar o rato), estado de ativação e versão do SO. Permite renomear,
  revogar (define `revoked=true`; o dispositivo deixa de conseguir
  iniciar sessão até ser des-revogado) e remover. Os dispositivos
  revogados têm um selo "Revogado" bem visível, e há uma caixa de
  procura para filtrar por nome ou identificador. Quando ainda não há
  dispositivos, mostra uma mensagem a dizer que basta entrar no C_A OS
  com a conta para o dispositivo aparecer aqui.
- **C_A Shield:** estado de segurança — se a conta tem um dispositivo
  associado, quantos dispositivos há e quantos estão revogados — mais
  uma lista de verificação: palavra-passe com pelo menos 12 caracteres,
  dispositivos associados e dispositivos revogados. A página repete a
  nota honesta: o C_A Shield protege o início de sessão, mas nenhum
  sistema é inviolável.
- **Reports da wiki (só admin):** na conta, o Miguel vê os reports
  enviados por utilizadores sobre páginas da wiki (uma consulta de
  grupo de coleções sobre `reports`, ordenada por data, 50 no máximo).
  A secção só aparece quando a sessão é do admin. Para a consulta
  funcionar, é preciso criar uma vez o índice de grupo de coleções
  «reports» no Console do Firebase — o erro da primeira consulta traz
  a ligação para o criar.
- **Terminal de administração (só admin):** a página `admin.html`
  corre os mesmos comandos de admin do terminal do sistema, com a
  sessão iniciada no browser (`admin-terminal.js`). Atribui e remove
  premium (`premium/{uid}`, só o admin pode escrever), consulta o
  premium de uma conta e lista os reports da wiki (20 no máximo).
  A página e a ligação na navegação só existem para o admin (UID do
  Miguel); os comandos nunca correm código nem comandos do sistema,
  e as regras Firestore continuam a impor quem pode escrever premium
  e ler reports.

### Wiki (wiki.html)

- **Conteúdo partilhado:** a wiki vive em `site/wiki.json` (páginas
  com `id`, `kind` — `guia` ou `erro` — `title`, `summary`, `body`,
  `updated` e `tags`) e é a mesma que o C_A OS descarrega de
  `https://caoos.netlify.app/wiki.json` e mostra no terminal (comando
  `wiki`, `wiki update` para atualizar). O ficheiro é gerado a partir
  de `cao_atrevido_os/caoatrevido_os/wiki.py` (`bundled_wiki_payload()`)
  — o SO guarda as mesmas páginas como reserva offline — por isso os
  dois lados mostram sempre o mesmo conteúdo. A página lista todas as
  páginas (com procura por título, resumo, texto e etiquetas) e mostra
  uma página de cada vez (`wiki.html?page=<id>`).
- **Só o Miguel pode adicionar páginas:** a wiki vive no repositório,
  por isso só quem tem acesso de escrita ao repositório a pode mudar.
  A página diz isto explicitamente. Não há editor público de wiki nem
  escrita de conteúdo da wiki através do site. Opção futura (não
  construída): uma coleção Firestore só de escrita do admin com um
  editor só para o admin.
- **Reports:** um utilizador com sessão iniciada pode reportar um
  problema numa página da wiki (informação errada ou desatualizada,
  instruções partidas) no formulário «Reportar problema nesta página»
  — mensagem de 10 a 1000 caracteres. O report é guardado em
  `users/{uid}/reports/{reportId}` (a própria área do utilizador),
  com `pageId`, `message`, `email` e `createdAt`, e validado pelas
  regras do Firestore (ver abaixo). Sem sessão iniciada, o formulário
  fica escondido e a página pede para entrares na conta.

## Configuração

O ficheiro `site/firebase-config.js` **é commitado** e já está no
repositório, com os mesmos valores do
`cao_atrevido_os/firebase_config.json`. Esses valores são
identificadores públicos da app web do Firebase, não são segredos — a
segurança é imposta pelo Auth e pelas regras do Firestore, não por
esconder a apiKey. É preciso que o ficheiro esteja no repositório
para o Netlify o incluir no deploy. O mesmo vale para
`site/usc-config.js` e `site/pixlet-config.js` (configs públicas da
USC e da Pixlet). Não escrevas palavras-passe nem tokens em nenhum
ficheiro do site.

## Abrir localmente

```sh
cd site
python3 -m http.server 8000
```

Depois abre `http://localhost:8000` no navegador. (Abrir o ficheiro
diretamente com `file://` não funciona, porque o JavaScript usa módulos
ES e importa a configuração como módulo.)

## Alojamento — Netlify (https://caoos.netlify.app)

O site está no Netlify, ligado ao repositório
`JeronymusAnonymus/caoatrevido_os`. O ficheiro `netlify.toml` na raiz
do repositório define tudo: **Publish directory** `site/`, sem build
command (o site não tem passo de build). Cada push para a branch
`main` faz o Netlify publicar de novo automaticamente em
https://caoos.netlify.app.

Depois de publicado, abre esse endereço e inicia sessão com a conta
Firebase para confirmar que a conta e os dispositivos aparecem.

## Regras do Firestore (rascunho, não deployado)

`firestore.rules` é apenas um rascunho: **não foi deployado**. Garante
que cada utilizador só lê/escreve os seus próprios dispositivos
(`request.auth.uid == userId`) e os seus dados de sincronização, valida
as contas ligadas (chaves permitidas, tipos, `verified` booleano, nome
Minecraft no formato da USC) e deixa os registos de premium
(`premium/{uid}`) só para escrita do admin — o Miguel, que é Premium
Plus por definição. Os reports da wiki (`users/{uid}/reports/{id}`)
só podem ser escritos pelo dono, com os campos validados
(`pageId`, `message` de 10 a 1000 caracteres, `email`, `createdAt`),
e lidos pelo dono ou pelo admin. Os pedidos de instalação remota
(`users/{uid}/pendingInstalls/{appId}`) só podem ser lidos e escritos
pelo dono, com o `appId` limitado às 19 aplicações publicadas e o
`status` a `pending` ou `failed` — sem leitura do admin, porque não
há nenhuma vista de admin para filas de instalação. Não há nenhuma
regra para tokens de ativação: esse sistema foi removido e o documento
antigo já não é usado pelo SO nem pelo site. Até as regras serem
publicadas, nada disto é imposto — incluindo os reports e os pedidos
de instalação.

## Testes do site

Os testes estáticos estão em `cao_atrevido_os/tests/test_site.py` e
cobrem: os ficheiros do site e a igualdade das configurações com os
projetos (C_A, USC, Pixlet); o CDN do Firebase por HTTPS; a ausência
de credenciais fora dos ficheiros `*-config.js`; a página pública
(hero, funcionalidades, loja, descarregar, rodapé); a página da conta
(início de sessão, dispositivos, contas ligadas, Premium); a página
da Loja; a página de Descarregar (botão e passos); o catálogo das 15
aplicações; a procura de dispositivos, o tempo relativo e o selo de
revogado; a lista de verificação do C_A Shield; as regras de premium
e contas ligadas; a wiki (JSON válido, páginas, procura, formulário de
report, vista de reports do admin) e as regras dos reports; e o
tema/responsivo do CSS.
