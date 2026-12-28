# Tests sans GPU ni téléchargement : le LLM et les embeddings sont simulés.
# Ils valident la tuyauterie, PAS la qualité de la recherche ni des réponses.
import ast
import json
import sys
import tempfile
from pathlib import Path

from langchain_core.embeddings import DeterministicFakeEmbedding

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "kaggle"))

from smartcv.indexing import build_index, load_pdf
from smartcv.retrieval import ask_question
from smartcv.job_processing import extract_requirements, parse_json_list

PDF = str(ROOT / "tests/data/fiche_poste_fictive.pdf")
EMB = DeterministicFakeEmbedding(size=32)


def v1_functions(*names):
    nb = json.loads((ROOT / "kaggle/feature_extraction.ipynb").read_text("utf-8"))
    source = next("".join(c["source"]) for c in nb["cells"]
                  if "def generate_text(" in "".join(c["source"]))
    tree = ast.parse(source)
    nodes = [n for n in tree.body if getattr(n, "name", None) in names]
    ns = {}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "nb", "exec"), ns)
    return ns


class Ids:
    shape = (1, 3)


class Inputs(dict):
    def to(self, device):
        return self


class Tok:
    def __call__(self, prompt, return_tensors):
        return Inputs(input_ids=Ids())

    def batch_decode(self, tokens, skip_special_tokens):
        return ["ok"]


class Model:
    device = "cpu"

    def generate(self, **kw):
        kw.pop("input_ids")
        self.kw = kw

        class Out:
            def __getitem__(self, key):
                return None
        return Out()


def test_generate_text():
    ns = v1_functions("generate_text")
    model = Model()
    ns.update(tokenizer=Tok(), model=model)
    assert ns["generate_text"]("x") == ["ok"]
    assert model.kw == dict(max_new_tokens=2000, num_return_sequences=1,
                            do_sample=True, top_k=50, top_p=0.95, temperature=0.7)
    ns["generate_text"]("x", do_sample=False)
    assert model.kw == dict(max_new_tokens=2000, num_return_sequences=1, do_sample=False)


def test_extract_cv_passes_do_sample():
    ns = v1_functions("extract_cv")
    seen = []

    class Prompt:
        def __init__(self, **kw): pass
        def format(self, **kw): return "p"

    class Parser:
        def parse(self, text): return text

    ns.update(PromptTemplate=Prompt, cv_extraction_template="", format_instructions="",
              output_parser=Parser(), extract_json_block=lambda t: t,
              generate_text=lambda p, **kw: seen.append(kw) or ["{}"])
    ns["extract_cv"]("cv")
    ns["extract_cv"]("cv", do_sample=False)
    assert seen == [{"max_new_tokens": 2000, "do_sample": True},
                    {"max_new_tokens": 2000, "do_sample": False}]


def test_index_and_pages():
    vectordb, chunks = build_index(PDF, EMB)
    assert {c.metadata["page"] for c in chunks} == {0, 1}
    assert all(len(c.page_content) <= 1000 for c in chunks)


def test_invalid_pdf():
    # Fichier fermé avant lecture : nécessaire sous Windows
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "faux.pdf"
        path.write_bytes(b"not a pdf")
        try:
            load_pdf(str(path))
        except ValueError:
            return
    raise AssertionError("fichier invalide accepté")


def test_ask_question():
    vectordb, _ = build_index(PDF, EMB)

    def fake(prompt, max_new_tokens, do_sample):
        assert do_sample is False and "Use only the following context" in prompt
        return [" Python\nQuestion: autre ?"]

    res = ask_question("Compétences ?", vectordb, fake)
    assert res["answer"] == "Python" and res["pages_consulted"]


def test_requirements():
    vectordb, chunks = build_index(PDF, EMB)
    calls = []

    def fake(prompt, max_new_tokens, do_sample):
        calls.append(prompt)
        return [json.dumps([
            {"category": "required_skills", "requirement": "Python", "quote": "Compétences obligatoires"},
            {"category": "inconnue", "requirement": "Kubernetes",
             "quote": "Maîtrise de Kubernetes"}])]

    res = extract_requirements(vectordb, fake, k=len(chunks))
    python, invented = res["requirements"]
    assert len(calls) == 1
    assert python["verified"] and python["page"] == 1
    assert python["quote"] == "- Python"
    assert invented["category"] == "other" and not invented["verified"]
    bad = extract_requirements(vectordb, lambda *a, **kw: ["pas du JSON"])
    assert bad["errors"] and not bad["requirements"]
    assert parse_json_list("x [1] y") is None


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("OK", name)
