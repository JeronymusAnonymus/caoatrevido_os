# Instalar C_A OS — Windows e Mac

Instalador nativo (binário único, sem Python nem dependências) que:
1. **Descarrega a ISO oficial** (`iso-latest`) com progresso;
2. **Verifica o SHA-256** e compara com o digest do GitHub quando existe;
3. **Cria a pen de arranque** com segurança: só pens removíveis, nunca o
   disco do sistema, confirmação escrita `APAGAR`, e verificação por
   leitura da pen no fim (hash tem de coincidir);
4. Mostra o **guia dual boot** (backup, BitLocker, reduzir volume,
   Secure Boot, menu de arranque por marca, Mac Intel Option ⌥).

Limites honestos: binários não assinados (SmartScreen/Gatekeeper avisam;
Windows: "Mais informações → Executar mesmo assim", Mac: clique direito →
Abrir). Escrever na pen pede administrador (Windows) / password (Mac).
ISO amd64 **não arranca em Mac Apple Silicon** — só Mac Intel ou PC.
A ISO atual pode ser anterior à versão mais recente do OS; depois de
instalar, o C_A Update traz a versão nova.

## Uso
Duplo clique no binário (abre a interface no browser, 127.0.0.1), ou:
`--check`, `--list-usb`, `--verify [ficheiro]`, `--guia`, `--version`.

## Build
`./build.sh` (precisa de Bun) → `dist/` Windows/macOS arm64+x64/Linux.
Testes: `bun test`.
