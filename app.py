
import requests
import streamlit as st

from ui.messages import english

st.set_page_config(
    page_title="CV Extraction",
    layout="centered"
)


def call_api(path, **kwargs):
    url = st.secrets["API_URL"].rstrip("/") + path

    # Authentication + ngrok browser warning bypass
    headers = {
        "Authorization": f"Bearer {st.secrets['API_KEY']}",
        "ngrok-skip-browser-warning": "true"
    }

    try:
        res = requests.post(
            url,
            headers=headers,
            timeout=600,
            **kwargs
        )

    except requests.RequestException as e:
        st.error(f"The Kaggle API cannot be reached: {e}")
        return None

    if res.status_code != 200:
        try:
            detail = res.json()["detail"]
        except (ValueError, KeyError):
            detail = "Check the Ngrok URL and that the notebook is running."

        st.error(f"Error {res.status_code}: {english(detail)}")
        return None

    return res.json()


def show_list(title, items):
    st.subheader(title)

    if not items:
        st.caption("No information found.")

    elif isinstance(items, list) and all(
        isinstance(i, dict) for i in items
    ):
        st.table(items)

    elif isinstance(items, list):
        st.markdown("\n".join(f"- {i}" for i in items))

    else:
        st.write(items)


st.title("CV Information Extraction")
st.caption(
    "Mistral Nemo on Kaggle · LangChain Output Parser · Streamlit"
)

source = st.radio(
    "CV source",
    ["PDF file", "Text"],
    horizontal=True
)

pdf, text = None, ""

if source == "PDF file":
    pdf = st.file_uploader(
        "Upload a CV",
        type="pdf"
    )

else:
    text = st.text_area(
        "Paste the CV text",
        height=250
    )


if st.button("Extract information", type="primary"):

    if pdf is None and not text.strip():
        st.warning("Add a PDF or some text.")

    else:
        st.session_state.pop("result", None)

        with st.spinner("Extracting on Kaggle..."):

            if pdf is not None:
                files = {
                    "file": (
                        pdf.name,
                        pdf.getvalue(),
                        "application/pdf"
                    )
                }

                result = call_api(
                    "/extract-pdf",
                    files=files
                )

            else:
                result = call_api(
                    "/extract-text",
                    json={"text": text}
                )

        if result is not None:
            st.session_state["result"] = result


result = st.session_state.get("result")

if result:
    st.divider()

    st.header(result.get("name") or "Candidate")

    col1, col2 = st.columns(2)

    col1.markdown(
        f"**Email**  \n{result.get('email') or '—'}"
    )

    col2.markdown(
        f"**Phone**  \n{result.get('phone') or '—'}"
    )

    show_list("Education", result.get("education"))
    show_list("Skills", result.get("skills"))
    show_list("AI projects", result.get("projects"))
    show_list("Certifications", result.get("certifications"))
    show_list("Languages", result.get("languages"))

    with st.expander("View JSON"):
        st.json(result)
