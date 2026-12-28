# SmartCV: AI-assisted CV screening and candidate ranking

SmartCV helps a recruiter compare several CVs with a **job description** (currently up to **five** at a time).
It extracts the job requirements, analyses each CV, shows which requirements are met, quotes the line of the CV used as
evidence, and ranks the candidates with a transparent weighted score.

It is an academic project (Master 2 Artificial Intelligence, Université Abou Bekr Belkaid, Tlemcen), built as a
**prototype**. It supports a decision; it does not make one.

![Ranking dashboard with fictional candidates](docs/overview.png)

*The screenshots in this document use fictional candidates. They were captured with a simulated model response; the
matching and scores are computed by the project's code.*

## Contents

1. [Problem and objectives](#1-problem-and-objectives)
2. [Features](#2-features)
3. [Architecture](#3-architecture)
4. [How it works](#4-how-it-works)
5. [Scoring method](#5-scoring-method)
6. [Design decisions](#6-design-decisions)
7. [Results](#7-results)
8. [Installation and use](#8-installation-and-use)
9. [API](#9-api)
10. [Project structure and tests](#10-project-structure-and-tests)
11. [Privacy, limitations and future work](#11-privacy-limitations-and-future-work)

## 1. Problem and objectives

Comparing several CVs with a job description by hand is slow, and it is hard to explain afterwards why one candidate
was placed before another.

The objectives of SmartCV are:

- turn an unstructured CV (PDF) into structured data;
- extract the requirements of a job description;
- compare each candidate with each requirement and **show the evidence**;
- produce a ranking that can be explained and reproduced.

The project was built in two versions:

| Version | Scope |
|---|---|
| **V1** | Information extraction from one CV (PDF or text) with a large language model |
| **V2** | Adds RAG on the job description, matching, weighted scoring, ranking and a dashboard. It reuses the V1 extraction |

## 2. Features

| Page | Purpose |
|---|---|
| **Recruitment** | Upload a job description and 1 to 5 CVs, then rank and compare the candidates |
| **Single CV extraction** | Extract structured information from one CV (PDF or text) |

- Editable list of requirements, so the recruiter validates them before any score is computed.
- Adjustable criterion weights.
- Overall score and score per criterion for each candidate.
- Each requirement marked **Met**, **Partly met**, **Not met**, **Not documented** or **To verify**.
- Line of the CV shown as evidence.
- Side-by-side comparison of all candidates.

**Job description, editable requirements and CV upload**

![Recruitment page](docs/recruitment.png)

**Detail of one candidate, with the evidence for each requirement**

![Candidate detail](docs/candidate.png)

**Comparison of the candidates**

![Side-by-side comparison](docs/comparison.png)

## 3. Architecture

The interface runs on the user's computer. The language model runs on a Kaggle GPU. Ngrok connects the two.

```mermaid
flowchart LR
    UI["Streamlit + React<br/>(local PC)"] -->|HTTPS + API key| NG["Ngrok"]
    NG --> API["FastAPI<br/>(Kaggle GPU)"]
    API --> JD["Job description<br/>RAG with FAISS"]
    API --> CV["CV extraction<br/>Mistral Nemo"]
    JD --> M["Matching and scoring<br/>(plain Python)"]
    CV --> M
    M --> R["Ranking with evidence"]
```

| Technology | Role |
|---|---|
| Mistral-Nemo-Instruct-2407 | Extracts information from CVs and requirements from the job description |
| LangChain | Prompt templates, structured output parser, PDF loader, text splitter |
| `all-MiniLM-L6-v2` | Embedding model |
| FAISS | Vector index of the job description |
| FastAPI + Ngrok | API served from Kaggle and reachable from the local computer |
| Streamlit + React | User interface and ranking dashboard |

The language model is loaded **once** and shared by V1 and V2. A lock (`gpu_lock`) prevents two requests from using the
GPU at the same time.

## 4. How it works

### 4.1 CV extraction (V1)

A prompt template is filled with the CV text and the expected JSON format. The model's answer is then parsed into a
Python dictionary: name, email, phone, education, skills, AI projects, certifications and languages.

```python
def extract_cv(cv_text, do_sample=True):
    prompt = PromptTemplate(
        template=cv_extraction_template,
        input_variables=["user_input", "format_instructions"]
    ).format(user_input=cv_text, format_instructions=format_instructions)

    response = generate_text(prompt, max_new_tokens=2000, do_sample=do_sample)[0]
    json_text = extract_json_block(response)
    return output_parser.parse(json_text)
```

V2 calls this function with `do_sample=False` to get stable results, and adds a second extraction of skills, all
projects, experience and languages. For each item, Python then looks for the line of the CV that contains it. An item
with no such line is reported as unverified.

### 4.2 Requirements from the job description (RAG)

```text
PDF -> load -> chunks -> embeddings -> FAISS -> similarity search -> Mistral Nemo -> requirements
```

```python
text_splitter = CharacterTextSplitter(separator="\n", chunk_size=1000, chunk_overlap=100)
chunks = text_splitter.split_documents(documents)
vectordb = FAISS.from_documents(chunks, embedding or get_embedding())
```

One similarity search is run for each of seven categories (required skills, preferred skills, experience, education,
project domain, languages, other). The retrieved chunks are merged and sent to the model in a single prompt, so that
each requirement receives exactly one category.

To limit hallucinations, Python searches the retrieved text for a line containing at least 60% of the words of each
requirement. The requirement is marked as verified only if such a line exists.

### 4.3 Matching

Each type of requirement has its own Python rule.

| Requirement | Rule |
|---|---|
| Skills | Search for the terms and their synonyms in the CV |
| Projects | Search for the domain terms in the candidate's projects |
| Experience | Check relevance and, when required, duration or internship |
| Education | Compare the degree level, then the field |
| Languages | Compare CEFR levels (A1 to C2) |

### 4.4 Ranking

```python
scored.sort(key=lambda c: (-c["proven"], -c["possible"], c["candidate_id"]))
```

Candidates are sorted by verified score, then by potential score. Candidates with equal scores share the same rank.

## 5. Scoring method

| Criterion | Default weight |
|---|---|
| Technical skills | 35% |
| Projects | 25% |
| Professional experience | 20% |
| Education | 10% |
| Languages | 10% |

- Criterion score = points obtained / points possible.
- Overall score = weighted average of the criterion scores.
- **Verified score** (`proven` in the code): counts only what the CV demonstrates.
- **Potential score** (`possible`): also counts what is not documented or still to verify, as if it were confirmed.
- A requirement that the CV contradicts (for example English B1 when B2 is required) counts in neither.
- Preferred skills weigh half as much as required skills.
- A criterion absent from the job description is ignored and the other weights are rescaled.
- Criteria such as teamwork are listed but not scored.

Example: two required skills (one demonstrated) and one demonstrated preferred skill give
`(1 + 0 + 0.5) / (1 + 1 + 0.5) = 60%` for technical skills.

## 6. Design decisions

| Decision | Reason |
|---|---|
| The language model extracts; Python computes the score | The same extracted data always gives the same score, and every point can be explained |
| Two scores | A skill absent from a CV does not prove the candidate lacks it |
| Evidence searched in the original text | The recruiter can check each statement |
| Recruiter validates the requirements | An extraction error can be corrected before it affects the ranking |
| Pretrained model with prompts and RAG, no fine-tuning | No suitable labelled dataset was available for this project |

## 7. Results

The application was run with five fictional CVs and an English job description, with the default weights:

| Rank | Profile of the fictional candidate | Verified score | Potential score |
|---|---|---|---|
| 1 | Strong match (`cv_01.pdf`) | 97.3 | 100 |
| 2 | Medium match (`cv_02.pdf`) | 58.5 | 100 |
| 3 | No experience or languages listed (`cv_04.pdf`) | 48.5 | 100 |
| 4 | Backend profile, English B1 (`cv_05.pdf`) | 36.5 | 95 |
| 5 | Web profile (`cv_03.pdf`) | 5.4 | 80 |

Five CVs were used for this **first test**. Five is the current limit, not a limit of the method: it can be raised later.

This shows that the pipeline works from end to end. It is **not** a measure of accuracy: the set is small and was
written for testing.

## 8. Installation and use

### Requirements

- A Kaggle account with GPU access
- An Ngrok account (authentication token)
- Python on the local computer (commands below use Windows PowerShell)

### Start the API on Kaggle

1. Import `kaggle/feature_extraction.ipynb`.
2. Select the **GPU T4 x2** accelerator and turn **Internet** on.
3. In **Add-ons > Secrets**, create `NGROK_TOKEN` and `API_KEY` (any password you choose).
4. Run the cells in order and copy the public URL printed by the API cell.

### Start the interface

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

Keep the Kaggle notebook running while using the application.

### Try it

1. Upload a job description (an English one works best; `tests/data/fiche_poste_fictive.pdf` is a French sample) and
   click **Extract requirements**.
2. Upload the CVs from `tests/data/cv/` and click **Analyse CVs**.
3. Click **Rank candidates**.

## 9. API

All routes require the header `Authorization: Bearer <API_KEY>`.

| Route | Input | Output |
|---|---|---|
| `POST /extract-text` | CV text | structured CV |
| `POST /extract-pdf` | CV PDF | structured CV |
| `POST /v2/job` | job description PDF | requirements with page references |
| `POST /v2/candidates` | one CV PDF | candidate profile with evidence |
| `POST /v2/rank` | requirements, profiles, weights | ranked candidates |

## 10. Project structure and tests

```
main.py                  application entry point
views/recruitment.py     recruitment page
app.py                   single CV extraction page
ui/dashboard/            React dashboard (already built)
kaggle/
  feature_extraction.ipynb   model, V1 API and V2 modules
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

To rebuild the React dashboard (Node.js required):

```powershell
cd ui\dashboard\frontend
npm install
npm run build
```

To run the tests:

```powershell
.\venv\Scripts\python.exe -m pip install faiss-cpu langchain-community langchain-text-splitters langchain-huggingface pypdf fastapi uvicorn python-multipart httpx
Get-ChildItem tests\test_*.py | ForEach-Object { .\venv\Scripts\python.exe $_.FullName }
```

The tests replace the language model with a fake one. They check the code, not the quality of the model.

## 11. Privacy, limitations and future work

### Privacy and responsible use

- Age, gender, nationality, religion and similar characteristics are not used in the score, and the V2 prompts ask the
  model to ignore them.
- Name, email and phone number are not used in the score.
- Test with fictional CVs only: the V1 PDF route still writes extracted data to the Kaggle log.
- A recruiter must review every result before any decision.

### Known limitations

- Matching relies on keywords and synonyms, so a skill worded differently can be missed.
- A negation such as "no experience with Docker" is wrongly counted as evidence.
- The evidence shown for a project can come from another section of the CV.
- The rules are designed mainly for English documents. Scanned PDFs are not supported.
- Accuracy, consistency and bias have not been formally evaluated.

### Future work

- Accept more than five CVs per evaluation. This means raising `MAX_CVS` (in `views/recruitment.py`, `api.py` and
  `extraction_v2.py`, plus the notebook cell) and checking processing time and the dashboard layout, since CVs are
  analysed one at a time.
- Semantic matching between requirements and CVs using embeddings.
- Evaluation on a larger set of CVs labelled by recruiters.
- Full support of French documents.
