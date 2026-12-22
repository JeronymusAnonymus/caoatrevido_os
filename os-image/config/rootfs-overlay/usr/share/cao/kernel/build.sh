#!/bin/sh
# Compila o C_A Kernel e (se houver QEMU) arranca-o.
# Uso: ./build.sh          -> kernel/cao-kernel.elf
#      ./build.sh run      -> compila e arranca no QEMU
set -eu
cd "$(dirname "$0")"
CC="${CC:-gcc}"
"$CC" -m64 -ffreestanding -fno-pic -fno-pie -mno-red-zone -mcmodel=large \
    -nostdlib -Wall -Wextra -c boot.S -o boot.o
"$CC" -m64 -ffreestanding -fno-pic -fno-pie -mno-red-zone -mcmodel=large \
    -nostdlib -Wall -Wextra -c kernel.c -o kernel.o
ld -T linker.ld -o cao-kernel64.elf boot.o kernel.o
# Multiboot (GRUB/QEMU) carrega ELF32; o codigo la dentro ja e 64-bit
objcopy -O elf32-i386 cao-kernel64.elf cao-kernel.elf
echo "OK: cao-kernel.elf ($(wc -c < cao-kernel.elf) bytes)"
if [ "${1:-}" = "run" ]; then
    exec qemu-system-x86_64 -kernel cao-kernel.elf -serial stdio
fi
