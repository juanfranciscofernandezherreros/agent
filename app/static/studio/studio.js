"use strict";
const $=id=>document.getElementById(id);
let token="", busy=false;
const controls=["workspace","profile","list","send","find"];
function enable(value){for(const id of controls) $(id).disabled=!value;}
function status(text){$("status").textContent=text;}
async function request(path,data){
  const res=await fetch("/studio/api/"+path,{method:data===undefined?"GET":"POST",headers:{"Authorization":"Bearer "+token,"Content-Type":"application/json"},body:data===undefined?undefined:JSON.stringify(data),cache:"no-store"});
  if(!res.ok){const error=await res.json().catch(()=>({}));throw Error(typeof error.detail==="string"?error.detail:"Error HTTP "+res.status);}
  return res.json();
}
function workspace(){return Number($("workspace").value);}
function options(element,items){element.replaceChildren();for(const [value,name] of items){const opt=document.createElement("option");opt.value=value;opt.textContent=name;element.append(opt);}}
async function operation(fn){if(busy)return;busy=true;enable(false);status("Trabajando…");try{await fn();status("Listo");}catch(err){status(err.message);}finally{busy=false;enable(Boolean(token)&&$("workspace").options.length>0);}}
function message(who,content){const item=document.createElement("div");item.className="message";const title=document.createElement("strong");title.textContent=who;item.append(title,document.createTextNode(content));$("conversation").append(item);$("conversation").scrollTop=$("conversation").scrollHeight;}
function show(title,data){$("resultTitle").textContent=title;$("result").textContent=typeof data==="string"?data:JSON.stringify(data,null,2);}
async function list(){const data=await request("tool",{workspace:workspace(),action:{action:"list"}});$("files").replaceChildren();for(const path of data.files){const button=document.createElement("button");button.textContent=path;button.type="button";button.addEventListener("click",()=>operation(async()=>{const result=await request("tool",{workspace:workspace(),action:{action:"read",path}});show(path,result.lines.map(line=>line.line+"  "+line.text).join("\n"));}));$("files").append(button);}if(data.truncated){const p=document.createElement("p");p.textContent="Listado parcial";$("files").append(p);}}
$("connect").addEventListener("submit",event=>{event.preventDefault();operation(async()=>{token=$("token").value;try{const data=await request("workspaces");options($("workspace"),data.workspaces.map(x=>[x.id,x.name]));options($("profile"),data.profiles.map(x=>[x,x]));$("token").value="";$("files").replaceChildren();$("conversation").replaceChildren();show("Resultados",data.workspaces.length?"Selecciona un archivo.":"No hay repositorios autorizados.");if(data.workspaces.length)await list();}catch(err){token="";$("workspace").replaceChildren();$("profile").replaceChildren();$("files").replaceChildren();$("conversation").replaceChildren();show("Resultados","Sin conexión");throw err;}});});
$("list").addEventListener("click",()=>operation(list));
$("workspace").addEventListener("change",()=>operation(async()=>{$("conversation").replaceChildren();show("Resultados","Selecciona un archivo.");await list();}));
$("search").addEventListener("submit",event=>{event.preventDefault();operation(async()=>{const kind=$("kind").value;const value=$("query").value;const action=kind==="impact"?{action:kind,path:value}:{action:kind,query:value};show("Resultados",await request("tool",{workspace:workspace(),action}));});});
$("chat").addEventListener("submit",event=>{event.preventDefault();operation(async()=>{const task=$("task").value;message("Tú",task);const result=await request("chat",{workspace:workspace(),profile:$("profile").value,task,consent:$("consent").checked});message("Agent · "+result.status,result.answer+"\n\nHerramientas: "+result.steps.join(", "));$("task").value="";});});
