/* C_A OS i386 - desktop grafico freestanding (framebuffer /dev/fb0).
   Sem libc: syscalls i386 diretas. Compila com gcc -m32 -nostdlib.
   Setas/Tab mudam app, Enter abre, Q sai para o terminal. */
#include "font.h"
typedef unsigned int u32; typedef unsigned short u16; typedef unsigned char u8;
static int sys3(int n,int a,int b,int c){int r;__asm__ volatile("int $0x80":"=a"(r):"a"(n),"b"(a),"c"(b),"d"(c));return r;}
static int sys6(int n,int a,int b,int c,int d,int e,int f){int r;__asm__ volatile("push %%ebp; mov %7,%%ebp; int $0x80; pop %%ebp":"=a"(r):"a"(n),"b"(a),"c"(b),"d"(c),"S"(d),"D"(e),"g"(f):"memory");return r;}
#define SYS_exit 1
#define SYS_read 3
#define SYS_write 4
#define SYS_open 5
#define SYS_close 6
#define SYS_time 13
#define SYS_ioctl 54
#define SYS_mmap 192
#define SYS_nanosleep 162
#define SYS_select 142
struct fb_var{ u32 xres,yres,xres_v,yres_v,xoff,yoff,bpp,gray; u32 red_off,red_len,red_msb,green_off,green_len,green_msb,blue_off,blue_len,blue_msb,trans_off,trans_len,trans_msb; u32 nonstd,activate,height,width,accel,vmode,rotate,colorspace,res[4]; };
struct fb_fix{ char id[16]; u32 smem_start,smem_len,type,type_aux,visual,xpan,ypan,ywrap,line_length,mmio_start,mmio_len,accel,cap,res[2]; };
static u8 *FB; static int W,H,BPP,STRIDE,RO,GO,BO;
static u32 col(int r,int g,int b){
  if(BPP==32) return (r<<RO)|(g<<GO)|(b<<BO);
  if(BPP==24) return (r<<RO)|(g<<GO)|(b<<BO);
  if(BPP==16) return ((r>>3)<<11)|((g>>2)<<5)|(b>>3);
  return r;
}
static void px(int x,int y,u32 c){
  if(x<0||y<0||x>=W||y>=H) return;
  u8*p=FB+y*STRIDE+x*(BPP/8);
  if(BPP==32||BPP==24){ p[0]=c; p[1]=c>>8; p[2]=c>>16; if(BPP==32)p[3]=0; }
  else if(BPP==16){ *(u16*)p=c; }
  else *p=c;
}
static void rect(int x,int y,int w,int h,u32 c){ for(int j=0;j<h;j++) for(int i=0;i<w;i++) px(x+i,y+j,c); }
static void rrect(int x,int y,int w,int h,int r,u32 c){
  for(int j=0;j<h;j++) for(int i=0;i<w;i++){
    int dx=i<r?r-i:(i>=w-r?i-(w-r-1):0), dy=j<r?r-j:(j>=h-r?j-(h-r-1):0);
    if(dx*dx+dy*dy<=r*r) px(x+i,y+j,c);
  }
}
static int slen(const char*s){int n=0;while(s[n])n++;return n;}
static void text(int x,int y,const char*s,u32 c,int scale){
  for(int k=0;s[k];k++){
    unsigned char ch=s[k]; if(ch<32||ch>126)ch='?';
    const u8*g=FONT[ch-32];
    for(int j=0;j<16;j++) for(int i=0;i<8;i++) if(g[j]&(0x80>>i))
      rect(x+k*8*scale+i*scale,y+j*scale,scale,scale,c);
  }
}
static void num2(char*buf,int v){ buf[0]='0'+(v/10)%10; buf[1]='0'+v%10; buf[2]=0; }
static const char*APPS[]={"Terminal","Ficheiros","Notas","Relogio","Ajuda","Sobre"};
static const char*DESC[]={
 "Shell busybox completo (Q sai do desktop)",
 "ls / cat - explora o sistema de ficheiros",
 "Editor vi incluido no busybox",
 "Hora do sistema em tempo real",
 "Comandos C_A: ajuda versao sobre apps",
 "C_A OS i386 Edicao Browser - C_A Studios"};
static const int ACOL[][3]={{40,40,46},{245,166,35},{80,200,120},{90,160,255},{180,120,255},{255,100,120}};
static int sel=0, opened=-1;
static void draw(void){
  /* wallpaper gradiente laranja/escuro */
  for(int y=0;y<H;y++){
    int t=y*255/H;
    u32 c=col(30+t/3,16+t/8,40-t/10);
    rect(0,y,W,1,c);
  }
  /* circulo decorativo */
  int cx=W*3/4, cy=H/3, r=H/4;
  for(int j=-r;j<r;j++) for(int i=-r;i<r;i++) if(i*i+j*j<r*r) px(cx+i,cy+j,col(245,120,30));
  /* barra superior */
  rect(0,0,W,28,col(18,18,22));
  text(12,6,"C_A OS",col(255,150,40),1);
  text(70,6,"Desktop i386",col(230,230,230),1);
  int t=sys3(SYS_time,0,0,0); int hh=(t/3600)%24, mm=(t/60)%60;
  char hb[3],mb[3],clock[8]; num2(hb,hh); num2(mb,mm);
  clock[0]=hb[0];clock[1]=hb[1];clock[2]=':';clock[3]=mb[0];clock[4]=mb[1];clock[5]=0;
  text(W-60,6,clock,col(255,255,255),1);
  /* relogio grande */
  text(40,60,clock,col(255,255,255),6);
  text(42,170,"Hey! Bem-vindo ao C_A OS",col(255,210,160),2);
  text(42,210,"Setas: escolher app   Enter: abrir   Q: terminal",col(220,220,220),1);
  /* janela da app aberta */
  if(opened>=0){
    int wx=W/2-220, wy=H/2-110;
    rrect(wx,wy,440,220,14,col(245,245,248));
    rect(wx,wy,440,36,col(30,30,36));
    text(wx+16,wy+10,APPS[opened],col(255,255,255),1);
    rect(wx+16,wy+48,14,14,col(255,90,90)); rect(wx+38,wy+48,14,14,col(255,200,60)); rect(wx+60,wy+48,14,14,col(90,210,120));
    /* descricao com quebra simples */
    const char*d=DESC[opened]; char line[52]; int li=0, ly=wy+84;
    for(int i=0;;i++){
      if(d[i]==' '||d[i]==0){
        if(li>42){ line[li]=0; text(wx+20,ly,line,col(40,40,46),1); ly+=22; li=0; }
        if(d[i]==0) break;
      }
      if(li<50) line[li++]=d[i];
    }
    if(li){ line[li]=0; text(wx+20,ly,line,col(40,40,46),1); }
    if(opened==3) text(wx+20,wy+150,clock,col(245,120,30),4);
    text(wx+20,wy+192,"Esc: fechar janela",col(120,120,130),1);
  }
  /* dock */
  int dw=6*76+20, dx=(W-dw)/2, dy=H-100;
  rrect(dx,dy,dw,80,18,col(24,24,30));
  for(int i=0;i<6;i++){
    int ix=dx+14+i*76;
    if(i==sel) rrect(ix-4,dy+4,68,72,14,col(255,140,30));
    rrect(ix,dy+10,60,52,12,col(ACOL[i][0],ACOL[i][1],ACOL[i][2]));
    char init[2]; init[0]=APPS[i][0]; init[1]=0;
    text(ix+18,dy+22,init,col(255,255,255),3);
    int tw=slen(APPS[i])*8;
    text(ix+30-tw/2,dy+64,APPS[i],i==sel?col(20,20,20):col(230,230,230),1);
  }
}
static int readkey(void){
  /* select com timeout 1s para relogio atualizar */
  int fds[32]; for(int i=0;i<32;i++)fds[i]=0; fds[0]=1;
  int tv[2]; tv[0]=1; tv[1]=0;
  int r=sys3(SYS_select,1,(int)fds,0);
  (void)r;
  /* select signature: nfds, readfds, writefds, exceptfds, timeout - via sys6 */
  return -2;
}
void _start(void){
  int fd=sys3(SYS_open,(int)"/dev/fb0",2,0);
  if(fd<0){ sys3(SYS_write,2,(int)"desktop: sem /dev/fb0\n",22); sys3(SYS_exit,1,0,0); }
  struct fb_var v; struct fb_fix f;
  sys3(SYS_ioctl,fd,0x4600,(int)&v);
  sys3(SYS_ioctl,fd,0x4602,(int)&f);
  W=v.xres; H=v.yres; BPP=v.bpp; STRIDE=f.line_length?f.line_length:W*(BPP/8);
  RO=v.red_off; GO=v.green_off; BO=v.blue_off;
  int len=f.smem_len;
  int addr=sys6(SYS_mmap,0,len,3,1,fd,0); /* PROT_READ|WRITE, MAP_SHARED */
  if(addr<0 && addr>-4096){ sys3(SYS_write,2,(int)"desktop: mmap falhou\n",21); sys3(SYS_exit,1,0,0); }
  FB=(u8*)addr;
  /* terminal raw */
  int tty=sys3(SYS_open,(int)"/dev/tty0",2,0);
  if(tty<0) tty=0;
  char termios[64], orig[64];
  sys3(SYS_ioctl,tty,0x5401,(int)orig);
  for(int i=0;i<64;i++)termios[i]=orig[i];
  termios[12]&=~0x0A; /* ICANON|ECHO em c_lflag (offset 12) */
  sys3(SYS_ioctl,tty,0x5402,(int)termios);
  sys3(SYS_write,tty,(int)"\033[?25l",6);
  draw();
  for(;;){
    int fds[32]; for(int i=0;i<32;i++)fds[i]=0; fds[0]=1<<(tty&31);
    int tv[2]; tv[0]=1; tv[1]=0;
    int r=sys6(SYS_select,tty+1,(int)fds,0,0,(int)tv,0);
    if(r<=0){ draw(); continue; }
    char buf[16]; int n=sys3(SYS_read,tty,(int)buf,16);
    if(n<=0) continue;
    if(buf[0]=='q'||buf[0]=='Q') break;
    if(buf[0]==27 && n==1){ opened=-1; }
    else if(buf[0]==27 && n>=3 && buf[1]=='['){
      if(buf[2]=='C') sel=(sel+1)%6;
      else if(buf[2]=='D') sel=(sel+5)%6;
      else if(buf[2]=='B') sel=(sel+1)%6;
      else if(buf[2]=='A') sel=(sel+5)%6;
    }
    else if(buf[0]=='\t') sel=(sel+1)%6;
    else if(buf[0]=='\n'||buf[0]=='\r') opened=sel;
    else if(buf[0]>='1'&&buf[0]<='6'){ sel=buf[0]-'1'; opened=sel; }
    draw();
  }
  sys3(SYS_ioctl,tty,0x5402,(int)orig);
  sys3(SYS_write,tty,(int)"\033[?25h\033[2J\033[H",13);
  sys3(SYS_exit,0,0,0);
}
