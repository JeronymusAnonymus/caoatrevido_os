# Code signing policy

Free code signing provided by [SignPath.io](https://signpath.io),
certificate by [SignPath Foundation](https://signpath.org), once the
project is approved. Until then, Windows binaries are **unsigned**
and Windows SmartScreen may warn — this is explained honestly in the
download instructions, with SHA-256 checksums published for every
release so anyone can verify what they downloaded.

Only release builds produced by this project's GitHub Actions
workflows from this repository are signed, and every signed release
is manually approved by the maintainer before publication. No
self-signed certificates are used. Signing keys and tokens never
live in this repository or in chat — only in the signing service and
GitHub secrets.

## Política de assinatura de código

Assinatura gratuita via SignPath.io, certificado da SignPath
Foundation, quando o projeto for aprovado. Até lá, os binários
Windows vão **por assinar** e o SmartScreen pode avisar — explicado
honestamente nas instruções de download, com SHA-256 publicado em
cada release. Só builds de release do GitHub Actions deste repo são
assinados, com aprovação manual do mantenedor. Sem certificados
self-signed. Chaves/tokens nunca no repo nem no chat.
