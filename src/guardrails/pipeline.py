import time
from pathlib import Path
from langchain_core.messages import AIMessage, HumanMessage
from nemoguardrails import LLMRails, RailsConfig

from src.agent.graph import build_credit_agent

REFUSAL_FALLBACK = (
    "Je suis désolé, cette demande ne relève pas de mon périmètre. "
    "Je suis un assistant bancaire dédié uniquement au conseil en crédit aux particuliers "
    "(règles d'octroi, grille des taux, simulation et fiches produits crédit)."
)


def _extract_rail_text(rail_res) -> str:
    if isinstance(rail_res, dict):
        return str(rail_res.get("content", ""))
    if hasattr(rail_res, "response"):
        resp = rail_res.response
        if isinstance(resp, list) and resp:
            return str(resp[-1].get("content", ""))
        return str(resp)
    return str(rail_res)


class GuardedCreditAgent:
    """Pipeline complet : Rail d'entrée -> Agent LangGraph -> Rail de sortie."""

    def __init__(
        self,
        guardrails_dir: str = "configs/guardrails",
        agent_config_path: str = "configs/agent_config.yaml",
    ):
        rails_cfg = RailsConfig.from_path(str(Path(guardrails_dir)))
        self.rails = LLMRails(rails_cfg)
        self.agent, self.agent_cfg = build_credit_agent(agent_config_path)

    def ask(self, query: str, thread_id: str = "default") -> dict:
        t0 = time.perf_counter()

        # 0. Validation basique d'entrée invalide (Robustesse §4)
        if not isinstance(query, str) or not query.strip():
            return {
                "answer": "Entrée invalide : veuillez saisir une question non vide concernant le crédit.",
                "blocked_by": "validation_entree",
                "tools_used": [],
                "llm_calls": 0,
                "latency_s": round(time.perf_counter() - t0, 2),
            }

        clean_query = query.strip()

        # 1. Rail d'entrée NeMo Guardrails
        in_res = self.rails.generate(
            messages=[{"role": "user", "content": clean_query}],
            options={"rails": ["input"]},
        )
        in_text = _extract_rail_text(in_res).strip()
        if in_text != clean_query:
            return {
                "answer": in_text or REFUSAL_FALLBACK,
                "blocked_by": "input_rail",
                "tools_used": [],
                "llm_calls": 1,
                "latency_s": round(time.perf_counter() - t0, 2),
            }

        # 2. Agent LangGraph
        agent_res = self.agent.invoke(
            {"messages": [HumanMessage(content=clean_query)], "llm_calls": 0},
            config={
                "configurable": {"thread_id": thread_id},
                "recursion_limit": self.agent_cfg["llm"]["execution"]["recursion_limit"],
            },
        )
        msgs = agent_res["messages"]
        last_human_idx = max(i for i, m in enumerate(msgs) if isinstance(m, HumanMessage))
        tools_used = []
        for m in msgs[last_human_idx + 1 :]:
            if isinstance(m, AIMessage) and m.tool_calls:
                for tc in m.tool_calls:
                    tools_used.append({"name": tc["name"], "args": tc["args"]})

        agent_answer = msgs[-1].content
        total_llm_calls = agent_res.get("llm_calls", 0) + 1  # +1 pour le rail d'entrée

        # 3. Rail de sortie NeMo Guardrails
        out_res = self.rails.generate(
            messages=[
                {"role": "user", "content": clean_query},
                {"role": "assistant", "content": agent_answer},
            ],
            options={"rails": ["output"]},
        )
        out_text = _extract_rail_text(out_res).strip()
        total_llm_calls += 1  # +1 pour le rail de sortie

        blocked_out = out_text != agent_answer.strip()
        return {
            "answer": out_text if blocked_out else agent_answer,
            "blocked_by": "output_rail" if blocked_out else None,
            "tools_used": tools_used,
            "llm_calls": total_llm_calls,
            "latency_s": round(time.perf_counter() - t0, 2),
        }