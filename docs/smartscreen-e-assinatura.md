# SmartScreen e assinatura — acabar com os avisos duvidosos (honesto)

Pedido do Miguel (29 dez 2026): «Acabar com SmartScreens duvidosos».
A verdade: **não há truque no código que tire o aviso**. O que dá
para fazer grátis, já, está feito/preparado abaixo. O aviso só cai
com assinatura reconhecida + reputação (semanas, centenas de
instalações limpas) — nem EV salta o SmartScreen desde 2024.

## O que já está feito (grátis)

1. **Metadados PE consistentes em todos os .exe Windows**
   (CompanyName `C_A Studios`, ProductName, FileDescription, versão,
   copyright, OriginalFilename): Launcher (build), `setup.exe` da
   ISO (`iso-setup/setup.rc`, PT+EN), instalador NSIS do OS
   (`installer/cao-os.nsi`). Nomes consistentes, sem `.exe` anónimos.
2. **Sem certificado self-signed.** Removido dos builds
   (`installer/build-installer.sh`, `tools/build-windows.sh`): um
   self-signed parece duvidoso nas Propriedades e não cala o
   SmartScreen — pior que por assinar e dito honestamente. A chave
   antiga nunca entra no repo.
3. **SHA256SUMS publicados**: ISO (`SHA256SUMS.txt` na Release
   `iso-latest`), `setup.exe` (`SHA256SUMS-setup.txt` no build),
   instaladores geram o seu `.sha256`. Quem descarrega pode conferir:
   PowerShell `Get-FileHash .\ficheiro.exe` e comparar.
4. **Builds determinísticos onde dá**: `setup.exe` sem timestamp PE
   (`--no-insert-timestamp`, `SOURCE_DATE_EPOCH`), versões de
   dependências fixas com hash nos instaladores, builds no GitHub
   Actions a partir do fonte público (requisito SignPath).
5. **Explicação ao utilizador** onde ele a vê: janela do `setup.exe`,
   `README-SETUP.txt` na raiz da ISO, README do Launcher — PT/EN:
   porque avisa, só continuar do link oficial com SHA-256 conferido,
   «Mais informações → Executar mesmo assim». Nunca ensinar a ignorar
   avisos de ficheiros de outra origem.

## Rota gratuita: SignPath Foundation (open source)

- Launcher: licença **MIT já publicada** (e93c5b3), repo público,
  releases pelo Actions, política em `CODE-SIGNING-POLICY.md` do
  repo C_A-Launcher. Falta: MFA do Miguel no GitHub/SignPath,
  auditoria de componentes do .exe (Python/Tkinter embutidos são
  open source; declarar na candidatura), submeter a candidatura
  (rascunho pronto) e, após aprovação, workflow de assinatura com
  aprovação manual de cada release. Secrets só no GitHub.
- C_A OS / setup.exe: mesma rota quando o projeto tiver licença OSI
  no repo e página de download com a política. Até lá, por assinar
  e explicado.
- Risco honesto: projetos novos/pequenos podem ser recusados ou
  demorar; mesmo assinado, o aviso continua até haver reputação.
  Manter **sempre a mesma assinatura** entre versões para a
  reputação acumular (sem assinatura, cada versão recomeça do zero).

## O que NÃO fazemos

- Self-signed a fingir de editor verificado.
- Pedir para desligar o SmartScreen/antivírus.
- Prometer «sem aviso» antes de assinatura + reputação provadas.
- Certificado pago OV/EV ou Azure Artifact Signing agora (custo /
  indivíduo em PT não elegível) — só se o Miguel decidir um dia.

## Texto para acompanhar o link de download (PT/EN)

PT: «O Windows pode mostrar um aviso azul do SmartScreen porque o
C_A OS/Launcher ainda não tem assinatura digital reconhecida — é
normal em programas novos. Só descarrega do link oficial, confere o
SHA-256, e depois: Mais informações → Executar mesmo assim.»

EN: "Windows may show a blue SmartScreen warning because C_A
OS/Launcher does not yet have a recognized digital signature — that
is normal for new programs. Only download from the official link,
check the SHA-256, then: More info -> Run anyway."
