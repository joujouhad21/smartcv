# Les messages de l'API (V1 et V2) sont en français : traduits ici pour l'interface
EXACT = {
    "Clé API incorrecte": "Invalid API key.",
    "Aucun texte à analyser": "There is no text to analyse.",
    "PDF illisible": "The PDF cannot be read.",
    "PDF trop volumineux (5 Mo maximum)": "The PDF is too large (5 MB maximum).",
    "Le fichier n'est pas un PDF": "The file is not a PDF.",
    "PDF vide ou scanné : aucun texte extrait": "Empty or scanned PDF: no text could be extracted.",
    "Extraction impossible": "The information could not be extracted.",
    "Exigences et 1 à 5 profils requis": "Requirements and 1 to 5 profiles are needed.",
    "Poids négatif": "Weights cannot be negative.",
    "sortie JSON illisible": "The model output could not be read. Please try again.",
    "Complément V2 illisible": "Additional details could not be read for this CV.",
}
PREFIXES = {
    "Extraction impossible :": "The information could not be extracted.",
    "Extraction V1 impossible": "Basic details (name, contact, education) could not be extracted.",
    "PDF illisible": "The PDF cannot be read.",
}
FIELDS = {"skills": "Skills", "experience": "Experience", "projects": "Projects", "languages": "Languages"}


def english(message):
    text = str(message)
    if text in EXACT:
        return EXACT[text]
    for start, translation in PREFIXES.items():
        if text.startswith(start):
            return translation
    if text.endswith("élément sans preuve dans le CV"):
        field = text.split(" ")[0]
        return f"{FIELDS.get(field, field)}: an item has no supporting line in the CV."
    return text
