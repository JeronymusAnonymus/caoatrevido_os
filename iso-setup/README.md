# setup.exe da ISO (preparação dual-boot)

Pedido do Miguel (29 dez 2026, lista fotografada): «ISO vem com
setup.exe (para preparação dual boot)». Truly useful, não brinquedo:
quem monta a ISO no Windows encontra `setup.exe` + `autorun.inf` +
`README-SETUP.txt` na raiz, em PT/EN, com avisos reais.

## O que faz / não faz

- `setup.c` — Win32 puro (sem Python, sem rede, sem progresso a
  fingir). Janela PT/EN (idioma do Windows + botão), caixa de cópia
  de segurança obrigatória antes de «Preparar», e abre o preparador
  oficial `C_A-OS-Setup/Instalar-CA-OS.ps1` (protótipo sem-pen 0.1)
  em Verificar / Preparar / Desfazer.
- Quem mexe em partições é o `.ps1`, com as regras duras dele:
  preflight UEFI/GPT/ESP/espaço/WinRE, **recusa BitLocker**, cópia
  BCD + ponto de restauro, encolhe o C: só com `Resize-Partition`,
  partição `CAO-INSTALL`, arranque UEFI de uma só vez (Windows
  continua defeito), Desfazer registado/verificado.
- `-FonteLocal <raiz-da-ISO>`: usa `live/` + `EFI/debian/` desta ISO
  montada em vez de descarregar ~1,5 GB outra vez. Valida presença,
  squashfs < 4 GiB e confere hashes cópia a cópia. A integridade da
  ISO confere-se pelo SHA-256 oficial antes de montar (README).
- `autorun.inf` honesto: o Windows moderno não corre autorun
  sozinho; só dá nome/ícone e sugere o setup. A pessoa abre-o.

## Build

`./build-setup.sh [saida]` — mingw-w64, metadados PE completos
(CompanyName C_A Studios, ProductName C_A OS, versão, copyright,
PT+EN), manifest administrador + Windows 10/11, build sem timestamp
PE, `SHA256SUMS-setup.txt` gerado, verificação MZ+metadados.

A ISO (`os-image/build.sh`) compila-o no build (instala mingw no
runner se faltar) e põe na raiz da ISO: `setup.exe`, `autorun.inf`,
`README-SETUP.txt`, `C_A-OS-Setup/Instalar-CA-OS.ps1|.bat`. Se não
conseguir compilar, o build da ISO **falha visivelmente** (opt-out
explícito `CAO_ISO_SEM_SETUP=1`) — nunca uma ISO silenciosamente sem
setup. Não toca na cadeia Secure Boot (shim/GRUB assinados) nem no
El Torito: são só ficheiros na raiz do ISO9660.

O binário `setup.exe` **não vai commitado** (push de binários não é
a rota; e binário no git envelhece). Nasce em cada build da ISO a
partir deste fonte — é também o que o SignPath exige (build
verificável no Actions).

## SmartScreen

Por assinar até SignPath aprovar + reputação acumular: o aviso azul
pode aparecer e é explicado na janela e no README. **Sem certificado
self-signed** (removido dos builds: parece duvidoso e não cala o
aviso). Ver `docs/smartscreen-e-assinatura.md`.

## Estado honesto

- Fonte + receita na ISO: feito. Compilação real: no próximo build
  da ISO (trigger do Miguel/Muse) ou local com mingw instalado.
- Nunca corrido num Windows real: primeiro VM/PC sacrificável,
  nunca clínica/amigo. Verificar → Preparar → reiniciar → instalar
  → Desfazer é o teste que falta.
