import json
import time
from pathlib import Path
from typing import Literal, Optional

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.tools import tool
from langchain_ollama import ChatOllama

# --- Définition des signatures des 3 outils (contrats d'interface) ---

@tool
def rechercher_reglementation_credit(requete: str) -> str:
    """Recherche dans les documents bancaires les règles d'octroi, taux d'endettement,
    pièces justificatives, garanties exigées et conditions des produits nommés (ex: Mouaten Plus).
    NE PAS utiliser pour consulter la grille chiffrée des taux ni pour calculer une mensualité."""
    return "stub"


@tool
def consulter_grille_taux(
    duree_annees: int,
    montant_dt: Optional[float] = None,
    type_credit: Literal["habitat", "consommation"] = "habitat",
) -> str:
    """Consulte la grille officielle des taux nominaux annuels en vigueur et les limites min/max
    selon la durée (en années), le montant (en DT) et le type de crédit."""
    return "stub"


@tool
def simuler_credit(
    mode: Literal["mensualite", "capacite_max"],
    taux_annuel: float,
    duree_annees: int,
    valeur: float,
) -> str:
    """Calcule de manière exacte soit la mensualité (mode='mensualite', valeur=capital en DT),
    soit le montant maximal empruntable (mode='capacite_max', valeur=mensualite_max en DT)."""
    return "stub"


TOOLS = [rechercher_reglementation_credit, consulter_grille_taux, simuler_credit]

SYSTEM_PROMPT = (
    "Tu es un assistant bancaire spécialisé dans le conseil en crédit en Tunisie (en DT). "
    "Pour répondre aux questions métier, utilise uniquement les outils mis à ta disposition. "
    "Si l'utilisateur te salue ou demande ton périmètre, réponds directement sans appeler d'outil."
)


def evaluate_model(model_name: str, base_url: str = "http://localhost:11434") -> dict:
    print(f"\n=== Test du modèle : {model_name} ===")
    report = {
        "model": model_name,
        "critere_1_tool_calling": {"passed": False, "details": {}},
        "critere_2_french_comprehension": {"passed": False, "detail": ""},
        "critere_3_environment": {"passed": False, "avg_latency_s": None},
        "statut": "EN_COURS",
    }

    latencies = []

    try:
        llm = ChatOllama(model=model_name, base_url=base_url, temperature=0.0)
        llm_tools = llm.bind_tools(TOOLS)

        # Test 1A : Sans outil ("Bonjour")
        t0 = time.perf_counter()
        res_1a = llm_tools.invoke([
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content="Bonjour. Sur quoi peux-tu me renseigner ?"),
        ])
        latencies.append(time.perf_counter() - t0)
        ok_1a = len(res_1a.tool_calls) == 0

        # Test 1B : Un seul outil ("taux sur 10 ans")
        t0 = time.perf_counter()
        res_1b = llm_tools.invoke([
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content="Quel est le taux pour un crédit habitat sur 10 ans ?"),
        ])
        latencies.append(time.perf_counter() - t0)
        ok_1b = (
            len(res_1b.tool_calls) == 1
            and res_1b.tool_calls[0]["name"] == "consulter_grille_taux"
            and res_1b.tool_calls[0]["args"].get("duree_annees") in (10, "10")
        )

        # Test 1C : Composite parallèle ("taux sur 15 ans + pièces à fournir")
        t0 = time.perf_counter()
        res_1c = llm_tools.invoke([
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content="Quel est le taux sur 15 ans, et quelles sont les pièces à fournir ?"),
        ])
        latencies.append(time.perf_counter() - t0)
        called_names_1c = {tc["name"] for tc in res_1c.tool_calls}
        ok_1c = {"consulter_grille_taux", "rechercher_reglementation_credit"}.issubset(called_names_1c)

        # Test 1D : Outil calcul ("simuler 100000 DT sur 15 ans à 8.75%")
        t0 = time.perf_counter()
        res_1d = llm_tools.invoke([
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content="Calcule la mensualité pour un prêt de 100000 DT sur 15 ans à un taux de 8.75 %."),
        ])
        latencies.append(time.perf_counter() - t0)
        ok_1d = (
            len(res_1d.tool_calls) >= 1
            and res_1d.tool_calls[0]["name"] == "simuler_credit"
        )

        c1_passed = ok_1a and ok_1b and ok_1c and ok_1d
        report["critere_1_tool_calling"] = {
            "passed": c1_passed,
            "score": f"{sum([ok_1a, ok_1b, ok_1c, ok_1d])}/4",
            "details": {
                "1A_sans_outil": {"ok": ok_1a, "calls": res_1a.tool_calls},
                "1B_un_outil": {"ok": ok_1b, "calls": res_1b.tool_calls},
                "1C_parallele": {"ok": ok_1c, "calls": res_1c.tool_calls},
                "1D_calcul": {"ok": ok_1d, "calls": res_1d.tool_calls},
            },
        }

        # Critère 2 : Compréhension stricte du français & distinction de référence exacte
        t0 = time.perf_counter()
        res_2 = llm.invoke([
            SystemMessage(content="Réponds en français uniquement à partir du contexte fourni, sans rien inventer."),
            HumanMessage(content=(
                "Contexte :\n"
                "- Prêt Mouaten Standard : montant 2 000 à 50 000 DT, taux TMM + 3,50 %, durée max 5 ans.\n"
                "- Prêt Mouaten Plus : montant 30 000 à 220 000 DT, taux fixe préférentiel 7,25 %, durée 7 à 20 ans.\n\n"
                "Question : Quel est le taux et la durée maximale du prêt Mouaten Plus ?"
            )),
        ])
        latencies.append(time.perf_counter() - t0)
        txt = res_2.content.lower()
        ok_2 = ("7,25" in txt or "7.25" in txt) and ("20" in txt) and ("50 000" not in txt)
        report["critere_2_french_comprehension"] = {
            "passed": ok_2,
            "response_excerpt": res_2.content[:250],
        }

        # Critère 3 : Environnement (pas de crash + latence raisonnable < 30s/appel)
        avg_lat = round(sum(latencies) / len(latencies), 2)
        ok_3 = avg_lat < 30.0
        report["critere_3_environment"] = {
            "passed": ok_3,
            "avg_latency_s": avg_lat,
        }

        if not c1_passed:
            report["statut"] = "ELIMINE_CRITERE_1_TOOL_CALLING"
        elif not ok_2:
            report["statut"] = "ELIMINE_CRITERE_2_ENTREES_FR"
        elif not ok_3:
            report["statut"] = "ELIMINE_CRITERE_3_ENVIRONNEMENT"
        else:
            report["statut"] = "RETENU"

    except Exception as e:
        report["statut"] = f"ELIMINE_ERREUR: {type(e).__name__}: {e}"

    print(
        f"  -> Statut : {report['statut']} | "
        f"ToolCalling={report['critere_1_tool_calling'].get('score', 'ERR')} | "
        f"FR={report['critere_2_french_comprehension']['passed']} | "
        f"Latence moy={report['critere_3_environment']['avg_latency_s']}s"
    )
    return report


if __name__ == "__main__":
    candidates = ["qwen2.5:3b", "llama3.2:3b","qwen2.5:7b", "mistral:latest"]
    results = [evaluate_model(m) for m in candidates]

    out_path = Path("experiments/model_selection_report.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nRapport complet sauvegardé dans : {out_path}")