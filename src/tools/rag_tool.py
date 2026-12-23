from langchain_core.tools import tool
from src.rag.retriever import TwoStageRetriever

_RETRIEVER: TwoStageRetriever | None = None


def _get_retriever() -> TwoStageRetriever:
    global _RETRIEVER 

    if _RETRIEVER is None:
        _RETRIEVER = TwoStageRetriever()
    return _RETRIEVER

@tool

def  rechercher_reglementation_credit(requete: str) -> str:
    """Recherche dans les documents bancaires les règles d'octroi, le taux d'endettement maximal,
    les pièces justificatives, les garanties exigées et les conditions des produits nommés
    (ex: Mouaten Plus, Mouaten Standard).
    NE PAS utiliser pour lire la grille chiffrée des taux ni pour calculer une mensualité."""
    if not requete or not requete.strip():
        return "Erreur d'entrée: la requete documentaire ne peut etre vide."

    results = _get_retriever().search(requete.strip())

    if not results:
        return "Aucun passage pertinenent trouvé ans le corpus documentaire."


    formatted = []

    for i, item in enumerate(results, start=1):
        m = item["metadata"]
        formatted.append(
            f"--- Passage {i} (score_rerank={item['rerank_score']:.3f}) ---\n"
            f"Source: {m['title']} | ID: {m['doc_id']} | Origine: {m['origin']} | "
            f"Ref: {m['source_ref']} | Section: {m['section']}\n"
            f"{item['content']}"

        )
    return "\n\n".join(formatted)