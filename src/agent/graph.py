#reel stuff langgraph is cooking


from pathlib import Path
import yaml

from langchain_core.messages import AIMessage, SystemMessage
from langchain_ollama import ChatOllama
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import ToolNode


from src.agent.prompts import SYSTEM_PROMPT
from src.agent.state import AgentState
from src.tools.calculator_tool import simuler_credit
from src.tools.rag_tool import rechercher_reglementation_credit
from src.tools.rate_grid_tool import consulter_grille_taux

TOOLS = [
    rechercher_reglementation_credit,
    consulter_grille_taux,
    simuler_credit
]

def load_agent_config(config_path: str = "configs/agent_config.yaml") -> dict:
    return yaml.safe_load(Path(config_path).read_text(encoding="utf-8"))


def build_credit_agent(config_path: str = "configs/agent_config.yaml"):
    cfg = load_agent_config(config_path)

    max_llm_calls = cfg["llm"]["execution"]["max_llm_calls"]
    llm = ChatOllama(
        model=cfg["llm"]["model_name"],
        base_url = cfg["llm"]["base_url"],
        temperature=cfg["llm"]["temperature"]
    )
    llm_with_tools = llm.bind_tools(TOOLS)

    def call_agent(state: AgentState) -> dict:
        messages = [SystemMessage(content=SYSTEM_PROMPT)] + state["messages"]
        try:
            response = llm_with_tools.invoke(messages)

        except Exception as exc:
            response = AIMessage(
                content=f"Une erreur technique est survenue lors du traitement ({type(exc).__name__}). Veuillez reformuler votre demande."
            )   
        return {
            "messages": [response],
            "llm_calls": state.get("llm_calls", 0) + 1

        }
    def stop_gracefully(state: AgentState) -> dict:
        """Garantit l'arrêt propre si l'agent atteint la limite d'appels sans conclure."""
        synth_prompt = (
            "Tu as atteint le nombre maximal d'étapes autorisées. "
            "Rédige maintenant une réponse finale claire et honnête uniquement à partir "
            "des résultats d'outils déjà présents dans la conversation, sans appeler d'outil.")

        messages = [SystemMessage(content=SYSTEM_PROMPT + "\n\n" + synth_prompt)] + state["messages"]
        response = llm.invoke(messages)
        return {
            "messages": [response],
            "llm_calls": state.get("llm_calls", 0) + 1
        }

    def route_after_agent(state: AgentState) -> str:
        last_msg = state["messages"][-1]
        has_tool_calls = isinstance(last_msg, AIMessage) and bool(last_msg.tool_calls)
        if not has_tool_calls:
            return "end"
        if state.get("llm_calls", 0) >= max_llm_calls:
            return "stop_gracefully"
        return "tools"
    
    tool_node = ToolNode(TOOLS, handle_tool_errors=True)


    graph = StateGraph(AgentState)
    graph.add_node("agent", call_agent)
    graph.add_node("tools", tool_node)
    graph.add_node("stop_gracefully", stop_gracefully)

    graph.add_edge(START, "agent")
    graph.add_conditional_edges(
        "agent",
        route_after_agent,
        {
            "tools": "tools",
            "stop_gracefully": "stop_gracefully",
            "end": END
        }
    )

    graph.add_edge("tools", "agent")
    graph.add_edge("stop_gracefully", END)


    memory = MemorySaver()
    app = graph.compile(checkpointer=memory)
    return app, cfg