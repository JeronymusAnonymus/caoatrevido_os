# signing/ — acabar com os SmartScreens duvidosos (rota gratuita)

Tudo o que dá para fazer **sem** a assinatura ainda, num sítio só.
A verdade primeiro: nenhum truque de código tira o aviso azul.
Ele cai com assinatura reconhecida (SignPath Foundation, grátis
para open source) **mais** reputação acumulada em semanas de
instalações limpas. Até lá, o trabalho é: nada duvidoso, tudo
verificável, explicação honesta onde o utilizador a vê.

## Ficheiros

- `gerar-sha256sums.py` — gera `SHA256SUMS.txt` + `PROVENANCE.txt`
  (commit, workflow, ferramentas, tamanhos) para uma release.
  Uso: `python3 signing/gerar-sha256sums.py build/ --saida build/
  --versao 27.12.52 --ferramenta "mingw-w64"`.
- `verificar-download.ps1` — o utilizador confere o SHA-256 de um
  download oficial antes de abrir. Não descarrega nem executa
  nada; se o Windows bloquear o .ps1 (Mark-of-the-Web), a página
  de download traz o comando manual `Get-FileHash`.
- `signpath-artifact-configuration.xml` — configuração de
  artefacto para colar no SignPath **depois** da aprovação
  (setup.exe, instaladores NSIS, Instalar-CA-OS.ps1). Sem tokens.
- `componentes-auditoria.md` — o que vai dentro de cada .exe e
  com que licença (requisito da candidatura).

Política pública: `../CODE-SIGNING-POLICY.md`.
Estado e auditoria completa: `../docs/smartscreen-e-assinatura.md`.

## Builds determinísticos (regras)

- `setup.exe`: mingw-w64 no GitHub Actions, sem timestamp PE
  (`--no-insert-timestamp`), `SOURCE_DATE_EPOCH` fixo, sem
  caminhos locais, metadados PE PT/EN consistentes
  (CompanyName `C_A Studios` em todos os .exe).
- Instaladores NSIS: dependências com versão e SHA-256 fixos no
  script de build; `.sha256` publicado ao lado de cada .exe.
- Nada de self-signed, packers ou ofuscação: parece duvidoso ao
  SmartScreen/antivírus e não compra reputação nenhuma.
- A mesma identidade de assinatura em todas as versões, quando
  houver assinatura, para a reputação somar entre releases.

## Mark-of-the-Web e scripts (honesto)

Ficheiros descarregados da Internet trazem a marca
Mark-of-the-Web: é ela que faz o SmartScreen perguntar e o
PowerShell recusar .ps1 não assinados em `RemoteSigned`. Hoje o
instalador sem pen usa `-ExecutionPolicy Bypass` limitado a esse
ficheiro local e documentado — funciona, mas é um padrão que os
antivírus olham de lado. A correção a sério é assinar o
`Instalar-CA-OS.ps1` no SignPath (está na configuração de
artefacto); depois disso o Bypass sai. Nunca pedimos para
desligar SmartScreen/antivírus nem para desbloquear ficheiros de
origem desconhecida.
