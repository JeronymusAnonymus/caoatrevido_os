# C_A Shield — website

O site do C_A OS: conta, dispositivos e estado de segurança. É uma página
estática, sem passo de build e sem npm: HTML + CSS + JavaScript, com o
Firebase Web SDK v10+ carregado por CDN (Auth + Firestore apenas), no
mesmo projeto Firebase do `firebase_config.json`.

O site nunca mostra tokens, palavras-passe nem os 12 tokens de ativação.
Tudo fica atrás do início de sessão Firebase com email e palavra-passe
(mínimo de 12 caracteres, como no SO).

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

## Configurar (uma vez)

1. Copia o modelo para o ficheiro local (gitignored, nunca é commitado):

   ```sh
   cp site/firebase-config.example.js site/firebase-config.js
   ```

2. Abre `firebase_config.json` na raiz do repositório e copia os valores
   para `site/firebase-config.js`: `apiKey`, `authDomain`, `projectId`,
   `storageBucket`, `messagingSenderId` e `appId`. Não escrevas a apiKey
   noutro ficheiro do site.

## Abrir localmente

```sh
cd site
python3 -m http.server 8000
```

Depois abre `http://localhost:8000` no navegador. (Abrir o ficheiro
diretamente com `file://` não funciona, porque o JavaScript usa módulos
ES e importa a configuração como módulo.)

## Alojamento gratuito (opcional, não feito)

Podes alojar a pasta `site/` num serviço estático gratuito, por exemplo
Firebase Hosting, Netlify ou GitHub Pages. Nada disto foi feito nem
deployado neste trabalho: se quiseres publicar, é um passo manual teu.
O `site/firebase-config.js` local tem de ser copiado para o alojamento
junto com os outros ficheiros.

## Regras do Firestore (rascunho, não deployado)

`firestore.rules` é apenas um rascunho: **não foi deployado**. Garante
que cada utilizador só lê/escreve os seus próprios dispositivos
(`request.auth.uid == userId`) e que os tokens de ativação em
`systemConfig/accessKeys` só podem ser lidos pelo operador. Atenção:
deployar este rascunho como está quebraria a ativação atual, porque o
SO ainda lê os 12 tokens como qualquer utilizador autenticado — faz
parte da migração de armazenamento de tokens descrita em `SECURITY.md`.
