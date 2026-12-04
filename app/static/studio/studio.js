"use strict";
const $=id=>document.getElementById(id);
let token="",busy=false,groups=[],projects=[],groupId=null,selected=new Set();
function status(message,state="ready"){$("gitlabStatus").textContent=message;$("statusDot").dataset.state=state;}
function empty(host,message){const el=document.createElement("div");el.className="empty";el.textContent=message;host.append(el);}
function rowIcon(kind){const box=document.createElement("span");box.className="row-icon";box.setAttribute("aria-hidden","true");const ns="http://www.w3.org/2000/svg";const svg=document.createElementNS(ns,"svg");svg.setAttribute("viewBox","0 0 24 24");const path=document.createElementNS(ns,"path");path.setAttribute("d",kind==="folder"?"M3 7a2 2 0 0 1 2-2h5l2 2h7a2 2 0 0 1 2 2v10H3Z":"M6 3h13v18H6a3 3 0 0 1 0-6h13M6 3a3 3 0 0 0-3 3v12M8 7h7");svg.append(path);box.append(svg);return box;}
function rowText(name,path){const box=document.createElement("span");box.className="row-text";const title=document.createElement("strong");title.textContent=name;box.append(title);if(path&&path!==name){const detail=document.createElement("small");detail.textContent=path;box.append(detail);}return box;}
function controls(){
 const ready=!!token&&!busy;
 $("gitlabReload").disabled=!ready;
 $("selectAll").disabled=!ready||!visibleProjects().length;
 $("clearSelection").disabled=!ready||!selected.size;
 for(const input of $("gitlabProjects").querySelectorAll("input"))input.disabled=!ready;
 for(const button of $("gitlabGroups").querySelectorAll("button"))button.disabled=!ready;
}
async function request(path){
 const response=await fetch("/studio/api/"+path,{headers:{Authorization:"Bearer "+token},cache:"no-store"});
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
  const checkbox=document.createElement("input");checkbox.type="checkbox";checkbox.checked=selected.has(project.id);
  checkbox.addEventListener("change",()=>{if(checkbox.checked)selected.add(project.id);else selected.delete(project.id);updateCount();controls();});
  label.append(checkbox,rowIcon("repo"),rowText(project.name.split("/").pop(),project.name));host.append(label);
 }
 if(!host.children.length)empty(host,groupId===null?"Selecciona un grupo de la lista.":busy?"Cargando repositorios…":"No hay repositorios que mostrar.");
 updateCount();controls();
}
function updateCount(){$("repoCount").textContent=projects.length;$("projectCount").textContent=projects.length+" repositorios · "+selected.size+" seleccionados";}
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
const params=new URLSearchParams(location.hash.slice(1));
if(params.has("token")){
 $("token").value=params.get("token");
 history.replaceState(null,"",location.pathname+location.search);
 $("connect").requestSubmit();
}else{status("Conecta Studio para cargar GitLab.","idle");renderGroups();renderProjects();}
