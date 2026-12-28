import requests
import streamlit as st

from ui.dashboard import dashboard
from ui.messages import english

MAX_CVS = 5
CATEGORIES = {
    "required_skills": "Required skill", "preferred_skills": "Preferred skill",
    "experience": "Experience", "education": "Education",
    "projects_domain": "Projects and domain", "languages": "Language", "other": "Other (not scored)",
}
WEIGHTS = {"skills": ("Technical skills", 35), "projects": ("Projects", 25),
           "experience": ("Experience", 20), "education": ("Education", 10),
           "languages": ("Languages", 10)}


def call(path, **kwargs):
    url = st.secrets["API_URL"].rstrip("/") + path
    headers = {"Authorization": f"Bearer {st.secrets['API_KEY']}",
               "ngrok-skip-browser-warning": "true"}
    try:
        res = requests.post(url, headers=headers, timeout=600, **kwargs)
    except requests.RequestException as e:
        return {"error": f"The API cannot be reached: {e}"}
    if res.status_code != 200:
        try:
            detail = res.json()["detail"]
        except (ValueError, KeyError):
            detail = "Check the Ngrok URL and the Kaggle notebook."
        return {"error": f"Error {res.status_code}: {english(detail)}"}
    return res.json()


def upload(pdf):
    return {"file": (pdf.name, pdf.getvalue(), "application/pdf")}


state = st.session_state
st.title("SmartCV Recruitment")
st.caption("Decision support tool. A score is not a probability of success: "
           "the recruiter makes the final decision.")

st.header("1. Job description")
job = st.file_uploader("Job description (PDF)", type="pdf")
if st.button("Extract requirements") and job:
    with st.spinner("Reading the job description..."):
        answer = call("/v2/job", files=upload(job))
    state.pop("ranking", None)
    if answer.get("error"):
        st.error(answer["error"])
    else:
        state["requirements"] = answer["requirements"]
        for problem in answer["errors"]:
            st.warning(english(problem))

requirements = []
if state.get("requirements"):
    st.write("Review the requirements before scoring. In search terms, \";\" separates "
             "concepts and \"|\" separates synonyms.")
    edited = st.data_editor(
        state["requirements"], num_rows="dynamic", hide_index=True, key="editor",
        column_order=["category", "requirement", "terms", "page", "verified"],
        column_config={
            "category": st.column_config.SelectboxColumn(
                "Category", options=list(CATEGORIES), format_func=CATEGORIES.get),
            "requirement": "Requirement", "terms": "Search terms",
            "page": "Page", "verified": "Found in document",
        },
        disabled=["page", "verified"],
    )
    requirements = [r for r in edited if r.get("requirement") and r.get("category")]

st.header("2. Candidate CVs")
pdfs = st.file_uploader("1 to 5 CVs (PDF)", type="pdf", accept_multiple_files=True)
if st.button("Analyse CVs"):
    if not pdfs or len(pdfs) > MAX_CVS:
        st.error(f"Add between 1 and {MAX_CVS} CVs.")
    else:
        state.pop("ranking", None)
        results = []
        bar = st.progress(0.0)
        for number, pdf in enumerate(pdfs, 1):
            bar.progress((number - 1) / len(pdfs), f"Analysing {pdf.name}...")
            results.append({"candidate_id": f"C{number:02d}", "file": pdf.name,
                            **call("/v2/candidates", files=upload(pdf))})
        bar.progress(1.0, "Done")
        state["profiles"] = results

profiles = state.get("profiles", [])
for p in profiles:
    if p.get("error"):
        st.error(f"{p['file']}: {p['error']}")
if profiles:
    st.success(f"Profiles extracted: {sum(not p.get('error') for p in profiles)}")

st.header("3. Ranking")
with st.expander("Scoring weights"):
    columns = st.columns(len(WEIGHTS))
    weights = {name: col.number_input(label, 0, 100, value)
               for col, (name, (label, value)) in zip(columns, WEIGHTS.items())}

if st.button("Rank candidates", type="primary"):
    if not requirements or not profiles:
        st.warning("Complete steps 1 and 2 first.")
    else:
        answer = call("/v2/rank", json={"requirements": requirements,
                                        "profiles": profiles, "weights": weights})
        if isinstance(answer, dict):
            st.error(answer["error"])
        else:
            state["ranking"] = answer

if state.get("ranking"):
    by_id = {p["candidate_id"]: p for p in profiles}
    candidates = []
    for c in state["ranking"]:
        p = by_id.get(c["candidate_id"], {})
        # Seuls les champs affichés sont transmis (pas le texte complet du CV)
        shown = {k: p.get(k) for k in ("email", "phone", "skills", "experience",
                                       "projects", "languages", "education")}
        notes = [english(n) for n in p.get("uncertainties", [])]
        candidates.append({**c, **shown, "notes": notes})
    dashboard(candidates)
