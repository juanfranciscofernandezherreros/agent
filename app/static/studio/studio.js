"use strict";
const $=id=>document.getElementById(id);
let token="", busy=false, sessionId="", findings=[], editing=false, pendingEdit=null, sddReport=null;
const controls=["workspace","profile","list","send","find","sessions","loadSession","deleteSession","architecture","bugs","preview","teamProfiles","sddPlan","sddRun"];
function enable(value){updateGitLabControls();for(const id of controls) $(id).disabled=!value; $("applyEdit").disabled=!value||!editing||!pendingEdit; $("checkpoints").disabled=!value||!editing; $("undoEdit").disabled=!value||!editing||!$("checkpoints").value;$("sddSection").disabled=!value||!sddReport;$("sddExport").disabled=!value||!sddReport;}
function status(text){$("status").textContent=text;}
async function request(path,data,method){
  const res=await fetch("/studio/api/"+path,{method:method||(data===undefined?"GET":"POST"),headers:{"Authorization":"Bearer "+token,"Content-Type":"application/json"},body:data===undefined?undefined:JSON.stringify(data),cache:"no-store"});
  if(!res.ok){const error=await res.json().catch(()=>({}));throw Error(typeof error.detail==="string"?error.detail:"Error HTTP "+res.status);}
  return res.json();
}
function workspace(){return Number($("workspace").value);}
function options(element,items){element.replaceChildren();for(const [value,name] of items){const opt=document.createElement("option");opt.value=value;opt.textContent=name;element.append(opt);}}
async function operation(fn){if(busy)return;busy=true;enable(false);status("Trabajando…");try{await fn();status("Listo");}catch(err){status(err.message);}finally{busy=false;enable(Boolean(token)&&$("workspace").options.length>0);}}
function message(who,content){const item=document.createElement("div");item.className="message";const title=document.createElement("strong");title.textContent=who;item.append(title,document.createTextNode(content));$("conversation").append(item);$("conversation").scrollTop=$("conversation").scrollHeight;}
function clearReview(){sddReport=null;$("sddSteps").replaceChildren();$("sddSection").replaceChildren();$("sddStatus").textContent="";pendingEdit=null;$("checkpoints").replaceChildren();findings=[];$("bugList").replaceChildren();$("bugSummary").textContent="";$("graph").replaceChildren();$("metrics").replaceChildren();$("editPath").value="";$("proposed").value="";}
function show(title,data){$("resultTitle").textContent=title;$("result").textContent=typeof data==="string"?data:JSON.stringify(data,null,2);}
async function list(){const data=await request("tool",{workspace:workspace(),action:{action:"list"}});$("files").replaceChildren();for(const path of data.files){const button=document.createElement("button");button.textContent=path;button.type="button";button.addEventListener("click",()=>operation(async()=>{const result=await request("tool",{workspace:workspace(),action:{action:"read",path}}); $("editPath").value=path;$("proposed").value="";show(path,result.lines.map(line=>line.line+"  "+line.text).join("\n"));}));$("files").append(button);}if(data.truncated){const p=document.createElement("p");p.textContent="Listado parcial";$("files").append(p);}}
$("connect").addEventListener("submit",event=>{event.preventDefault();operation(async()=>{clearReview();resetGitLab();token=$("token").value;try{const data=await request("workspaces");editing=Boolean(data.editing);$("editStatus").textContent=editing?"Edición autorizada localmente. Revisa el diff antes de aplicar.":"Edición desactivada. Activa AGENT_STUDIO_EDIT=1 antes de arrancar.";options($("workspace"),data.workspaces.map(x=>[x.id,x.name]));options($("profile"),data.profiles.map(x=>[x,x]));options($("teamProfiles"),data.profiles.map(x=>[x,x]));$("token").value="";$("files").replaceChildren();$("conversation").replaceChildren();show("Resultados",data.workspaces.length?"Selecciona un archivo.":"No hay repositorios autorizados.");await loadGitLabGroups();if(data.workspaces.length){sessionId="";await list();await refreshSessions();await refreshCheckpoints();}}catch(err){token="";$("workspace").replaceChildren();$("profile").replaceChildren();$("files").replaceChildren();$("conversation").replaceChildren();show("Resultados","Sin conexión");throw err;}});});
$("list").addEventListener("click",()=>operation(list));
$("workspace").addEventListener("change",()=>operation(async()=>{sessionId="";clearReview();$("conversation").replaceChildren();show("Resultados","Selecciona un archivo.");await list();await refreshSessions();await refreshCheckpoints();}));
$("search").addEventListener("submit",event=>{event.preventDefault();operation(async()=>{const kind=$("kind").value;const value=$("query").value;const action=kind==="impact"?{action:kind,path:value}:{action:kind,query:value};show("Resultados",await request("tool",{workspace:workspace(),action}));});});
$("chat").addEventListener("submit",event=>{event.preventDefault();operation(async()=>{const task=$("task").value;if($("teamMode").checked){const profiles=Array.from($("teamProfiles").selectedOptions,x=>x.value);if(profiles.length<1||profiles.length>3)throw Error("Selecciona entre uno y tres especialistas");message("Tú · equipo",task);const team=await request("team",{workspace:workspace(),task,profiles,consent:$("consent").checked});for(const report of team.reports)message(report.profile+" · "+report.status,report.answer);message("Síntesis · "+team.status,team.summary+"\n\nLlamadas al modelo: "+team.model_calls+" · Investigación no guardada");$("task").value="";return;}message("Tú",task);const result=await request("chat",{workspace:workspace(),profile:$("profile").value,task,consent:$("consent").checked,persist:$("persist").checked,session_id:$("persist").checked&&sessionId?sessionId:null});message("Agent · "+result.status,result.answer+"\n\nHerramientas: "+result.steps.join(", "));sessionId=result.session_id||"";await refreshSessions();await refreshCheckpoints();$("task").value="";});});

async function refreshSessions(){const data=await request("sessions/"+workspace());options($("sessions"),[["","Nueva sesión"],...data.sessions.map(x=>[x.id,x.created.slice(0,16).replace("T"," ")+" · "+x.id.slice(0,8)])]);$("sessions").value=sessionId;}
$("loadSession").addEventListener("click",()=>operation(async()=>{const id=$("sessions").value;$("conversation").replaceChildren();sessionId="";if(!id)return;const data=await request("sessions/"+workspace()+"/"+encodeURIComponent(id));sessionId=id;$("persist").checked=true;for(const event of data.events){if(event.kind==="task")message("Tú",event.payload.task||"Registro parcial");if(event.kind==="summary")message("Agent",event.payload.message||"Registro parcial");}}));
$("deleteSession").addEventListener("click",()=>operation(async()=>{const id=$("sessions").value;if(!id||!confirm("¿Eliminar esta sesión local?"))return;await request("sessions/"+workspace()+"/"+encodeURIComponent(id),undefined,"DELETE");if(sessionId===id){sessionId="";$("conversation").replaceChildren();}await refreshSessions();await refreshCheckpoints();}));
$("architecture").addEventListener("click",()=>operation(async()=>{const data=await request("architecture/"+workspace());$("metrics").replaceChildren();for(const [name,value] of [["Archivos",data.files_scanned],["Clases",data.counts.class||0],["Funciones",data.counts.function||0]]){const box=document.createElement("div");const number=document.createElement("strong");number.textContent=value;box.append(number,document.createTextNode(name));$("metrics").append(box);}drawGraph(data.dependencies);show("Dependencias Python"+(data.partial?" · parcial":""),data.dependencies.map(e=>e.file+":"+e.line+" → "+e.resolved_file).join("\n")+"\n\n"+data.limitations.join("\n"));}));

function drawGraph(edges){
  const host=$("graph");host.replaceChildren();
  const shown=edges.slice(0,20);
  if(!shown.length){host.textContent="Sin dependencias internas resueltas.";return;}
  const ns="http://www.w3.org/2000/svg";
  const svg=document.createElementNS(ns,"svg");svg.setAttribute("viewBox","0 0 640 "+(shown.length*42+12));svg.setAttribute("role","img");svg.setAttribute("aria-label","Importaciones de módulos, origen a destino");
  shown.forEach((edge,i)=>{
    const y=i*42+6;
    for(const [x,name] of [[5,edge.file],[350,edge.resolved_file]]){
      const rect=document.createElementNS(ns,"rect");rect.setAttribute("x",x);rect.setAttribute("y",y);rect.setAttribute("width","285");rect.setAttribute("height","32");rect.setAttribute("rx","5");rect.setAttribute("class","graph-node");
      const text=document.createElementNS(ns,"text");text.setAttribute("x",x+8);text.setAttribute("y",y+20);text.textContent=name.length>34?"…"+name.slice(-33):name;
      const title=document.createElementNS(ns,"title");title.textContent=name;text.append(title);svg.append(rect,text);
    }
    const arrow=document.createElementNS(ns,"path");arrow.setAttribute("d","M290 "+(y+16)+" H350 l-8 -5 m8 5 l-8 5");arrow.setAttribute("class","graph-edge");svg.append(arrow);
  });
  host.append(svg);if(edges.length>20){const note=document.createElement("p");note.textContent="Vista limitada a 20 relaciones; consulta el listado completo disponible.";host.append(note);}
}
function renderFindings(){
  const severity=$("severity").value, host=$("bugList");host.replaceChildren();
  const items=findings.filter(f=>!severity||f.severity===severity);
  for(const finding of items){
    const row=document.createElement("button");row.type="button";row.className="finding";const title=document.createElement("strong");title.textContent=finding.severity.toUpperCase()+" · "+finding.title;const detail=document.createElement("span");detail.textContent=finding.file+":"+finding.line+" · "+finding.scope;row.append(title,detail);row.addEventListener("click",()=>operation(async()=>{
      const result=await request("tool",{workspace:workspace(),action:{action:"read",path:finding.file,start:Math.max(1,finding.line-5),end:finding.line+5}});
      show(finding.title,finding.description+"\n\n"+result.lines.map(l=>l.line+"  "+l.text).join("\n"));$("editPath").value=finding.file;$("proposed").value="";
    }));host.append(row);
  }
  if(!items.length)host.textContent="Sin candidatos en este filtro.";
}
$("bugs").addEventListener("click",()=>operation(async()=>{const result=await request("findings/"+workspace());findings=result.findings;$("bugSummary").textContent=findings.length+" candidatos · "+result.files_scanned+" archivos"+(result.partial?" · análisis parcial":"")+" · No son fallos confirmados.";renderFindings();}));
$("severity").addEventListener("change",renderFindings);
$("previewForm").addEventListener("submit",event=>{event.preventDefault();operation(async()=>{pendingEdit=null;const draft={workspace:workspace(),path:$("editPath").value,proposed:$("proposed").value};const result=await request("preview",draft);if(result.changed&&!result.truncated)pendingEdit={...draft,base_hash:result.base_hash};show("Propuesta no aplicada"+(result.truncated?" · parcial":""),result.diff||"Sin diferencias.");});});


async function refreshCheckpoints(){if(!editing)return;const data=await request("checkpoints/"+workspace());options($("checkpoints"),[["","Selecciona checkpoint"],...data.checkpoints.map(x=>[x.id,x.path+" · "+x.state])]);}
for(const id of ["editPath","proposed"]){$(id).addEventListener("input",()=>{pendingEdit=null;$("applyEdit").disabled=true;});}
$("checkpoints").addEventListener("change",()=>enable(!busy&&Boolean(token)));
$("applyEdit").addEventListener("click",()=>operation(async()=>{if(!pendingEdit||pendingEdit.workspace!==workspace()||pendingEdit.path!==$("editPath").value||pendingEdit.proposed!==$("proposed").value)throw Error("Revisa la propuesta de nuevo");if(!confirm("¿Aplicar el cambio revisado en "+pendingEdit.path+"? Se guardará una copia local del original."))return;const result=await request("apply",{...pendingEdit,approved:true});pendingEdit=null;show("Resultado de edición",result);await refreshCheckpoints();}));
$("undoEdit").addEventListener("click",()=>operation(async()=>{const checkpoint=$("checkpoints").value;if(!checkpoint||!confirm("¿Restaurar el archivo de este checkpoint?"))return;const result=await request("undo",{workspace:workspace(),checkpoint,approved:true});pendingEdit=null;show("Resultado de restauración",result);await refreshCheckpoints();}));

function showSDDSteps(steps){
 const host=$("sddSteps");host.replaceChildren();
 for(const step of steps){const row=document.createElement("div");row.className="sdd-step";const name=document.createElement("strong");name.textContent=step.step+". "+step.label;const state=document.createElement("span");state.textContent=({PENDING:"Pendiente",RUNNING:"En curso",COMPLETED:"Completado",SKIPPED:"Omitido",FAILED:"Error"})[step.status||"PENDING"]||step.status;state.dataset.status=step.status||"PENDING";row.append(name,state);if(step.duration_ms!=null){const meta=document.createElement("small");meta.textContent=step.duration_ms+" ms · "+(step.evidence_count||0)+" evidencias";row.append(meta);}if(step.detail){const detail=document.createElement("small");detail.textContent=step.detail;row.append(detail);}host.append(row);}
}
async function loadSDDPlan(){sddReport=null;$("sddSection").replaceChildren();$("sddStatus").textContent="Plan previsto, sin ejecutar.";const plan=await request("sdd/plan?use_llm="+$("sddLLM").checked);showSDDSteps(plan.steps);}
$("sddPlan").addEventListener("click",()=>operation(loadSDDPlan));
$("sddLLM").addEventListener("change",()=>{if(token&&!busy)operation(loadSDDPlan);});
$("sddRun").addEventListener("click",()=>operation(async()=>{
 if($("sddLLM").checked&&!$("sddConsent").checked)throw Error("Autoriza el proveedor LLM o desactívalo.");
 await loadSDDPlan();$("sddStatus").textContent="Análisis en curso. Los estados finales aparecerán al terminar.";
 try{const result=await request("sdd/run",{workspace:workspace(),use_llm:$("sddLLM").checked,consent:$("sddConsent").checked});sddReport=result;showSDDSteps(result.steps);$("sddStatus").textContent="Resultado: "+result.status+" · Sin validación runtime";options($("sddSection"),[["limitations","Limitaciones"],["evidence","Evidencias"],["manifest","Manifiesto de agentes"],...Object.keys(result.results).map(k=>["result:"+k,k])]);show("Limitaciones del análisis SDD",result.limitations);}catch(err){$("sddStatus").textContent="Análisis interrumpido: "+err.message;throw err;}
}));
$("sddSection").addEventListener("change",()=>{if(!sddReport)return;const key=$("sddSection").value;show("SDD · "+key,key.startsWith("result:")?sddReport.results[key.slice(7)]:sddReport[key]);});
$("sddExport").addEventListener("click",()=>{if(!sddReport)return;const url=URL.createObjectURL(new Blob([JSON.stringify(sddReport,null,2)],{type:"application/json"}));const a=document.createElement("a");a.href=url;a.download="sdd-analysis.json";a.click();URL.revokeObjectURL(url);});

let glGroups=[],glProjects=[],glGroup=null,glSelected=new Set(),glReport=null;
function updateGitLabControls(){
 const ready=!!token&&!busy;
 $("gitlabReload").disabled=!ready;
 $("selectAll").disabled=!ready||!glProjects.length;
 $("clearSelection").disabled=!ready||!glSelected.size;
 $("gitlabAnalyze").disabled=!ready||!glGroup||!glSelected.size||glSelected.size>20;
 $("gitlabResults").disabled=!ready||!glReport;
 $("gitlabView").disabled=!ready||!glReport;
}
function resetGitLab(){glGroups=[];glProjects=[];glGroup=null;glSelected.clear();glReport=null;$("gitlabResults").replaceChildren();renderGroups();renderProjects();$("gitlabStatus").textContent="Conectando con GitLab…";}
function renderGroups(){
 const host=$("gitlabGroups");host.replaceChildren();
 const q=$("groupSearch").value.toLowerCase();
 for(const group of glGroups.filter(g=>(g.name+" "+g.full_path).toLowerCase().includes(q))){
  const btn=document.createElement("button");btn.type="button";btn.className="gitlab-row"+(glGroup===group.id?" selected":"");btn.textContent=group.full_path;btn.addEventListener("click",()=>operation(async()=>{glGroup=group.id;glProjects=[];glSelected.clear();glReport=null;$("gitlabResults").replaceChildren();$("projectTitle").textContent="Repositorios · "+group.full_path;renderGroups();renderProjects();$("gitlabStatus").textContent="Cargando repositorios…";try{const result=await request("gitlab/groups/"+group.id+"/projects");glProjects=result.projects;renderProjects();$("gitlabStatus").textContent="Selecciona los repositorios que quieras analizar.";}catch(err){$("gitlabStatus").textContent=err.message;throw err;}}));host.append(btn);
 }
 if(!host.children.length)host.textContent="No hay grupos que mostrar.";
}
function visibleProjects(){const q=$("projectSearch").value.toLowerCase();return glProjects.filter(p=>p.name.toLowerCase().includes(q));}
function renderProjects(){
 const host=$("gitlabProjects");host.replaceChildren();
 for(const project of visibleProjects()){
  const label=document.createElement("label");label.className="gitlab-project";
  const check=document.createElement("input");check.type="checkbox";check.checked=glSelected.has(project.id);
  check.addEventListener("change",()=>{if(busy){check.checked=glSelected.has(project.id);return;}if(check.checked)glSelected.add(project.id);else glSelected.delete(project.id);renderProjects();});
  label.append(check,document.createTextNode(project.name));host.append(label);
 }
 if(!host.children.length)host.textContent="No hay repositorios que mostrar.";
 $("projectCount").textContent=glProjects.length+" repositorios · "+glSelected.size+" seleccionados"+(glSelected.size>20?" · Máximo 20 por análisis":"");
 updateGitLabControls();
}
async function loadGitLabGroups(){try{const result=await request("gitlab/groups");glGroups=result.groups;renderGroups();$("gitlabStatus").textContent=glGroups.length+" grupos accesibles. Selecciona un grupo.";}catch(err){$("gitlabStatus").textContent=err.message;}}
$("gitlabReload").addEventListener("click",()=>operation(async()=>{resetGitLab();await loadGitLabGroups();}));
$("groupSearch").addEventListener("input",renderGroups);
$("projectSearch").addEventListener("input",renderProjects);
$("selectAll").addEventListener("click",()=>{for(const p of visibleProjects())glSelected.add(p.id);renderProjects();});
$("clearSelection").addEventListener("click",()=>{glSelected.clear();renderProjects();});
$("gitlabAnalyze").addEventListener("click",()=>operation(async()=>{
 if($("gitlabLLM").checked&&!$("gitlabConsent").checked)throw Error("Autoriza el proveedor LLM o desactívalo.");
 glReport=null;$("gitlabResults").replaceChildren();$("gitlabStatus").textContent="Clonando y analizando la selección…";
 try{glReport=await request("gitlab/sdd",{group_id:glGroup,project_ids:[...glSelected],use_llm:$("gitlabLLM").checked,consent:$("gitlabConsent").checked});options($("gitlabResults"),glReport.repositories.map(r=>[r.id,r.name+" · "+r.status]));$("gitlabStatus").textContent="Resultado: "+glReport.status+" · "+glReport.repositories.length+" repositorios. Sin ejecución de código.";}catch(err){$("gitlabStatus").textContent=err.message;throw err;}
}));
$("gitlabView").addEventListener("click",()=>{if(!glReport)return;const item=glReport.repositories.find(r=>String(r.id)===$("gitlabResults").value);if(!item)return;if(!item.report){show(item.name,item.error);return;}sddReport=item.report;showSDDSteps(sddReport.steps);$("sddStatus").textContent=item.name+" · "+sddReport.status;options($("sddSection"),[["limitations","Limitaciones"],["evidence","Evidencias"],["manifest","Manifiesto"],...Object.keys(sddReport.results).map(k=>["result:"+k,k])]);show(item.name,sddReport.limitations);$("sddSection").disabled=false;$("sddExport").disabled=false;$("sddPanel").scrollIntoView({behavior:"smooth"});});
// The launcher passes the ephemeral token in a fragment, never in the HTTP URL.
const launchParams=new URLSearchParams(location.hash.slice(1));
if(launchParams.has("token")){
  const launchToken=launchParams.get("token");
  history.replaceState(null,"",location.pathname+location.search);
  $("token").value=launchToken;
  $("connect").requestSubmit();
}
