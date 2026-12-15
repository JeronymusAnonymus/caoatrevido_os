# C_A OS — imagem Linux arrancável (fase 1: terminal)

O C_A OS como sistema operativo de verdade: uma imagem que arranca
de pen USB ou máquina virtual e entra **direto no terminal do C_A OS**,
com login Firebase, Shield, amigos, chat e tudo o que o terminal já faz.

**Base honesta:** é **Debian GNU/Linux 13** por baixo (kernel, drivers,
systemd), com a identidade e o ambiente do C_A OS por cima. Não é um
kernel escrito de raiz — é assim que quase todas as distros funcionam.

## O que acontece ao arrancar

1. GRUB com o nome "C_A OS 0.1" (BIOS e UEFI).
2. Linux arranca, rede por cabo via DHCP automática.
3. Autologin do utilizador `cao` na consola principal.
4. O terminal do C_A OS abre sozinho (`python3 main.py --terminal`).
5. Sair do terminal (`exit`) cai numa shell bash normal;
   escrever `cao` volta a arrancar o terminal.

Detalhes: hostname `cao-os`, fuso `Europe/Lisbon`, teclado português,
língua `pt_PT.UTF-8`. Utilizador `cao`, palavra-passe `cao`,
sudo sem palavra-passe (sessão live).

## Construir a ISO

Num PC Debian/Ubuntu:

```bash
sudo apt install debootstrap squashfs-tools grub-pc-bin grub-efi-amd64-bin xorriso mtools
cd os-image
sudo ./build.sh
```

Saída: `out/cao-os-0.1-amd64.iso`. A ISO **não entra no git**
(é grande; está no `.gitignore`).

## Testar em máquina virtual (recomendado primeiro)

```bash
qemu-system-x86_64 -m 2048 -cdrom out/cao-os-0.1-amd64.iso -boot d
```

Com rede (para o login Firebase): acrescenta
`-netdev user,id=net0 -device e1000,netdev=net0`.

## Gravar numa pen USB

> ⚠️ **Isto apaga a pen inteira.** Confirma duas vezes o dispositivo
> (`lsblk`) antes de correr. Nunca uses o disco do teu PC.

```bash
sudo dd if=out/cao-os-0.1-amd64.iso of=/dev/sdX bs=4M status=progress conv=fsync
```

Depois arranca o PC pela pen (menu de boot: F12/F8/Esc, depende do PC).

## Limites honestos desta fase

- **Sem persistência:** é uma sessão live — contas locais, dados e
  definições perdem-se ao desligar. (A conta Firebase e a sincronização
  vivem na nuvem; o registo do dispositivo no Shield é novo em cada
  arranque.)
- **Wi-Fi:** sem firmware proprietário incluído; muitos adaptadores
  Wi-Fi não vão funcionar ainda. Cabo de rede funciona. O
  `wpa_supplicant` está incluído para configuração manual onde houver
  driver.
- **Sem instalador:** ainda não instala no disco; corre da pen/VM.
- **Sem ambiente gráfico:** fase 1 é terminal, como pedido. O desktop
  Tkinter fica para uma fase seguinte.
- Drivers gráficos/som genéricos do kernel Debian; sem drivers
  proprietários (NVIDIA etc.).

## Fases seguintes (ideias)

1. Persistência (partição `persistence` na pen ou disco).
2. Firmware Wi-Fi (`firmware-iwlwifi`, `firmware-realtek`, …) e
   ferramenta simples de ligação Wi-Fi no terminal.
3. Instalador para disco.
4. Ambiente gráfico com o desktop do C_A OS.
5. Atualizações do C_A OS dentro da imagem (hoje: reconstruir a ISO).
