# Questions sur la fiche de poste (adapté de ask_question de update-rag.ipynb)
NOT_SPECIFIED = "Not specified in the job description"


def page_of(doc):
    # PyPDFLoader numérote les pages à partir de 0
    return doc.metadata.get("page", 0) + 1


def ask_question(query, vectordb, generate_text, k=3):
    docs = vectordb.similarity_search(query, k=k)
    context = "\n\n".join([doc.page_content for doc in docs])

    # Format [INST] attendu par Mistral Nemo Instruct
    prompt = f"""[INST]You are a helpful assistant. Use only the following context to answer the question.
If the answer is not written in the context, answer exactly: {NOT_SPECIFIED}
Answer in English.

Context:
{context}

Question: {query}[/INST]"""

    # generate_text de la V1 : renvoie une liste, nouveaux tokens seulement
    result = generate_text(prompt, max_new_tokens=300, do_sample=False)[0]

    # Le modèle peut continuer avec une nouvelle question : on coupe
    answer = result.split("\nQuestion:")[0].split("\nContext:")[0].strip()

    return {
        "answer": answer,
        "pages_consulted": sorted({page_of(d) for d in docs}),
        "context": context,
    }
