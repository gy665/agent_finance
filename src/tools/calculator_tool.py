import json
from typing import Literal
from langchain_core.tools import tool


@tool
def simuler_credit(
    mode: Literal["mensualite", "capacite_max"],
    taux_annuel: float,
    duree_annees: int,
    valeur: float,
) -> str:
    """Outil de calcul financier déterministe (sans recherche documentaire).
    - mode='mensualite' : 'valeur' est le capital emprunté en DT -> retourne la mensualité constante en DT.
    - mode='capacite_max' : 'valeur' est la mensualité maximale autorisée en DT -> retourne le montant maximal empruntable en DT."""
    if duree_annees <= 0 or duree_annees > 50:
        return json.dumps(
            {"statut": "entree_invalide", "message": "La durée doit être comprise entre 1 et 50 ans."},
            ensure_ascii=False,
        )
    if taux_annuel <= 0 or taux_annuel > 50:
        return json.dumps(
            {
                "statut": "entree_invalide",
                "message": (
                    "Le taux annuel doit être strictement supérieur à 0 % (ex: 8.25). "
                    "Tu dois d'abord appeler consulter_grille_taux(duree_annees=...) pour obtenir "
                    "les taux en vigueur avant de lancer une simulation."
                ),
            },
            ensure_ascii=False,
        )
    if valeur <= 0:
        return json.dumps(
            {"statut": "entree_invalide", "message": "La valeur (capital ou mensualité) doit être > 0."},
            ensure_ascii=False,
        )

    n = duree_annees * 12
    r = (taux_annuel / 100.0) / 12.0

    if mode == "mensualite":
        capital = valeur
        if r == 0:
            mensualite = capital / n
        else:
            mensualite = capital * (r / (1.0 - (1.0 + r) ** (-n)))
        cout_total = mensualite * n
        interets_totaux = cout_total - capital
        return json.dumps(
            {
                "statut": "ok",
                "mode": "mensualite",
                "capital_dt": round(capital, 2),
                "taux_annuel_pct": taux_annuel,
                "duree_annees": duree_annees,
                "nombre_mensualites": n,
                "mensualite_dt": round(mensualite, 2),
                "cout_total_dt": round(cout_total, 2),
                "interets_totaux_dt": round(interets_totaux, 2),
            },
            ensure_ascii=False,
        )

    elif mode == "capacite_max":
        mensualite_max = valeur
        if r == 0:
            capital_max = mensualite_max * n
        else:
            capital_max = mensualite_max * ((1.0 - (1.0 + r) ** (-n)) / r)
        return json.dumps(
            {
                "statut": "ok",
                "mode": "capacite_max",
                "mensualite_max_dt": round(mensualite_max, 2),
                "taux_annuel_pct": taux_annuel,
                "duree_annees": duree_annees,
                "capital_max_empruntable_dt": round(capital_max, 2),
                "verification_requise": (
                    f"Appelle maintenant consulter_grille_taux(duree_annees={duree_annees}, "
                    f"montant_dt={round(capital_max, 2)}) pour vérifier si ce montant appartient bien "
                    f"à la tranche à {taux_annuel} %. Si le taux de cette tranche est différent, "
                    "rappelle simuler_credit avec ce nouveau taux."
                ),
            },
            ensure_ascii=False,
        )

    return json.dumps(
        {"statut": "entree_invalide", "message": f"Mode inconnu : {mode}"},
        ensure_ascii=False,
    )