# Point d'entrée : streamlit run main.py
import streamlit as st

st.set_page_config(page_title="SmartCV", layout="wide")

st.navigation([
    st.Page("views/recruitment.py", title="Recruitment", default=True),
    st.Page("app.py", title="Single CV extraction"),
]).run()
