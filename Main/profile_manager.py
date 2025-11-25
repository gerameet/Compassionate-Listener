import os
import json
from datetime import datetime
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import SystemMessage, HumanMessage

PROFILE_FILE = "user_profiles.json"
CHATS_DIR = os.path.join("rag_data", "chats")

class ProfileManager:
    def __init__(self):
        self.llm = ChatGoogleGenerativeAI(model="gemini-2.5-flash", temperature=0)
        self._load_profiles()
        os.makedirs(CHATS_DIR, exist_ok=True)

    def _load_profiles(self):
        if os.path.exists(PROFILE_FILE):
            with open(PROFILE_FILE, "r") as f:
                self.profiles = json.load(f)
        else:
            self.profiles = {}

    def _save_profiles(self):
        with open(PROFILE_FILE, "w") as f:
            json.dump(self.profiles, f, indent=2)

    # --- FIX IS HERE ---
    def get_or_create_user(self, user_id, email=None, interactive=True):
        """
        Retrieves a user profile or creates one.
        :param email: Optional email passed from API.
        :param interactive: If True, asks for email via input() if missing. False for API.
        """
        if user_id not in self.profiles:
            print(f"New user detected: {user_id}")
            
            final_email = email if email else ""
            
            # Only ask interactively if we are in CLI mode AND no email was provided
            if not final_email and interactive:
                try:
                    final_email = input("Please enter your email for session summaries: ").strip()
                except EOFError:
                    pass # Handle cases where input is not possible

            self.profiles[user_id] = {
                "email": final_email,
                "profile_summary": "New user. No known patterns yet.",
                "history_files": []
            }
            self._save_profiles()
        
        return self.profiles[user_id]

    def get_recent_context(self, user_id, k=3):
        # (Keep existing logic)
        if user_id not in self.profiles: return ""
        files = self.profiles[user_id]["history_files"][-k:]
        context = ""
        for filename in files:
            path = os.path.join(CHATS_DIR, filename)
            if os.path.exists(path):
                with open(path, "r") as f:
                    context += f"\n--- Previous Session ({filename}) ---\n{f.read()[:1000]}...\n"
        return context if context else "No recent context."

    def save_session(self, user_id, messages):
        # (Keep existing logic)
        if not messages:
            return None, None

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{user_id}_{timestamp}.txt"
        filepath = os.path.join(CHATS_DIR, filename)
        
        chat_text = ""
        for msg in messages:
            role = "User" if isinstance(msg, HumanMessage) else "Agent"
            content = str(msg.content)
            chat_text += f"{role}: {content}\n"
            
        with open(filepath, "w") as f:
            f.write(chat_text)
            
        if user_id in self.profiles:
            self.profiles[user_id]["history_files"].append(filename)
            
            print("\n🧠 Analyzing session patterns...")
            essence = self._generate_essence(chat_text)
            
            current_profile = self.profiles[user_id]["profile_summary"]
            new_profile = self._update_clinical_profile(current_profile, essence)
            self.profiles[user_id]["profile_summary"] = new_profile
            
            self._save_profiles()
            return essence, self.profiles[user_id].get("email")
        return None, None

    def _generate_essence(self, chat_text):
        prompt = f"Summarize the following therapy/support session in 3-4 bullet points (Issue, Emotion, Strategy):\n\n{chat_text}"
        response = self.llm.invoke([HumanMessage(content=prompt)])
        return response.content

    def _update_clinical_profile(self, current_profile, new_essence):
        prompt = f"Update the user's psychological profile (patterns/triggers) based on new insights. Keep it concise.\n\nCurrent Profile:\n{current_profile}\n\nNew Insights:\n{new_essence}"
        response = self.llm.invoke([HumanMessage(content=prompt)])
        return response.content