"""Compare normalized static findings across runs without claiming runtime proof."""
import hashlib
import json
from collections import defaultdict

def identity(finding):
    fields = [finding.get(k, "") for k in ("repository", "file", "code", "title", "symbol")]
    if not fields[2] and not fields[3]:
        raise ValueError("Hallazgo sin regla ni título")
    return hashlib.sha256(json.dumps(fields, ensure_ascii=False).encode()).hexdigest()

def compare_findings(previous, current):
    def group(items):
        groups = defaultdict(list)
        for finding in items:
            groups[identity(finding)].append(finding)
        return groups
    before, after = group(previous), group(current)
    new, missing, retained = [], [], []
    for key in sorted(before.keys() | after.keys()):
        old, fresh = before.get(key, []), after.get(key, [])
        common = min(len(old), len(fresh))
        retained.extend({"id": key, "before": a, "after": b} for a,b in zip(old[:common], fresh[:common]))
        new.extend(fresh[common:])
        missing.extend(old[common:])
    return {"new": new, "not_detected": missing, "retained": retained,
            "limitations": ["A finding not detected again is not necessarily fixed.",
                            "Identity is heuristic; renamed files and titles can change it.",
                            "Compare runs only when detector configuration and coverage match."]}
