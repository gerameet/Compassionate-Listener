import os
import re
from datetime import datetime
from langchain_core.messages import HumanMessage, AIMessage, ToolMessage
from graph.builder import graph
from profile_manager import ProfileManager
from tools.email import send_email

# Colors
YELLOW = "\033[93m"
GREEN = "\033[92m"
CYAN = "\033[96m"
RED = "\033[91m"
MAGENTA = "\033[95m"
RESET = "\033[0m"
BOLD = "\033[1m"

def parse_agent_output(content):
    if isinstance(content, list):
        text_parts = [b.get("text", "") for b in content if isinstance(b, dict)]
        content = "".join(text_parts)
    content = str(content)
    thought_match = re.search(r'<THOUGHT_PROCESS>(.*?)</THOUGHT_PROCESS>', content, re.DOTALL)
    response_match = re.search(r'<RESPONSE>(.*?)</RESPONSE>', content, re.DOTALL)
    thought = thought_match.group(1).strip() if thought_match else None
    response = response_match.group(1).strip() if response_match else content
    return thought, response

def run_chat():
    print(f"{BOLD}--- Compassionate Listener AI ---{RESET}")

    # --- 1. LOGIN & PROFILE LOADING ---
    pm = ProfileManager()
    user_id = input(f"{BOLD}Enter User ID: {RESET}").strip()
    if not user_id: user_id = "guest"

    user_data = pm.get_or_create_user(user_id)
    user_profile = user_data["profile_summary"]
    user_email = user_data.get("email", "")
    recent_context = pm.get_recent_context(user_id, k=3)

    print(f"\n{GREEN}✅ Profile Loaded for {user_id}{RESET}")
    print(f"{CYAN}Patterns:{RESET} {user_profile}\n")

    # Prepare State Config
    config = {"configurable": {"thread_id": user_id}}

    # Track session for saving
    session_messages = []

    while True:
        try:
            user_input = input(f"{BOLD}You: {RESET}")
            if not user_input.strip():
                continue
            if user_input.lower() in ["quit", "exit", "q"]:
                break
        except EOFError:
            break

        # Check for toxicity before processing
        toxicity_detected = False
        toxicity_warning = None
        try:
            from safety.guardrails import check_toxicity
            is_toxic, warning = check_toxicity(user_input)
            if is_toxic:
                toxicity_detected = True
                toxicity_warning = warning
                print(f"\n{RED}{'='*80}{RESET}")
                print(f"{RED}{BOLD}⚠️  TOXIC CONTENT DETECTED ⚠️{RESET}")
                print(f"{RED}{'='*80}{RESET}")
                if warning:
                    print(f"{MAGENTA}🚨 Warning: {warning}{RESET}")
                print(f"{RED}{'='*80}{RESET}\n")
        except Exception as e:
            print(f"[MAIN] Error checking toxicity: {str(e)}")

        session_messages.append(HumanMessage(content=user_input))
        print(f"\n{CYAN}Agent is thinking...{RESET}")

        final_response = None

        # Inject Profile Data into State with every turn
        inputs = {
            "messages": [HumanMessage(content=user_input)],
            "user_profile": user_profile,
            "user_context": recent_context,
            "user_email": user_email
        }

        audio_generated = False
        for event in graph.stream(inputs, config, stream_mode="values"):
            last_msg = event["messages"][-1]

            # Grounding Display
            if isinstance(last_msg, ToolMessage):
                content = str(last_msg.content)
                # Check if TTS tool was called
                if "temp.wav" in content or "Audio generated" in content:
                    audio_generated = True
                    print(f"\n{GREEN}--- AUDIO GENERATED ---{RESET}")
                    print(f"{GREEN}🎵 Audio file created: temp.wav{RESET}")
                    print(f"{GREEN}---------------------------{RESET}\n")
                else:
                    print(f"\n{GREEN}--- KNOWLEDGE RETRIEVED ---{RESET}")
                    print(f"{GREEN}{last_msg.content.strip()}{RESET}")
                    print(f"{GREEN}---------------------------{RESET}\n")

            if isinstance(last_msg, AIMessage) and last_msg.content:
                final_response = last_msg.content

        if final_response:
            session_messages.append(AIMessage(content=final_response))
            # print(final_response)
            thought, response = parse_agent_output(final_response)

            if thought:
                print(f"{YELLOW}--- THOUGHT PROCESS ---{RESET}")
                print(f"{YELLOW}{thought}{RESET}")
                print(f"{YELLOW}-----------------------{RESET}\n")

            # Clean bullets
            response = response.replace("<ul>", "").replace("</ul>", "").replace("<li>", "\n• ").replace("</li>", "").replace("<p>", "").replace("</p>", "\n")

            # Check if response contains toxicity warning
            if "⚠️" in response or toxicity_detected:
                print(f"{BOLD}Agent:{RESET}")
                # Highlight the warning portion if present
                if "⚠️" in response:
                    parts = response.split("⚠️", 1)
                    if len(parts) > 1:
                        print(f"{parts[0]}{RED}{BOLD}⚠️{RESET}{parts[1]}")
                    else:
                        print(response)
                else:
                    print(response)
            else:
                print(f"{BOLD}Agent:{RESET} {response}")

            # Show audio notification if generated
            if audio_generated:
                import os
                if os.path.exists("temp.wav"):
                    print(f"\n{GREEN}🎵 Audio version available: temp.wav{RESET}")
                    print(f"{CYAN}   You can play this file to hear the response{RESET}\n")

            print()

    # --- 2. AUTO-SUMMARY & EMAIL ---
    print(f"\n{BOLD}--- Ending Session ---{RESET}")
    if session_messages:
        # Save and Summarize
        essence, email_addr = pm.save_session(user_id, session_messages)

        print(f"\n{CYAN}📝 Session Essence:{RESET}\n{essence}")

        # Auto-Send Email
        if email_addr:
            print(f"\n📧 Sending summary to {email_addr}...")
            subject = f"Compassionate Listener - Session Summary {datetime.now().strftime('%Y-%m-%d')}"
            body = f"Hello,\n\nHere is a summary of our conversation today:\n\n{essence}\n\nTake care,\nCompassionate Listener AI"

            # Direct tool usage (bypassing LLM logic for robustness)
            result = send_email.invoke({"recipient": email_addr, "subject": subject, "body": body})
            print(f"{GREEN}{result}{RESET}")

        # [OPTIONAL] AUTO-INGEST
        print(f"{CYAN}🔄 Indexing memory...{RESET}")
        os.system("python ingest.py")

    print("Goodbye!")

if __name__ == "__main__":
    run_chat()