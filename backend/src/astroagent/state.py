from typing import Annotated, Optional
from typing_extensions import TypedDict
from langgraph.graph.message import add_messages


class AgentState(TypedDict):
    messages: Annotated[list, add_messages]  # only messages gets add_messages
    birth_details: dict                        # plain dict, no reducer
    chart_data: dict                           # plain dict, no reducer
    intent: str
    tool_outputs: list
    error: Optional[str]
