# C_A Shield — website

O site do C_A OS: conta, dispositivos e estado de segurança. É uma página
estática, sem passo de build e sem npm: HTML + CSS + JavaScript, com o
Firebase Web SDK v10+ carregado por CDN (Auth + Firestore apenas), no
mesmo projeto Firebase do `firebase_config.json`.

O site nunca mostra palavras-passe. Tudo fica atrás do início de
sessão Firebase com email e palavra-passe (mínimo de 12 caracteres,
como no SO). Não há sistema de tokens de ativação: a ativação é
por dispositivo, no C_A Shield (ver abaixo).

## O que faz

- **Conta:** mostra email, UID, data de criação da conta e último início
  de sessão (dos metadados do utilizador Auth). Permite mudar a
  palavra-passe (com re-autenticação: pede a palavra-passe atual) e sair.
- **Dispositivos:** lista os dispositivos registados em
  `users/{uid}/devices/{deviceId}` no Firestore — nome, última atividade,
  estado de ativação e versão do SO. Permite renomear, revogar (define
  `revoked=true`; o dispositivo deixa de conseguir iniciar sessão até ser
  des-revogado) e remover. Quando ainda não há dispositivos, mostra uma
  mensagem a dizer que basta entrar no C_A OS com a conta para o
  dispositivo aparecer aqui.
- **C_A Shield:** estado de segurança — se a conta tem um dispositivo
  associado, quantos dispositivos há e quantos estão revogados.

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
