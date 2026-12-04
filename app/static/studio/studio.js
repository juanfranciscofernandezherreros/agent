"use strict";
const $=id=>document.getElementById(id);
let token="",busy=false,groups=[],projects=[],groupId=null,selected=new Set();
function status(message,state="ready"){$("gitlabStatus").textContent=message;$("statusDot").dataset.state=state;}
function empty(host,message){const el=document.createElement("div");el.className="empty";el.textContent=message;host.append(el);}
function rowIcon(kind){const box=document.createElement("span");box.className="row-icon";box.setAttribute("aria-hidden","true");const ns="http://www.w3.org/2000/svg";const svg=document.createElementNS(ns,"svg");svg.setAttribute("viewBox","0 0 24 24");const path=document.createElementNS(ns,"path");path.setAttribute("d",kind==="folder"?"M3 7a2 2 0 0 1 2-2h5l2 2h7a2 2 0 0 1 2 2v10H3Z":"M6 3h13v18H6a3 3 0 0 1 0-6h13M6 3a3 3 0 0 0-3 3v12M8 7h7");svg.append(path);box.append(svg);return box;}
function rowText(name,path){const box=document.createElement("span");box.className="row-text";const title=document.createElement("strong");title.textContent=name;box.append(title);if(path&&path!==name){const detail=document.createElement("small");detail.textContent=path;box.append(detail);}return box;}
function canContinue(){return !busy && groupId!==null && selected.size>0;}
function syncContinue(){const button=$("continueMenu");button.disabled=!canContinue();button.textContent=selected.size?"Continuar al menú ("+selected.size+") →":"Selecciona un repositorio para continuar";}
function controls(){
 const ready=!!token&&!busy;
 syncContinue();
 $("backSelection").disabled=busy;
 $("runOperation").disabled=!ready;
 for(const button of $("operationCards").querySelectorAll("button"))button.disabled=!ready;
 $("gitlabReload").disabled=!ready;
 $("selectAll").disabled=!ready||!visibleProjects().length;
 $("clearSelection").disabled=!ready||!selected.size;
 for(const input of $("gitlabProjects").querySelectorAll("input"))input.disabled=!ready;
 for(const button of $("gitlabGroups").querySelectorAll("button"))button.disabled=!ready;
}
async function request(path,data){
 const response=await fetch("/studio/api/"+path,{method:data===undefined?"GET":"POST",headers:{Authorization:"Bearer "+token,"Content-Type":"application/json"},body:data===undefined?undefined:JSON.stringify(data),cache:"no-store"});
 if(!response.ok){const error=await response.json().catch(()=>({}));throw Error(typeof error.detail==="string"?error.detail:"Error HTTP "+response.status);}
 return response.json();
}
async function operation(fn){
 if(busy)return;
 busy=true;controls();
 try{await fn();}catch(error){status(error.message,"error");}finally{busy=false;controls();}
}
function visibleProjects(){const q=$("projectSearch").value.toLowerCase();return projects.filter(p=>p.name.toLowerCase().includes(q));}
function renderGroups(){
 const host=$("gitlabGroups");host.replaceChildren();
 const q=$("groupSearch").value.toLowerCase();
 for(const group of groups.filter(g=>(g.name+" "+g.full_path).toLowerCase().includes(q))){
  const button=document.createElement("button");button.type="button";button.className="gitlab-row"+(groupId===group.id?" selected":"");const arrow=document.createElement("span");arrow.className="row-arrow";arrow.textContent="›";arrow.setAttribute("aria-hidden","true");button.append(rowIcon("folder"),rowText(group.name,group.full_path),arrow);
  button.setAttribute("aria-pressed",String(groupId===group.id));
  button.addEventListener("click",()=>operation(async()=>{
   groupId=group.id;projects=[];selected.clear();$("projectTitle").textContent="Repositorios";$("groupPath").textContent=group.full_path;$("projectSearch").value="";
   renderGroups();renderProjects();status("Cargando repositorios…","busy");
   const result=await request("gitlab/groups/"+group.id+"/projects");projects=result.projects;renderProjects();status("Selecciona uno o varios repositorios.");
  }));host.append(button);
 }
 if(!host.children.length)empty(host,busy?"Cargando grupos…":"No hay grupos que mostrar.");$("groupCount").textContent=groups.length;
 controls();
}
function renderProjects(){
 const host=$("gitlabProjects");host.replaceChildren();
 for(const project of visibleProjects()){
  const label=document.createElement("label");label.className="gitlab-project";
  const checkbox=document.createElement("input");checkbox.type="checkbox";checkbox.value=String(project.id);checkbox.checked=selected.has(project.id);
  checkbox.addEventListener("change",()=>{if(checkbox.checked)selected.add(project.id);else selected.delete(project.id);updateCount();syncContinue();controls();});
  label.append(checkbox,rowIcon("repo"),rowText(project.name.split("/").pop(),project.name));host.append(label);
 }
 if(!host.children.length)empty(host,groupId===null?"Selecciona un grupo de la lista.":busy?"Cargando repositorios…":"No hay repositorios que mostrar.");
 updateCount();controls();
}
function updateCount(){$("repoCount").textContent=projects.length;$("projectCount").textContent=projects.length+" repositorios · "+selected.size+" seleccionados";syncContinue();}
async function loadGroups(){
 groups=[];projects=[];groupId=null;selected.clear();$("projectTitle").textContent="Repositorios del grupo";$("groupPath").textContent="Selecciona un grupo para empezar";$("projectSearch").value="";renderGroups();renderProjects();status("Cargando grupos de GitLab…","busy");
 const data=await request("gitlab/groups");groups=data.groups;renderGroups();status(groups.length+" grupos accesibles.");
}
$("connect").addEventListener("submit",event=>{event.preventDefault();operation(async()=>{
 token=$("token").value;
 try{await loadGroups();$("token").value="";$("connect").hidden=true;}
 catch(error){token="";$("connect").hidden=false;throw error;}
});});
$("gitlabReload").addEventListener("click",()=>operation(loadGroups));
$("groupSearch").addEventListener("input",renderGroups);
$("projectSearch").addEventListener("input",renderProjects);
$("selectAll").addEventListener("click",()=>{for(const p of visibleProjects())selected.add(p.id);renderProjects();});
$("clearSelection").addEventListener("click",()=>{selected.clear();renderProjects();});

const menu=[
 [1,"Analizar grupo GitLab","Ejecutar el flujo SDD en los repositorios seleccionados."],
 [2,"Descargar repositorios","Guardar una copia local de la selección."],
 [3,"Buscar texto","Descargar y buscar coincidencias por archivo y línea."],
 [4,"Analizar repositorio local","Ejecutar el flujo SDD en una carpeta autorizada."],
 [5,"Listar modelos LLM","Consultar los modelos del proveedor configurado."],
 [6,"Agent personalizado","Investigar un repositorio local con instrucciones libres, en modo lectura."],
 [7,"Laravel Tinker","Ejecutar PHP en un entorno local de desarrollo autorizado."]
];
let activeOperation=0,lastResult=null;
for(const [id,title,description] of menu){
 const button=document.createElement("button");button.type="button";button.className="operation-card";
 const number=document.createElement("span");number.className="operation-number";number.textContent=String(id).padStart(2,"0");
 const info=rowText(title,description);button.append(number,info);button.addEventListener("click",()=>operation(()=>chooseOperation(id)));$("operationCards").append(button);
}
$("continueMenu").addEventListener("click",()=>{
 if(!canContinue())return;
 $("selectionStep").hidden=true;$("menuStep").hidden=false;
 $("menuSelection").textContent=groups.find(g=>g.id===groupId)?.full_path+" · "+selected.size+" repositorios seleccionados";
 $("operationPanel").hidden=true;activeOperation=0;lastResult=null;window.scrollTo(0,0);
});
$("backSelection").addEventListener("click",()=>{if(busy)return;$("menuStep").hidden=true;$("selectionStep").hidden=false;activeOperation=0;lastResult=null;window.scrollTo(0,0);});
async function chooseOperation(id){
 activeOperation=id;lastResult=null;
 const item=menu.find(x=>x[0]===id);$("operationTitle").textContent=item[1];$("operationHint").textContent=item[2];
 $("operationPanel").hidden=false;$("operationOutput").hidden=true;$("exportOperation").hidden=true;$("operationStatus").textContent="";
 $("localField").hidden=![4,6,7].includes(id);$("queryField").hidden=id!==3;$("taskField").hidden=![6,7].includes(id);$("llmField").hidden=![1,4,6].includes(id);$("tinkerField").hidden=id!==7;
 $("operationQuery").required=id===3;$("operationTask").required=[6,7].includes(id);$("localWorkspace").required=[4,6,7].includes(id);
 $("operationTask").value="";$("operationQuery").value="";$("useLLM").checked=id===6;$("useLLM").disabled=id===6;$("providerConsent").checked=false;$("tinkerApproved").checked=false;
 $("runOperation").textContent=item[1];
 if([4,6,7].includes(id)){
  const data=await request("workspaces");$("localWorkspace").replaceChildren();
  for(const w of data.workspaces){const opt=document.createElement("option");opt.value=w.id;opt.textContent=w.name;$("localWorkspace").append(opt);}
  if(!data.workspaces.length)$("operationStatus").textContent="No hay carpetas autorizadas. Configura AGENT_STUDIO_ROOTS.";
 }
 $("operationPanel").scrollIntoView({behavior:"smooth",block:"nearest"});
}
$("operationForm").addEventListener("submit",event=>{event.preventDefault();operation(async()=>{
 lastResult=null;$("operationOutput").hidden=true;$("exportOperation").hidden=true;$("operationStatus").textContent="Procesando…";
 try{
  const id=activeOperation, use_llm=$("useLLM").checked,consent=$("providerConsent").checked;
  const selection={group_id:groupId,project_ids:[...selected]};
  if([1,4,6].includes(id)&&use_llm&&!consent)throw Error("Debes autorizar el envío al proveedor LLM.");
  if([4,6,7].includes(id)&&!$("localWorkspace").value)throw Error("Selecciona una carpeta autorizada.");
  const workspace=Number($("localWorkspace").value);
  if(id===1){if(selected.size>20)throw Error("Máximo 20 repositorios por análisis SDD.");lastResult=await request("gitlab/sdd",{...selection,use_llm,consent});}
  else if(id===2||id===3){if(selected.size>100)throw Error("Máximo 100 repositorios por descarga.");lastResult=await request("gitlab/download",{...selection,query:id===3?$("operationQuery").value:null});}
  else if(id===4)lastResult=await request("sdd/run",{workspace,use_llm,consent});
  else if(id===5)lastResult=await request("models");
  else if(id===6)lastResult=await request("chat",{workspace,task:$("operationTask").value,profile:"general",consent,persist:false});
  else if(id===7){if(!$("tinkerApproved").checked||!confirm("¿Ejecutar este PHP en el proyecto local?"))throw Error("Ejecución no autorizada.");lastResult=await request("tinker",{workspace,code:$("operationTask").value,approved:true});}
  else throw Error("Selecciona una operación.");
  $("operationStatus").textContent="Operación finalizada. Revisa el resultado.";
  $("operationOutput").textContent=JSON.stringify(lastResult,null,2);$("operationOutput").hidden=false;$("exportOperation").hidden=false;
 }catch(error){$("operationStatus").textContent=error.message;throw error;}
});});
$("exportOperation").addEventListener("click",()=>{if(!lastResult)return;const url=URL.createObjectURL(new Blob([JSON.stringify(lastResult,null,2)],{type:"application/json"}));const a=document.createElement("a");a.href=url;a.download="agent-studio-result.json";a.click();URL.revokeObjectURL(url);});
const params=new URLSearchParams(location.hash.slice(1));
if(params.has("token")){
 $("token").value=params.get("token");
 history.replaceState(null,"",location.pathname+location.search);
 $("connect").requestSubmit();
}else{status("Conecta Studio para cargar GitLab.","idle");renderGroups();renderProjects();}
