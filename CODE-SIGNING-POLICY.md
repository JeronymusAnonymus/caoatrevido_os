# Code signing policy / Política de assinatura de código

Free code signing provided by [SignPath.io](https://signpath.io),
certificate by [SignPath Foundation](https://signpath.org), once the
project is approved. Until approval, Windows binaries from this
project are **unsigned** and Windows SmartScreen may show a warning.
That is stated honestly on the download page, with SHA-256
checksums published for every release so anyone can verify what
they downloaded before running it.

Assinatura de código gratuita via [SignPath.io](https://signpath.io),
certificado da [SignPath Foundation](https://signpath.org), quando o
projeto for aprovado. Até lá, os binários Windows deste projeto vão
**por assinar** e o SmartScreen pode mostrar um aviso. Isso é dito
honestamente na página de download, com SHA-256 publicado em cada
release para qualquer pessoa conferir o que descarregou antes de
executar.

## What gets signed / O que é assinado

Only release artifacts built by this project's GitHub Actions
workflows from this public repository, for example:

- `setup.exe` (ISO root, dual-boot preparation entry point)
- `C_A-OS-Setup-*.exe` and `C_A-Tools-Setup.exe` (NSIS installers)
- `Instalar-CA-OS.ps1` (no-USB-stick installer script)

Nothing built on a personal machine, nothing from a fork, and no
third-party binary re-signed as ours is ever published as a signed
C_A OS release.

Só artefactos de release construídos pelos workflows GitHub Actions
deste repositório público. Nada construído num PC pessoal, nada de
forks, nenhum binário de terceiros re-assinado como nosso.

## Roles and approval / Papéis e aprovação

- **Maintainer / mantenedor:** the repository owner
  (JeronymusAnonymus, C_A Studios). Only the maintainer approves a
  signing request, manually, per release.
- **Approver:** same maintainer, with multi-factor authentication
  (MFA) enabled on GitHub and on SignPath.
- No other person or automation can approve signing. AutoBuild and
  other automations never sign and never approve.

Só o mantenedor aprova cada pedido de assinatura, manualmente, com
MFA ligado no GitHub e no SignPath. Nenhuma automação assina ou
aprova.

## Rules we keep / Regras que mantemos

- No self-signed certificates, ever. A self-signed certificate
  looks dubious and does not silence SmartScreen.
- Signing keys and tokens never live in this repository, in the
  app/site, or in chat — only in the signing service and in GitHub
  secrets.
- The same signing identity is kept across versions so SmartScreen
  reputation can accumulate instead of restarting at zero.
- Every release publishes `SHA256SUMS` next to the downloads, plus
  build provenance (source commit, workflow run, compiler) — see
  `signing/`.
- We never ask users to disable SmartScreen or their antivirus.
  The honest instruction is: download only from the official link,
  verify the SHA-256, and only then use
  "More info → Run anyway" / «Mais informações → Executar mesmo
  assim» if Windows still warns.
- Signing does not make software inviolable and does not remove
  the warning on day one: reputation builds over weeks of clean
  installs. We say so plainly instead of promising "no warning".

- Sem certificados self-signed, nunca.
- Chaves e tokens nunca no repositório, na app/site nem no chat —
  só no serviço de assinatura e nos secrets do GitHub.
- A mesma identidade de assinatura entre versões, para a reputação
  do SmartScreen acumular em vez de recomeçar do zero.
- Cada release publica `SHA256SUMS` ao lado dos downloads e a
  proveniência do build (commit, workflow, compilador) — ver
  `signing/`.
- Nunca pedimos para desligar o SmartScreen ou o antivírus. A
  instrução honesta é: só do link oficial, conferir o SHA-256, e
  só depois «Mais informações → Executar mesmo assim» se o Windows
  ainda avisar.
- Assinar não torna nada inviolável nem tira o aviso no primeiro
  dia: a reputação constrói-se em semanas de instalações limpas.

## Licence / Licença

This project is open source under the MIT licence (`LICENSE`).
Third-party components keep their own licences; the audited list
is in `signing/componentes-auditoria.md`.

Este projeto é open source com licença MIT (`LICENSE`). Os
componentes de terceiros mantêm as suas licenças; a lista auditada
está em `signing/componentes-auditoria.md`.

## Official downloads / Downloads oficiais

- Site: https://jeronymusanonymus.github.io/caoatrevido_os/descarregar.html
- Releases: https://github.com/JeronymusAnonymus/caoatrevido_os/releases
- Publisher name shown in Windows file properties:
  **C_A Studios** / Editor nas Propriedades do Windows:
  **C_A Studios**. After SignPath approval the verified publisher
  in the UAC/SmartScreen prompt becomes **SignPath Foundation**.

Anything offered under the C_A OS name from another site is not an
official download. / Qualquer coisa com o nome C_A OS vinda de
outro site não é um download oficial.
