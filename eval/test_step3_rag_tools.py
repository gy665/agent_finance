from src.tools.rag_tool import rechercher_reglementation_credit
from src.tools.rate_grid_tool import consulter_grille_taux
from src.tools.calculator_tool import simuler_credit

print("=== 1. Test RAG Référence exacte : Mouaten Plus ===")
res_rag = rechercher_reglementation_credit.invoke(
    {"requete": "Quelles sont les conditions du prêt Mouaten Plus ?"}
)
print(res_rag[:700], "\n...")

print("\n=== 2. Test Grille : taux sur 10 ans ===")
print(consulter_grille_taux.invoke({"duree_annees": 10, "type_credit": "habitat"}))

print("\n=== 3. Test Grille Hors Limites : 3 millions sur 40 ans ===")
print(consulter_grille_taux.invoke({"duree_annees": 40, "montant_dt": 3000000, "type_credit": "habitat"}))

print("\n=== 4. Test Calculateur : 1000 DT/mois sur 15 ans à 8.75% ===")
print(simuler_credit.invoke({"mode": "capacite_max", "taux_annuel": 8.75, "duree_annees": 15, "valeur": 1000}))