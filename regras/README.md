# Regras Firebase — integração Muse ↔ Firestore/RTDB

Pedido do Miguel (29–30 dez 2026): *"Integração de acesso do Muse à
aplicação das rules Firestore e RDTB"*. A resposta segura **não** é a
Muse guardar uma chave de admin do Firebase: quem tem essa chave
controla o projeto, e nenhuma chave dessas vive num chat, no repo ou
numa página pública. A integração é este fluxo:

1. **A Muse prepara** as regras no repo (fonte de verdade), valida
   (`validar_regras.py` + testes) e atualiza o manifest.
2. **A Muse pode disparar** o workflow em modo *validar* (dry-run,
   não publica nada) e ler as anotações públicas de erro.
3. **O Miguel aprova publicar**: corre o workflow em modo *publicar*
   e aprova no environment `firebase-rules` do GitHub. A chave é uma
   conta de serviço guardada **só como secret do GitHub**, criada e
   revogável pelo Miguel — a Muse nunca a vê.
4. **O workflow publica** Firestore + RTDB e **verifica ao vivo**
   (`verificar_publicado.py`: hash das regras live == hash do repo).
5. Verde + `IGUAL ✓` nos dois = publicado. Depois atualiza-se o
   manifest (`published` = `repo`). Vermelho = a anotação nomeia a
   permissão em falta; a rota manual em partes continua válida.

Nunca: tokens/passwords no repo/site/chat, backdoor, contornar
2FA/Shield, pedir ao Miguel que envie valores de secrets. O canal
privado Muse continua só com gate admin nas regras
(`isOwner(userId) && isAdmin()`), sem sessão admin da Muse.

## Fonte de verdade e estado

| Regras | Ficheiro | Repo | Publicado (Console) |
|---|---|---|---|
| Firestore | `site/firestore.rules` | 1496 linhas (30 dez, +profileLinks/controlo/admin) | 1435 linhas, coladas pelo Miguel a 29 dez |
| Realtime Database | `site/realtime-database.rules.json` | 271 linhas (30 dez, correção `publicStats`) | 265 linhas, 23 dez |

`site/regras-manifest.json` regista repo **e** publicado (linhas,
caracteres, SHA-256, rótulo de versão, o que substitui, links da
Console, ordem segura, estado da automação). O painel admin
(`site/admin.html`, só conta admin com sessão — visibilidade ligada
no `onAuthStateChanged`) mostra repo vs publicado dos dois, copia em
partes de ~9 500 caracteres, compara com texto colado da Console e
liga para a Console/Actions.

**Ordem segura código vs regras:** regras que só acrescentam
permissões/coleções → publicar regras primeiro; regras que apertam →
código compatível primeiro, regras depois. As 1496/271 são
acréscimo/correção: qualquer ordem serve, nada parte entretanto.

## Validar e dividir (sem rede, sem credenciais)

```bash
python3 regras/validar_regras.py --manifest   # sintaxe/armadilhas + repo vs publicado
python3 regras/dividir_regras.py --verificar  # partes ≤9 500 chars reconstroem o original
python3 regras/test_validar_regras.py         # testes (bons e maus)
```

Armadilhas verificadas: `if`/`var`/`const` dentro de `function`
Firestore; escrita aberta (`allow … if true`); método fora da
allowlist de cada linguagem (SDK cliente não existe nas regras;
RTDB não tem `numChildren()`); RTDB `matches()` só com regex
literal `/.../` (padrão com variável → `beginsWith`/`endsWith`);
RTDB `hasChildren([...])` + `"$other": {".validate": false}` exige
nó explícito por campo — foi este o bug `publicStats` (`versao`/`mes`
sem nó eram rejeitados pelo `$other`), corrigido nas 271 linhas;
`match` com wildcard a ocupar o segmento todo e `{x=**}` só no fim;
caminhos de documento com nº par de segmentos depois de `documents/`;
canal Muse sem gate admin; RTDB com raiz aberta ou JSON inválido.
Aviso (não erro): `hasChildren` sem `$other` fechado
(`reports`/`hackWarnings`) — forma não fechada, campos extra passam;
fechar exige confirmar o que os clientes enviam.

## Publicar

1. **Automático (a provar)**: seguir `site/firebase-rules-workflow.txt`
   (v2, 30 dez) — conta de serviço com 3 roles de privilégio mínimo
   (`roles/firebaserules.admin`, `roles/firebasedatabase.admin`,
   `roles/serviceusage.serviceUsageConsumer` — esta última porque o
   Firebase CLI pergunta à Service Usage API, `serviceusage.services.get`,
   antes de chegar às regras), chave só como secret
   `FIREBASE_SERVICE_ACCOUNT`, workflow colado pelo Miguel em
   `.github/workflows/firebase-rules.yml`, environment
   `firebase-rules` com o Miguel como revisor obrigatório.
2. **Manual (oficial até a automação provar)**: painel admin ou
   `dividir_regras.py` → partes de ~9 500 caracteres → colar por
   ordem na Firebase Console (apagar o editor antes da parte 1,
   publicar só depois da última) → atualizar o manifest.

## Porque falhou a corrida #4 (29 dez 2026, 17:15)

Evidência pública: o workflow v1 no repo não validava, não tinha
aprovação, não anotava o erro nem verificava o resultado — a causa
exata ficou nos logs que só o Miguel vê. Causa provável (não
confirmada): permissão em falta na conta de serviço, nomeadamente o
pré-check do CLI à Service Usage API (`serviceusage.services.get`),
que as roles só-de-regras podem não cobrir. A v2 corrige as quatro
falhas: validação, dry-run por omissão, anotação `::error::` com a
permissão exata em falta, e verificação do hash ao vivo. Se a v2
falhar, a anotação diz exatamente o que falta — sem subir para Owner.

## Limites honestos

- **Automação não provada** até uma corrida verde publicar **e**
  verificar ao vivo. Até lá, não dizer "publica sozinho".
- O manifest é um registo do que foi publicado; publicar na Console
  sem atualizar o manifest mostra "diferente" no painel (é o objetivo).
- O validador apanha armadilhas conhecidas; não substitui o
  compilador/simulador da Firebase Console nem um teste real na app.
- `roles/firebasedatabase.admin` também dá acesso aos dados RTDB —
  é a role mais pequena que publica regras RTDB; revogar = apagar
  chave/conta + secret (passos no guia).
