# C_A Kernel — kernel único do C_A OS

O kernel próprio do C_A OS, escrito de raiz. **Meta do Miguel: TUDO no
kernel** — o Debian encolhe à medida que o kernel cresce, por fases.
**Honesto:** a 0.2 ainda NÃO substitui o Debian (sem os drivers/apps
dele); o Debian continua omissão e fallback no GRUB, e o C_A Update
entrega o kernel como entrada GRUB experimental ao lado dele.

## As 100 coisas da 0.2

1. Arranque Multiboot1 (GRUB/QEMU)
2. Long mode x86_64
3. Paginacao identidade 4 GiB
4. GDT propria
5. Stack propria 16 KiB
6. Magic Multiboot validado
7. Mapa de memoria Multiboot lido
8. CPUID: fabricante
9. CPUID: familia/modelo
10. CPUID: flags (SSE e amigos)
11. IDT com 256 entradas
12. Excecoes CPU 0-19 com handler
13. Page fault com endereco CR2
14. GPF explicado em portugues
15. PIC remapeado (IRQ 32/40)
16. IRQ0 timer por interrupcao
17. PIT a 100 Hz
18. Uptime em ticks
19. Uptime formatado h/m/s
20. sleep com hlt (nao queima CPU)
21. IRQ1 teclado por interrupcao
22. Buffer circular de teclado
23. Shift maiusculas/simbolos
24. Caps Lock
25. Layout com c-cedilha
26. Backspace na linha
27. Historico com setas cima/baixo
28. Ctrl+C cancela a linha
29. Ctrl+L limpa o ecra
30. Tab completa comandos
31. VGA texto 80x25
32. Scroll do ecra
33. 6 temas de cores
34. Cursor VGA por hardware
35. Serie COM1 (log)
36. Serie COM1 (entrada alternativa)
37. Framebuffer Bochs VBE detetado via PCI
38. Framebuffer 1024x768x32
39. Gradiente desenhado pixel a pixel
40. Janela+barra+dock desenhados (gfx)
41. Retangulos e pilulas graficas
42. Voltar ao texto apos gfx
43. Heap kmalloc (free-list)
44. kfree com fusao de blocos
45. Alocador de paginas 4 KiB (bitmap)
46. Comando mem: uso de memoria
47. memteste: aloca/liberta e verifica
48. memset/memcpy proprios
49. strlen/strcpy/strcmp proprios
50. printf minimo (%s %d %u %x %c)
51. ramfs: ficheiros em memoria
52. ls lista ficheiros
53. cat mostra ficheiro
54. escreve cria/substitui ficheiro
55. acrescenta texto a ficheiro
56. rm apaga ficheiro
57. cp copia ficheiro
58. mv renomeia ficheiro
59. cria ficheiro vazio (touch)
60. wc conta linhas/palavras/bytes
61. grep procura texto
62. head primeiras linhas
63. tail ultimas linhas
64. du tamanho total da ramfs
65. Ficheiros predefinidos de boas-vindas
66. Prompt explicito em portugues
67. ajuda detalhada por categorias
68. ajuda <comando> explica um comando
69. Comando desconhecido sugere o parecido
70. echo repete texto
71. limpa/clear
72. historico de comandos
73. Sinonimos PT/EN dos comandos
74. Variaveis da shell (define/mostra)
75. Calculadora de expressoes (calc)
76. Raiz quadrada inteira
77. Conversor de unidades
78. App Notas (ramfs)
79. Relogio real RTC (data/hora CMOS)
80. Cronometro
81. Temporizador com contagem
82. Jogo: adivinha o numero
83. Jogo: dados
84. Gerador de palavras-passe
85. Numeros primos
86. Fibonacci
87. Tabuada
88. Texto: maiusculas/minusculas/inverter
89. Contar letras de um texto
90. IMC (indice de massa corporal)
91. Percentagens
92. sistema: info completa
93. cpu: info do processador
94. pci: lista dispositivos PCI
95. reiniciar (reboot)
96. desligar (shutdown QEMU/ACPI)
97. beep no speaker
98. temas: lista e muda cores
99. versao/sobre
100. coisas: esta lista das 100

Na shell do kernel, `coisas` lista-as e `ajuda` explica os comandos.
Prompt explícito em português, erros explicados com o uso certo e
sugestão do comando parecido.

## Compilar e correr
```sh
cd kernel
./build.sh        # gera cao-kernel.elf (gcc + ld, sem dependências)
./build.sh run    # arranca no QEMU
```
No C_A OS instalado: update, reinicia, Shift/Esc no GRUB e escolhe
«C_A Kernel 0.2 (único, experimental)».

## Roadmap — tudo no kernel, por fases
1. **0.1** arranque Multiboot + VGA + teclado + shell (feito)
2. **0.2** IDT/timer, heap/páginas, ramfs, framebuffer, apps, 100 coisas (feito)
3. Disco: ATA/AHCI leitura, sistema de ficheiros persistente
4. Processos: multitasking, syscalls, user mode (ring 3)
5. Drivers: rato, rede (e1000/virtio), som
6. Portar as apps C_A para cima do kernel (shell gráfica própria)
7. Só então deixar o Debian: kernel omissão, Debian removido

Cada fase só conta quando arranca em QEMU com prova (screenshot/log)
e, depois, no OptiPlex do Miguel.
