(function(){
"use strict";
var section=document.querySelector("[data-v86-lib]");
var statusEl=document.getElementById("vm-status");
var stopBtn=document.getElementById("vm-stop"),restartBtn=document.getElementById("vm-restart");
var emulator=null,libPromise=null;
function setStatus(s){statusEl.textContent=s;}
function loadLib(){
 if(window.V86)return Promise.resolve();
 if(!libPromise)libPromise=new Promise(function(resolve,reject){
  var s=document.createElement("script");s.src=section.dataset.v86Lib;
  s.onload=resolve;s.onerror=function(){reject(new Error("não consegui carregar o v86 do CDN"));};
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
 setStatus("A carregar v86 e a arrancar "+label+" … (emulação lenta, dá-lhe tempo)");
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
  emulator.add_listener("emulator-ready",function(){setStatus("A correr: "+label+" — clica no ecrã para o teclado entrar na VM.");});
 }).catch(function(err){setStatus("Erro: "+err.message);});
}
document.getElementById("vm-file").addEventListener("change",function(e){
 var f=e.target.files&&e.target.files[0];if(!f)return;
 if(f.size>1500*1024*1024){setStatus("Ficheiro grande demais para a memória do browser ("+Math.round(f.size/1048576)+" MB). Usa uma ISO pequena de 32 bits.");return;}
 setStatus("A ler "+f.name+" ("+Math.round(f.size/1048576)+" MB)…");
 f.arrayBuffer().then(function(buf){boot({buffer:buf},f.name);})
  .catch(function(err){setStatus("Erro a ler o ficheiro: "+err.message);});
});
function bootUrl(url){
 if(!/^https:\/\//.test(url)){setStatus("O URL tem de começar por https://");return;}
 setStatus("A verificar o tamanho da ISO (streaming por intervalos)…");
 fetch(url,{method:"HEAD"}).then(function(r){
  var size=parseInt(r.headers.get("content-length")||"0",10);
  if(!r.ok||!size)throw new Error("sem tamanho legível (CORS/HEAD) — o streaming precisa de content-length");
  boot({url:url,async:true,size:size},url+" ("+Math.round(size/1048576)+" MB, streaming)");
 }).catch(function(err){setStatus("Erro: "+err.message+" (releases do GitHub nao dao CORS a outros sites; usa o botao Arrancar C_A OS i386 ou escolhe o ficheiro)");});
}
function bootEmbedded(){
 var n=parseInt(section.dataset.isoPartes||"0",10),base=section.dataset.isoBase||"vm-iso/parte-";
 if(!n){setStatus("ISO embutida nao configurada.");return;}
 setStatus("A descarregar a ISO i386 deste site (11 partes, ~7 MB)...");
 var jobs=[];for(var i=0;i<n;i++){(function(k){
  jobs.push(fetch(base+(k<10?"0":"")+k+".txt").then(function(r){
   if(!r.ok)throw new Error("parte "+k+" HTTP "+r.status);return r.text();}));})(i);}
 Promise.all(jobs).then(function(texts){
  var b64=texts.join("").replace(/\s+/g,"");
  var bin=atob(b64),buf=new Uint8Array(bin.length);
  for(var i=0;i<bin.length;i++)buf[i]=bin.charCodeAt(i);
  boot({buffer:buf.buffer},"C_A OS i386 embutida ("+Math.round(buf.length/1048576)+" MB)");
 }).catch(function(err){setStatus("Erro a descarregar a ISO embutida: "+err.message);});
}
document.getElementById("vm-start-default").addEventListener("click",bootEmbedded);
document.getElementById("vm-start-url").addEventListener("click",function(){
 bootUrl(document.getElementById("vm-url").value.trim());});
stopBtn.addEventListener("click",function(){destroyEmulator();setStatus("Parado.");});
restartBtn.addEventListener("click",function(){if(emulator)emulator.restart();});
var isoParam=new URLSearchParams(location.search).get("iso");
if(isoParam){document.getElementById("vm-url").value=isoParam;bootUrl(isoParam);}
/* Terminal de demonstração */
var out=document.getElementById("vm-out"),form=document.getElementById("vm-form"),input=document.getElementById("vm-in");
function print(s){out.textContent+=s+"\n";out.scrollTop=out.scrollHeight;}
print("C_A OS 2.9 build 31 — terminal de demonstração");
print("Hey! Escreve help. Para a ISO real, usa os controlos acima.");
function run(raw){
 var parts=raw.trim().split(/\s+/),cmd=(parts[0]||"").toLowerCase(),arg=parts.slice(1).join(" ");
 print("cao@browser:~$ "+raw);
 if(cmd==="help")print("help versao apps sobre data limpar eco <texto>");
 else if(cmd==="versao")print("C_A OS 2.9 build 31 (demo no browser)");
 else if(cmd==="apps")print("89 apps na loja · Terminal · Ficheiros · Notas · Loja · Definições");
 else if(cmd==="sobre")print("C_A Studios. ISO completa em Descarregar; aqui, v86 + demo leve.");
 else if(cmd==="data")print(new Date().toLocaleString("pt-PT"));
 else if(cmd==="limpar")out.textContent="";
 else if(cmd==="eco")print(arg);
 else if(cmd)print("Comando desconhecido: "+cmd+" (help)");
}
form.addEventListener("submit",function(e){e.preventDefault();run(input.value);input.value="";});
})();
