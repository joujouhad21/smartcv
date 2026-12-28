# Route ajoutée à un serveur DÉJÀ démarré, comme sur Kaggle (LLM simulé)
import json
import socket
import sys
import threading
import time
from pathlib import Path

import requests
import uvicorn
from fastapi import FastAPI, HTTPException

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "kaggle"))

from langchain_core.embeddings import DeterministicFakeEmbedding

from smartcv.api import register


def check_key(authorization):
    if authorization != "Bearer k":
        raise HTTPException(status_code=401, detail="Clé API incorrecte")


def main():
    app = FastAPI()
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    threading.Thread(
        target=lambda: uvicorn.run(app, host="127.0.0.1", port=port, log_level="error"),
        daemon=True,
    ).start()
    url = f"http://127.0.0.1:{port}/v2/candidates"
    for _ in range(50):
        try:
            requests.get(url, timeout=1)
            break
        except requests.ConnectionError:
            time.sleep(0.1)

    fake = lambda *a, **k: [json.dumps({"skills": ["Python"]})]
    for _ in range(2):  # réexécution de la cellule
        register(app, check_key, lambda t: {"name": "X"}, fake, DeterministicFakeEmbedding(size=32))
    assert sum(getattr(r, "path", "") == "/v2/candidates" for r in app.router.routes) == 1

    pdf = (ROOT / "tests/data/cv/cv_01.pdf").read_bytes()
    auth = {"Authorization": "Bearer k"}
    session = requests.Session()
    session.trust_env = False
    ok = session.post(url, headers=auth, files={"file": ("a.pdf", pdf)})
    assert ok.status_code == 200 and ok.json()["skills"][0]["verified"]
    assert session.post(url, files={"file": ("a.pdf", pdf)}).status_code == 401
    bad = session.post(url, headers=auth, files={"file": ("a.pdf", b"nope")})
    assert bad.status_code == 400

    job_pdf = (ROOT / "tests/data/fiche_poste_fictive.pdf").read_bytes()
    reply = json.dumps([{"category": "required_skills", "requirement": "Python"}])
    register(app, check_key, lambda t: {"name": "X"},
             lambda prompt, **k: [reply if "Extract every" in prompt else json.dumps({"skills": ["Python"]})],
             DeterministicFakeEmbedding(size=32))
    base = url.replace("/candidates", "")
    found = session.post(base + "/job", headers=auth, files={"file": ("j.pdf", job_pdf)}).json()
    assert found["requirements"][0]["terms"] == "Python"
    profile = session.post(url, headers=auth, files={"file": ("a.pdf", pdf)}).json()
    body = {"requirements": found["requirements"],
            "profiles": [{"candidate_id": "C01", **profile}]}
    ranked = session.post(base + "/rank", headers=auth, json=body).json()
    assert ranked[0]["proven"] == 100.0 and ranked[0]["rank"] == 1
    body["profiles"] = body["profiles"] * 6
    assert session.post(base + "/rank", headers=auth, json=body).status_code == 400
    assert session.post(base + "/rank", json=body).status_code == 401
    print("OK test_api")


if __name__ == "__main__":
    main()
