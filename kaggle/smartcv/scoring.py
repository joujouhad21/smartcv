# Score pondéré. Les poids sont configurables.
from .matching import MATCHERS

DEFAULT_WEIGHTS = {"skills": 35, "projects": 25, "experience": 20, "education": 10, "languages": 10}
CRITERION = {
    "required_skills": "skills", "preferred_skills": "skills", "projects_domain": "projects",
    "experience": "experience", "education": "education", "languages": "languages",
}


def score_candidate(profile, requirements, weights=None):
    weights = {**DEFAULT_WEIGHTS, **(weights or {})}
    details, totals = [], {}

    for req in requirements:
        category = req["category"]
        if category not in MATCHERS:  # "other" : affiché, jamais noté
            continue
        match = MATCHERS[category](req, profile)
        details.append({"category": category, "requirement": req["requirement"], **match})
        share = 0.5 if category == "preferred_skills" else 1.0
        total = totals.setdefault(CRITERION[category], [0.0, 0.0, 0.0])
        total[0] += share * match["proven"]
        total[1] += share * match["possible"]
        total[2] += share

    criteria = {
        name: {"proven": round(100 * p / n, 1), "possible": round(100 * q / n, 1)}
        for name, (p, q, n) in totals.items()
    }
    # Un critère absent de la fiche ne compte pas
    used = sum(weights[name] for name in criteria)
    overall = {
        key: round(sum(weights[n] * c[key] for n, c in criteria.items()) / used, 1) if used else 0.0
        for key in ("proven", "possible")
    }
    return {**overall, "criteria": criteria, "details": details}
