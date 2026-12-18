(function(){
"use strict";
var out=document.getElementById("vm-out"),form=document.getElementById("vm-form"),input=document.getElementById("vm-in");
function print(s){out.textContent+=s+"\n";out.scrollTop=out.scrollHeight;}
print("C_A OS 2.9 build 31 — VM no browser (demonstração)");
print("Hey! Terminal local, sem servidor. Escreve help.");
function run(raw){
 var parts=raw.trim().split(/\s+/),cmd=(parts[0]||"").toLowerCase(),arg=parts.slice(1).join(" ");
 print("cao@browser:~$ "+raw);
 if(cmd==="help")print("help versao apps sobre data limpar eco <texto>");
 else if(cmd==="versao")print("C_A OS 2.9 build 31 (demo no browser)");
 else if(cmd==="apps")print("69 apps na loja · Terminal · Ficheiros · Notas · Loja · Definições");
 else if(cmd==="sobre")print("C_A Studios. Linux real: descarrega a ISO. Aqui: demo local honesta.");
 else if(cmd==="data")print(new Date().toLocaleString("pt-PT"));
 else if(cmd==="limpar")out.textContent="";
 else if(cmd==="eco")print(arg);
 else if(cmd)print("Comando desconhecido: "+cmd+" (help)");
}
form.addEventListener("submit",function(e){e.preventDefault();run(input.value);input.value="";input.focus();});
input.focus();
})();
