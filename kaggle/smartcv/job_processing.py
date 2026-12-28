# Extraction structurée des exigences à partir des morceaux retrouvés
import json
import re
import unicodedata

from .retrieval import page_of

CATEGORIES = {
    "required_skills": "Compétences techniques obligatoires (required technical skills)",
    "preferred_skills": "Compétences souhaitées, atouts (preferred skills)",
    "experience": "Expérience professionnelle demandée (required experience)",
    "education": "Formation et diplôme demandés (education requirements)",
    "projects_domain": "Projets et domaine d'expertise (projects, domain expertise)",
    "languages": "Langues demandées et niveau (language requirements)",
    "other": "Autres critères professionnels (other professional criteria)",
}


def normalize(text):
    text = unicodedata.normalize("NFKC", text).replace("\u2019", "'")
    return " ".join(text.lower().split())


def parse_json_list(text):
    # Sortie mal formée : on renvoie None au lieu de planter
    decoder = json.JSONDecoder()
    for match in re.finditer(r"\[", text):
        try:
            value, _ = decoder.raw_decode(text[match.start():])
        except ValueError:
            continue
        if isinstance(value, list) and all(isinstance(i, dict) for i in value):
            return value
    return None


def find_evidence(requirement, docs):
    # La preuve est la ligne de la fiche qui reprend les mots de l'exigence.
    # Calculée en Python : un titre de section ne peut pas servir de preuve.
    words = set(re.findall(r"\w+", normalize(requirement)))
    best, best_doc, best_score = "", None, 0
    for d in docs:
        for line in d.page_content.splitlines():
            line_words = set(re.findall(r"\w+", normalize(line)))
            score = len(words & line_words) / len(words) if words else 0
            if score > best_score:
                best, best_doc, best_score = line.strip(), d, score
    if best_score < 0.6:
        return "", None
    return best, best_doc


def extract_requirements(vectordb, generate_text, k=4):
    # Recherche par catégorie, puis UNE seule extraction sur les morceaux réunis :
    # chaque exigence reçoit ainsi une seule catégorie
    found = {}
    for description in CATEGORIES.values():
        for d in vectordb.similarity_search(description, k=k):
            found[d.page_content] = d
    docs = sorted(found.values(), key=page_of)
    context = "\n\n".join(d.page_content for d in docs)
    categories = "\n".join(f"- {key}: {value}" for key, value in CATEGORIES.items())

    prompt = f"""[INST]Extract every requirement from the job description below.
Give each requirement exactly one category from this list:
{categories}

A language level belongs to "languages", not to "education". An expected project belongs to "projects_domain", not to "education".
Do not invent anything. Ignore age, gender, nationality, religion, marital status and other personal characteristics.
Respond ONLY with a JSON list. Each item: {{"category": "...", "requirement": "..."}}
Copy each requirement in the words and language of the job description.

Job description:
{context}

[/INST]"""

    response = generate_text(prompt, max_new_tokens=1500, do_sample=False)[0]
    items = parse_json_list(response)

    if items is None:
        return {"requirements": [], "errors": ["sortie JSON illisible"]}

    requirements, seen = [], set()
    for item in items:
        name = str(item.get("requirement") or "").strip()
        category = item.get("category")
        if not name or normalize(name) in seen:
            continue
        seen.add(normalize(name))

        quote, source = find_evidence(name, docs)

        requirements.append({
            "category": category if category in CATEGORIES else "other",
            "requirement": name,
            "quote": quote,
            "page": page_of(source) if source else None,
            "verified": source is not None,
        })

    # Le recruteur valide la liste avant tout calcul de score
    return {"requirements": requirements, "errors": []}
