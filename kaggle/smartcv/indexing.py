# Indexation de la fiche de poste (même flux que update-rag.ipynb)
import os

from langchain_community.vectorstores import FAISS
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import CharacterTextSplitter

embedding_model_name = "sentence-transformers/all-MiniLM-L6-v2"
MAX_PDF_BYTES = 5 * 1024 * 1024
_embedding = None


def get_embedding():
    # Chargé une seule fois puis partagé
    global _embedding
    if _embedding is None:
        _embedding = HuggingFaceEmbeddings(model_name=embedding_model_name)
    return _embedding


def load_pdf(pdf_path):
    if os.path.getsize(pdf_path) > MAX_PDF_BYTES:
        raise ValueError("PDF trop volumineux (5 Mo maximum)")

    with open(pdf_path, "rb") as f:
        if f.read(5) != b"%PDF-":
            raise ValueError("Le fichier n'est pas un PDF")

    try:
        documents = PyPDFLoader(pdf_path).load()
    except Exception as e:
        raise ValueError(f"PDF illisible ({type(e).__name__})")

    if not any(d.page_content.strip() for d in documents):
        raise ValueError("PDF vide ou scanné : aucun texte extrait")

    return documents


def build_index(pdf_path, embedding=None):
    documents = load_pdf(pdf_path)

    # separator="\n" : le texte d'un PDF contient rarement "\n\n"
    text_splitter = CharacterTextSplitter(
        separator="\n", chunk_size=1000, chunk_overlap=100
    )
    chunks = text_splitter.split_documents(documents)

    vectordb = FAISS.from_documents(chunks, embedding or get_embedding())

    return vectordb, chunks
