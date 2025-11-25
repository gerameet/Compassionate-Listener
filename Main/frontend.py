import streamlit as st
import requests
import re # <--- ADDED REQUIRED IMPORT

# --- Configuration ---
API_URL = "http://localhost:8001/chat"  # Changed to 8001 since 8000 is in use
st.set_page_config(
    page_title="Compassionate Listener",
    page_icon="🤗",
    layout="centered"
)

# --- Helper Function to Parse API Output (FIXED/ADDED) ---
def parse_agent_output(data):
    """
    Extracts XML tags and cleans up stray <text> tags from the raw API response data.
    The parsing logic is simplified here as the server should handle the heavy lifting.
    """

    # 1. Get raw text fields
    reply_text = data.get("response", "")
    thought = data.get("thought_process")
    grounding = data.get("grounding")

    # 2. Cleanup: Remove rogue XML/HTML tags from the main response text
    if reply_text:
        # Simple pattern to strip tags like <text>, <p>, <ul> that might leak through
        reply_text = re.sub(r'<[^>]+>', '', reply_text.strip())
        # Convert literal \n strings to actual newlines (in case they're escaped)
        reply_text = reply_text.replace('\\n', '\n')

    # 3. Handle PDF link (If the server returns a URL in the response, Streamlit will render it)

    return reply_text, thought, grounding


# --- Session State Initialization ---
if "messages" not in st.session_state:
    st.session_state.messages = []
if "user_id" not in st.session_state:
    st.session_state.user_id = "guest"
if "user_email" not in st.session_state:
    st.session_state.user_email = ""

# --- Sidebar: Profile Settings ---
with st.sidebar:
    st.title("👤 Profile")

    # Inputs for User ID and Email
    new_user_id = st.text_input("User ID", value=st.session_state.user_id)
    new_email = st.text_input("Email (Optional)", value=st.session_state.user_email)

    if st.button("Save Profile"):
        st.session_state.user_id = new_user_id
        st.session_state.user_email = new_email
        st.success(f"Logged in as: {new_user_id}")
        # Clear chat on user switch
        st.session_state.messages = []
        st.rerun()

    st.markdown("---")
    st.markdown("**Debug Info**")
    st.caption(f"Connected to: `{API_URL}`")

    # Clear Chat History Button
    if st.button("Clear Chat History"):
        st.session_state.messages = []
        st.info("Browser history cleared. Your long-term session memory remains on the server.")
        st.rerun()

# --- Main Chat Interface ---
st.title("🤗 Compassionate Listener")
st.markdown("I am here to support you through stress and difficult emotions.")

# 1. Display Chat History
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        # Show toxicity warning for user messages
        if msg.get("role") == "user" and msg.get("toxicity_detected"):
            st.warning("⚠️ **TOXIC CONTENT FLAGGED**")
            if msg.get("toxicity_warning"):
                st.error(f"🚨 {msg.get('toxicity_warning')}")
            st.markdown("---")

        st.markdown(msg["content"])

        # Note: Audio is NOT displayed in chat history - only in the current turn when requested

        # Render specific UI elements if they exist in the message data
        if "thought" in msg and msg["thought"]:
            with st.expander("🧠 Agent Thoughts (Debug)", expanded=False):
                st.markdown(msg["thought"])

        if "grounding" in msg and msg["grounding"]:
            with st.expander("📚 Knowledge Source (RAG)", expanded=False):
                st.info(msg["grounding"])

# 2. Chat Input
if prompt := st.chat_input("How are you feeling today?"):
    # Add User Message to UI
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # 3. Call API
    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            try:
                payload = {
                    "user_id": st.session_state.user_id,
                    "message": prompt,
                    "email": st.session_state.user_email if st.session_state.user_email else None
                }

                response = requests.post(API_URL, json=payload)

                if response.status_code == 200:
                    data = response.json()
                    # print the response data
                    # print(data)
                    # --- CALL THE NEW PARSER FUNCTION ---
                    reply_text, thought, grounding = parse_agent_output(data)

                    session_ended = data.get("session_ended", False)
                    summary = data.get("summary")
                    toxicity_detected = data.get("toxicity_detected", False)
                    toxicity_warning = data.get("toxicity_warning")
                    audio_generated = data.get("audio_generated", False)
                    audio_url = data.get("audio_url")

                    # Display Toxicity Warning if detected
                    if toxicity_detected:
                        st.warning("⚠️ **TOXIC CONTENT DETECTED**")
                        if toxicity_warning:
                            st.error(f"🚨 {toxicity_warning}")
                        st.markdown("---")

                    # Display Agent Response
                    st.markdown(reply_text)

                    # Display Audio Player if audio was generated
                    if audio_generated and audio_url:
                        st.markdown("---")
                        st.markdown("🎵 **Audio Version Available**")
                        st.audio(audio_url, format="audio/wav", autoplay=False)
                        st.caption("Click play to listen to the response")

                    # Display Thoughts/Grounding in Expanders
                    if thought:
                        with st.expander("🧠 Agent Thoughts (Debug)", expanded=False):
                            st.markdown(thought)

                    if grounding:
                        with st.expander("📚 Knowledge Source (RAG)", expanded=False):
                            st.info(grounding)

                    # Save to History (without audio flags - audio only shows in current turn)
                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": reply_text,
                        "thought": thought,
                        "grounding": grounding,
                        "toxicity_detected": toxicity_detected,
                        "toxicity_warning": toxicity_warning
                        # Note: audio_generated and audio_url are NOT saved to history
                        # Audio only displays in the current turn when requested
                    })

                    # Also mark the user message as toxic if detected
                    if toxicity_detected and st.session_state.messages:
                        # Find the last user message and mark it
                        for msg in reversed(st.session_state.messages):
                            if msg.get("role") == "user":
                                msg["toxicity_detected"] = True
                                msg["toxicity_warning"] = toxicity_warning
                                break

                    # Special UI for Session End
                    if session_ended:
                        st.success("✅ Session has ended.")
                        if summary:
                            st.markdown("### 📝 Session Summary")
                            st.markdown(summary)
                            st.caption("This summary has been emailed to you.")

                else:
                    st.error(f"API Error: {response.status_code} - {response.text}")

            except Exception as e:
                st.error(f"Connection Failed: {e}")