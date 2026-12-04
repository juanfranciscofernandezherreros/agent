"use strict";
const $=id=>document.getElementById(id);
let token="",busy=false,groups=[],projects=[],groupId=null,selected=new Set();
function status(message){$("gitlabStatus").textContent=message;}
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
 try{await fn();}catch(error){status(error.message);}finally{busy=false;controls();}
}
function visibleProjects(){const q=$("projectSearch").value.toLowerCase();return projects.filter(p=>p.name.toLowerCase().includes(q));}
function renderGroups(){
 const host=$("gitlabGroups");host.replaceChildren();
 const q=$("groupSearch").value.toLowerCase();
 for(const group of groups.filter(g=>(g.name+" "+g.full_path).toLowerCase().includes(q))){
  const button=document.createElement("button");button.type="button";button.className="gitlab-row"+(groupId===group.id?" selected":"");button.textContent=group.full_path;
  button.setAttribute("aria-pressed",String(groupId===group.id));
  button.addEventListener("click",()=>operation(async()=>{
   groupId=group.id;projects=[];selected.clear();$("projectTitle").textContent="Repositorios · "+group.full_path;
   renderGroups();renderProjects();status("Cargando repositorios…");
   const result=await request("gitlab/groups/"+group.id+"/projects");projects=result.projects;renderProjects();status("Selecciona uno o varios repositorios.");
  }));host.append(button);
 }
 if(!host.children.length)host.textContent="No hay grupos que mostrar.";
 controls();
}
function renderProjects(){
 const host=$("gitlabProjects");host.replaceChildren();
 for(const project of visibleProjects()){
  const label=document.createElement("label");label.className="gitlab-project";
  const checkbox=document.createElement("input");checkbox.type="checkbox";checkbox.checked=selected.has(project.id);
  checkbox.addEventListener("change",()=>{if(checkbox.checked)selected.add(project.id);else selected.delete(project.id);updateCount();controls();});
  label.append(checkbox,document.createTextNode(project.name));host.append(label);
 }
 if(!host.children.length)host.textContent=groupId===null?"Selecciona un grupo.":"No hay repositorios que mostrar.";
 updateCount();controls();
}
function updateCount(){$("projectCount").textContent=projects.length+" repositorios · "+selected.size+" seleccionados";}
async function loadGroups(){
 groups=[];projects=[];groupId=null;selected.clear();$("projectTitle").textContent="Repositorios del grupo";renderGroups();renderProjects();status("Cargando grupos de GitLab…");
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
}else{status("Conecta Studio para cargar GitLab.");}
