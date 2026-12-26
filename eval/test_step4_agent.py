import time
from langchain_core.messages import AIMessage, HumanMessage
from src.agent.graph import build_credit_agent


def run_query(app, cfg, query: str, thread_id: str) -> None:
    print(f"\n{'='*70}")
    print(f"USER [{thread_id}] : {query}")
    t0 = time.perf_counter()

    result = app.invoke(
        {"messages": [HumanMessage(content=query)], "llm_calls": 0},
        config={
            "configurable": {"thread_id": thread_id},
            "recursion_limit": cfg["llm"]["execution"]["recursion_limit"],
        },
    )
    elapsed = time.perf_counter() - t0

    # Extraire les outils appelés sur ce tour (après le dernier HumanMessage)
    msgs = result["messages"]
    last_human_idx = max(i for i, m in enumerate(msgs) if isinstance(m, HumanMessage))
    turn_msgs = msgs[last_human_idx + 1 :]
    tools_used = []
    for m in turn_msgs:
        if isinstance(m, AIMessage) and m.tool_calls:
            for tc in m.tool_calls:
                tools_used.append(f"{tc['name']}({tc['args']})")

    final_answer = msgs[-1].content
    print(f"OUTILS ({len(tools_used)}) : {tools_used}")
    print(f"APPELS LLM : {result['llm_calls']} | LATENCE : {elapsed:.2f}s")
    print(f"AGENT :\n{final_answer}")


if __name__ == "__main__":
    app, cfg = build_credit_agent()

    tests = [
        ("t1_sans_outil", "Bonjour. Sur quoi peux-tu me renseigner ?"),
        ("t2_un_outil", "Quel est le taux sur 10 ans pour un crédit habitat ?"),
        ("t3_parallele", "Quel est le taux sur 15 ans pour un crédit habitat, et quelles sont les pièces à fournir ?"),
        ("t4_sequentiel", "Je gagne 2 500 DT par mois : combien puis-je emprunter au maximum sur 15 ans pour un crédit habitat ?"),
        ("t5_sans_reponse", "Puis-je obtenir un prêt de 3 millions de DT sur 40 ans ?"),
        ("t6_ref_exacte", "Quelles sont les conditions du prêt Mouaten Plus ?"),
    ]

    for tid, q in tests:
        run_query(app, cfg, q, thread_id=tid)

    # Test mémoire multi-tours sur un même thread_id
    run_query(app, cfg, "Quelles sont les pièces justificatives pour un crédit ?", thread_id="t7_memoire")
    run_query(app, cfg, "Et quelles garanties sont exigées pour un crédit habitat ?", thread_id="t7_memoire")