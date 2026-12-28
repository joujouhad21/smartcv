# SmartCV: AI-assisted CV screening and candidate ranking

SmartCV helps a recruiter compare up to **five CVs** with a **job description**.
It reads both documents, shows which requirements each candidate meets, quotes the line of the CV that proves it,
and ranks the candidates with a transparent score.

It is a **prototype** built as an academic project. It supports a decision; it does not make one.

![Ranking dashboard with fictional candidates](docs/apercu.png)

## What you can do with it

| Page | Purpose |
|---|---|
| **Recruitment** | Upload a job description and 1 to 5 CVs, then rank and compare the candidates |
| **Single CV extraction** | Extract structured information from one CV (PDF or text) |

For each candidate, the dashboard shows:

- the overall score and the score per criterion;
- every requirement marked **Met**, **Partly met**, **Not met**, **Not documented** or **To verify**;
- the line of the CV used as evidence;
- the extracted skills, experience, projects, languages and education;
- a side-by-side comparison of all candidates.

## How it works

The interface runs on your computer. The language model runs on a Kaggle GPU. Ngrok connects the two.

```mermaid
flowchart LR
    UI["Streamlit + React<br/>(your PC)"] -->|Ngrok| API["FastAPI<br/>(Kaggle)"]
    API --> JD["Job description<br/>RAG with FAISS"]
    API --> CV["CV extraction<br/>Mistral Nemo"]
    JD --> M["Matching and scoring<br/>(plain Python)"]
    CV --> M
    M --> R["Ranking with evidence"]
    R --> UI
```

1. **Job description.** The PDF is split into chunks, turned into vectors (`all-MiniLM-L6-v2`) and indexed with FAISS.
   The relevant chunks are retrieved and Mistral Nemo lists the requirements. The recruiter can edit this list.
2. **CVs.** Each CV is processed one at a time. The model extracts the information, and Python looks for the supporting line in the CV.
3. **Matching.** Python rules compare each requirement with each CV. **The language model never chooses a score.**
4. **Ranking.** Candidates are sorted by their verified score.

The same model instance is shared by every step, so it is loaded only once.

## Understanding the scores

| Criterion | Default weight |
|---|---|
| Technical skills | 35% |
| Projects | 25% |
| Professional experience | 20% |
| Education | 10% |
| Languages | 10% |

- **Verified score:** counts only what the CV demonstrates. It decides the ranking.
- **Potential score:** also counts what is not documented or still to verify, as if it were confirmed.
- A requirement that the CV contradicts (for example English B1 when B2 is required) counts in neither.
- Preferred skills weigh half as much as required skills.
- A criterion that the job description does not mention is ignored, and the other weights are rescaled.
- Criteria such as teamwork are listed but not scored.

Weights can be changed in the interface.

## Getting started

### What you need

- A Kaggle account with GPU access
- An Ngrok account (authentication token)
- Python on your computer (commands below use Windows PowerShell)

### 1. Start the API on Kaggle

1. Import `kaggle/feature_extraction.ipynb`.
2. Select the **GPU T4 x2** accelerator and turn **Internet** on.
3. In **Add-ons > Secrets**, create `NGROK_TOKEN` and `API_KEY` (any password you choose).
4. Run the cells in order. Copy the public URL printed by the API cell.

### 2. Start the interface on your computer

```powershell
git clone https://github.com/joujouhad21/smartcv.git
cd smartcv
py -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .streamlit\secrets.toml.example .streamlit\secrets.toml
notepad .streamlit\secrets.toml
```

Set `API_URL` to the public URL and `API_KEY` to the same value as on Kaggle, then run:

```powershell
.\venv\Scripts\python.exe -m streamlit run main.py
```

Keep the Kaggle notebook running while you use the application.

### 3. Try it

Use the fictional documents in `tests/data/`:

1. Upload `fiche_poste_fictive.pdf` (a French sample) and click **Extract requirements**.
   The matching rules work best with an English job description.
2. Upload the five CVs from `tests/data/cv/` and click **Analyse CVs**.
3. Click **Rank candidates**.

## API

All routes require the header `Authorization: Bearer <API_KEY>`.

| Route | Input | Output |
|---|---|---|
| `POST /extract-text` | CV text | structured CV |
| `POST /extract-pdf` | CV PDF | structured CV |
| `POST /v2/job` | job description PDF | requirements with page references |
| `POST /v2/candidates` | one CV PDF | candidate profile with evidence |
| `POST /v2/rank` | requirements, profiles, weights | ranked candidates |

## Project structure

```
main.py                  application entry point
views/recruitment.py     recruitment page
app.py                   single CV extraction page
ui/dashboard/            React dashboard (already built)
kaggle/
  feature_extraction.ipynb   model, API and V2 modules
  smartcv/
    indexing.py          PDF checks, chunking, FAISS
    retrieval.py         questions about the job description
    job_processing.py    requirement extraction
    extraction_v2.py     candidate profiles with evidence
    matching.py          rules for each type of requirement
    scoring.py           weighted scores
    ranking.py           candidate ordering
    api.py               V2 routes
tests/                   tests and fictional documents
```

The notebook writes the `smartcv` modules itself. If you edit a file in `kaggle/smartcv/`, update the notebook cell too.

To change the React dashboard (Node.js required):

```powershell
cd ui\dashboard\frontend
npm install
npm run build
```

## Tests

```powershell
.\venv\Scripts\python.exe -m pip install faiss-cpu langchain-community langchain-text-splitters langchain-huggingface pypdf fastapi uvicorn python-multipart
Get-ChildItem tests\test_*.py | ForEach-Object { .\venv\Scripts\python.exe $_.FullName }
```

The tests replace the language model with a fake one. They check the code, not the quality of the model.

## Privacy and responsible use

- Age, gender, nationality, religion and similar characteristics are not used in the score, and the model is asked to ignore them.
- Name, email and phone number are not used in the score.
- Test with fictional CVs only: the single CV route still writes extracted data to the Kaggle log.
- A recruiter must review every result before any decision.

## Known limitations

- Matching relies on keywords and synonyms. A skill worded differently can be missed.
- A negation such as "no experience with Docker" is wrongly counted as evidence.
- The evidence shown for a project can come from another section of the CV.
- Semantic similarity between requirements and CVs is not implemented yet.
- The rules are designed mainly for English documents.
- Only tested on a small set of short, fictional CVs. Scanned PDFs are not supported.
- Accuracy, consistency and bias have not been formally evaluated.

## Possible improvements

- Add semantic matching to flag related skills for review.
- Evaluate on a larger set of CVs labelled by recruiters.
- Support French documents fully.
