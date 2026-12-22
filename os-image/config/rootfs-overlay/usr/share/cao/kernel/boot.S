/* C_A Kernel - arranque Multiboot1 -> long mode x86_64.
   GRUB/QEMU carregam em 32-bit; aqui ligamos paginacao identidade (4 GiB),
   PAE + LME e saltamos para 64-bit. Sem Linux, sem Debian: codigo nosso. */
.set MB_MAGIC, 0x1BADB002
.set MB_FLAGS, 0x0
.section .multiboot, "a"
.align 4
.long MB_MAGIC
.long MB_FLAGS
.long -(MB_MAGIC + MB_FLAGS)

.section .bss
.align 4096
pml4: .skip 4096
pdpt: .skip 4096
pd:   .skip 4096
pd1:  .skip 4096
pd2:  .skip 4096
pd3:  .skip 4096
.align 16
stack_bottom: .skip 16384
stack_top:
.global mb_magic
.global mb_info
mb_magic: .long 0
mb_info:  .long 0

.section .rodata
.align 8
gdt64:
    .quad 0
    .quad 0x00AF9A000000FFFF  /* codigo 64-bit */
    .quad 0x00CF92000000FFFF  /* dados */
gdt64_ptr:
    .word gdt64_ptr - gdt64 - 1
    .long gdt64

.section .text
.code32
.global _start
_start:
    mov %eax, mb_magic
    mov %ebx, mb_info
    mov $stack_top, %esp
    /* PML4[0] -> PDPT, PDPT[0] -> PD, PD: 512 paginas de 2MiB = 1GiB identidade */
    mov $pdpt, %eax
    or $0x3, %eax
    mov %eax, pml4
    /* PDPT[0..3] -> 4 PDs: identidade 4 GiB (framebuffer PCI incluido) */
    mov $pd, %eax
    or $0x3, %eax
    mov %eax, pdpt
    mov $pd1, %eax
    or $0x3, %eax
    mov %eax, pdpt+8
    mov $pd2, %eax
    or $0x3, %eax
    mov %eax, pdpt+16
    mov $pd3, %eax
    or $0x3, %eax
    mov %eax, pdpt+24
    xor %ecx, %ecx
1:  mov %ecx, %eax
    shl $21, %eax
    or $0x83, %eax            /* presente + escrita + pagina grande */
    mov %eax, pd(,%ecx,8)
    inc %ecx
    cmp $2048, %ecx
    jne 1b
    mov $pml4, %eax
    mov %eax, %cr3
    mov %cr4, %eax
    or $0x20, %eax            /* PAE */
    mov %eax, %cr4
    mov $0xC0000080, %ecx     /* EFER */
    rdmsr
    or $0x100, %eax           /* LME */
    wrmsr
    mov %cr0, %eax
    or $0x80000001, %eax      /* PG + PE */
    mov %eax, %cr0
    lgdt gdt64_ptr
    ljmp $0x08, $long_mode

.code64
long_mode:
    mov $0x10, %ax
    mov %ax, %ds
    mov %ax, %es
    mov %ax, %ss
    xor %eax, %eax
    mov %ax, %fs
    mov %ax, %gs
    mov mb_magic(%rip), %edi
    mov mb_info(%rip), %esi
    call kernel_main
2:  cli
    hlt
    jmp 2b

/* ---- Stubs de interrupcao (0.2): IRQ0 timer, IRQ1 teclado,
   excecoes CPU. Guardam registos, chamam C, iretq. ---- */
.code64
.macro ISR_NOERR name, num
.global \name
\name:
    push $0
    push $\num
    jmp isr_common
.endm
.macro ISR_ERR name, num
.global \name
\name:
    push $\num
    jmp isr_common
.endm
ISR_NOERR isr0, 0
ISR_NOERR isr1, 1
ISR_NOERR isr2, 2
ISR_NOERR isr3, 3
ISR_NOERR isr4, 4
ISR_NOERR isr5, 5
ISR_NOERR isr6, 6
ISR_NOERR isr7, 7
ISR_ERR   isr8, 8
ISR_NOERR isr9, 9
ISR_ERR   isr10, 10
ISR_ERR   isr11, 11
ISR_ERR   isr12, 12
ISR_ERR   isr13, 13
ISR_ERR   isr14, 14
ISR_NOERR isr15, 15
ISR_NOERR isr16, 16
ISR_ERR   isr17, 17
ISR_NOERR isr18, 18
ISR_NOERR isr19, 19
.global irq0
irq0:
    push $0
    push $32
    jmp isr_common
.global irq1
irq1:
    push $0
    push $33
    jmp isr_common
isr_common:
    push %rax; push %rbx; push %rcx; push %rdx
    push %rsi; push %rdi; push %rbp
    push %r8; push %r9; push %r10; push %r11
    push %r12; push %r13; push %r14; push %r15
    mov 120(%rsp), %rdi        /* numero da interrupcao */
    mov 128(%rsp), %rsi        /* codigo de erro */
    call interrupt_handler
    pop %r15; pop %r14; pop %r13; pop %r12
    pop %r11; pop %r10; pop %r9; pop %r8
    pop %rbp; pop %rdi; pop %rsi; pop %rdx
    pop %rcx; pop %rbx; pop %rax
    add $16, %rsp
    iretq
