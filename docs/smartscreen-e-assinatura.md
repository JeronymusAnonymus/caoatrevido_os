# SmartScreen e assinatura — acabar com os avisos duvidosos (honesto)

Pedido do Miguel (29 dez 2026, repetido na lista de 30 dez):
«Acabar com SmartScreens duvidosos».
A verdade: **não há truque no código que tire o aviso**. O aviso
só cai com assinatura reconhecida + reputação (semanas, centenas
de instalações limpas) — nem EV salta o SmartScreen desde 2024.
Rota escolhida pelo Miguel: **grátis** — SignPath Foundation
(open source). Sem certificado pago, sem self-signed a fingir.

## Auditoria de 30 dez 2026 — o que dispara o aviso hoje

| Artefacto | Estado | Porque avisa |
|---|---|---|
| `setup.exe` (raiz da ISO) | Metadados PE PT/EN completos, build determinístico no Actions, SHA256SUMS, explicação PT/EN na janela e no README-SETUP | Por assinar; reputação zero a cada build novo |
| Instalador sem pen (.bat + .ps1) | Descarrega ISO oficial e verifica SHA-256 antes de mexer em partições; sem código ofuscado | Scripts descarregados têm Mark-of-the-Web; `.ps1` não assinado exige `-ExecutionPolicy Bypass` (limitado a esse ficheiro, documentado) — padrão olhado de lado por antivírus |
| `instalar-ca-os.bat` (instalador leve) | Descarrega ISO + SHA256SUMS oficiais, verifica hash, não grava pen nem apaga discos | .bat descarregado da Internet (Mark-of-the-Web) |
| `C_A-OS-Setup-0.1.exe` (NSIS) | Metadados PE completos, Python embutido com hash fixo, `.sha256` ao lado | Por assinar |
| `C_A-Tools-Setup.exe` (NSIS) | `.sha256` ao lado, sem self-signed | Por assinar **e** sem metadados PE completos no script NSIS — corrigir antes de assinar |
| `autorun.inf` (raiz da ISO) | Tinha `open=setup.exe`/`action=` | Padrão de autorun que tenta arrancar um .exe: duvidoso para antivírus e ignorado pelo Windows moderno. **Removido a 30 dez** — fica só o nome da unidade |
| Página de download | Dizia «não assinado, o Windows avisa» numa linha | Sem secção de confiança: editor, links oficiais, conferir SHA-256 passo a passo, o que a assinatura vai mudar. **Secção preparada a 30 dez** |
| Repo `caoatrevido_os` | Política de assinatura publicada, mas **sem ficheiro LICENSE** | Sem licença OSI não há candidatura SignPath para o C_A OS. **LICENSE MIT preparada a 30 dez** (decisão do Miguel ao publicar) |

## O que ficou feito/preparado (grátis)

1. **Metadados PE consistentes** em todos os .exe principais
   (CompanyName `C_A Studios`, ProductName, FileDescription,
   versão, copyright, OriginalFilename), PT/EN no `setup.exe`.
2. **Sem certificado self-signed** (removido a 29 dez): parece
   duvidoso e não cala o SmartScreen.
3. **SHA256SUMS + proveniência**: `signing/gerar-sha256sums.py`
   gera `SHA256SUMS.txt` e `PROVENANCE.txt` (commit, workflow,
   ferramentas); `signing/verificar-download.ps1` deixa o
   utilizador conferir antes de abrir.
4. **Builds determinísticos**: sem timestamp PE,
   `SOURCE_DATE_EPOCH`, dependências com hash fixo, builds no
   GitHub Actions a partir do fonte público (requisito SignPath).
5. **Nada duvidoso**: autorun sem arranque automático, sem
   packers/ofuscação, sem download-and-execute de código (o que
   se descarrega é a ISO, conferida por SHA-256).
6. **Pacote SignPath completo**: `LICENSE` (MIT),
   `CODE-SIGNING-POLICY.md` (artefactos, papéis, aprovação manual,
   MFA, PT/EN), `signing/componentes-auditoria.md` (o que vai
   dentro de cada .exe e licenças) e
   `signing/signpath-artifact-configuration.xml` (setup.exe,
   instaladores NSIS e o .ps1 — assinar o .ps1 tira o Bypass).
7. **Explicação ao utilizador** onde ele a vê: janela do
   `setup.exe`, `README-SETUP.txt`, README do Launcher e secção
   de confiança na página de download — só do link oficial,
   conferir SHA-256, e só depois «Mais informações → Executar
   mesmo assim». Nunca ensinar a ignorar avisos de outra origem,
   nunca pedir para desligar SmartScreen/antivírus.

## O que falta e só o Miguel pode fazer

1. Confirmar MFA no GitHub (e ligar no SignPath ao criar conta).
2. Submeter as candidaturas SignPath (Launcher primeiro — MIT já
   publicado lá; C_A OS depois desta LICENSE publicada), com os
   textos pré-preenchidos entregues em .txt.
3. Após aprovação: colar o workflow de assinatura (.txt) e
   aprovar manualmente cada release assinada. Secrets só no
   GitHub, nunca no chat/repo.
4. Manter sempre a mesma assinatura entre versões.

Risco honesto: projetos novos/pequenos podem ser recusados ou
demorar; mesmo assinado, o aviso continua até haver reputação.
Assinar não torna nada inviolável.

## Texto para acompanhar o link de download (PT/EN)

PT: «O Windows pode mostrar um aviso azul do SmartScreen porque o
C_A OS/Launcher ainda não tem assinatura digital reconhecida — é
normal em programas novos. Só descarrega do link oficial, confere
o SHA-256, e depois: Mais informações → Executar mesmo assim.»

EN: "Windows may show a blue SmartScreen warning because C_A
OS/Launcher does not yet have a recognized digital signature —
that is normal for new programs. Only download from the official
link, check the SHA-256, then: More info -> Run anyway."
