(function(){
"use strict";
var section=document.querySelector("[data-v86-lib]");
var statusEl=document.getElementById("vm-status");
var stopBtn=document.getElementById("vm-stop"),restartBtn=document.getElementById("vm-restart");
var emulator=null,libPromise=null;
function en(){return window.CAO_LANG==="en";}
function setStatus(s){statusEl.textContent=s;}
function T(pt,enText){return en()?enText:pt;}
function loadLib(){
 if(window.V86)return Promise.resolve();
 if(!libPromise)libPromise=new Promise(function(resolve,reject){
  var s=document.createElement("script");s.src=section.dataset.v86Lib;
  s.onload=resolve;s.onerror=function(){reject(new Error(T("não consegui carregar o v86 do CDN","could not load v86 from the CDN")));};
  document.head.appendChild(s);});
 return libPromise;
}
function destroyEmulator(){
 if(emulator){try{emulator.destroy();}catch(e){}emulator=null;}
 stopBtn.disabled=true;restartBtn.disabled=true;
}
function boot(cdrom,label){
 destroyEmulator();
 var ph=document.getElementById("vm-placeholder");if(ph)ph.remove();
 setStatus(T("A carregar v86 e a arrancar ","Loading v86 and starting ")+label+T(" … (emulação lenta, dá-lhe tempo)"," … (slow emulation, give it time)"));
 loadLib().then(function(){
  var ram=parseInt(document.getElementById("vm-ram").value,10)||512;
  emulator=new window.V86({
   wasm_path:section.dataset.v86Wasm,
   memory_size:ram*1024*1024,
   vga_memory_size:16*1024*1024,
   screen_container:document.getElementById("screen_container"),
   bios:{url:section.dataset.v86Bios},
   vga_bios:{url:section.dataset.v86Vgabios},
   cdrom:cdrom,
   boot_order:0x123,
   autostart:true
  });
  stopBtn.disabled=false;restartBtn.disabled=false;
  emulator.add_listener("emulator-ready",function(){setStatus(T("A correr: ","Running: ")+label+T(" — clica no ecrã para o teclado entrar na VM."," — click the screen so the keyboard goes to the VM."));});
 }).catch(function(err){setStatus(T("Erro: ","Error: ")+err.message);});
}
document.getElementById("vm-file").addEventListener("change",function(e){
 var f=e.target.files&&e.target.files[0];if(!f)return;
 if(f.size>1500*1024*1024){setStatus(T("Ficheiro grande demais para a memória do browser (","File too large for browser memory (")+Math.round(f.size/1048576)+T(" MB). Usa uma ISO pequena de 32 bits."," MB). Use a small 32-bit ISO."));return;}
 setStatus(T("A ler ","Reading ")+f.name+" ("+Math.round(f.size/1048576)+" MB)…");
 f.arrayBuffer().then(function(buf){boot({buffer:buf},f.name);})
  .catch(function(err){setStatus(T("Erro a ler o ficheiro: ","Error reading the file: ")+err.message);});
});
function bootUrl(url){
 if(!/^https:\/\//.test(url)){setStatus(T("O URL tem de começar por https://","The URL must start with https://"));return;}
 setStatus(T("A verificar o tamanho da ISO (streaming por intervalos)…","Checking the ISO size (range streaming)…"));
 fetch(url,{method:"HEAD"}).then(function(r){
  var size=parseInt(r.headers.get("content-length")||"0",10);
  if(!r.ok||!size)throw new Error(T("sem tamanho legível (CORS/HEAD) — o streaming precisa de content-length","no readable size (CORS/HEAD) — streaming needs content-length"));
  boot({url:url,async:true,size:size},url+" ("+Math.round(size/1048576)+" MB, streaming)");
 }).catch(function(err){setStatus(T("Erro: ","Error: ")+err.message+T(" (releases do GitHub nao dao CORS a outros sites; usa o botao Arrancar C_A OS i386 ou escolhe o ficheiro)"," (GitHub releases do not give CORS to other sites; use the Start C_A OS i386 button or choose the file)"));});
}
function bootEmbedded(){
 var n=parseInt(section.dataset.isoPartes||"0",10),base=section.dataset.isoBase||"vm-iso/parte-";
 if(!n){setStatus(T("ISO embutida nao configurada.","Embedded ISO not configured."));return;}
 setStatus(T("A descarregar a ISO i386 deste site (11 partes, ~7 MB)...","Downloading the i386 ISO from this site (11 parts, ~7 MB)..."));
 var jobs=[];for(var i=0;i<n;i++){(function(k){
  jobs.push(fetch(base+(k<10?"0":"")+k+".txt").then(function(r){
   if(!r.ok)throw new Error(T("parte ","part ")+k+" HTTP "+r.status);return r.text();}));})(i);}
 Promise.all(jobs).then(function(texts){
  var b64=texts.join("").replace(/\s+/g,"");
  var bin=atob(b64),buf=new Uint8Array(bin.length);
  for(var i=0;i<bin.length;i++)buf[i]=bin.charCodeAt(i);
  boot({buffer:buf.buffer},T("C_A OS i386 embutida (","Embedded C_A OS i386 (")+Math.round(buf.length/1048576)+" MB)");
 }).catch(function(err){setStatus(T("Erro a descarregar a ISO embutida: ","Error downloading the embedded ISO: ")+err.message);});
}
document.getElementById("vm-start-default").addEventListener("click",bootEmbedded);
document.getElementById("vm-start-url").addEventListener("click",function(){
 bootUrl(document.getElementById("vm-url").value.trim());});
stopBtn.addEventListener("click",function(){destroyEmulator();setStatus(T("Parado.","Stopped."));});
restartBtn.addEventListener("click",function(){if(emulator)emulator.restart();});
var isoParam=new URLSearchParams(location.search).get("iso");
if(isoParam){document.getElementById("vm-url").value=isoParam;bootUrl(isoParam);}
})();
