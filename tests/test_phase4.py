# Matching et classement sur les 5 CV fictifs, profils écrits à la main (sans LLM)
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "kaggle"))

from smartcv.indexing import load_pdf
from smartcv.matching import default_terms
from smartcv.ranking import rank_candidates

REQUIREMENTS = [{"category": c, "requirement": r, "terms": default_terms(c, r)} for c, r in [
    ("required_skills", "Python"),
    ("required_skills", "NLP and language models (Hugging Face Transformers)"),
    ("required_skills", "RAG and the FAISS vector database"),
    ("required_skills", "API development with FastAPI"),
    ("required_skills", "Git"),
    ("preferred_skills", "LangChain"),
    ("preferred_skills", "Docker"),
    ("preferred_skills", "Streamlit"),
    ("experience", "At least one internship or one year of professional project experience in artificial intelligence."),
    ("education", "Master's degree in Computer Science or Artificial Intelligence (Bac+5)."),
    ("projects_domain", "At least one NLP or information retrieval project, presented and documented."),
    ("languages", "French: C1 level"),
    ("languages", "English: B2 level minimum, including the ability to read technical documentation"),
    ("other", "Teamwork and technical documentation writing."),
]]


def job(title, description, dates):
    return [{"title": title, "description": description, "dates": dates}]


def lang(*levels):
    return [{"language": n, "level": v} for n, v in zip(("French", "English"), levels)]


DATA = [
    ("Master in Artificial Intelligence",
     job("AI Intern", "Built a RAG assistant exposed through a FastAPI service.", "February 2025 - August 2025"),
     [{"title": "Document Search Assistant", "description": "RAG pipeline over PDF files with FAISS and LangChain, fully documented."}],
     lang("C1", "C1")),
    ("Master in Computer Science",
     job("Data Analyst", "Built dashboards and data cleaning scripts.", "September 2024 - September 2025"),
     [{"title": "Review Sentiment Classifier", "description": "Text classification of customer reviews with PyTorch."}],
     lang("C1", "B2")),
    ("Bachelor in Computer Science",
     job("Web Developer Intern", "Developed pages for an online shop.", "July 2024 - August 2024"),
     [{"title": "Library Management System", "description": "Web application built with Laravel and React."}],
     lang("B2", "B1")),
    ("Master in Artificial Intelligence", [],
     [{"title": "Question Answering on Course Notes", "description": "Retrieval system using embeddings and FAISS."}],
     []),
    ("Engineering degree in Computer Science",
     job("Backend Developer", "Designed REST APIs with FastAPI and deployed them with Docker.", "October 2024 - December 2026"),
     [{"title": "Monitoring Dashboard", "description": "Streamlit dashboard for API metrics."}],
     lang("C1", "B1")),
]


def profiles():
    result = []
    for number, (degree, experience, projects, languages) in enumerate(DATA, 1):
        pdf = str(ROOT / f"tests/data/cv/cv_0{number}.pdf")
        result.append({
            "candidate_id": f"C0{number}", "education": [{"degree": degree}],
            "experience": experience, "projects": projects, "languages": languages,
            "cv_text": "\n".join(p.page_content for p in load_pdf(pdf)),
        })
    return result


def status(candidate, start):
    return next(d["status"] for d in candidate["details"] if d["requirement"].startswith(start))


def test_ranking():
    ranking = rank_candidates(profiles(), REQUIREMENTS)
    by_id = {c["candidate_id"]: c for c in ranking}
    for c in ranking:
        print(f"   #{c['rank']} {c['candidate_id']} prouvé={c['proven']} possible={c['possible']}")
    assert ranking[0]["candidate_id"] == "C01" and ranking[-1]["candidate_id"] == "C03"
    assert status(by_id["C03"], "Master") == "mismatch"
    assert status(by_id["C03"], "English") == "mismatch"
    assert status(by_id["C04"], "English") == "not documented"
    assert status(by_id["C04"], "At least one internship") == "not documented"
    assert by_id["C04"]["possible"] > by_id["C04"]["proven"]
    assert rank_candidates(profiles(), REQUIREMENTS) == ranking


def test_terms():
    assert default_terms("required_skills", "RAG and the FAISS vector database") == "RAG ; FAISS"
    assert default_terms("required_skills", "API development with FastAPI") == "FastAPI"


if __name__ == "__main__":
    test_terms(); print("OK test_terms")
    test_ranking(); print("OK test_ranking")
