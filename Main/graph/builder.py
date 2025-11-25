import os
import sqlite3
from dotenv import load_dotenv
from typing import Literal

from langgraph.graph import StateGraph, START, END
from langgraph.prebuilt import ToolNode, tools_condition
from langgraph.checkpoint.sqlite import SqliteSaver
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage

from langchain_community.tools import DuckDuckGoSearchRun
from tools.worksheet import generate_cbt_worksheet
from tools.video_gen import generate_mental_health_video
from tools.tts import generate_audio_response
from .state import AgentState
from .prompts import SYSTEM_PROMPT
from tools.rag import rag_knowledge
from tools.email import send_email
from tools.treatment_finder import find_treatment_resources
from safety.guardrails import is_crisis, CRISIS_MESSAGE, check_toxicity

load_dotenv()
web_search = DuckDuckGoSearchRun(name="web_search")
llm = ChatGoogleGenerativeAI(model="gemini-2.5-flash", temperature=0.2)
tools = [rag_knowledge, send_email, generate_cbt_worksheet, web_search, find_treatment_resources, generate_mental_health_video, generate_audio_response]
llm_with_tools = llm.bind_tools(tools)

def chatbot_node(state: AgentState):
    # 1. Get Dynamic Context from State
    user_profile = state.get("user_profile", "Unknown")
    user_context = state.get("user_context", "No recent history")
    user_email = state.get("user_email", "No email provided")

    # 2. Check for toxicity in the latest user message
    toxicity_warning = ""
    warning_text = ""
    last_user_message = None
    for msg in reversed(state["messages"]):
        if isinstance(msg, HumanMessage):
            last_user_message = msg.content
            break

    if last_user_message:
        is_toxic, warning = check_toxicity(last_user_message)
        if is_toxic:
            warning_text = warning
            toxicity_warning = f"\n\n⚠️ TOXICITY WARNING: {warning}\n"
            print(f"[TOXICITY_CHECK] Toxic content detected in user message")

    # 3. Inject into System Prompt
    dynamic_prompt = f"""{SYSTEM_PROMPT}

=========================================================
USER CONTEXT (READ CAREFULLY):
---------------------------------------------------------
USER EMAIL : {user_email}

USER PROFILE (Patterns & History):
{user_profile}

RECENT CONVERSATION HISTORY (Last few sessions):
{user_context}
{toxicity_warning}
=========================================================
"""
    messages = [SystemMessage(content=dynamic_prompt)] + state["messages"]
    response = llm_with_tools.invoke(messages)

    # Note: Toxicity warning is handled in server.py after XML parsing
    # because prepending here would place it outside <RESPONSE> tags and it gets lost

    return {"messages": [response]}

def crisis_node(state: AgentState):
    # ... (Keep existing crisis logic) ...
    crisis_output = f"<THOUGHT_PROCESS>\nCRISIS DETECTED\n</THOUGHT_PROCESS>\n<RESPONSE>\n{CRISIS_MESSAGE}\n</RESPONSE>"
    return {"messages": [AIMessage(content=crisis_output)]}

def route_safety(state: AgentState) -> Literal["crisis_handler", "chatbot"]:
    last_msg = state["messages"][-1]
    if isinstance(last_msg, HumanMessage) and is_crisis(last_msg.content):
        return "crisis_handler"
    return "chatbot"

# Build Graph
builder = StateGraph(AgentState)
builder.add_node("chatbot", chatbot_node)
builder.add_node("tools", ToolNode(tools))
builder.add_node("crisis_handler", crisis_node)

builder.add_conditional_edges(START, route_safety, {"crisis_handler": "crisis_handler", "chatbot": "chatbot"})
builder.add_conditional_edges("chatbot", tools_condition)
builder.add_edge("tools", "chatbot")
builder.add_edge("crisis_handler", END)

conn = sqlite3.connect("chat_history.db", check_same_thread=False)
memory = SqliteSaver(conn)

graph = builder.compile(checkpointer=memory)