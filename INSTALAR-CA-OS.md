# Instalar o C_A OS — instalador leve

Em vez de andares à procura da ISO numa Release, descarrega **um ficheiro
pequeno** da árvore principal (`main`) do repositório e corre-o. Ele:

1. descarrega a ISO oficial `iso-latest` (27.12.63 build 132, cerca de 1,8 GB) para
   `Downloads/C_A-OS`;
2. descarrega o `SHA256SUMS.txt` oficial e **verifica o SHA-256** — uma ISO
   incompleta ou alterada é recusada e nunca é promovida para uso;
3. se já tiveres a ISO completa, aproveita-a sem descarregar outra vez;
4. guia-te **passo a passo**: Rufus no Windows (Device → SELECT ISO →
   GPT/UEFI ou MBR/BIOS → START → DD Image se perguntar), arranque pela pen,
   Secure Boot, testar em live, instalar e atualizar.

O instalador leve **não grava a pen nem apaga discos**. Quem grava és tu, no
Rufus (Windows) ou balenaEtcher/Ventoy (Linux/Mac), com os avisos todos.

> Nota honesta: a ISO da Release pode ser mais antiga que a versão mais
> recente do C_A OS. Depois de instalar, abre **Definições → C_A Update**.

## Windows

Descarrega [`instalar-ca-os.bat`](instalar-ca-os.bat) e faz duplo clique.
Ou, num terminal:

```bat
curl.exe -L -o "%USERPROFILE%\Downloads\instalar-ca-os.bat" https://raw.githubusercontent.com/JeronymusAnonymus/caoatrevido_os/main/instalar-ca-os.bat
"%USERPROFILE%\Downloads\instalar-ca-os.bat"
```

Só o guia do Rufus, sem descarregar:

```bat
instalar-ca-os.bat --guia
```

## Linux / macOS

```sh
curl -LO https://raw.githubusercontent.com/JeronymusAnonymus/caoatrevido_os/main/instalar-ca-os.sh
sh instalar-ca-os.sh
```

Opções: `--so-descarregar`, `--guia`, `--destino PASTA`, `--sem-pausas`,
`--ajuda`.

## Requisitos e limites

- PC amd64 (64-bit), UEFI ou BIOS antigo; pen USB de 2 GB ou mais (apagada
  ao gravar); cópia de segurança antes de instalar.
- Mac Apple Silicon não arranca esta ISO amd64 — só Mac Intel ou PC.
- Secure Boot pode ficar ligado: a ISO foi desenhada para isso (shim
  assinado pela Microsoft + GRUB assinado pela Debian, desde a 27.12.45).
  Honesto (beta): o arranque da pen num PC real ainda está em teste.
- O Rufus é só para Windows e deve ser descarregado apenas de
  <https://rufus.ie/>.

Estes dois scripts são texto simples e podem ser lidos antes de correr.
Quando houver tempo, os mesmos ficheiros podem ir também para uma Release —
mas não é preciso esperar por ela: vivem na `main`.

## SmartScreen e Mark-of-the-Web

Os programas Windows do C_A OS ainda não têm assinatura digital
reconhecida, por isso o Windows pode mostrar o aviso azul do
SmartScreen («O Windows protegeu o seu PC») e scripts
descarregados podem trazer Mark-of-the-Web. Ordem certa:
1) descarregar só dos links oficiais (site e Releases do
GitHub); 2) conferir o SHA-256 com o `SHA256SUMS.txt` da
release; 3) só então escolher **Mais informações → Executar
mesmo assim**. Se o hash não coincide ou o ficheiro veio de
outro sítio, não executes. Nunca te pedimos para desligar o
SmartScreen ou o antivírus. Os scripts `.bat`/`.ps1` são texto
legível: podes abri-los e lê-los antes de correr. Assinatura
gratuita via SignPath Foundation está em curso — ver
`CODE-SIGNING-POLICY.md`. / Windows binaries are currently
unsigned; verify the SHA-256 from the official release before
choosing **More info → Run anyway**. Never disable SmartScreen
or your antivirus for us.
