# C_A OS — website

O site do C_A OS: apresentação pública, conta, dispositivos, loja de
aplicações e estado de segurança. É uma página estática, sem passo de
build e sem npm: HTML + CSS + JavaScript, com o Firebase Web SDK v10+
carregado por CDN (Auth + Firestore apenas), no mesmo projeto Firebase
do `firebase_config.json`.

O site nunca mostra palavras-passe. A conta, os dispositivos e o
C_A Shield ficam atrás do início de sessão Firebase com email e
palavra-passe (mínimo de 12 caracteres, como no SO). Não há sistema
de tokens de ativação: a ativação é por dispositivo, no C_A Shield
(ver abaixo).

## O que faz

### Página pública (sem início de sessão)

- **Apresentação:** o que é o C_A OS — uma simulação de ambiente de
  trabalho em Python (Tkinter) da C_A Studios — com cartões de
  funcionalidades (ambiente em janela, primeira execução, C_A Shield,
  Loja de aplicações, sincronização na nuvem, terminal e comandos).
- **Loja de aplicações:** as 15 aplicações publicadas no repositório
  `JeronymusAnonymus/ca-os-appstore` — `codepode`, `calculator`,
  `games`, `calendar`, `tasks`, `timer`, `stopwatch`, `converter`,
  `colors`, `text_stats`, `random`, `system`, `images`, `pomodoro` e
  `paixel` — cada uma com descrição e o comando para instalar dentro
  do C_A OS (`appstore install <id>`), mais a ligação à pasta da
  aplicação no repositório. A lista está em `app.js` (`STORE_APPS`);
  os endereços do repositório vivem no atributo `data-repo` das
  grelhas em `index.html`, para o `app.js` só carregar scripts do CDN
  do Firebase (ver `tests/test_site.py` e o `security_audit`).
- **Descarregar:** requisitos (Python 3.9 ou superior, Pillow,
  cryptography), os passos de instalação e o comando
  `python main.py`, com ligação ao README do repositório.
- **C_A Shield:** uma explicação curta da segurança por dispositivo,
  com linguagem honesta — nenhum sistema é inviolável — e ligação ao
  `SECURITY.md` do repositório.

### Depois do início de sessão

- **Conta:** mostra email, UID, data de criação da conta e último início
  de sessão (dos metadados do utilizador Auth). Permite mudar a
  palavra-passe (com re-autenticação: pede a palavra-passe atual) e sair.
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
- **Aplicações:** a mesma Loja de 15 aplicações da página pública, num
  separador próprio depois do início de sessão.
- **C_A Shield:** estado de segurança — se a conta tem um dispositivo
  associado, quantos dispositivos há e quantos estão revogados — mais
  uma lista de verificação: palavra-passe com pelo menos 12 caracteres,
  dispositivos associados e dispositivos revogados. A página repete a
  nota honesta: o C_A Shield protege o início de sessão, mas nenhum
  sistema é inviolável.

## Configuração

O ficheiro `site/firebase-config.js` **é commitado** e já está no
repositório, com os mesmos valores do `firebase_config.json` da raiz.
Esses valores são identificadores públicos da app web do Firebase, não
são segredos — a segurança é imposta pelo Auth e pelas regras do
Firestore, não por esconder a apiKey. É preciso que o ficheiro esteja
no repositório para o Netlify o incluir no deploy. Não escrevas
palavras-passe nem tokens em nenhum ficheiro do site.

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
(`request.auth.uid == userId`) e os seus dados de sincronização.
Não há nenhuma regra para tokens de ativação: esse sistema foi
removido e o documento antigo já não é usado pelo SO nem pelo site.

## Testes do site

Os testes estáticos estão em `tests/test_site.py` e cobrem: os
ficheiros do site e a igualdade da configuração com o
`firebase_config.json`; o CDN do Firebase por HTTPS; a ausência de
credenciais fora do `firebase-config.js`; a página pública (hero,
funcionalidades, loja, descarregar, rodapé); o catálogo das 15
aplicações; a procura de dispositivos, o tempo relativo e o selo de
revogado; a lista de verificação do C_A Shield; e o tema/responsivo
do CSS.
