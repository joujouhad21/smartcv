# Extraction V2 : réutilise extract_cv (V1) et ajoute un complément avec preuves
import json
import re

from .indexing import load_pdf
from .job_processing import normalize

MAX_CVS = 5


def parse_json_object(text):
    decoder = json.JSONDecoder()
    for match in re.finditer(r"\{", text):
        try:
            value, _ = decoder.raw_decode(text[match.start():])
        except ValueError:
            continue
        if isinstance(value, dict):
            return value
    return None


def find_line(term, cv_text):
    # Preuve : première ligne du CV contenant le terme exact (mot entier)
    term = normalize(str(term or ""))
    if not term:
        return ""
    pattern = r"(?<!\w)" + re.escape(term) + r"(?!\w)"
    for line in cv_text.splitlines():
        if re.search(pattern, normalize(line)):
            return line.strip()
    return ""


def with_evidence(items, key, cv_text):
    result = []
    for item in items if isinstance(items, list) else []:
        data = item if isinstance(item, dict) else {key: item}
        value = str(data.get(key) or "").strip()
        if not value:
            continue
        evidence = find_line(value, cv_text)
        result.append({**data, "evidence": evidence, "verified": bool(evidence)})
    return result


def complete_profile(cv_text, generate_text):
    prompt = f"""[INST]Extract information written in this CV. Do not invent anything.
Ignore age, gender, nationality, religion, marital status and photo.
Respond ONLY with one JSON object with these keys:
"skills": list of single technical skills, one per item, copied exactly from the CV
"experience": list of {{"title", "organization", "dates", "description"}} (jobs and internships only)
"projects": list of {{"title", "description"}}
"languages": list of {{"language", "level"}}
Use an empty list when the CV says nothing.

CV:
{cv_text}
[/INST]"""

    response = generate_text(prompt, max_new_tokens=1500, do_sample=False)[0]
    return parse_json_object(response)


def extract_profile(cv_text, extract_cv, generate_text):
    uncertainties = []

    try:
        base = extract_cv(cv_text)
    except Exception as e:
        base = {}
        uncertainties.append(f"Extraction V1 impossible ({type(e).__name__})")

    extra = complete_profile(cv_text, generate_text)
    if extra is None:
        extra = {}
        uncertainties.append("Complément V2 illisible")

    profile = {
        "name": base.get("name"),
        "email": base.get("email"),
        "phone": base.get("phone"),
        "education": base.get("education") or [],
        "certifications": base.get("certifications") or [],
        "skills": with_evidence(extra.get("skills"), "name", cv_text),
        "experience": with_evidence(extra.get("experience"), "title", cv_text),
        "projects": with_evidence(extra.get("projects"), "title", cv_text),
        "languages": with_evidence(extra.get("languages"), "language", cv_text),
    }

    for field in ("skills", "experience", "projects", "languages"):
        for item in profile[field]:
            if not item["verified"]:
                uncertainties.append(f"{field} : élément sans preuve dans le CV")

    profile["uncertainties"] = uncertainties
    return profile


def extract_profiles(pdf_paths, extract_cv, generate_text):
    if not 1 <= len(pdf_paths) <= MAX_CVS:
        raise ValueError(f"Entre 1 et {MAX_CVS} CV par évaluation")

    profiles = []
    # Un CV à la fois pour ménager la mémoire GPU
    for number, path in enumerate(pdf_paths, 1):
        candidate_id = f"C{number:02d}"
        try:
            text = "\n".join(p.page_content for p in load_pdf(path))
            profile = extract_profile(text, extract_cv, generate_text)
        except ValueError as e:
            profile = {"error": str(e)}
        profiles.append({"candidate_id": candidate_id, **profile})

    return profiles
