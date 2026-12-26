from langchain_core.tools import tool
from src.rag.retriever import TwoStageRetriever

_RETRIEVER: TwoStageRetriever | None = None


def _get_retriever() -> TwoStageRetriever:
    global _RETRIEVER 

    if _RETRIEVER is None:
        _RETRIEVER = TwoStageRetriever()
    return _RETRIEVER

@tool


def rechercher_reglementation_credit(requete: str) -> str:
    """Recherche textuelle dans les documents bancaires : taux d'endettement maximal,
    pièces justificatives, garanties exigées, critères d'éligibilité et fiches produits nommées (ex: Mouaten Plus).
    NE PAS utiliser pour les taux chiffrés standard (utilise consulter_grille_taux) ni pour calculer.
    L'argument 'requete' doit obligatoirement contenir une phrase ou des mots-clés non vides."""
    if not requete or not requete.strip():
        return (
            "Paramètre 'requete' vide. Tu dois rappeler cet outil en fournissant une requête précise, "
            "par exemple 'taux endettement maximum' ou 'pièces justificatives crédit'."
        )
        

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