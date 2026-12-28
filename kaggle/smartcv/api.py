# Endpoint V2 ajouté à l'application FastAPI de la V1 (même clé API)
import os
import tempfile
from contextlib import contextmanager

from fastapi import File, Header, HTTPException, UploadFile
from pydantic import BaseModel

from .extraction_v2 import extract_profile
from .indexing import MAX_PDF_BYTES, build_index, load_pdf
from .job_processing import extract_requirements
from .matching import default_terms
from .ranking import rank_candidates

PATHS = ("/v2/job", "/v2/candidates", "/v2/rank")
MAX_CVS = 5


class RankRequest(BaseModel):
    requirements: list[dict]
    profiles: list[dict]
    weights: dict[str, float] | None = None


@contextmanager
def saved_pdf(file):
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "document.pdf")
        with open(path, "wb") as f:
            f.write(file.file.read(MAX_PDF_BYTES + 1))
        try:
            yield path
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))


def register(app, check_key, extract_cv, generate_text, embedding=None):
    # Réexécuter la cellule remplace les anciennes routes au lieu de les doubler
    app.router.routes[:] = [
        r for r in app.router.routes if getattr(r, "path", None) not in PATHS
    ]

    @app.post("/v2/job")
    def job(file: UploadFile = File(...), authorization: str = Header(None)):
        check_key(authorization)
        with saved_pdf(file) as path:
            vectordb, _ = build_index(path, embedding)
        found = extract_requirements(vectordb, generate_text)
        for r in found["requirements"]:
            r["terms"] = default_terms(r["category"], r["requirement"])
        return found

    @app.post("/v2/candidates")
    def candidate(file: UploadFile = File(...), authorization: str = Header(None)):
        check_key(authorization)
        with saved_pdf(file) as path:
            text = "\n".join(p.page_content for p in load_pdf(path))
        try:
            profile = extract_profile(text, extract_cv, generate_text)
        except Exception as e:
            # Aucun contenu du CV dans les logs ni dans la réponse
            print("ERREUR V2 :", type(e).__name__)
            raise HTTPException(status_code=422, detail="Extraction impossible")
        return {**profile, "cv_text": text}

    @app.post("/v2/rank")
    def rank(body: RankRequest, authorization: str = Header(None)):
        check_key(authorization)
        if not body.requirements or not 1 <= len(body.profiles) <= MAX_CVS:
            raise HTTPException(status_code=400, detail="Exigences et 1 à 5 profils requis")
        if any(w < 0 for w in (body.weights or {}).values()):
            raise HTTPException(status_code=400, detail="Poids négatif")
        return rank_candidates(body.profiles, body.requirements, body.weights)
