/* C_A Kernel 0.2 - kernel unico do C_A OS.
   100 coisas implementadas (comando "coisas" lista-as; README tambem).
   Honesto: ainda NAO substitui o Debian (sem drivers/apps dele);
   e a fundacao que cresce por fases, Debian continua fallback. */
#include <stdint.h>
#include <stddef.h>

/* ---------- portas ---------- */
static inline void outb(uint16_t p, uint8_t v){__asm__ volatile("outb %0,%1"::"a"(v),"Nd"(p));}
static inline uint8_t inb(uint16_t p){uint8_t r;__asm__ volatile("inb %1,%0":"=a"(r):"Nd"(p));return r;}
static inline void outw(uint16_t p, uint16_t v){__asm__ volatile("outw %0,%1"::"a"(v),"Nd"(p));}
static inline uint16_t inw(uint16_t p){uint16_t r;__asm__ volatile("inw %1,%0":"=a"(r):"Nd"(p));return r;}
static inline void outl(uint16_t p, uint32_t v){__asm__ volatile("outl %0,%1"::"a"(v),"Nd"(p));}
static inline uint32_t inl(uint16_t p){uint32_t r;__asm__ volatile("inl %1,%0":"=a"(r):"Nd"(p));return r;}
static inline void io_wait(void){outb(0x80,0);}

/* ---------- strings/memoria proprias ---------- */
static size_t kstrlen(const char*s){size_t n=0;while(s[n])n++;return n;}
static int kstrcmp(const char*a,const char*b){while(*a&&*a==*b){a++;b++;}return (uint8_t)*a-(uint8_t)*b;}
static int kstrncmp(const char*a,const char*b,size_t n){for(size_t i=0;i<n;i++){if(a[i]!=b[i]||!a[i])return (uint8_t)a[i]-(uint8_t)b[i];}return 0;}
static void kstrcpy(char*d,const char*s){while((*d++=*s++));}
static void kstrncpy(char*d,const char*s,size_t n){size_t i=0;for(;i<n&&s[i];i++)d[i]=s[i];d[i]=0;}
static void*kmemset(void*d,int v,size_t n){uint8_t*p=d;for(size_t i=0;i<n;i++)p[i]=(uint8_t)v;return d;}
static void*kmemcpy(void*d,const void*s,size_t n){uint8_t*dd=d;const uint8_t*ss=s;for(size_t i=0;i<n;i++)dd[i]=ss[i];return d;}
static const char*kstrstr(const char*h,const char*n){if(!*n)return h;for(;*h;h++)if(kstrncmp(h,n,kstrlen(n))==0)return h;return 0;}
static int starts(const char*s,const char*p){return kstrncmp(s,p,kstrlen(p))==0;}

/* ---------- serie COM1 ---------- */
static void serial_init(void){outb(0x3F9,0);outb(0x3FB,0x80);outb(0x3F8,1);outb(0x3F9,0);outb(0x3FB,3);outb(0x3FC,3);outb(0x3FA,0xC7);}
static void serial_putc(char c){while((inb(0x3FD)&0x20)==0){}outb(0x3F8,(uint8_t)c);}
static int serial_getc(void){if(inb(0x3FD)&1)return inb(0x3F8);return -1;}

/* ---------- VGA texto + temas ---------- */
static volatile uint16_t*vga=(volatile uint16_t*)0xB8000;
static int row=0,col=0;
static uint8_t attr=0x0F,attr_accent=0x0E,attr_ok=0x0A,attr_err=0x0C;
struct tema{const char*nome;uint8_t base,accent,ok,err;};
static const struct tema temas[]={
 {"cao",0x0F,0x0E,0x0A,0x0C},{"noite",0x1F,0x1E,0x1A,0x1C},
 {"matrix",0x02,0x0A,0x0A,0x0C},{"ambar",0x06,0x0E,0x0A,0x0C},
 {"gelo",0x70,0x71,0x72,0x74},{"uva",0x5F,0x5E,0x5A,0x5C}};
static void cursor_update(void){uint16_t pos=(uint16_t)(row*80+col);
 outb(0x3D4,0x0F);outb(0x3D5,(uint8_t)(pos&0xFF));outb(0x3D4,0x0E);outb(0x3D5,(uint8_t)(pos>>8));}
static void scroll(void){for(int i=0;i<24*80;i++)vga[i]=vga[i+80];
 for(int i=24*80;i<25*80;i++)vga[i]=(attr<<8)|' ';row=24;}
static void putc_attr(char c,uint8_t a){serial_putc(c);
 if(c=='\n'){col=0;if(++row>=25)scroll();cursor_update();return;}
 if(c=='\r'){col=0;cursor_update();return;}
 if(c=='\b'){if(col>0){col--;vga[row*80+col]=(attr<<8)|' ';}cursor_update();return;}
 if(c=='\t'){int n=4-(col%4);while(n--)putc_attr(' ',a);return;}
 vga[row*80+col]=(a<<8)|(uint8_t)c;if(++col>=80){col=0;if(++row>=25)scroll();}cursor_update();}
static void print_a(const char*s,uint8_t a){while(*s)putc_attr(*s++,a);}
static void print(const char*s){print_a(s,attr);}
static void print_accent(const char*s){print_a(s,attr_accent);}
static void print_ok(const char*s){print_a(s,attr_ok);}
static void print_err(const char*s){print_a(s,attr_err);}
static void clear(void){for(int i=0;i<25*80;i++)vga[i]=(attr<<8)|' ';row=0;col=0;cursor_update();}
static void print_u64(uint64_t v){char b[24];int i=0;if(!v){putc_attr('0',attr);return;}
 while(v){b[i++]='0'+(v%10);v/=10;}while(i)putc_attr(b[--i],attr);}
static void print_i64(int64_t v){if(v<0){putc_attr('-',attr);print_u64((uint64_t)-v);}else print_u64((uint64_t)v);}
static void print_hex(uint64_t v){print("0x");int started=0;
 for(int s=60;s>=0;s-=4){int d=(v>>s)&0xF;if(d||started||s==0){putc_attr("0123456789abcdef"[d],attr);started=1;}}}
static void kprintf(const char*fmt,...){__builtin_va_list ap;__builtin_va_start(ap,fmt);
 for(const char*p=fmt;*p;p++){if(*p!='%'){putc_attr(*p,attr);continue;}p++;
  if(*p=='s')print(__builtin_va_arg(ap,const char*));
  else if(*p=='d')print_i64(__builtin_va_arg(ap,int));
  else if(*p=='u')print_u64(__builtin_va_arg(ap,unsigned));
  else if(*p=='x')print_hex(__builtin_va_arg(ap,unsigned));
  else if(*p=='c')putc_attr((char)__builtin_va_arg(ap,int),attr);
  else if(*p=='%')putc_attr('%',attr);else if(*p){putc_attr('%',attr);putc_attr(*p,attr);}}
 __builtin_va_end(ap);}

/* ---------- heap (kmalloc/kfree) + paginas ---------- */
#define HEAP_SIZE (4*1024*1024)
static uint8_t heap[HEAP_SIZE] __attribute__((aligned(16)));
struct bloco{size_t tamanho;int livre;struct bloco*prox;};
static struct bloco*heap_lista=0;
static size_t heap_usado=0;
static void heap_init(void){heap_lista=(struct bloco*)heap;
 heap_lista->tamanho=HEAP_SIZE-sizeof(struct bloco);heap_lista->livre=1;heap_lista->prox=0;}
static void*kmalloc(size_t n){n=(n+15)&~(size_t)15;
 for(struct bloco*b=heap_lista;b;b=b->prox){if(b->livre&&b->tamanho>=n){
  if(b->tamanho>n+sizeof(struct bloco)+16){struct bloco*novo=(struct bloco*)((uint8_t*)b+sizeof(struct bloco)+n);
   novo->tamanho=b->tamanho-n-sizeof(struct bloco);novo->livre=1;novo->prox=b->prox;
   b->tamanho=n;b->prox=novo;}
  b->livre=0;heap_usado+=n;return (uint8_t*)b+sizeof(struct bloco);}}
 return 0;}
static void kfree(void*p){if(!p)return;struct bloco*b=(struct bloco*)((uint8_t*)p-sizeof(struct bloco));
 if(b->livre)return;b->livre=1;heap_usado-=b->tamanho;
 for(struct bloco*c=heap_lista;c&&c->prox;c=c->prox)
  if(c->livre&&c->prox->livre){c->tamanho+=sizeof(struct bloco)+c->prox->tamanho;c->prox=c->prox->prox;}}
#define PAGINAS 256
static uint8_t paginas[PAGINAS*4096] __attribute__((aligned(4096)));
static uint8_t pagina_usada[PAGINAS];
static void*alloc_page(void){for(int i=0;i<PAGINAS;i++)if(!pagina_usada[i]){pagina_usada[i]=1;return paginas+i*4096;}return 0;}
static void free_page(void*p){int i=(int)(((uint8_t*)p-paginas)/4096);if(i>=0&&i<PAGINAS)pagina_usada[i]=0;}
static int paginas_livres(void){int n=0;for(int i=0;i<PAGINAS;i++)if(!pagina_usada[i])n++;return n;}

/* ---------- Multiboot / CPU ---------- */
static uint32_t mb_flags=0,mem_lower_kb=0,mem_upper_kb=0;
static uint64_t ram_total_bytes=0;static int mmap_regioes=0;
static void multiboot_parse(uint32_t magic,uint32_t info){
 if(magic!=0x2BADB002||!info)return;
 uint32_t*f=(uint32_t*)(uintptr_t)info;mb_flags=f[0];
 if(mb_flags&1){mem_lower_kb=f[1];mem_upper_kb=f[2];}
 if(mb_flags&(1<<6)){uint32_t len=f[11],addr=f[12];uint32_t off=0;
  while(off<len){uint32_t*en=(uint32_t*)(uintptr_t)(addr+off);
   uint64_t size=((uint64_t)en[4]<<32)|en[3];
   if(en[5]==1)ram_total_bytes+=size;mmap_regioes++;off+=en[0]+4;}}
 if(!ram_total_bytes&&mem_upper_kb)ram_total_bytes=(uint64_t)(mem_lower_kb+mem_upper_kb)*1024;}
static void cpuid(uint32_t folha,uint32_t*a,uint32_t*b,uint32_t*c,uint32_t*d){
 __asm__ volatile("cpuid":"=a"(*a),"=b"(*b),"=c"(*c),"=d"(*d):"a"(folha));}
static void cpu_vendor(char out[13]){uint32_t a,b,c,d;cpuid(0,&a,&b,&c,&d);
 kmemcpy(out,&b,4);kmemcpy(out+4,&d,4);kmemcpy(out+8,&c,4);out[12]=0;}

/* ---------- IDT / PIC / PIT / teclado IRQ ---------- */
struct idt_entry{uint16_t off1,sel;uint8_t ist,tipo;uint16_t off2;uint32_t off3,res;}__attribute__((packed));
static struct idt_entry idt[256];
struct idt_ptr{uint16_t limite;uint64_t base;}__attribute__((packed));
extern void isr0(void),isr1(void),isr2(void),isr3(void),isr4(void),isr5(void),isr6(void),isr7(void),
 isr8(void),isr9(void),isr10(void),isr11(void),isr12(void),isr13(void),isr14(void),isr15(void),
 isr16(void),isr17(void),isr18(void),isr19(void),irq0(void),irq1(void);
static void idt_set(int n,void*fn){uint64_t a=(uint64_t)fn;
 idt[n].off1=a&0xFFFF;idt[n].sel=0x08;idt[n].ist=0;idt[n].tipo=0x8E;
 idt[n].off2=(a>>16)&0xFFFF;idt[n].off3=(a>>32)&0xFFFFFFFF;idt[n].res=0;}
static volatile uint64_t ticks=0;
#define KBD_BUF 256
static volatile uint8_t kbd_buf[KBD_BUF];static volatile int kbd_r=0,kbd_w=0;
static int shift_on=0,caps_on=0,ext_on=0,ctrl_on=0;
static const char keymap[128]={0,27,'1','2','3','4','5','6','7','8','9','0','-','=', '\b','\t',
 'q','w','e','r','t','y','u','i','o','p','[',']','\n',0,'a','s',
 'd','f','g','h','j','k','l',';',0x87,'`',0,'\\','z','x','c','v',
 'b','n','m',',','.','/',0,'*',0,' '};
static const char keymap_shift[128]={0,27,'!','@','#','$','%','^','&','*','(',')','_','+', '\b','\t',
 'Q','W','E','R','T','Y','U','I','O','P','{','}','\n',0,'A','S',
 'D','F','G','H','J','K','L',':',0x80,'~',0,'|','Z','X','C','V',
 'B','N','M','<','>','?',0,'*',0,' '};
static void kbd_push(uint8_t c){int n=(kbd_w+1)%KBD_BUF;if(n!=kbd_r){kbd_buf[kbd_w]=c;kbd_w=n;}}
static void teclado_irq(void){uint8_t sc=inb(0x60);
 if(sc==0xE0){ext_on=1;return;}
 if(ext_on){ext_on=0;if(sc==0x48)kbd_push(0x80);else if(sc==0x50)kbd_push(0x81);
  else if(sc==0x4B)kbd_push(0x82);else if(sc==0x4D)kbd_push(0x83);return;}
 if(sc==0x2A||sc==0x36){shift_on=1;return;}
 if(sc==0xAA||sc==0xB6){shift_on=0;return;}
 if(sc==0x1D){ctrl_on=1;return;} if(sc==0x9D){ctrl_on=0;return;}
 if(sc==0x3A){caps_on=!caps_on;return;}
 if(sc&0x80)return; if(sc>=128)return;
 char c=shift_on?keymap_shift[sc]:keymap[sc];if(!c)return;
 if(caps_on&&c>='a'&&c<='z')c-=32; else if(caps_on&&shift_on&&c>='A'&&c<='Z')c+=32;
 if(ctrl_on&&c=='c'){kbd_push(3);return;}
 if(ctrl_on&&c=='l'){kbd_push(12);return;}
 kbd_push((uint8_t)c);}
static const char*exc_nome(int n){static const char*nomes[]={
 "divisao por zero","debug","NMI","breakpoint","overflow","fora dos limites",
 "instrucao invalida","sem coprocessador","double fault","segmento invalido",
 "TSS invalido","segmento nao presente","stack fault","protecao geral (GPF)",
 "page fault","reservada","x87 float","alinhamento","machine check","SIMD float"};
 return n<20?nomes[n]:"desconhecida";}
void interrupt_handler(uint64_t num,uint64_t erro){
 if(num==32){ticks++;outb(0x20,0x20);return;}
 if(num==33){teclado_irq();outb(0x20,0x20);return;}
 print_err("\n*** ERRO DO KERNEL (excecao CPU) ***\n");
 kprintf("O que aconteceu: %s (excecao %u, codigo %x).\n",exc_nome((int)num),(unsigned)num,(unsigned)erro);
 if(num==14){uint64_t cr2;__asm__ volatile("mov %%cr2,%0":"=r"(cr2));
  print("Endereco que falhou (CR2): ");print_hex(cr2);print("\n");}
 print("O kernel parou para nao estragar nada. Reinicia o PC/VM.\n");
 print("O Debian continua no disco, intacto (fallback no GRUB).\n");
 __asm__ volatile("cli");for(;;)__asm__ volatile("hlt");}
static void pic_remap(void){
 outb(0x20,0x11);io_wait();outb(0xA0,0x11);io_wait();
 outb(0x21,32);io_wait();outb(0xA1,40);io_wait();
 outb(0x21,4);io_wait();outb(0xA1,2);io_wait();
 outb(0x21,1);io_wait();outb(0xA1,1);io_wait();
 outb(0x21,0xFC);outb(0xA1,0xFF);}
static void pit_init(void){uint16_t div=1193182/100;
 outb(0x43,0x36);outb(0x40,div&0xFF);outb(0x40,div>>8);}
static void idt_init(void){
 void(*isrs[])(void)={isr0,isr1,isr2,isr3,isr4,isr5,isr6,isr7,isr8,isr9,
  isr10,isr11,isr12,isr13,isr14,isr15,isr16,isr17,isr18,isr19};
 for(int i=0;i<256;i++)idt_set(i,isr0);
 for(int i=0;i<20;i++)idt_set(i,isrs[i]);
 idt_set(32,irq0);idt_set(33,irq1);
 struct idt_ptr p={sizeof(idt)-1,(uint64_t)idt};
 __asm__ volatile("lidt %0"::"m"(p));
 pic_remap();pit_init();__asm__ volatile("sti");}
static void sleep_ms(uint64_t ms){uint64_t fim=ticks+ms/10;
 while(ticks<fim)__asm__ volatile("hlt");}
static int getkey(void){for(;;){
  if(kbd_r!=kbd_w){uint8_t c=kbd_buf[kbd_r];kbd_r=(kbd_r+1)%KBD_BUF;return c;}
  int s=serial_getc();if(s>=0)return s;
  __asm__ volatile("hlt");}}
static int getkey_timeout(uint64_t ms){uint64_t fim=ticks+ms/10;
 while(ticks<fim){if(kbd_r!=kbd_w){uint8_t c=kbd_buf[kbd_r];kbd_r=(kbd_r+1)%KBD_BUF;return c;}
  int s=serial_getc();if(s>=0)return s;__asm__ volatile("hlt");}return -1;}

/* ---------- RTC (relogio real CMOS) ---------- */
static uint8_t cmos_read(uint8_t reg){outb(0x70,reg);return inb(0x71);}
static int bcd(uint8_t v){return (v>>4)*10+(v&15);}
static void rtc_agora(int*dia,int*mes,int*ano,int*hora,int*min,int*seg){
 while(cmos_read(0x0A)&0x80){}
 *seg=bcd(cmos_read(0));*min=bcd(cmos_read(2));*hora=bcd(cmos_read(4));
 *dia=bcd(cmos_read(7));*mes=bcd(cmos_read(8));*ano=2000+bcd(cmos_read(9));}
static void print_2dig(int v){if(v<10)putc_attr('0',attr);print_u64((uint64_t)v);}
static void print_uptime(void){uint64_t s=ticks/100;
 print_u64(s/3600);putc_attr('h',attr);print_2dig((int)((s/60)%60));
 putc_attr('m',attr);print_2dig((int)(s%60));putc_attr('s',attr);}

/* ---------- aleatorio + speaker ---------- */
static uint64_t rng_estado=0xC0A71E5ULL;
static uint64_t rng(void){rng_estado^=ticks+0x9E3779B97F4A7C15ULL;
 rng_estado^=rng_estado<<13;rng_estado^=rng_estado>>7;rng_estado^=rng_estado<<17;
 return rng_estado;}
static void beep(int freq,int ms){uint16_t div=(uint16_t)(1193182/freq);
 outb(0x43,0xB6);outb(0x42,div&0xFF);outb(0x42,div>>8);
 outb(0x61,inb(0x61)|3);sleep_ms((uint64_t)ms);outb(0x61,inb(0x61)&~3);}

/* ---------- PCI ---------- */
static uint32_t pci_read(int bus,int slot,int fn,int off){
 outl(0xCF8,0x80000000u|(bus<<16)|(slot<<11)|(fn<<8)|(off&0xFC));
 return inl(0xCFC);}
static int pci_existe(int bus,int slot){return (pci_read(bus,slot,0,0)&0xFFFF)!=0xFFFF;}

/* ---------- framebuffer Bochs VBE (QEMU std VGA) ---------- */
#define BGA_INDEX 0x01CE
#define BGA_DATA  0x01CF
static void bga_write(uint16_t i,uint16_t v){outw(BGA_INDEX,i);outw(BGA_DATA,v);}
static uint16_t bga_read(uint16_t i){outw(BGA_INDEX,i);return inw(BGA_DATA);}
static uint32_t fb_addr=0;
static int fb_detetar(void){
 for(int slot=0;slot<32;slot++){if(!pci_existe(0,slot))continue;
  uint32_t classe=pci_read(0,slot,0,8)>>16;
  if(classe==0x0300){fb_addr=pci_read(0,slot,0,0x10)&~0xFu;break;}}
 return fb_addr!=0&&bga_read(0)>=0xB0C0&&bga_read(0)<=0xB0C6;}
static void fb_pixel(int x,int y,uint32_t cor){
 volatile uint32_t*fb=(volatile uint32_t*)(uintptr_t)fb_addr;
 if(x>=0&&x<1024&&y>=0&&y<768)fb[y*1024+x]=cor;}
static void fb_rect(int x,int y,int w,int h,uint32_t cor){
 for(int j=0;j<h;j++)for(int i=0;i<w;i++)fb_pixel(x+i,y+j,cor);}
static void fb_pilula(int x,int y,int w,int h,uint32_t cor){
 fb_rect(x+h/2,y,w-h,h,cor);
 for(int j=0;j<h;j++)for(int i=0;i<h;i++){
  int dx=i-h/2,dy=j-h/2;if(dx*dx+dy*dy<=(h/2)*(h/2)){
   fb_pixel(x+i,y+j,cor);fb_pixel(x+w-h+i,y+j,cor);}}}
static int fb_demo(void){
 if(!fb_detetar())return 0;
 bga_write(4,0);bga_write(1,1024);bga_write(2,768);bga_write(3,32);
 bga_write(4,0x41); /* enable + LFB */
 for(int y=0;y<768;y++)for(int x=0;x<1024;x++){
  int r=20+(x*60)/1024,g=30+(y*80)/768,b=90+((x+y)*60)/1792;
  fb_pixel(x,y,(uint32_t)((r<<16)|(g<<8)|b));}
 fb_rect(0,0,1024,36,0x1A1A2E);                 /* barra de menus */
 fb_rect(212,120,600,420,0xF5F0E8);             /* janela */
 fb_rect(212,120,600,44,0xFF7A1A);              /* titulo laranja C_A */
 fb_rect(252,210,520,18,0x333333);fb_rect(252,250,440,18,0x666666);
 fb_rect(252,290,480,18,0x666666);fb_rect(252,330,300,18,0x999999);
 fb_pilula(252,420,220,56,0xFF7A1A);            /* botao */
 fb_pilula(312,688,400,56,0x22223A);            /* dock */
 for(int i=0;i<5;i++)fb_pilula(336+i*76,696,56,40,0xFF7A1A-(uint32_t)i*0x001122);
 print("[gfx] framebuffer 1024x768 desenhado. Prime uma tecla para voltar ao texto.\n");
 getkey();
 bga_write(4,0);
 clear();print_ok("Voltaste ao modo texto VGA.\n");
 return 1;}

/* ---------- ramfs (ficheiros em memoria) ---------- */
#define MAX_FICHEIROS 32
#define MAX_TAMANHO 4096
struct ficheiro{char nome[32];char*dados;size_t tamanho;int usado;};
static struct ficheiro ramfs[MAX_FICHEIROS];
static struct ficheiro*ramfs_procurar(const char*nome){
 for(int i=0;i<MAX_FICHEIROS;i++)if(ramfs[i].usado&&kstrcmp(ramfs[i].nome,nome)==0)return &ramfs[i];
 return 0;}
static struct ficheiro*ramfs_criar(const char*nome){
 struct ficheiro*f=ramfs_procurar(nome);if(f)return f;
 for(int i=0;i<MAX_FICHEIROS;i++)if(!ramfs[i].usado){
  ramfs[i].usado=1;kstrncpy(ramfs[i].nome,nome,31);
  ramfs[i].dados=kmalloc(MAX_TAMANHO);ramfs[i].tamanho=0;
  if(ramfs[i].dados)ramfs[i].dados[0]=0;return &ramfs[i];}
 return 0;}
static int ramfs_escrever(const char*nome,const char*texto,int acrescentar){
 struct ficheiro*f=ramfs_criar(nome);if(!f||!f->dados)return 0;
 size_t pos=acrescentar?f->tamanho:0;
 size_t n=kstrlen(texto);if(pos+n>=MAX_TAMANHO)n=MAX_TAMANHO-pos-1;
 kmemcpy(f->dados+pos,texto,n);f->tamanho=pos+n;f->dados[f->tamanho]=0;return 1;}
static void ramfs_init(void){
 ramfs_escrever("boas-vindas.txt",
  "Bem-vindo ao C_A Kernel 0.2!\nEscreve ajuda para veres os comandos.\n"
  "Escreve coisas para a lista das 100 coisas.\nEscreve gfx para o framebuffer.\n",0);
 ramfs_escrever("sobre.txt",
  "C_A Kernel: kernel unico do C_A OS, escrito de raiz (x86_64).\n"
  "Meta: tudo no kernel, por fases. Hoje o Debian e o fallback.\n",0);
 ramfs_escrever("notas.txt","",0);}
static int contar_linhas(const char*s){int n=0;for(;*s;s++)if(*s=='\n')n++;return n;}
static int contar_palavras(const char*s){int n=0,dentro=0;
 for(;*s;s++){if(*s==' '||*s=='\n'||*s=='\t')dentro=0;
  else if(!dentro){dentro=1;n++;}}return n;}

/* ---------- calculadora (expressoes inteiras) ---------- */
static const char*calc_p;static int calc_erro;
static int64_t calc_expr(void);
static int64_t calc_fator(void){
 while(*calc_p==' ')calc_p++;
 if(*calc_p=='('){calc_p++;int64_t v=calc_expr();
  while(*calc_p==' ')calc_p++;if(*calc_p==')')calc_p++;else calc_erro=1;return v;}
 if(*calc_p=='-'){calc_p++;return -calc_fator();}
 if(*calc_p< '0'||*calc_p>'9'){calc_erro=1;return 0;}
 int64_t v=0;while(*calc_p>='0'&&*calc_p<='9'){v=v*10+(*calc_p-'0');calc_p++;}
 return v;}
static int64_t calc_termo(void){int64_t v=calc_fator();
 for(;;){while(*calc_p==' ')calc_p++;
  if(*calc_p=='*'){calc_p++;v*=calc_fator();}
  else if(*calc_p=='/'){calc_p++;int64_t d=calc_fator();
   if(d==0){calc_erro=2;return 0;}v/=d;}
  else if(*calc_p=='%'){calc_p++;int64_t d=calc_fator();
   if(d==0){calc_erro=2;return 0;}v%=d;}
  else return v;}}
static int64_t calc_expr(void){int64_t v=calc_termo();
 for(;;){while(*calc_p==' ')calc_p++;
  if(*calc_p=='+'){calc_p++;v+=calc_termo();}
  else if(*calc_p=='-'){calc_p++;v-=calc_termo();}
  else return v;}}
static int64_t parse_i64(const char*s,int*ok){int64_t v=0;int neg=0;*ok=0;
 while(*s==' ')s++;if(*s=='-'){neg=1;s++;}
 if(*s<'0'||*s>'9')return 0;
 while(*s>='0'&&*s<='9'){v=v*10+(*s-'0');s++;}
 *ok=1;return neg?-v:v;}
static int64_t raiz_inteira(int64_t v){int64_t r=0;while((r+1)*(r+1)<=v)r++;return r;}

/* ---------- as 100 coisas (lista canonica) ---------- */
static const char*COISAS[100]={
"Arranque Multiboot1 (GRUB/QEMU)","Long mode x86_64","Paginacao identidade 4 GiB",
"GDT propria","Stack propria 16 KiB","Magic Multiboot validado",
"Mapa de memoria Multiboot lido","CPUID: fabricante","CPUID: familia/modelo",
"CPUID: flags (SSE e amigos)","IDT com 256 entradas","Excecoes CPU 0-19 com handler",
"Page fault com endereco CR2","GPF explicado em portugues","PIC remapeado (IRQ 32/40)",
"IRQ0 timer por interrupcao","PIT a 100 Hz","Uptime em ticks",
"Uptime formatado h/m/s","sleep com hlt (nao queima CPU)",
"IRQ1 teclado por interrupcao","Buffer circular de teclado","Shift maiusculas/simbolos",
"Caps Lock","Layout com c-cedilha","Backspace na linha",
"Historico com setas cima/baixo","Ctrl+C cancela a linha","Ctrl+L limpa o ecra",
"Tab completa comandos","VGA texto 80x25","Scroll do ecra",
"6 temas de cores","Cursor VGA por hardware","Serie COM1 (log)",
"Serie COM1 (entrada alternativa)","Framebuffer Bochs VBE detetado via PCI",
"Framebuffer 1024x768x32","Gradiente desenhado pixel a pixel",
"Janela+barra+dock desenhados (gfx)","Retangulos e pilulas graficas",
"Voltar ao texto apos gfx","Heap kmalloc (free-list)","kfree com fusao de blocos",
"Alocador de paginas 4 KiB (bitmap)","Comando mem: uso de memoria",
"memteste: aloca/liberta e verifica","memset/memcpy proprios",
"strlen/strcpy/strcmp proprios","printf minimo (%s %d %u %x %c)",
"ramfs: ficheiros em memoria","ls lista ficheiros","cat mostra ficheiro",
"escreve cria/substitui ficheiro","acrescenta texto a ficheiro","rm apaga ficheiro",
"cp copia ficheiro","mv renomeia ficheiro","cria ficheiro vazio (touch)",
"wc conta linhas/palavras/bytes","grep procura texto","head primeiras linhas",
"tail ultimas linhas","du tamanho total da ramfs","Ficheiros predefinidos de boas-vindas",
"Prompt explicito em portugues","ajuda detalhada por categorias",
"ajuda <comando> explica um comando","Comando desconhecido sugere o parecido",
"echo repete texto","limpa/clear","historico de comandos",
"Sinonimos PT/EN dos comandos","Variaveis da shell (define/mostra)",
"Calculadora de expressoes (calc)","Raiz quadrada inteira","Conversor de unidades",
"App Notas (ramfs)","Relogio real RTC (data/hora CMOS)","Cronometro",
"Temporizador com contagem","Jogo: adivinha o numero","Jogo: dados",
"Gerador de palavras-passe","Numeros primos","Fibonacci",
"Tabuada","Texto: maiusculas/minusculas/inverter","Contar letras de um texto",
"IMC (indice de massa corporal)","Percentagens","sistema: info completa",
"cpu: info do processador","pci: lista dispositivos PCI",
"reiniciar (reboot)","desligar (shutdown QEMU/ACPI)","beep no speaker",
"temas: lista e muda cores","versao/sobre","coisas: esta lista das 100"};

/* ---------- comandos: nome, sinonimo, explicacao ---------- */
struct comando{const char*nome;const char*uso;};
static const struct comando COMANDOS[]={
 {"ajuda","ajuda [comando] - mostra ajuda geral ou de um comando"},
 {"coisas","coisas [n] - lista as 100 coisas do kernel"},
 {"sobre","sobre - o que e o C_A Kernel"},
 {"versao","versao - versao do kernel"},
 {"sistema","sistema - CPU, RAM, uptime, heap, tudo"},
 {"cpu","cpu - fabricante, familia, modelo, flags"},
 {"mem","mem - memoria: RAM, heap, paginas"},
 {"memteste","memteste - testa kmalloc/kfree/paginas"},
 {"pci","pci - dispositivos PCI encontrados"},
 {"relogio","relogio - data/hora reais (RTC) + uptime"},
 {"uptime","uptime - ha quanto tempo o kernel arrancou"},
 {"echo","echo <texto> - repete o texto ($VAR expande)"},
 {"limpa","limpa - limpa o ecra (clear)"},
 {"historico","historico - comandos anteriores"},
 {"define","define NOME valor - variavel da shell"},
 {"mostra","mostra NOME - valor da variavel"},
 {"ls","ls - lista ficheiros da ramfs"},
 {"cat","cat <ficheiro> - mostra o conteudo"},
 {"escreve","escreve <ficheiro> <texto> - cria/substitui"},
 {"acrescenta","acrescenta <ficheiro> <texto> - junta no fim"},
 {"cria","cria <ficheiro> - ficheiro vazio"},
 {"rm","rm <ficheiro> - apaga"},
 {"cp","cp <origem> <destino> - copia"},
 {"mv","mv <antes> <depois> - renomeia"},
 {"wc","wc <ficheiro> - linhas palavras bytes"},
 {"grep","grep <texto> <ficheiro> - linhas com o texto"},
 {"head","head <ficheiro> - primeiras 5 linhas"},
 {"tail","tail <ficheiro> - ultimas 5 linhas"},
 {"du","du - tamanho total da ramfs"},
 {"calc","calc <expressao> - ex: calc (3+4)*5"},
 {"raiz","raiz <n> - raiz quadrada inteira"},
 {"converte","converte km 10 | mi 10 | c 20 | f 68 | mb 512"},
 {"notas","notas [escrever <texto>|apagar] - app Notas"},
 {"cronometro","cronometro - Enter para parar"},
 {"temporizador","temporizador <segundos> - contagem decrescente"},
 {"adivinha","adivinha - jogo: adivinha 1-100"},
 {"dados","dados [n] - lanca dados de 6 lados"},
 {"senha","senha [n] - gera palavra-passe de n letras"},
 {"primos","primos <n> - primos ate n"},
 {"fibonacci","fibonacci <n> - primeiros n numeros"},
 {"tabuada","tabuada <n> - tabuada do n"},
 {"maiusculas","maiusculas <texto>"},
 {"minusculas","minusculas <texto>"},
 {"inverter","inverter <texto> - texto ao contrario"},
 {"letras","letras <texto> - conta letras/palavras"},
 {"imc","imc <kg> <cm> - indice de massa corporal"},
 {"percentagem","percentagem <parte> <total>"},
 {"gfx","gfx - framebuffer grafico 1024x768"},
 {"temas","temas [nome] - lista/muda tema de cores"},
 {"beep","beep - apita no speaker"},
 {"reiniciar","reiniciar - reinicia o PC/VM"},
 {"desligar","desligar - desliga (QEMU/ACPI)"},
 {0,0}};
static const char*SINONIMOS[][2]={{"help","ajuda"},{"clear","limpa"},
 {"about","sobre"},{"version","versao"},{"history","historico"},
 {"notes","notas"},{"reboot","reiniciar"},{"halt","desligar"},
 {"shutdown","desligar"},{"clock","relogio"},{"memory","mem"},
 {"touch","cria"},{0,0}};
static char variaveis[8][2][64];
static const char*var_get(const char*nome){
 for(int i=0;i<8;i++)if(variaveis[i][0][0]&&kstrcmp(variaveis[i][0],nome)==0)return variaveis[i][1];
 return 0;}
static int distancia(const char*a,const char*b){
 int la=(int)kstrlen(a),lb=(int)kstrlen(b),d=la>lb?la-lb:lb-la;
 int m=la<lb?la:lb;for(int i=0;i<m;i++)if(a[i]!=b[i])d++;return d;}
static void erro_uso(const char*cmd){
 print_err("Erro: faltam argumentos ou estao errados.\n");
 for(int i=0;COMANDOS[i].nome;i++)if(kstrcmp(COMANDOS[i].nome,cmd)==0)
  kprintf("Uso certo: %s\n",COMANDOS[i].uso);
 print("Escreve ajuda ");print(cmd);print(" para mais detalhe.\n");}
static void erro_ficheiro(const char*nome){
 print_err("Erro: ficheiro nao encontrado: ");print(nome);print("\n");
 print("Ve os que existem com: ls\n");}
static char historico[16][128];static int hist_n=0;

static void cmd_ajuda(const char*arg){
 if(arg&&*arg){
  for(int i=0;COMANDOS[i].nome;i++)if(kstrcmp(COMANDOS[i].nome,arg)==0){
   print_accent(COMANDOS[i].nome);print("\n  ");print(COMANDOS[i].uso);print("\n");return;}
  print_err("Nao conheco esse comando: ");print(arg);print("\nEscreve ajuda para a lista.\n");return;}
 print_accent("=== Ajuda do C_A Kernel 0.2 ===\n");
 print("Escreve um comando e prime Enter. Tab completa, setas dao historico.\n\n");
 print_accent("Sistema: ");print("sistema cpu mem memteste pci relogio uptime versao sobre coisas\n");
 print_accent("Ficheiros (ramfs): ");print("ls cat escreve acrescenta cria rm cp mv wc grep head tail du\n");
 print_accent("Apps: ");print("calc raiz converte notas cronometro temporizador adivinha dados\n");
 print("      senha primos fibonacci tabuada maiusculas minusculas inverter\n");
 print("      letras imc percentagem gfx temas beep\n");
 print_accent("Shell: ");print("ajuda echo limpa historico define mostra\n");
 print_accent("Energia: ");print("reiniciar desligar\n");
 print("\nDetalhe de um comando: ajuda <comando>   Ex: ajuda calc\n");}
static void cmd_sistema(void){
 char vend[13];cpu_vendor(vend);
 print_accent("=== C_A Kernel 0.2 ===\n");
 kprintf("CPU: %s (x86_64 long mode)\n",vend);
 print("RAM total: ");print_u64(ram_total_bytes/(1024*1024));print(" MiB");
 kprintf(" (%u regioes no mapa Multiboot)\n",(unsigned)mmap_regioes);
 print("Uptime: ");print_uptime();print("\n");
 kprintf("Heap: %u/%u KiB usados. Paginas livres: %d/%d\n",
  (unsigned)(heap_usado/1024),(unsigned)(HEAP_SIZE/1024),paginas_livres(),PAGINAS);
 print("Interrupcoes: IDT 256, timer PIT 100 Hz, teclado IRQ1.\n");
 print("Framebuffer: ");print(fb_detetar()?"Bochs VBE detetado (comando gfx)\n":"nao detetado (so VGA texto)\n");
 print("Debian: continua no disco como fallback (GRUB).\n");}
static void cmd_cpu(void){
 char vend[13];cpu_vendor(vend);uint32_t a,b,c,d;cpuid(1,&a,&b,&c,&d);
 kprintf("Fabricante: %s\n",vend);
 kprintf("Familia %u, modelo %u, stepping %u\n",
  (unsigned)((a>>8)&15)+((a>>20)&255),(unsigned)(((a>>4)&15)|((a>>12)&0xF0)),(unsigned)(a&15));
 print("Flags:");if(d&(1<<25))print(" SSE");if(d&(1<<26))print(" SSE2");
 if(c&1)print(" SSE3");if(c&(1<<28))print(" AVX");if(d&(1<<9))print(" APIC");
 if(d&(1<<4))print(" TSC");print("\n");}
static void cmd_mem(void){
 print("RAM total: ");print_u64(ram_total_bytes/(1024*1024));print(" MiB\n");
 kprintf("Heap do kernel: %u KiB usados de %u KiB\n",
  (unsigned)(heap_usado/1024),(unsigned)(HEAP_SIZE/1024));
 kprintf("Paginas 4 KiB: %d livres de %d\n",paginas_livres(),PAGINAS);
 kprintf("Mapa Multiboot: %u regioes, flags %x\n",(unsigned)mmap_regioes,(unsigned)mb_flags);}
static void cmd_memteste(void){
 void*p1=kmalloc(1000),*p2=kmalloc(50000);void*pg=alloc_page();
 if(!p1||!p2||!pg){print_err("Erro: alocacao falhou.\n");return;}
 kmemset(p1,0xAB,1000);kmemset(p2,0xCD,50000);kmemset(pg,0xEF,4096);
 int ok=((uint8_t*)p1)[999]==0xAB&&((uint8_t*)p2)[49999]==0xCD&&((uint8_t*)pg)[4095]==0xEF;
 kfree(p1);kfree(p2);free_page(pg);
 if(ok)print_ok("memteste OK: kmalloc/kfree/pagina alocados, escritos, libertados.\n");
 else print_err("memteste FALHOU: memoria corrompida.\n");}
static void cmd_pci(void){int n=0;
 for(int slot=0;slot<32;slot++){if(!pci_existe(0,slot))continue;
  uint32_t id=pci_read(0,slot,0,0),cl=pci_read(0,slot,0,8);
  kprintf("PCI 00:%u.0 fabricante %x aparelho %x classe %x\n",
   (unsigned)slot,(unsigned)(id&0xFFFF),(unsigned)(id>>16),(unsigned)(cl>>16));n++;}
 kprintf("%d dispositivo(s) PCI no bus 0.\n",n);}
static void cmd_relogio(void){int dia,mes,ano,hora,min,seg;
 rtc_agora(&dia,&mes,&ano,&hora,&min,&seg);
 print("Data/hora reais (RTC): ");print_2dig(dia);putc_attr('/',attr);
 print_2dig(mes);putc_attr('/',attr);print_u64((uint64_t)ano);putc_attr(' ',attr);
 print_2dig(hora);putc_attr(':',attr);print_2dig(min);putc_attr(':',attr);print_2dig(seg);
 print("\nUptime do kernel: ");print_uptime();print("\n");}
/* separa primeiro argumento; devolve resto */
static char*arg1(char*arg,char*out,size_t max){
 while(*arg==' ')arg++;size_t i=0;
 while(arg[i]&&arg[i]!=' '&&i<max-1){out[i]=arg[i];i++;}
 out[i]=0;arg+=i;while(*arg==' ')arg++;return arg;}
static void run_command(char*line){
 while(*line==' ')line++;if(!*line)return;
 char cmd[32];char*arg=arg1(line,cmd,sizeof cmd);
 for(int i=0;SINONIMOS[i][0];i++)if(kstrcmp(cmd,SINONIMOS[i][0])==0)kstrcpy(cmd,SINONIMOS[i][1]);
 if(kstrcmp(cmd,"ajuda")==0)cmd_ajuda(arg);
 else if(kstrcmp(cmd,"coisas")==0){
  int ok;int64_t desde=parse_i64(arg,&ok);int ini=ok?(int)desde:1;
  if(ini<1)ini=1;if(ini>100)ini=100;
  print_accent("=== As 100 coisas do C_A Kernel 0.2 ===\n");
  for(int i=ini-1;i<100;i++){print_u64((uint64_t)(i+1));print(". ");print(COISAS[i]);print("\n");}}
 else if(kstrcmp(cmd,"sobre")==0){
  print("C_A Kernel: kernel unico do C_A OS, escrito de raiz (x86_64).\n");
  print("Meta do Miguel: TUDO no kernel, por fases - o Debian encolhe\n");
  print("a medida que o kernel cresce. Hoje: 100 coisas (comando coisas).\n");
  print("Honesto: ainda sem drivers/apps do Debian; ele e o fallback.\n");}
 else if(kstrcmp(cmd,"versao")==0)print("C_A Kernel 0.2 (x86_64, Multiboot, 100 coisas)\n");
 else if(kstrcmp(cmd,"sistema")==0)cmd_sistema();
 else if(kstrcmp(cmd,"cpu")==0)cmd_cpu();
 else if(kstrcmp(cmd,"mem")==0)cmd_mem();
 else if(kstrcmp(cmd,"memteste")==0)cmd_memteste();
 else if(kstrcmp(cmd,"pci")==0)cmd_pci();
 else if(kstrcmp(cmd,"relogio")==0)cmd_relogio();
 else if(kstrcmp(cmd,"uptime")==0){print("Uptime: ");print_uptime();print("\n");}
 else if(kstrcmp(cmd,"echo")==0){
  for(char*p=arg;*p;p++){if(*p=='$'){char nome[32];int i=0;p++;
    while((*p>='A'&&*p<='Z')||(*p>='a'&&*p<='z')||(*p>='0'&&*p<='9')||*p=='_'){
     if(i<31)nome[i++]=*p;p++;}nome[i]=0;p--;
    const char*v=var_get(nome);print(v?v:"");}
   else putc_attr(*p,attr);}print("\n");}
 else if(kstrcmp(cmd,"limpa")==0)clear();
 else if(kstrcmp(cmd,"historico")==0){
  for(int i=0;i<hist_n;i++){print_u64((uint64_t)(i+1));print("  ");print(historico[i]);print("\n");}}
 else if(kstrcmp(cmd,"define")==0){char nome[32];char*valor=arg1(arg,nome,sizeof nome);
  if(!nome[0]||!*valor){erro_uso(cmd);return;}
  for(int i=0;i<8;i++)if(!variaveis[i][0][0]||kstrcmp(variaveis[i][0],nome)==0){
   kstrncpy(variaveis[i][0],nome,63);kstrncpy(variaveis[i][1],valor,63);
   kprintf("Definido: $%s = %s\n",nome,valor);return;}
  print_err("Erro: sem espaco para mais variaveis (max 8).\n");}
 else if(kstrcmp(cmd,"mostra")==0){const char*v=var_get(arg);
  if(v){print(arg);print(" = ");print(v);print("\n");}
  else{print_err("Erro: variavel nao definida: ");print(arg);print("\nDefine com: define NOME valor\n");}}
 else if(kstrcmp(cmd,"ls")==0){int n=0;
  for(int i=0;i<MAX_FICHEIROS;i++)if(ramfs[i].usado){
   print(ramfs[i].nome);print("  (");print_u64(ramfs[i].tamanho);print(" bytes)\n");n++;}
  if(!n)print("(ramfs vazia - cria com: escreve nome.txt texto)\n");}
 else if(kstrcmp(cmd,"cat")==0){struct ficheiro*f=ramfs_procurar(arg);
  if(!f)erro_ficheiro(arg);else{print(f->dados);if(f->tamanho&&f->dados[f->tamanho-1]!='\n')print("\n");}}
 else if(kstrcmp(cmd,"escreve")==0||kstrcmp(cmd,"acrescenta")==0){
  char nome[32];char*texto=arg1(arg,nome,sizeof nome);
  if(!nome[0]||!*texto){erro_uso(cmd);return;}
  char buf[MAX_TAMANHO];kstrncpy(buf,texto,MAX_TAMANHO-2);
  size_t l=kstrlen(buf);buf[l++]='\n';buf[l]=0;
  if(ramfs_escrever(nome,buf,kstrcmp(cmd,"acrescenta")==0))
   kprintf("Guardado em %s (ramfs, some ao reiniciar).\n",nome);
  else print_err("Erro: ramfs cheia.\n");}
 else if(kstrcmp(cmd,"cria")==0){if(!*arg){erro_uso(cmd);return;}
  if(ramfs_criar(arg))kprintf("Ficheiro criado: %s\n",arg);else print_err("Erro: ramfs cheia.\n");}
 else if(kstrcmp(cmd,"rm")==0){struct ficheiro*f=ramfs_procurar(arg);
  if(!f)erro_ficheiro(arg);else{f->usado=0;f->tamanho=0;kprintf("Apagado: %s\n",arg);}}
 else if(kstrcmp(cmd,"cp")==0){char orig[32];char*dest=arg1(arg,orig,sizeof orig);
  struct ficheiro*f=ramfs_procurar(orig);
  if(!orig[0]||!*dest)erro_uso(cmd);
  else if(!f)erro_ficheiro(orig);
  else if(ramfs_escrever(dest,f->dados,0))kprintf("Copiado %s -> %s\n",orig,dest);
  else print_err("Erro: ramfs cheia.\n");}
 else if(kstrcmp(cmd,"mv")==0){char orig[32];char*dest=arg1(arg,orig,sizeof orig);
  struct ficheiro*f=ramfs_procurar(orig);
  if(!orig[0]||!*dest)erro_uso(cmd);
  else if(!f)erro_ficheiro(orig);
  else{kstrncpy(f->nome,dest,31);kprintf("Renomeado %s -> %s\n",orig,dest);}}
 else if(kstrcmp(cmd,"wc")==0){struct ficheiro*f=ramfs_procurar(arg);
  if(!f)erro_ficheiro(arg);
  else kprintf("%s: %d linhas, %d palavras, %u bytes\n",arg,
   contar_linhas(f->dados),contar_palavras(f->dados),(unsigned)f->tamanho);}
 else if(kstrcmp(cmd,"grep")==0){char termo[64];char*nome=arg1(arg,termo,sizeof termo);
  struct ficheiro*f=ramfs_procurar(nome);
  if(!termo[0]||!*nome)erro_uso(cmd);
  else if(!f)erro_ficheiro(nome);
  else{int achou=0;const char*p=f->dados;
   while(*p){const char*fim=p;while(*fim&&*fim!='\n')fim++;
    char linha[256];size_t n=(size_t)(fim-p);if(n>255)n=255;
    kmemcpy(linha,p,n);linha[n]=0;
    if(kstrstr(linha,termo)){print(linha);print("\n");achou=1;}
    p=*fim?fim+1:fim;}
   if(!achou)kprintf("Sem linhas com '%s' em %s.\n",termo,nome);}}
 else if(kstrcmp(cmd,"head")==0||kstrcmp(cmd,"tail")==0){
  struct ficheiro*f=ramfs_procurar(arg);
  if(!f)erro_ficheiro(arg);
  else{int total=contar_linhas(f->dados),linha=0;const char*p=f->dados;
   while(*p){const char*fim=p;while(*fim&&*fim!='\n')fim++;
    int mostrar=kstrcmp(cmd,"head")==0?linha<5:linha>=total-5;
    if(mostrar){for(const char*q=p;q<fim;q++)putc_attr(*q,attr);print("\n");}
    linha++;p=*fim?fim+1:fim;}}}
 else if(kstrcmp(cmd,"du")==0){size_t total=0;int n=0;
  for(int i=0;i<MAX_FICHEIROS;i++)if(ramfs[i].usado){total+=ramfs[i].tamanho;n++;}
  kprintf("ramfs: %d ficheiro(s), %u bytes no total.\n",n,(unsigned)total);}
 else if(kstrcmp(cmd,"calc")==0){if(!*arg){erro_uso(cmd);return;}
  calc_p=arg;calc_erro=0;int64_t v=calc_expr();
  if(calc_erro==2)print_err("Erro: divisao por zero nao existe. Tenta outro numero.\n");
  else if(calc_erro||*calc_p){print_err("Erro: expressao invalida. Ex: calc (3+4)*5\n");}
  else{print(arg);print(" = ");print_i64(v);print("\n");}}
 else if(kstrcmp(cmd,"raiz")==0){int ok;int64_t v=parse_i64(arg,&ok);
  if(!ok||v<0)erro_uso(cmd);
  else{int64_t r=raiz_inteira(v);kprintf("raiz(%d) = %d (resto %d)\n",(int)v,(int)r,(int)(v-r*r));}}
 else if(kstrcmp(cmd,"converte")==0){char un[16];char*num=arg1(arg,un,sizeof un);
  int ok;int64_t v=parse_i64(num,&ok);
  if(!ok)erro_uso(cmd);
  else if(kstrcmp(un,"km")==0)kprintf("%d km = %d milhas (aprox)\n",(int)v,(int)(v*621/1000));
  else if(kstrcmp(un,"mi")==0)kprintf("%d milhas = %d km (aprox)\n",(int)v,(int)(v*1609/1000));
  else if(kstrcmp(un,"c")==0)kprintf("%d C = %d F\n",(int)v,(int)(v*9/5+32));
  else if(kstrcmp(un,"f")==0)kprintf("%d F = %d C\n",(int)v,(int)((v-32)*5/9));
  else if(kstrcmp(un,"mb")==0)kprintf("%d MB = %d KiB = %d bytes\n",(int)v,(int)(v*1024),(int)(v*1048576));
  else{print_err("Erro: unidade desconhecida. Usa km, mi, c, f ou mb.\n");}}
 else if(kstrcmp(cmd,"notas")==0){
  if(starts(arg,"escrever ")){
   if(ramfs_escrever("notas.txt",arg+9,1)&&ramfs_escrever("notas.txt","\n",1))
    print_ok("Nota guardada (notas.txt na ramfs).\n");}
  else if(kstrcmp(arg,"apagar")==0){ramfs_escrever("notas.txt","",0);print("Notas apagadas.\n");}
  else{struct ficheiro*f=ramfs_procurar("notas.txt");
   print_accent("=== Notas ===\n");
   if(f&&f->tamanho)print(f->dados);else print("(sem notas - notas escrever <texto>)\n");}}
 else if(kstrcmp(cmd,"cronometro")==0){
  print("Cronometro a contar... prime Enter para parar.\n");
  uint64_t ini=ticks;int c;
  do{c=getkey_timeout(100);
   print("\rTempo: ");uint64_t s=(ticks-ini)/100;
   print_u64(s/60);putc_attr('m',attr);print_2dig((int)(s%60));putc_attr('s',attr);
   print("   ");}while(c!='\n'&&c!='\r');
  print("\nParou.\n");}
 else if(kstrcmp(cmd,"temporizador")==0){int ok;int64_t seg=parse_i64(arg,&ok);
  if(!ok||seg<=0||seg>3600){erro_uso(cmd);return;}
  for(int64_t s=seg;s>0;s--){print("\rFaltam ");print_i64(s);print("s...   ");
   if(getkey_timeout(1000)==3){print("\nCancelado (Ctrl+C).\n");return;}}
  print("\rAcabou o tempo!   \n");beep(880,300);}
 else if(kstrcmp(cmd,"adivinha")==0){
  int alvo=1+(int)(rng()%100),tentativas=0;
  print("Pensei num numero de 1 a 100. Escreve palpites (Ctrl+C sai).\n");
  for(;;){print("Palpite: ");char linha[16];int len=0,c;
   while((c=getkey())!='\n'&&c!='\r'){if(c==3){print("\nSaiste do jogo.\n");return;}
    if(c=='\b'){if(len>0){len--;putc_attr('\b',attr);}continue;}
    if(c>='0'&&c<='9'&&len<15){linha[len++]=(char)c;putc_attr((char)c,attr);}}
   linha[len]=0;print("\n");int ok;int64_t v=parse_i64(linha,&ok);
   if(!ok){print("Isso nao e um numero. Tenta outra vez.\n");continue;}
   tentativas++;
   if(v<alvo)print("Mais alto!\n");else if(v>alvo)print("Mais baixo!\n");
   else{kprintf("Acertaste em %d tentativa(s)! Era %d.\n",tentativas,alvo);beep(660,150);return;}}}
 else if(kstrcmp(cmd,"dados")==0){int ok;int64_t n=parse_i64(arg,&ok);
  if(!ok)n=1;if(n<1)n=1;if(n>20)n=20;int total=0;
  print("Dados:");for(int i=0;i<n;i++){int d=1+(int)(rng()%6);total+=d;
   putc_attr(' ',attr);putc_attr('[',attr);print_u64((uint64_t)d);putc_attr(']',attr);}
  kprintf("  total %d\n",total);}
 else if(kstrcmp(cmd,"senha")==0){int ok;int64_t n=parse_i64(arg,&ok);
  if(!ok)n=16;if(n<4)n=4;if(n>64)n=64;
  const char*abc="abcdefghjkmnpqrstuvwxyzABCDEFGHJKMNPQRSTUVWXYZ23456789";
  print("Palavra-passe gerada: ");
  for(int i=0;i<n;i++)putc_attr(abc[rng()%54],attr);
  print("\n(Nao fica guardada em lado nenhum.)\n");}
 else if(kstrcmp(cmd,"primos")==0){int ok;int64_t n=parse_i64(arg,&ok);
  if(!ok||n<2||n>100000){erro_uso(cmd);return;}
  int conta=0;for(int64_t i=2;i<=n;i++){int primo=1;
   for(int64_t j=2;j*j<=i;j++)if(i%j==0){primo=0;break;}
   if(primo){print_i64(i);putc_attr(' ',attr);conta++;}}
  kprintf("\n%d primo(s) ate %d.\n",conta,(int)n);}
 else if(kstrcmp(cmd,"fibonacci")==0){int ok;int64_t n=parse_i64(arg,&ok);
  if(!ok||n<1||n>90){erro_uso(cmd);return;}
  uint64_t a=0,b=1;for(int i=0;i<n;i++){print_u64(a);putc_attr(' ',attr);
   uint64_t t=a+b;a=b;b=t;}print("\n");}
 else if(kstrcmp(cmd,"tabuada")==0){int ok;int64_t n=parse_i64(arg,&ok);
  if(!ok){erro_uso(cmd);return;}
  for(int i=1;i<=10;i++)kprintf("%d x %d = %d\n",(int)n,i,(int)(n*i));}
 else if(kstrcmp(cmd,"maiusculas")==0||kstrcmp(cmd,"minusculas")==0){
  int mai=kstrcmp(cmd,"maiusculas")==0;
  for(char*p=arg;*p;p++){char c=*p;
   if(mai&&c>='a'&&c<='z')c-=32;if(!mai&&c>='A'&&c<='Z')c+=32;
   putc_attr(c,attr);}print("\n");}
 else if(kstrcmp(cmd,"inverter")==0){
  for(int i=(int)kstrlen(arg)-1;i>=0;i--)putc_attr(arg[i],attr);print("\n");}
 else if(kstrcmp(cmd,"letras")==0){
  kprintf("%u caracteres, %d palavras.\n",(unsigned)kstrlen(arg),contar_palavras(arg));}
 else if(kstrcmp(cmd,"imc")==0){char kg[16];char*cm=arg1(arg,kg,sizeof kg);
  int ok1,ok2;int64_t peso=parse_i64(kg,&ok1),altura=parse_i64(cm,&ok2);
  if(!ok1||!ok2||altura<=0){erro_uso(cmd);return;}
  int64_t imc=peso*10000/(altura*altura/100);
  kprintf("IMC aprox: %d - ",(int)imc);
  print(imc<18?"abaixo do peso\n":imc<25?"peso saudavel\n":imc<30?"excesso de peso\n":"obesidade\n");}
 else if(kstrcmp(cmd,"percentagem")==0){char parte[16];char*total=arg1(arg,parte,sizeof parte);
  int ok1,ok2;int64_t p=parse_i64(parte,&ok1),t=parse_i64(total,&ok2);
  if(!ok1||!ok2||t==0){erro_uso(cmd);return;}
  kprintf("%d de %d = %d%%\n",(int)p,(int)t,(int)(p*100/t));}
 else if(kstrcmp(cmd,"gfx")==0){
  if(!fb_demo()){print_err("Erro: framebuffer Bochs VBE nao detetado neste hardware.\n");
   print("Funciona no QEMU (std VGA). No OptiPlex pode nao existir.\n");}}
 else if(kstrcmp(cmd,"temas")==0){
  if(!*arg){print("Temas:");for(unsigned i=0;i<sizeof temas/sizeof temas[0];i++){
    putc_attr(' ',attr);print(temas[i].nome);}print("\nMuda com: temas <nome>\n");}
  else{int achou=0;
   for(unsigned i=0;i<sizeof temas/sizeof temas[0];i++)
    if(kstrcmp(arg,temas[i].nome)==0){attr=temas[i].base;attr_accent=temas[i].accent;
     attr_ok=temas[i].ok;attr_err=temas[i].err;achou=1;}
   if(achou){clear();kprintf("Tema mudado para %s.\n",arg);}
   else{print_err("Erro: tema desconhecido. Ve a lista com: temas\n");}}}
 else if(kstrcmp(cmd,"beep")==0){beep(880,200);print("Beep!\n");}
 else if(kstrcmp(cmd,"reiniciar")==0){
  print("A reiniciar... (o Debian e o kernel ficam no GRUB)\n");sleep_ms(300);
  outb(0x64,0xFE);for(;;)__asm__ volatile("hlt");}
 else if(kstrcmp(cmd,"desligar")==0){
  print("A desligar...\n");sleep_ms(300);
  outw(0x604,0x2000);outw(0xB004,0x2000);outl(0xCF9,0x0E);
  print("Nao consegui desligar por ACPI/QEMU. Podes desligar no botao.\n");}
 else{
  print_err("Erro: comando desconhecido: ");print(cmd);print("\n");
  const char*melhor=0;int melhor_d=100;
  for(int i=0;COMANDOS[i].nome;i++){int d=distancia(cmd,COMANDOS[i].nome);
   if(d<melhor_d){melhor_d=d;melhor=COMANDOS[i].nome;}}
  if(melhor&&melhor_d<=3){print("Querias dizer: ");print_accent(melhor);print(" ?\n");}
  print("Escreve ajuda para veres todos os comandos.\n");}}

/* ---------- shell: prompt explicito, historico, Tab ---------- */
static void prompt(void){
 print_accent("C_A Kernel");
 print(" [utilizador@cao-kernel ~]$ ");}
static void redesenhar(char*linha,int len,int*mostrado){
 for(int i=0;i<*mostrado;i++)putc_attr('\b',attr);
 for(int i=0;i<len;i++)putc_attr(linha[i],attr);
 for(int i=len;i<*mostrado;i++)putc_attr(' ',attr);
 for(int i=len;i<*mostrado;i++)putc_attr('\b',attr);
 *mostrado=len;}
void kernel_main(uint32_t magic,uint32_t info){
 serial_init();heap_init();multiboot_parse(magic,info);idt_init();ramfs_init();
 clear();
 print_accent("C_A Kernel 0.2");
 print(" - kernel unico do C_A OS (x86_64, long mode)\n");
 print("100 coisas implementadas. Debian continua fallback no GRUB.\n");
 char vend[13];cpu_vendor(vend);
 kprintf("CPU %s | RAM %u MiB | timer 100 Hz | teclado IRQ | ramfs pronta\n",
  vend,(unsigned)(ram_total_bytes/(1024*1024)));
 print_ok("Escreve ajuda e prime Enter. Tab completa, setas dao historico.\n\n");
 char linha[128];int len=0,mostrado=0,hist_pos=0;
 prompt();
 for(;;){
  int c=getkey();
  if(c=='\n'||c=='\r'){putc_attr('\n',attr);linha[len]=0;
   if(len>0){if(hist_n<16)kstrncpy(historico[hist_n++],linha,127);
    else{for(int i=0;i<15;i++)kstrcpy(historico[i],historico[i+1]);
     kstrncpy(historico[15],linha,127);}}
   hist_pos=hist_n;run_command(linha);len=0;mostrado=0;prompt();}
  else if(c==3){print("^C\n");len=0;mostrado=0;hist_pos=hist_n;prompt();}
  else if(c==12){clear();prompt();mostrado=0;redesenhar(linha,len,&mostrado);}
  else if(c==0x80||c==0x81){ /* setas cima/baixo */
   if(c==0x80&&hist_pos>0)hist_pos--;
   else if(c==0x81&&hist_pos<hist_n)hist_pos++;
   else continue;
   if(hist_pos<hist_n){kstrncpy(linha,historico[hist_pos],127);len=(int)kstrlen(linha);}
   else len=0;
   redesenhar(linha,len,&mostrado);}
  else if(c=='\t'){ /* completar comando */
   linha[len]=0;const char*unico=0;int conta=0;
   for(int i=0;COMANDOS[i].nome;i++)
    if(starts(COMANDOS[i].nome,linha)){unico=COMANDOS[i].nome;conta++;}
   if(conta==1){kstrncpy(linha,unico,120);len=(int)kstrlen(linha);
    linha[len++]=' ';linha[len]=0;redesenhar(linha,len,&mostrado);}
   else if(conta>1){print("\n");
    for(int i=0;COMANDOS[i].nome;i++)
     if(starts(COMANDOS[i].nome,linha)){print(COMANDOS[i].nome);print("  ");}
    print("\n");prompt();mostrado=0;redesenhar(linha,len,&mostrado);}
   else beep(220,60);}
  else if(c=='\b'||c==127){if(len>0){len--;linha[len]=0;redesenhar(linha,len,&mostrado);}}
  else if(c>=32&&c<127&&len<127){linha[len++]=(char)c;linha[len]=0;
   redesenhar(linha,len,&mostrado);}}}
