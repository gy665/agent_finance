from typing import Annotated
from typing_extensions import TypedDict
from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages



class AgentState(TypedDict):
    """État partagé dans le graphe LangGraph."""

    messages: Annotated[list[AnyMessage], add_messages]
    llm_calls: int

    