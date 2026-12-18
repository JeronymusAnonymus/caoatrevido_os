# C_A Tools (Windows + macOS)

Tipo 3uTools para o C_A OS: pen de update limpo, chave USB de início
de sessão, backup/restaurar, verificar ISO, discos e recuperação.

## Windows
`C_A-Tools-Setup.exe` — instala por utilizador (sem admin para
instalar; gravar a pen pede administrador). Assinado com certificado
self-signed C_A Studios: o SmartScreen pode avisar ("Mais informações"
→ "Executar mesmo assim"). Só certificado OV/EV pago cala o aviso.
Construir: `bash tools/build-windows.sh` (Linux + `nsis`).

## macOS
`C_A-Tools-macOS.zip` — descomprime e arrasta `C_A Tools.app` para
Aplicações. Sem assinatura Apple (conta paga): no 1.º arranque,
clique direito → Abrir. Precisa de Python 3 com tkinter
(python.org). Construir: `bash tools/build-macos.sh`.

## Ferramentas
- **Pen de update**: grava a ISO (apaga a pen, confirmação escrita
  `APAGAR`, disco do sistema recusado, checksum SHA-256 verificado) +
  pedido `cao-tools-pedido.json` (versão, preservar dados ou limpo).
  Arranca o PC pela pen (F12/F8/Esc/F11, Option no Mac Intel) e corre
  `sudo cao-tools aplicar`. Nunca formata partições Windows (NTFS)
  nem Mac (APFS) automaticamente.
- **Chave USB login**: cria `.cao-usb-key` na pen + cartão de registo
  (só o SHA-256, nunca o segredo). Quem tiver a pen entra — guarda-a
  bem. Registar no C_A OS: Definições → Contas → Chave USB.
- **Backup**: pasta → `.tar.gz`, reposição sem escrever fora do destino.
- **ISO**: verificar SHA-256; ISO nova no GitHub Actions (artefacto
  `cao-os-iso`).
- **Discos**: lista só de leitura, para confirmar qual é a pen.
- **Recuperação**: `cao-recuperacao.sh` destrava updater/dpkg
  interrompido (Ctrl+Alt+F3 → `bash cao-recuperacao.sh`).
