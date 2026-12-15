# Instalador Windows do C_A OS (.exe)

Instalador a sério para Windows, feito com NSIS: um único
`C_A-OS-Setup-0.1.exe` que instala o C_A OS **só para o utilizador
atual** (sem permissões de administrador), com atalhos no ambiente de
trabalho e no menu Iniciar e desinstalador próprio.

Traz tudo incluído — quem instala **não precisa de Python, pip nem
git**: o instalador inclui o Python 3.12.7 para Windows (build
python-build-standalone da Astral, escolhida porque o Python
"embeddable" oficial do python.org não traz o tkinter de que o
ambiente de trabalho precisa) e as dependências Pillow e cryptography
(wheels oficiais win_amd64).

- Instala em `%LOCALAPPDATA%\C_A OS` (pasta do utilizador, gravável —
  é onde ficam também os dados locais do sistema).
- Interface do instalador em português.
- Desinstalar apaga o programa mas **mantém os dados locais**
  (`app\data`) e avisa onde ficaram.
- Atualizar = correr o instalador novo por cima; os dados ficam.

## Construir (em Linux)

```bash
sudo apt install nsis   # só uma vez
cd installer
./build-installer.sh
# -> installer/build/C_A-OS-Setup-0.1.exe
```

O script descarrega o Python fixo (versão + SHA-256 verificados) e as
wheels, monta o payload e compila com `makensis`. A pasta `build/`
está no `.gitignore`: **o .exe nunca se commita** (binário grande;
publica-se como asset de release, abaixo).

## Publicar para download (passos do Miguel)

O site já aponta para o asset da release. Para o botão passar a
funcionar:

1. No GitHub, repo `caoatrevido_os` → **Releases** → **Draft a new
   release**.
2. Tag: `v0.1` · Título: `C_A OS 0.1 — instalador Windows`.
3. Descrição sugerida:

   > Instalador do C_A OS para Windows (64 bits). Descarrega o
   > `C_A-OS-Setup-0.1.exe`, corre-o e segue o assistente — não
   > precisa de Python nem de permissões de administrador. O Windows
   > pode mostrar um aviso do SmartScreen por o instalador não ser
   > assinado: clica em "Mais informações" → "Executar mesmo assim".

4. Arrasta o `C_A-OS-Setup-0.1.exe` para os assets (o nome tem de
   ser exatamente esse — é o que o site procura) e publica.

## Assinatura

O instalador sai **assinado com um certificado self-signed da
C_A Studios** (osslsigncode, SHA-256; o build script assina
automaticamente se o certificado existir em
`~/workspace/cao-signing/` — a chave privada fica **fora do
repositório**, nunca se commita).

O que isto dá e não dá, honestamente:

- ✅ Nas propriedades do ficheiro aparece o editor "C_A Studios" e a
  assinatura prova que o ficheiro não foi alterado depois de assinado.
- ❌ **O SmartScreen continua a avisar** na primeira execução ("O
  Windows protegeu o PC" → "Mais informações" → "Executar mesmo
  assim"). Um certificado self-signed não é reconhecido pelo Windows.
  Sem carimbo temporal (os servidores TSA gratuitos não responderam
  da máquina de build), a assinatura vale enquanto o certificado for
  válido (até 2036).
- Para calar o SmartScreen seria preciso um certificado de assinatura
  de código **pago** (OV: ordem das centenas de euros/ano, com
  verificação de identidade; EV: mais caro, reputação imediata) —
  fora da regra da casa de não gastar dinheiro. Se um dia valer a
  pena: comprar OV/EV a uma CA (Sectigo, DigiCert, SSL.com…),
  verificar identidade, assinar com o mesmo osslsigncode trocando o
  certificado, e a reputação constrói-se com downloads sem queixas.

## Limites honestos

- **SmartScreen avisa** (ver Assinatura acima). Nunca dizer que o
  aviso não aparece.
- Só Windows 64 bits (x86_64). Sem versão ARM64 por agora.
- Construído e verificado em Linux (NSIS compila o .exe; conteúdo
  inspecionado). A instalação em Windows real tem de ser confirmada
  num PC Windows — é o teste que falta antes de anunciar.
