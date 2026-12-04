"""Dedicated GitLab Bug Hunter, using existing agents rather than a new detector."""
from .agents import AnalysisContext
from .communication import SharedStore
from .supervisor import default_supervisor
from .llm import agents_enabled, _scrub

def hunt(root, repository):
    if not agents_enabled():
        raise ValueError("Bug Hunter requiere LLM_AGENTS_ENABLED=true")
    context = AnalysisContext(root=root,repository=repository,store=SharedStore())
    supervisor = default_supervisor()
    try:
        supervisor.run(context,only=["llm_bug_hunter"])
    except Exception:
        pass
    message = context.store.get("llm_bug_hunter",repository)
    status = message.status if message else "FAILED"
    result = context.results.get("llm_bug_hunter") or {}
    findings = result.get("findings",[])
    return _scrub({
        "schema_version":"1.0","repository":repository,
        "status":"COMPLETED" if status=="COMPLETED" else "PARTIAL" if context.results else "FAILED",
        "hunter_status":status,"runtime_validation":"NOT_PERFORMED",
        "findings":findings,
        "summary":{"candidates":len(findings),"high":sum(f.get("severity")=="high" for f in findings),
                   "medium":sum(f.get("severity")=="medium" for f in findings),
                   "low":sum(f.get("severity")=="low" for f in findings)},
        "manifest":context.store.manifest(),
        "limitations":["Candidatos LLM inferidos, no defectos confirmados.",
                       "Se comprueba la existencia de las citas, no la validez del escenario.",
                       "Cobertura acotada a los fragmentos seleccionados por el agente (hasta 12 archivos y 20 hallazgos).",
                       "No se ejecuta código ni se realizan modificaciones.",
                       "La redacción de secretos es heurística."]
    })
