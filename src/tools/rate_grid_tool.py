import json
from pathlib import Path
from typing import Literal, Optional
from langchain_core.tools import tool

GRID_PATH = Path("data/structured/grille_taux.json")


@tool
def consulter_grille_taux(
    duree_annees: int,
    montant_dt: Optional[float] = None,
    type_credit: Literal["habitat", "consommation"] = "habitat",
) -> str:
    """Consulte la grille structurée officielle des taux nominaux annuels en vigueur (en %)
    et vérifie si la durée (en années) et le montant (en DT) respectent les limites autorisées.
    Si montant_dt n'est pas précisé, retourne toutes les tranches de taux pour la durée demandée."""
    if duree_annees <= 0:
        return json.dumps(
            {"statut": "entree_invalide", "message": "La durée doit être strictement positive."},
            ensure_ascii=False,
        )
    if montant_dt is not None and montant_dt <= 0:
        return json.dumps(
            {"statut": "entree_invalide", "message": "Le montant doit être strictement positif."},
            ensure_ascii=False,
        )

    data = json.loads(GRID_PATH.read_text(encoding="utf-8"))
    if type_credit not in data["limites_globales"]:
        return json.dumps(
            {"statut": "entree_invalide", "message": f"Type de crédit inconnu : {type_credit}."},
            ensure_ascii=False,
        )

    limites = data["limites_globales"][type_credit]

    # Vérification stricte des bornes (permet de traiter la forme 'Sans réponse' sans inventer)
    raisons = []
    if duree_annees < limites["duree_min_annees"] or duree_annees > limites["duree_max_annees"]:
        raisons.append(
            f"Durée demandée ({duree_annees} ans) hors limites autorisées "
            f"[{limites['duree_min_annees']} à {limites['duree_max_annees']} ans] pour un crédit {type_credit}."
        )
    if montant_dt is not None and (
        montant_dt < limites["montant_min"] or montant_dt > limites["montant_max"]
    ):
        raisons.append(
            f"Montant demandé ({montant_dt:,.0f} DT) hors limites autorisées "
            f"[{limites['montant_min']:,.0f} à {limites['montant_max']:,.0f} DT] pour un crédit {type_credit}."
        )

    if raisons:
        return json.dumps(
            {
                "statut": "hors_limites",
                "type_credit": type_credit,
                "raisons": raisons,
                "limites_autorisees": limites,
                "instruction_stricte": (
                    "Refuse la demande en citant uniquement les limites_autorisees ci-dessus. "
                    "N'invente et ne mentionne AUCUN taux d'intérêt."
                ),
                "source": "grille_taux.json (v" + data["metadata"]["version"] + ")",
            },
            ensure_ascii=False,
        )

    # Recherche dans les tranches de durée
    tranches_trouvees = None
    for bloc in data["grilles"][type_credit]:
        if bloc["duree_min"] <= duree_annees <= bloc["duree_max"]:
            tranches_trouvees = bloc["tranches"]
            break

    if not tranches_trouvees:
        return json.dumps(
            {"statut": "hors_limites", "raisons": ["Aucune tranche tarifaire pour cette durée."]},
            ensure_ascii=False,
        )

    if montant_dt is None:
        return json.dumps(
            {
                "statut": "ok_tranches_multiples",
                "type_credit": type_credit,
                "duree_annees": duree_annees,
                "tranches": tranches_trouvees,
                "limites_autorisees": limites,
                "source": "grille_taux.json (v" + data["metadata"]["version"] + ")",
            },
            ensure_ascii=False,
        )

    for t in tranches_trouvees:
        if t["montant_min"] <= montant_dt <= t["montant_max"]:
            return json.dumps(
                {
                    "statut": "ok",
                    "type_credit": type_credit,
                    "duree_annees": duree_annees,
                    "montant_dt": montant_dt,
                    "tranche_appliquee": f"{t['montant_min']} - {t['montant_max']} DT",
                    "taux_annuel_pct": t["taux_annuel"],
                    "note_simulation": (
                        f"Si tu vérifies un capital issu d'une simulation précédente et que ce taux "
                        f"({t['taux_annuel']} %) diffère du taux utilisé avant, tu DOIS rappeler "
                        f"simuler_credit avec taux_annuel={t['taux_annuel']} pour obtenir le vrai capital final."
                    ),
                    "source": "grille_taux.json (v" + data["metadata"]["version"] + ")",
                },
                ensure_ascii=False,
            )

    return json.dumps({"statut": "hors_limites", "raisons": ["Montant hors tranches."]}, ensure_ascii=False)