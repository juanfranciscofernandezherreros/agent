"use strict";
const $=id=>document.getElementById(id);
let provider="gitlab";
let token="",busy=false,groups=[],projects=[],groupId=null,selected=new Map(),mode="group",contentMatches=[],contentSearched=false;
function status(message,state="ready"){$("gitlabStatus").textContent=message;$("statusDot").dataset.state=state;}
function empty(host,message){const el=document.createElement("div");el.className="empty";el.textContent=message;host.append(el);}
function rowIcon(kind){const box=document.createElement("span");box.className="row-icon";box.setAttribute("aria-hidden","true");const ns="http://www.w3.org/2000/svg";const svg=document.createElementNS(ns,"svg");svg.setAttribute("viewBox","0 0 24 24");const path=document.createElementNS(ns,"path");path.setAttribute("d",kind==="folder"?"M3 7a2 2 0 0 1 2-2h5l2 2h7a2 2 0 0 1 2 2v10H3Z":"M6 3h13v18H6a3 3 0 0 1 0-6h13M6 3a3 3 0 0 0-3 3v12M8 7h7");svg.append(path);box.append(svg);return box;}
function rowText(name,path){const box=document.createElement("span");box.className="row-text";const title=document.createElement("strong");title.textContent=name;box.append(title);if(path&&path!==name){const detail=document.createElement("small");detail.textContent=path;box.append(detail);}return box;}
function canContinue(){return !!token && !busy && selected.size>0;}
function syncContinue(){for(const id of ["continueMenu","continueTop"]){const button=$(id);button.disabled=!canContinue();button.textContent=selected.size===1?"Continuar al microservicio →":selected.size?"Continuar al menú ("+selected.size+") →":"Selecciona un repositorio para continuar";} $("continueTop").hidden=!selected.size;}
function controls(){
 const ready=!!token&&!busy;
 syncContinue();
 $("backSelection").disabled=busy;
 $("runOperation").disabled=!ready;
 for(const button of $("operationCards").querySelectorAll("button"))button.disabled=!ready;
 for(const button of $("menuRepositories").querySelectorAll("button"))button.disabled=!ready;
 for(const control of $("gitFields").querySelectorAll("input,select,button"))control.disabled=!ready;
 for(const button of $("gitResults").querySelectorAll("button"))button.disabled=!ready;
 $("gitlabReload").disabled=!ready;
 $("repositoryProvider").disabled=busy;
 $("modeGroup").disabled=!ready;$("modeGlobal").disabled=!ready;$("modeContent").disabled=!ready;$("globalSearch").disabled=!ready||$("projectSearch").value.trim().length<(mode==="content"?1:2);$("projectSearch").disabled=!ready;
 for(const button of $("selectedItems").querySelectorAll("button"))button.disabled=!ready;
 $("selectAll").disabled=!ready||!visibleProjects().length;
 $("clearSelection").disabled=!ready||!selected.size;
 for(const input of $("gitlabProjects").querySelectorAll("input"))input.disabled=!ready;
 for(const button of $("gitlabProjects").querySelectorAll("button[data-open-project]"))button.disabled=!ready;
 for(const button of $("gitlabGroups").querySelectorAll("button"))button.disabled=!ready;
}
async function request(path,data){
 if(path.startsWith("gitlab/"))path=provider+path.slice(6);
 const response=await fetch("/studio/api/"+path,{method:data===undefined?"GET":"POST",headers:{Authorization:"Bearer "+token,"Content-Type":"application/json"},body:data===undefined?undefined:JSON.stringify(data),cache:"no-store"});
 if(!response.ok){const error=await response.json().catch(()=>({}));throw Error(typeof error.detail==="string"?error.detail:"Error HTTP "+response.status);}
 return response.json();
}
async function operation(fn){
 if(busy)return;
 busy=true;controls();
 try{await fn();}catch(error){status(error.message,"error");}finally{busy=false;controls();}
}
function visibleProjects(){const q=$("projectSearch").value.toLowerCase();return mode!=="group"?projects:projects.filter(p=>p.name.toLowerCase().includes(q));}
function renderGroups(){
 const host=$("gitlabGroups");host.replaceChildren();
 const q=$("groupSearch").value.toLowerCase();
 for(const group of groups.filter(g=>(g.name+" "+g.full_path).toLowerCase().includes(q))){
  const button=document.createElement("button");button.type="button";button.className="gitlab-row"+(groupId===group.id?" selected":"");const arrow=document.createElement("span");arrow.className="row-arrow";arrow.textContent="›";arrow.setAttribute("aria-hidden","true");button.append(rowIcon("folder"),rowText(group.name,group.full_path),arrow);
  button.setAttribute("aria-pressed",String(groupId===group.id));
  button.addEventListener("click",()=>operation(async()=>{
   let scope=group.id;
   if(provider==="github"&&scope==="~url"){
    const value=window.prompt("Introduce owner/repo (ejemplo: usuario/mi-repo)");
    if(value===null)return;
    const trimmed=value.trim();
    if(!/^[A-Za-z0-9-]{1,100}\/[A-Za-z0-9_.-]{1,100}$/.test(trimmed))throw Error("Introduce owner/repo.");
    scope="~repo:"+trimmed.replace("/",":");
   }
   groupId=scope;projects=[];$("projectTitle").textContent="Repositorios";$("groupPath").textContent=group.full_path;$("projectSearch").value="";
   renderGroups();renderProjects();status("Cargando repositorios…","busy");
   const result=await request("gitlab/groups/"+encodeURIComponent(scope)+"/projects");projects=result.projects;renderProjects();status("Selecciona uno o varios repositorios.");
  }));host.append(button);
 }
 if(!host.children.length)empty(host,busy?"Cargando grupos…":"No hay grupos que mostrar.");$("groupCount").textContent=groups.length;
 controls();
}
function renderProjects(){
 const host=$("gitlabProjects");host.replaceChildren();
 if(mode==="content"){renderContent(host);updateCount();controls();return;}
 for(const project of visibleProjects()){
  const label=document.createElement("label");label.className="gitlab-project";
  const checkbox=document.createElement("input");checkbox.type="checkbox";checkbox.value=String(project.id);checkbox.checked=selected.has(project.id);
  checkbox.addEventListener("change",()=>{if(checkbox.checked)selected.set(project.id,project);else selected.delete(project.id);updateCount();syncContinue();controls();});
  label.append(checkbox,rowIcon("repo"),rowText(project.name.split("/").pop(),project.name));host.append(label);
 }
 if(!host.children.length)empty(host,mode==="global"?"Introduce un nombre y pulsa Buscar en el proveedor.":groupId===null?"Selecciona un grupo de la lista.":busy?"Cargando repositorios…":"No hay repositorios que mostrar.");
 updateCount();controls();
}
function updateCount(){$("repoCount").textContent=projects.length;$("projectCount").textContent=projects.length+" repositorios · "+selected.size+" seleccionados";syncContinue();renderSelection();}
function renderSelection(){const host=$("selectedItems");host.replaceChildren();$("selectedTray").hidden=!selected.size;for(const p of selected.values()){const button=document.createElement("button");button.type="button";button.className="selection-chip";button.textContent=p.name+" ×";button.setAttribute("aria-label","Quitar "+p.name);button.addEventListener("click",()=>{if(busy)return;selected.delete(p.id);renderProjects();});host.append(button);}}
async function loadGroups(){
 if(mode!=="group"){mode="group";$("groupsPanel").hidden=false;$("catalogGrid").classList.remove("global-mode");$("modeGroup").setAttribute("aria-pressed","true");$("modeGlobal").setAttribute("aria-pressed","false");$("modeContent").setAttribute("aria-pressed","false");$("globalSearch").hidden=true;$("contentInfo").hidden=true;$("projectSearch").placeholder="Buscar repositorio…";}
 groups=[];projects=[];groupId=null;$("projectTitle").textContent="Repositorios del grupo";$("groupPath").textContent="Selecciona un grupo para empezar";$("projectSearch").value="";renderGroups();renderProjects();status("Cargando grupos u owners…","busy");
 const data=await request("gitlab/groups");groups=data.groups;renderGroups();status(groups.length+" grupos accesibles.");
}
$("connect").addEventListener("submit",event=>{event.preventDefault();operation(async()=>{
 token=$("token").value;
 try{
  const config=await request("providers");
  provider=config.default==="github"?"github":"gitlab";
  $("repositoryProvider").value=provider;
  $("token").value="";$("connect").hidden=true;
 }catch(error){token="";$("connect").hidden=false;throw error;}
 await loadGroups();
});});
$("gitlabReload").addEventListener("click",()=>operation(loadGroups));
$("repositoryProvider").addEventListener("change",()=>{if(busy)return;provider=$("repositoryProvider").value;selected.clear();contentMatches=[];contentSearched=false;groups=[];projects=[];groupId=null;renderGroups();renderProjects();if(token)operation(loadGroups);});
$("groupSearch").addEventListener("input",renderGroups);
$("projectSearch").addEventListener("input",()=>{if(mode==="group")renderProjects();else controls();});
$("projectSearch").addEventListener("keydown",event=>{if(event.key==="Enter"&&mode!=="group"){event.preventDefault();if(!$("globalSearch").disabled)searchGlobal();}});
function switchMode(next){
 if(busy||mode===next)return;
 mode=next;groupId=null;projects=[];contentMatches=[];contentSearched=false;
 $("projectSearch").value="";$("projectSearch").placeholder=mode==="content"?"Texto, clase, método, endpoint…":"Buscar repositorio…";
 $("groupsPanel").hidden=mode!=="group";$("catalogGrid").classList.toggle("global-mode",mode!=="group");
 for(const [id,value] of [["modeGroup","group"],["modeGlobal","global"],["modeContent","content"]])$(id).setAttribute("aria-pressed",String(mode===value));
 $("globalSearch").hidden=mode==="group";$("globalSearch").textContent=mode==="content"?"Buscar contenido":"Buscar en el proveedor";$("contentInfo").hidden=true;
 $("projectTitle").textContent=mode==="content"?"Buscar contenido remoto":mode==="global"?"Buscar en todos los grupos":"Repositorios del grupo";
 $("groupPath").textContent=mode==="content"?"Búsqueda de código por API, sin descargar repositorios":mode==="global"?"Busca por nombre o ruta completa":"Selecciona un grupo para empezar";
 renderGroups();renderProjects();
}
$("modeGroup").addEventListener("click",()=>switchMode("group"));
$("modeGlobal").addEventListener("click",()=>switchMode("global"));
$("modeContent").addEventListener("click",()=>switchMode("content"));
function searchGlobal(){operation(async()=>{
 const q=$("projectSearch").value.trim();if(q.length<(mode==="content"?1:2))return;
 projects=[];contentMatches=[];contentSearched=false;$("contentInfo").hidden=true;renderProjects();
 status(mode==="content"?"Buscando contenido mediante la API…":"Buscando repositorios accesibles…","busy");
 if(mode==="content"){
  const data=await request("gitlab/content/search?q="+encodeURIComponent(q));
  contentMatches=data.matches||[];contentSearched=true;
  projects=[...new Map(contentMatches.map(m=>[m.id,{id:m.id,name:m.name}])).values()];
  $("contentInfo").hidden=false;
  $("contentInfo").textContent=(data.method==="global"?"Búsqueda global":"Búsqueda alternativa por proyecto")+" · "+contentMatches.length+" coincidencias · "+projects.length+" repositorios"+(data.projects_checked!==undefined?" · "+data.projects_checked+" consultados":"")+(data.projects_failed?" · "+data.projects_failed+" con errores":"")+(data.partial?" · Cobertura parcial; los resultados no son exhaustivos":"");
  renderProjects();status(data.partial?"Búsqueda finalizada con cobertura parcial.":"Búsqueda finalizada.");
 }else{
  const data=await request("gitlab/projects/search?q="+encodeURIComponent(q));projects=data.projects;renderProjects();status(projects.length+" resultados"+(data.truncated?" · límite alcanzado, afina la búsqueda":""));
 }
});}
$("globalSearch").addEventListener("click",searchGlobal);
function renderContent(host){
 if(!contentMatches.length){empty(host,contentSearched?"No hay coincidencias en la cobertura consultada.":"Introduce un texto y pulsa Buscar contenido.");return;}
 for(const p of projects){
  const card=document.createElement("section");card.className="content-card";
  const header=document.createElement("div");header.className="content-card-header";
  const label=document.createElement("label");label.className="gitlab-project";
  const check=document.createElement("input");check.type="checkbox";check.checked=selected.has(p.id);
  check.addEventListener("change",()=>{if(check.checked)selected.set(p.id,p);else selected.delete(p.id);updateCount();controls();});
  label.append(check,rowIcon("repo"),rowText(p.name.split("/").pop(),p.name));header.append(label);
  const open=document.createElement("button");open.type="button";open.className="button secondary small";open.dataset.openProject=String(p.id);open.textContent="Abrir microservicio →";open.addEventListener("click",()=>{if(busy||!token)return;openMenu([p]);});header.append(open);card.append(header);
  for(const match of contentMatches.filter(m=>m.id===p.id)){
   const row=document.createElement("div");row.className="content-match";
   const link=document.createElement("a");link.textContent=match.file+(match.start_line?":"+match.start_line:"");link.href=match.url;link.target="_blank";link.rel="noopener noreferrer";
   const ref=document.createElement("small");ref.textContent="Referencia: "+match.ref;
   const snippet=document.createElement("pre");snippet.textContent=match.snippet||"Sin fragmento disponible";
   row.append(link,ref,snippet);card.append(row);
  }
  host.append(card);
 }
}
$("selectAll").addEventListener("click",()=>{for(const p of visibleProjects())selected.set(p.id,p);renderProjects();});
$("clearSelection").addEventListener("click",()=>{selected.clear();renderProjects();});

const menu=[
 [2,"Descargar repositorios","Guardar una copia local de los proyectos seleccionados, sin analizarlos."],
 [3,"Buscar texto en el código","Encontrar clases, métodos, endpoints o referencias en toda la selección."],
 [4,"Arquitectura y dependencias","Consultar estructura, componentes e integraciones detectadas estáticamente."],
 [5,"Calidad y posibles errores","Consultar candidatos de bugs y seguridad, con evidencias y limitaciones."],
 [6,"Análisis funcional","Consultar operaciones y comportamiento inferido a partir del código."],
 [7,"Bug Hunter","Investigar posibles defectos de lógica con el agente especializado y evidencias del código."],
 [8,"Explorador de código","Navegar por archivos y carpetas mediante la API."],
 [9,"Impacto entre microservicios","Buscar referencias potenciales a contratos, endpoints y eventos."],
 [10,"Comparador de versiones","Consultar diferencias entre ramas, etiquetas y commits."],
 [11,"Auditoría de seguridad","Revisión estática de patrones inseguros."],
 [12,"Análisis de tests","Inventario de pruebas y candidatos a revisión."],
 [13,"Agente personalizado","Investigar una pregunta con el agente de solo lectura."],
 [14,"Histórico de Git","Commits, autores, cambios de archivos y Git Blame sin IA."]
];
let activeOperation=0,lastResult=null;
for(const [heading,ids] of [["Exploración",[2,3,8]],["Conocimiento del sistema",[4,6,9]],["Calidad y seguridad",[5,7,11]],["Ingeniería",[10,12,13,14]]]){
 const section=document.createElement("section");const h=document.createElement("h2");h.textContent=heading;section.append(h);const grid=document.createElement("div");grid.className="menu-grid";section.append(grid);$("operationCards").append(section);
 for(const [id,title,description] of menu.filter(m=>ids.includes(m[0]))){
 const button=document.createElement("button");button.type="button";button.className="operation-card";
 const number=document.createElement("span");number.className="operation-number";number.textContent=String(menu.findIndex(x=>x[0]===id)+1).padStart(2,"0");
 const info=rowText(title,description);button.append(number,info);button.addEventListener("click",()=>operation(()=>chooseOperation(id)));grid.append(button);
 }
}
let operationProjects=[];
function openMenu(items){
 if(busy||!token||!items.length)return;
 operationProjects=items.slice();
 $("selectionStep").hidden=true;$("menuStep").hidden=false;
 $("menuTitle").textContent=items.length===1?items[0].name.split("/").pop():"Operaciones sobre tu selección";
 $("menuSelection").textContent=items.length===1?items[0].name:items.length+" repositorios seleccionados · "+new Set(items.map(p=>p.name.split("/").slice(0,-1).join("/"))).size+" grupos";
 $("menuRepositories").replaceChildren();for(const p of items){const el=document.createElement("button");el.type="button";el.className="menu-repository";el.textContent=p.name+" ×";el.setAttribute("aria-label","Quitar "+p.name);el.addEventListener("click",()=>{if(busy)return;selected.delete(p.id);const remaining=operationProjects.filter(x=>x.id!==p.id);renderProjects();if(remaining.length)openMenu(remaining);else{$("backSelection").click();operationProjects=[];}});$("menuRepositories").append(el);}
 $("operationPanel").hidden=true;activeOperation=0;lastResult=null;window.scrollTo(0,0);
}
for(const id of ["continueMenu","continueTop"])$(id).addEventListener("click",()=>{if(canContinue())openMenu([...selected.values()]);});
$("backSelection").addEventListener("click",()=>{if(busy)return;$("menuStep").hidden=true;$("selectionStep").hidden=false;activeOperation=0;lastResult=null;window.scrollTo(0,0);});
async function chooseOperation(id){
 activeOperation=id;lastResult=null;
 const item=menu.find(x=>x[0]===id);$("operationTitle").textContent=item[1];$("operationHint").textContent=item[2];
 $("operationPanel").hidden=false;$("analysisProgress").hidden=true;$("operationOutput").hidden=true;$("exportOperation").hidden=true;$("operationStatus").textContent="";
 $( "queryField").hidden=![3,9].includes(id);$("operationQueryLabel").textContent=id===9?"Endpoint, contrato, evento o símbolo":"Texto a buscar";$("hunterField").hidden=![7,13].includes(id);$("taskField").hidden=id!==13;$("customTask").required=id===13;$("customTask").value="";$("gitResults").hidden=true;$("gitFields").hidden=![8,10,14].includes(id);$("gitOtherField").hidden=id!==10;$("gitPathField").hidden=![8,14].includes(id);$("historyFields").hidden=id!==14;setupGitFields();$("hunterConsent").checked=false;$("hunterResults").hidden=true;
 $("operationQuery").required=[3,9].includes(id);$("operationQuery").value="";
 $("runOperation").textContent=id===2?"Elegir carpeta y descargar":item[1];
 $("operationPanel").scrollIntoView({behavior:"smooth",block:"nearest"});
}
function focusedReport(report,id){
 const keys={4:["inventory","deep_analysis","java_analysis"],5:["quality_analysis","cross_validation"],6:["functional_analysis"]}[id];
 return {...report,repositories:report.repositories.map(item=>{
  if(!item.report)return item;
  const source=item.report;
  return {...item,report:{schema_version:source.schema_version,status:source.status,runtime_validation:source.runtime_validation,limitations:source.limitations,steps:source.steps,manifest:source.manifest,results:Object.fromEntries(Object.entries(source.results||{}).filter(([k])=>keys.includes(k))),evidence:(source.evidence||[]).filter(e=>keys.includes(e.source_agent))}};
 })};
}
$("operationForm").addEventListener("submit",event=>{event.preventDefault();operation(async()=>{
 lastResult=null;$("analysisProgress").hidden=true;$("operationOutput").hidden=true;$("exportOperation").hidden=true;$("hunterResults").hidden=true;$("operationStatus").textContent=activeOperation===2?"Selecciona una carpeta en la ventana del sistema. Después comenzará la descarga.":"Procesando los repositorios seleccionados…";
 try{
  const id=activeOperation;
  const selection={group_id:null,project_ids:operationProjects.map(p=>p.id)};
  if([8,10,14].includes(id)){await executeGitView(id);return;}
  if(id===9){lastResult=await request("gitlab/impact",{project_ids:selection.project_ids,query:$("operationQuery").value});}
  else if([11,12,13].includes(id)){
   if(id===13&&!$("hunterConsent").checked)throw Error("Debes autorizar el envío de fragmentos al proveedor LLM.");
   if(operationProjects.length>20)throw Error("Máximo 20 repositorios por análisis.");
   lastResult=await runAnalysisJob(selection.project_ids,false,{specialty:{11:"security",12:"tests",13:"custom"}[id],task:$("customTask").value,consent:id===13});
  }else if(id===7){
   if(!$("hunterConsent").checked)throw Error("Debes autorizar el envío de fragmentos al proveedor LLM.");
   if(operationProjects.length>20)throw Error("Máximo 20 repositorios por investigación.");
   lastResult=await runAnalysisJob(selection.project_ids,true);
  }else if([4,5,6].includes(id)){
   if(operationProjects.length>20)throw Error("Máximo 20 repositorios por análisis.");
   const report=await runAnalysisJob(selection.project_ids,false);
   lastResult=focusedReport(report,id);
  }else if(id===2||id===3){
   if(operationProjects.length>100)throw Error("Máximo 100 repositorios por descarga.");
   lastResult=await request("gitlab/download",{...selection,query:id===3?$("operationQuery").value:null,choose_folder:id===2});
  }else throw Error("Selecciona una operación.");
  if(lastResult.status==="CANCELLED"){$("operationStatus").textContent="Descarga cancelada. No se ha descargado ningún repositorio.";lastResult=null;return;}
  $("operationStatus").textContent=id===2?"Descarga "+(lastResult.status==="COMPLETED"?"completada":"parcial")+" · "+lastResult.folder:"Resultado: "+(lastResult.status||"finalizado")+". Revisa las evidencias y limitaciones.";
  if(id===7){renderHunter(lastResult);}else{$("operationOutput").textContent=JSON.stringify(lastResult,null,2);$("operationOutput").hidden=false;}$("exportOperation").hidden=false;
 }catch(error){$("operationStatus").textContent=error.message;throw error;}
});});
$("exportOperation").addEventListener("click",()=>{if(!lastResult)return;const url=URL.createObjectURL(new Blob([JSON.stringify(lastResult,null,2)],{type:"application/json"}));const a=document.createElement("a");a.href=url;a.download="agent-studio-result.json";a.click();URL.revokeObjectURL(url);});
function setupGitFields(){
 historyPage=null;historyParams=null;
 const select=$("gitProject");select.replaceChildren();
 for(const p of operationProjects){const option=document.createElement("option");option.value=p.id;option.textContent=p.name;select.append(option);}
 for(const id of ["gitRef","gitOther","gitPath","gitSince","gitUntil","gitFilter"])$(id).value="";
 $("gitAll").checked=false;$("gitRefs").replaceChildren();
}
function gitRequest(op,extra={}){return request("gitlab/tool",{project_id:Number($("gitProject").value),operation:op,ref:$("gitRef").value.trim(),...extra});}
function gitNode(parent,tag,value,cls){const node=document.createElement(tag);node.textContent=String(value??"");if(cls)node.className=cls;parent.append(node);return node;}
function gitButton(parent,label,fn){const b=gitNode(parent,"button",label,"button secondary small");b.type="button";b.addEventListener("click",()=>gitAction(fn));return b;}
function gitAction(fn){operation(async()=>{try{await fn();}catch(e){$("operationStatus").textContent=e.message;throw e;}});}
function gitHost(data){lastResult=data;$("gitResults").hidden=false;$("gitResults").replaceChildren();$("exportOperation").hidden=false;$("operationStatus").textContent="Consulta completada · API del proveedor";return $("gitResults");}
$("gitProject").addEventListener("change",()=>{$("gitRef").value="";$("gitOther").value="";$("gitRefs").replaceChildren();$("gitResults").hidden=true;});
$("gitLoadRefs").addEventListener("click",()=>gitAction(async()=>{const data=await gitRequest("refs");$("gitRefs").replaceChildren();for(const name of new Set([...data.branches,...data.tags])){const option=document.createElement("option");option.value=name;$("gitRefs").append(option);}if(!$("gitRef").value)$("gitRef").value=data.default_branch||"";$("operationStatus").textContent="Ramas y etiquetas cargadas"+(data.partial?" (lista limitada)":"");}));
async function executeGitView(id){if(id===8)return browseTree($("gitPath").value.trim());if(id===14)return loadHistory(1);const data=await gitRequest("compare",{other_ref:$("gitOther").value.trim()});const host=gitHost(data);gitNode(host,"h3",data.from+" → "+data.to);gitNode(host,"p",data.commits.length+" commits · "+data.diffs.length+" archivos"+(data.partial?" · Resultado parcial":""));renderDiffs(host,data.diffs);}
async function browseTree(path,page=1){$("gitPath").value=path;const data=await gitRequest("tree",{path,page});const host=gitHost(data);gitNode(host,"h3",path||"/");if(path)gitButton(host,"← Carpeta superior",()=>browseTree(path.split("/").slice(0,-1).join("/")));for(const e of data.entries)gitButton(gitNode(host,"div","","git-entry"),(e.type==="tree"?"Carpeta · ":"Archivo · ")+e.name,()=>e.type==="tree"?browseTree(e.path):browseFile(e.path));if(page>1)gitButton(host,"Anterior",()=>browseTree(path,page-1));if(data.next_page)gitButton(host,"Siguiente",()=>browseTree(path,data.next_page));}
async function browseFile(path,page=1){const data=await gitRequest("file",{path,page});const host=gitHost(data);gitNode(host,"h3",path);gitButton(host,"← Carpeta",()=>browseTree(path.split("/").slice(0,-1).join("/")));gitNode(host,"pre",data.lines.map(x=>x.line+"  "+x.text).join("\n"));if(page>1)gitButton(host,"Anterior",()=>browseFile(path,page-1));if(data.next_page)gitButton(host,"Siguiente",()=>browseFile(path,data.next_page));}
let historyPage=null,historyParams=null;
async function loadHistory(page=1,params=null){historyParams=params||{path:$("gitPath").value.trim(),ref:$("gitRef").value.trim(),since:$("gitSince").value,until:$("gitUntil").value,all_refs:$("gitAll").checked};historyPage=await gitRequest("history",{...historyParams,page});renderHistory();}
function renderHistory(){if(!historyPage)return;const data=historyPage,host=gitHost(data),filter=$("gitFilter").value.toLowerCase();gitNode(host,"p","Página "+data.page+" · "+(data.all_refs?"Todas las referencias":"Referencia seleccionada o rama por defecto")+(data.partial?" · Cobertura parcial":""),"muted");for(const c of data.commits.filter(x=>[x.title,x.message,x.author_name,x.id].join(" ").toLowerCase().includes(filter))){const card=gitNode(host,"section","","git-commit");gitNode(card,"strong",c.title);gitNode(card,"p",[c.short_id,c.author_name,c.committed_date].join(" · "),"muted");if(c.stats)gitNode(card,"p","+"+c.stats.additions+" / −"+c.stats.deletions);gitNode(card,"p",c.message);gitButton(card,"Ver cambios",()=>loadCommit(c.id));}if(data.page>1)gitButton(host,"Anterior",()=>loadHistory(data.page-1,historyParams));if(data.next_page)gitButton(host,"Siguiente",()=>loadHistory(data.next_page,historyParams));}
$("gitFilter").addEventListener("input",()=>{if(!busy&&activeOperation===14&&historyPage)renderHistory();});
async function loadCommit(ref,page=1){const data=await gitRequest("commit_diff",{ref,page});const host=gitHost(data);gitNode(host,"h3","Commit "+ref);gitButton(host,"← Historial",renderHistory);renderDiffs(host,data.diffs);if(page>1)gitButton(host,"Anterior",()=>loadCommit(ref,page-1));if(data.next_page)gitButton(host,"Siguiente",()=>loadCommit(ref,data.next_page));}
function renderDiffs(host,diffs){for(const d of diffs){const card=gitNode(host,"details","","git-commit");gitNode(card,"summary",(d.new_file?"Añadido · ":d.deleted_file?"Eliminado · ":d.renamed_file?"Renombrado · ":"Modificado · ")+(d.new_path||d.old_path));if(d.truncated)gitNode(card,"p","Diff limitado o excluido","muted");const pre=gitNode(card,"pre","","git-diff");for(const line of (d.diff||"").split("\n"))gitNode(pre,"span",line+"\n",line.startsWith("+")&&!line.startsWith("+++")?"diff-add":line.startsWith("-")&&!line.startsWith("---")?"diff-remove":"");}}
$("gitBlame").addEventListener("click",()=>gitAction(()=>loadBlame($("gitPath").value.trim())));
async function loadBlame(path,page=1){if(!path)throw Error("Introduce una ruta de archivo para Git Blame.");const data=await gitRequest("blame",{path,page});const host=gitHost(data);gitNode(host,"h3","Git Blame · "+path);for(const line of data.lines){const row=gitNode(host,"div","","git-blame");gitNode(row,"small",line.line+" · "+line.author+" · "+String(line.commit||"").slice(0,8)+" · "+line.date);gitNode(row,"pre",line.text);}if(page>1)gitButton(host,"Anterior",()=>loadBlame(path,page-1));if(data.next_page)gitButton(host,"Siguiente",()=>loadBlame(path,data.next_page));}
const progressLabels={PENDING:"Pendiente",CLONING:"Clonando",RUNNING:"En ejecución",COMPLETED:"Completado",PARTIAL:"Parcial",FAILED:"Error",SKIPPED:"Omitido"};
async function runAnalysisJob(ids,hunter,extra={}){
 $("analysisProgress").hidden=false;$("progressRepos").replaceChildren();$("progressBar").value=0;
 $("progressSummary").textContent="Validando selección…";$("progressTime").textContent="0 s";
 $("operationStatus").textContent="Iniciando análisis…";
 const job=await request("gitlab/jobs",{project_ids:ids,bug_hunter:hunter,consent:hunter,...extra});
 let failures=0;
 while(true){
  let state;
  try{state=await request("gitlab/jobs/"+encodeURIComponent(job.id));failures=0;}
  catch(error){if(++failures>=5)throw Error("Se perdió la conexión con el análisis. Puede continuar en el servidor.");$("progressSummary").textContent="Reconectando…";await new Promise(r=>setTimeout(r,2000));continue;}
  renderProgress(state);
  if(state.finished_at!==null){
   const final=await request("gitlab/jobs/"+encodeURIComponent(job.id)+"?result=true");
   if(!final.result)throw Error(final.error||"El análisis terminó sin informe.");
   return final.result;
  }
  await new Promise(r=>setTimeout(r,1000));
 }
}
function renderProgress(state){
 $("progressBar").max=Math.max(1,state.total);$("progressBar").value=state.finished;
 $("progressSummary").textContent=state.finished+" de "+state.total+" repositorios procesados · "+(progressLabels[state.status]||state.status);
 const sec=Math.floor(state.elapsed_seconds);$("progressTime").textContent=Math.floor(sec/60)+" min "+sec%60+" s";
 const host=$("progressRepos");host.replaceChildren();
 for(const repo of state.repositories){
  const card=document.createElement("section");card.className="progress-repo";
  const head=document.createElement("div");head.className="progress-repo-head";
  const title=document.createElement("strong");title.textContent=repo.name;
  const badge=document.createElement("span");badge.className="phase-state";badge.dataset.state=repo.status;badge.textContent=progressLabels[repo.status]||repo.status;
  head.append(title,badge);card.append(head);
  if(repo.error){const p=document.createElement("p");p.className="warning";p.textContent=repo.error;card.append(p);}
  for(const phase of repo.steps||[]){
   const row=document.createElement("div");row.className="progress-phase";
   const name=document.createElement("span");name.textContent=phase.label||phase.agent;
   const details=document.createElement("small");details.textContent=[phase.duration_ms!=null?(phase.duration_ms/1000).toFixed(1)+" s":"",phase.evidence_count!=null?phase.evidence_count+" evidencias":"",phase.error_count?phase.error_count+" errores":""].filter(Boolean).join(" · ");
   const status=document.createElement("span");status.className="phase-state";status.dataset.state=phase.status;status.textContent=progressLabels[phase.status]||phase.status;
   row.append(name,details,status);card.append(row);
  }
  host.append(card);
 }
}
function renderHunter(data){
 const host=$("hunterResults");host.replaceChildren();
 function add(parent,tag,value,cls){const node=document.createElement(tag);node.textContent=String(value??"");if(cls)node.className=cls;parent.append(node);return node;}
 for(const item of data.repositories||[]){
  const panel=document.createElement("section");panel.className="hunter-repo";host.append(panel);add(panel,"h3",item.name);
  const report=item.report;
  if(!report){add(panel,"p",item.error||item.status,"warning");continue;}
  add(panel,"p","Estado: "+report.hunter_status+" · "+report.findings.length+" candidatos · Sin validación runtime","muted");
  if(report.hunter_status!=="COMPLETED")add(panel,"p","Investigación incompleta. Revisa el manifiesto exportado.","warning");
  else if(!report.findings.length)add(panel,"p","No se encontraron candidatos adicionales en los fragmentos analizados. No demuestra ausencia de errores.","muted");
  for(const finding of report.findings){
   const card=document.createElement("details");card.className="hunter-finding";panel.append(card);
   add(card,"summary",(finding.severity||"") .toUpperCase()+" · "+finding.title);
   add(card,"p",finding.file+":"+finding.line+" · "+finding.confidence,"muted");
   for(const [label,key] of [["Escenario","execution_scenario"],["Esperado","expected_behavior"],["Detectado","actual_behavior"],["Impacto","impact"],["Sugerencia","fix_suggestion"]]){
    add(card,"h4",label);add(card,"p",finding[key]);
   }
   for(const evidence of finding.evidence||[]){add(card,"p",evidence.file+":"+evidence.line,"muted");add(card,"pre",evidence.excerpt);}
  }
  for(const limit of report.limitations||[])add(panel,"p",limit,"muted");
 }
 host.hidden=false;
}
const params=new URLSearchParams(location.hash.slice(1));
if(params.has("token")){
 $("token").value=params.get("token");
 history.replaceState(null,"",location.pathname+location.search);
 $("connect").requestSubmit();
}else{status("Conecta Studio para cargar repositorios.","idle");renderGroups();renderProjects();}
