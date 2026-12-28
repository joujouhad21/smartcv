# Tests sans GPU : le LLM est simulé, la qualité d'extraction n'est PAS testée
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "kaggle"))

from smartcv.extraction_v2 import extract_profiles, find_line

CVS = sorted(str(p) for p in (ROOT / "tests/data/cv").glob("*.pdf"))


def fake_generate(prompt, max_new_tokens, do_sample):
    assert prompt.startswith("[INST]") and do_sample is False
    return [json.dumps({"skills": ["Python", "Kubernetes"], "experience": [],
                        "projects": [], "languages": []})]


def test_evidence():
    assert find_line("Java", "JavaScript\nJava, PHP") == "Java, PHP"
    assert find_line("R", "React") == ""


def test_five_profiles():
    profiles = extract_profiles(CVS, lambda t: {"name": "X"}, fake_generate)
    assert [p["candidate_id"] for p in profiles] == ["C01", "C02", "C03", "C04", "C05"]
    python, invented = profiles[0]["skills"]
    assert python["verified"] and not invented["verified"]
    assert profiles[0]["uncertainties"]


def test_failures_are_reported():
    def broken(text):
        raise ValueError("x")

    profile = extract_profiles(CVS[:1], broken, lambda *a, **k: ["pas du JSON"])[0]
    assert len(profile["uncertainties"]) == 2


def test_limit():
    for paths in ([], CVS + CVS[:1]):
        try:
            extract_profiles(paths, None, None)
        except ValueError:
            continue
        raise AssertionError("limite non respectée")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("OK", name)
