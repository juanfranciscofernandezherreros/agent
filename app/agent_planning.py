"""Validated task plans, independent of the model provider."""
from dataclasses import dataclass, field

@dataclass
class Plan:
    steps: list[str]
    completed: set[int] = field(default_factory=set)

    def __post_init__(self):
        if not isinstance(self.steps, list) or not 1 <= len(self.steps) <= 12:
            raise ValueError("Plan: se requieren entre 1 y 12 pasos")
        if any(type(s) is not str or not s.strip() or len(s) > 500 for s in self.steps):
            raise ValueError("Paso inválido")

    def complete(self, index: int, evidence: str):
        if type(index) is not int or not 0 <= index < len(self.steps):
            raise ValueError("Paso inexistente")
        if not isinstance(evidence, str) or not evidence.strip():
            raise ValueError("Se requiere una referencia a evidencia")
        self.completed.add(index)

    def status(self):
        return [{"index": i, "step": step, "status": "reported_complete" if i in self.completed else "pending"}
                for i, step in enumerate(self.steps)]
