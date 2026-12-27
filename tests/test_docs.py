"""Every number in the written findings must trace to an artefact or to a constant fixed in the plan."""
import json
import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
DOCS = ["docs/FINDINGS.md", "README.md"]
# Numbers fixed in the plan, the calendar or the data layout, not results.
PLAN_NUMBERS = {"1", "2", "3", "4", "5", "6", "10", "12", "95", "100", "120", "2024", "2025", "2,000", "90.0", "89.0",
                "0.40", "2.0", "36", "49", "50", "80", "300"}


def artefact_values():
    vals = set()

    def walk(x):
        if isinstance(x, dict):
            for k, v in x.items():
                walk(k)
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
        elif isinstance(x, bool):
            return
        elif isinstance(x, (int, float)):
            for scale in (1, 100):
                v = x * scale
                for d in range(5):
                    vals.add(f"{abs(v):,.{d}f}")
                    vals.add(f"{abs(v):.{d}f}")
        elif isinstance(x, str):
            vals.update(re.findall(r"\d[\d,]*\.?\d*", x))

    for p in sorted((ROOT / "artefacts").glob("*.json")):
        walk(json.loads(p.read_text()))
    walk(yaml.safe_load((ROOT / "config/frozen.yaml").read_text()))
    return vals


def numbers(text):
    text = re.sub(r"`[^`]*`", "", text)
    text = re.sub(r"\]\([^)]*\)", "]", text)
    text = re.sub(r"\b\d{1,2} (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\w* \d{4}\b", "", text)
    text = re.sub(r"```.*?```", "", text, flags=re.DOTALL)
    return re.findall(r"[−+-]?\d[\d,]*(?:\.\d+)?", text)


@pytest.mark.parametrize("doc", DOCS)
def test_doc_numbers_trace_to_artefacts(doc):
    known = artefact_values()
    bad = []
    for n in numbers((ROOT / doc).read_text()):
        bare = n.lstrip("+−-").rstrip(",")
        if bare in PLAN_NUMBERS or bare in known:
            continue
        bad.append(n)
    assert bad == [], f"{doc}: numbers not found in artefacts: {sorted(set(bad))}"
