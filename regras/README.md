# Regras Firebase — integração segura (Batch E, 29 dez 2026)

Pedido do Miguel: *"Integração de acesso do Muse à aplicação das
rules Firestore e RTDB"*. A resposta segura **não** é a Muse guardar
uma chave de admin do Firebase: quem tem essa chave controla o
projeto, e nenhuma chave dessas deve viver num chat, no repo ou numa
página pública. A ponte segura é: **repo como fonte de verdade +
validação automática + GitHub Actions com a chave guardada só como
secret do GitHub, criada e revogável pelo Miguel**.

## Fonte de verdade

| Regras | Ficheiro | Publicado |
|---|---|---|
| Firestore | `site/firestore.rules` | Publicado: 1435 linhas coladas pelo Miguel a 29 dez 2026. Repo: 1472 (Batch C `profileLinks`, ainda por colar) — painel mostra DIFERENTE até publicar |
| Realtime Database | `site/realtime-database.rules.json` | 265 linhas (com `publicStats`), 23 dez 2026 |

`site/regras-manifest.json` regista linhas + SHA-256 do publicado.
O painel admin (`site/admin.html`, só conta admin com sessão) mostra
versão/hash do repo vs manifest, copia em partes seguras para o
telemóvel, compara com texto colado da Console e liga para a
Firebase Console.

## Validar antes de publicar

```bash
python3 regras/validar_regras.py            # sintaxe/armadilhas
python3 regras/validar_regras.py --manifest # + repo == publicado registado
```

Armadilhas verificadas: `if` dentro de `function` (proibido nas
regras Firestore — usa `&&`/`||`/`?:`; `let` é válido, `var`/`const`
não), chavetas desbalanceadas, escrita aberta (`allow … if true`),
canal Muse sem gate admin, RTDB com raiz aberta ou JSON inválido.

## Publicar

1. **À mão (hoje)**: painel admin → copiar (inteiro ou em partes de
   ~300 linhas) → colar na Firebase Console → Publicar → atualizar
   `site/regras-manifest.json` (linhas, hash, data).
2. **Automático (quando o Miguel quiser)**: seguir
   `site/firebase-rules-workflow.txt` — criar conta de serviço com
   privilégio mínimo (só regras), guardar a chave **só** como secret
   `FIREBASE_SERVICE_ACCOUNT` no GitHub, colar o workflow em
   `.github/workflows/firebase-rules.yml`. A Muse não vê nem guarda
   a chave; revogar = apagar a chave/conta + o secret.

## Limites honestos

- Sem o workflow colado e o secret criado pelo Miguel, nada publica
  sozinho — e é de propósito.
- O manifest é um registo manual do que foi publicado; se alguém
  publicar na Console sem atualizar o manifest, o painel mostra
  "diferente" (é esse o objetivo).
- O validador apanha armadilhas conhecidas, não substitui o
  simulador/compilador da Firebase Console.
