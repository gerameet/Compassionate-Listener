from typing import Annotated, List
from typing_extensions import TypedDict
from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages

class AgentState(TypedDict):
    """State for the chatbot agent."""
    messages: Annotated[List[AnyMessage], add_messages]
    # New fields for personalization
    user_profile: str    # The "Essence" of the user (patterns, history)
    user_context: str    # Summary of recent K chats
    user_email: str      # User's email address for sending worksheets