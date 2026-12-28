# Classement sur le score prouvé
from .scoring import score_candidate


def rank_candidates(profiles, requirements, weights=None):
    scored = [
        {"candidate_id": p["candidate_id"], "name": p.get("name"),
         **score_candidate(p, requirements, weights)}
        for p in profiles if not p.get("error") and p.get("cv_text")
    ]
    scored.sort(key=lambda c: (-c["proven"], -c["possible"], c["candidate_id"]))

    previous = None
    for position, candidate in enumerate(scored, 1):
        key = (candidate["proven"], candidate["possible"])
        candidate["rank"] = previous[1] if previous and previous[0] == key else position
        previous = (key, candidate["rank"])
    return scored
