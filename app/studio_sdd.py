"""SDD repository workflow. Never invokes the development agent or target code."""
import json
from pathlib import Path
from .agents import AnalysisContext
from .communication import SharedStore
from .supervisor import default_supervisor
from .agents.validation import STATIC
from .llm import agents_enabled, _scrub

LLM = ("llm_bug_hunter", "llm_functional_interpretation", "llm_bug_review", "llm_architecture_explanation")
LABELS = {
    "inventory":"Inventario del repositorio",
    "deep_analysis":"Arquitectura y estructura",
    "functional_analysis":"Comportamiento funcional",
    "java_analysis":"Java / Spring",
    "quality_analysis":"Calidad y candidatos de seguridad",
    "llm_bug_hunter":"Investigación LLM",
    "llm_functional_interpretation":"Interpretación funcional LLM",
    "llm_bug_review":"Revisión LLM de candidatos",
    "llm_architecture_explanation":"Explicación arquitectónica LLM",
    "cross_validation":"Validación cruzada",
    "repository_report":"Informe documental",
}

def selected(use_llm=False):
    return [*STATIC, *(LLM if use_llm else ()), "cross_validation"]

def describe(use_llm=False):
    steps = default_supervisor().describe_plan("repository", only=selected(use_llm))
    steps.append({"step":len(steps)+1,"agent":"repository_report","scope":"repository","requires":list(STATIC)})
    return [{**step,"label":LABELS.get(step["agent"],step["agent"])} for step in steps]

def run_analysis(root: Path, use_llm=False, consent=False, progress=lambda _: None):
    if use_llm and (not consent or not agents_enabled()):
        raise ValueError("El LLM requiere configuración y consentimiento explícito")
    root = root.resolve(strict=True)
    supervisor = default_supervisor()
    states = {s["agent"]:{**s,"status":"PENDING"} for s in describe(use_llm)}
    class ProgressStore(SharedStore):
        def publish(self, message):
            result = super().publish(message)
            states[message.agent].update(status=message.status,duration_ms=message.duration_ms,
                                        evidence_count=len(message.evidence),error_count=len(message.errors),
                                        detail=_scrub(message.detail))
            progress(list(states.values()))
            return result
    store = ProgressStore()
    context = AnalysisContext(root=root,repository=root.name,store=store)
    status = "COMPLETED"
    try:
        supervisor.run(context,only=selected(use_llm))
    except Exception:
        status = "FAILED"
    for state in states.values():
        if state["status"] in {"PENDING","RUNNING"} and state["agent"]!="repository_report":
            state["status"]="SKIPPED" if state["status"]=="PENDING" else "FAILED"
    if status != "FAILED" and any(s["status"]!="COMPLETED" for s in states.values() if s["agent"]!="repository_report"):
        status = "PARTIAL"
    states["repository_report"]["status"]="RUNNING"
    progress(list(states.values()))
    report = _scrub({"schema_version":"1.0","repository":root.name,"status":status,
              "runtime_validation":"NOT_PERFORMED","llm_enabled":use_llm,
              "results":context.results,"manifest":store.manifest(),
              "evidence":store.evidence(),
              "limitations":["Análisis estático; no confirma comportamiento ni explotabilidad.",
                             "Cobertura dependiente de los analizadores existentes.",
                             "Redacción heurística de secretos; no garantiza su eliminación.",
                             "Integración entre repositorios e histórico GitLab no incluidos en este flujo local.",
                             "El SDD objetivo incluye detectores y contratos aún no implementados."]})
    states["repository_report"]["status"]="COMPLETED"
    report["steps"]=list(states.values())
    progress(report["steps"])
    return report
