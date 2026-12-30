# Auditoria de componentes — o que vai dentro de cada artefacto Windows

Feita a 30 dez 2026 para a candidatura SignPath Foundation
(requisito: licença OSI em todos os componentes, sem código
proprietário fechado dentro do pacote assinado). Atualizar sempre
que um build mudar de dependências. Isto é a lista declarada na
candidatura — honesta, sem esconder binários de terceiros.

## setup.exe (raiz da ISO, `iso-setup/`)

| Componente | Origem | Licença |
|---|---|---|
| Código próprio Win32 (`setup.c`, `setup.rc`, manifest) | este repo | MIT |
| Runtime mingw-w64 ligado estaticamente | mingw-w64 | domínio público / ZPL / permissiva |
| DLLs do sistema Windows (kernel32, shell32, user32…) | Windows do utilizador, não vão no ficheiro | Microsoft (sistema) |

Sem Python, sem rede, sem downloads. Metadados PE PT/EN:
CompanyName `C_A Studios`, ProductName `C_A OS`,
OriginalFilename `setup.exe`. Build determinístico no GitHub
Actions (sem timestamp PE, `SOURCE_DATE_EPOCH`).

## C_A-OS-Setup-0.1.exe (`installer/`, NSIS)

| Componente | Origem | Licença |
|---|---|---|
| Instalador NSIS + script próprio (`cao-os.nsi`) | NSIS / este repo | zlib/libpng (NSIS), MIT (script) |
| Python 3.12.7 embutido (python-build-standalone, hash SHA-256 fixo no build) | python.org / astral-sh | PSF License |
| Tkinter + Tcl/Tk | Python / Tcl core team | PSF / Tcl-Tk (permissiva) |
| Código do C_A OS (arquivo Python) | este repo | MIT |

Declarar na candidatura: o .exe embute um runtime Python/Tkinter
open source para o utilizador não ter de instalar Python.

## C_A-Tools-Setup.exe (`tools/`, NSIS)

Mesma base do anterior: NSIS (zlib/libpng), Python 3.12.7 embutido
com hash fixo (PSF), Tkinter/Tcl-Tk, código próprio MIT.
Nota: este instalador ainda não tem metadados PE completos no
script NSIS (ver `docs/smartscreen-e-assinatura.md`) — corrigir
antes de o submeter para assinatura.

## Instalar-CA-OS.ps1 + Instalar-CA-OS.bat (`instalador-sem-pen/`)

Código próprio MIT, texto simples legível. Descarrega a ISO e o
`SHA256SUMS.txt` oficiais do GitHub e verifica o hash antes de
mexer em partições. Sem binários embutidos, sem código ofuscado,
sem download-and-execute de código: o que descarrega é a ISO
(dados), conferida por SHA-256.

## ISO (`cao-os-0.1-amd64.iso`) — não é assinada pelo SignPath

A ISO arranca com shim assinado pela Microsoft + GRUB assinado
pela Debian (Secure Boot). Os pacotes Debian mantêm as suas
licenças (maioritariamente GPL/LGPL/MIT/BSD). A confiança do
download da ISO faz-se por `SHA256SUMS.txt` na Release
`iso-latest` + proveniência do workflow. O SignPath assina
artefactos Windows; não assina ISOs Linux.

## O que NÃO vai em nenhum artefacto

- Certificado self-signed (removido dos builds a 29 dez 2026).
- Tokens, chaves ou segredos (só GitHub secrets / SignPath).
- Código proprietário fechado nosso ou de terceiros.
- Ofuscação, packers ou comportamento download-and-execute.
