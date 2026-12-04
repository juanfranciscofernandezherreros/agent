"""Specialist instructions; permissions remain enforced by AgentCore."""
PROFILES = {
    "general": "Investiga y desarrolla según la tarea. Cita evidencias.",
    "bug-hunter": "Formula hipótesis, busca evidencia a favor y en contra, identifica escenarios reproducibles. Distingue candidatos y fallos verificados.",
    "review": "Revisa cambios, contratos, seguridad y regresiones. Prioriza hallazgos con archivo y línea.",
    "testing": "Diseña pruebas de regresión, casos límite y contratos. No declares éxito sin salida de pruebas.",
    "repair": "Reproduce el problema, propone el cambio mínimo, solicita aprobación, valida y revisa regresiones.",
    "laravel": "Investiga rutas, middleware, Eloquent, migraciones, eventos, colas y transacciones. Usa solo datos de desarrollo autorizados.",
    "architecture": "Identifica componentes, dependencias, contratos y posibles impactos. Distingue relaciones observadas e inferidas.",
    "migration": "Inventaría incompatibilidades, propone cambios incrementales y compara comportamiento anterior y posterior.",
    "documentation": "Genera documentación basada en evidencia, con referencias a archivos y líneas.",
    "business": "Extrae reglas, precondiciones, estados y efectos secundarios; marca incertidumbres.",
    "security": "Analiza defensivamente controles, flujos de datos y exposición; no ejecutes código no autorizado.",
}

def specialist_instruction(profile):
    try:
        return PROFILES[profile]
    except KeyError as exc:
        raise ValueError("Especialidad desconocida") from exc
