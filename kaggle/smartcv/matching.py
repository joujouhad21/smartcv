# Comparaison exigence par exigence : règles Python, aucune décision du LLM
import re

from .job_processing import normalize

FOUND, MISMATCH, MISSING, UNCERTAIN = (
    "demonstrated", "mismatch", "not documented", "uncertain")

# Synonymes visibles et modifiables par le recruteur dans l'interface
SYNONYMS = {
    "nlp": ["natural language processing", "text classification", "sentiment", "rag", "transformers"],
    "information retrieval": ["retrieval", "document search", "rag", "question answering"],
    "artificial intelligence": ["ai", "machine learning", "deep learning", "nlp", "rag"],
}
FILLER = {
    "the", "a", "an", "with", "of", "in", "at", "least", "one", "api", "development",
    "vector", "database", "language", "models", "model", "project", "projects",
    "presented", "documented", "experience", "professional", "internship", "year",
}
LEVELS = ["a1", "a2", "b1", "b2", "c1", "c2"]
MONTHS = ["january", "february", "march", "april", "may", "june", "july",
          "august", "september", "october", "november", "december"]


def has(term, text):
    return re.search(r"(?<!\w)" + re.escape(normalize(term)) + r"(?!\w)",
                     normalize(text)) is not None


def evidence(terms, cv_text):
    for line in cv_text.splitlines():
        if any(has(t, line) for t in terms):
            return line.strip()
    return ""


def default_terms(category, requirement):
    # Format : "a|synonyme ; b" (";" sépare les notions, "|" les synonymes)
    if category == "experience":
        parts = ["artificial intelligence"]
    elif category in ("required_skills", "preferred_skills", "projects_domain"):
        parts = []
        for piece in re.split(r"\(|\)|,|/|\band\b|\bor\b|\bwith\b", requirement):
            words = [w for w in re.findall(r"[\w+#.-]+", piece) if w.lower().strip(".") not in FILLER]
            if words:
                parts.append(" ".join(words).strip("."))
    else:
        return ""
    return " ; ".join("|".join([p] + SYNONYMS.get(p.lower(), [])) for p in parts)


def groups(terms):
    return [[s.strip() for s in g.split("|") if s.strip()]
            for g in str(terms or "").split(";") if g.strip()]


def result(status, proven=0.0, possible=None, proof="", reason=""):
    if possible is None:
        possible = 1.0 if status in (FOUND, MISSING, UNCERTAIN) else proven
    return {"status": status, "proven": proven, "possible": possible,
            "evidence": proof, "reason": reason}


def match_skill(req, profile):
    cv = profile["cv_text"]
    terms = groups(req.get("terms")) or [[req["requirement"]]]
    proofs = [evidence(g, cv) for g in terms]
    share = sum(1 for p in proofs if p) / len(terms)
    proof = " | ".join(dict.fromkeys(p for p in proofs if p))
    absent = ", ".join(g[0] for g, p in zip(terms, proofs) if not p)
    if share == 1:
        return result(FOUND, 1.0, 1.0, proof, "Terms found in the CV")
    reason = f"Not documented: {absent}"
    return result(FOUND if share else MISSING, share, 1.0, proof, reason)


def item_text(item):
    return " ".join(str(item.get(k) or "") for k in ("title", "description"))


def match_project(req, profile):
    cv = profile["cv_text"]
    projects = profile.get("projects") or []
    terms = [t for g in groups(req.get("terms")) for t in g]
    for item in projects:
        text = item_text(item)
        hit = [t for t in terms if has(t, text) and has(t, cv)]
        if hit:
            return result(FOUND, 1.0, 1.0, evidence(hit, cv), f"Project: {item.get('title')}")
    if projects:
        return result(UNCERTAIN, reason="Projects listed, relevance to be checked by the recruiter")
    return result(MISSING, reason="No project in the CV")


def month_count(dates):
    found = re.findall(r"([a-z]+)\s+(\d{4})", normalize(str(dates or "")))
    values = [int(y) * 12 + MONTHS.index(m) for m, y in found if m in MONTHS]
    return values[1] - values[0] if len(values) == 2 else None


def match_experience(req, profile):
    cv = profile["cv_text"]
    wanted = normalize(req["requirement"])
    years = re.search(r"(one|two|three|\d+)[- ]year", wanted)
    needed = 12 * ({"one": 1, "two": 2, "three": 3}.get(years[1]) or int(years[1])) if years else 0
    terms = [t for g in groups(req.get("terms")) for t in g]
    best = result(MISSING, reason="No relevant experience documented")
    for item in profile.get("experience") or []:
        if not any(has(t, item_text(item)) for t in terms):
            continue
        title = str(item.get("title") or "")
        proof = evidence([title], cv) if title else ""
        months = month_count(item.get("dates"))
        intern = "intern" in normalize(title)
        if ("intern" in wanted and intern) or (needed and months is not None and months >= needed) or not (needed or "intern" in wanted):
            return result(FOUND, 1.0, 1.0, proof, f"Relevant experience: {title}")
        if months is None:
            best = result(UNCERTAIN, proof=proof, reason="Duration unclear")
        else:
            best = result(MISMATCH, proof=proof, reason=f"Only {months} months, {needed} required")
    return best


def degree_level(text):
    text = normalize(text)
    if re.search(r"ph\.?d|doctorate", text):
        return 8
    if re.search(r"master|engineering degree|bac\s*\+\s*5", text):
        return 5
    if re.search(r"bachelor|licence", text):
        return 3
    return 0


def match_education(req, profile):
    cv = profile["cv_text"]
    wanted = degree_level(req["requirement"])
    fields = [f for f in ("computer science", "artificial intelligence", "data science", "mathematics")
              if has(f, req["requirement"])]
    degrees = []
    for item in profile.get("education") or []:
        name = str(item.get("degree") if isinstance(item, dict) else item)
        if degree_level(name) and evidence([name], cv):
            degrees.append(name)
    if not degrees or not wanted:
        return result(MISSING if not degrees else UNCERTAIN, reason="Degree to be checked")
    top = max(degrees, key=degree_level)
    proof = evidence([top], cv)
    if degree_level(top) < wanted:
        return result(MISMATCH, proof=proof, reason="Highest degree listed is below the requirement")
    if fields and not any(has(f, top) for f in fields):
        return result(UNCERTAIN, proof=proof, reason="Level reached, field to be checked")
    return result(FOUND, 1.0, 1.0, proof, "Degree level and field match")


def match_language(req, profile):
    cv = profile["cv_text"]
    wanted = normalize(req["requirement"])
    name = next((n for n in ("english", "french", "arabic", "spanish", "german") if has(n, wanted)), None)
    level = re.search(r"\b([abc][12])\b", wanted)
    if not name:
        return result(UNCERTAIN, reason="Language to be checked")
    for item in profile.get("languages") or []:
        if not has(name, str(item.get("language"))):
            continue
        said = normalize(str(item.get("level")))
        proof = evidence([name], cv)
        got = re.search(r"\b([abc][12])\b", said)
        got = got[1] if got else ("c2" if "native" in said else None)
        if not level:
            return result(FOUND, 1.0, 1.0, proof, "Language listed")
        if not got:
            return result(UNCERTAIN, proof=proof, reason="No CEFR level given")
        if LEVELS.index(got) >= LEVELS.index(level[1]):
            return result(FOUND, 1.0, 1.0, proof, f"{got.upper()} meets {level[1].upper()}")
        return result(MISMATCH, proof=proof, reason=f"{got.upper()} below {level[1].upper()}")
    return result(MISSING, reason=f"{name.title()} not mentioned")


MATCHERS = {
    "required_skills": match_skill,
    "preferred_skills": match_skill,
    "projects_domain": match_project,
    "experience": match_experience,
    "education": match_education,
    "languages": match_language,
}
