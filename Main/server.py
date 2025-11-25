import os
import re
import uvicorn
from datetime import datetime
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from langchain_core.messages import HumanMessage, AIMessage, ToolMessage

# Import your project modules
from graph.builder import graph
from profile_manager import ProfileManager
from tools.email import send_email

# Configuration
WORKSHEET_DIR = "user_worksheets"
if not os.path.exists(WORKSHEET_DIR):
    os.makedirs(WORKSHEET_DIR)

app = FastAPI(title="Compassionate Listener API", version="2.0")

# Mount the worksheets directory so PDFs can be downloaded
# URL will be: http://localhost:8001/downloads/filename.pdf
app.mount("/downloads", StaticFiles(directory=WORKSHEET_DIR), name="downloads")

# Serve audio files (temp.wav)
# URL will be: http://localhost:8001/audio/temp.wav
@app.get("/audio/{filename}")
async def get_audio(filename: str):
    """Serve audio files."""
    audio_path = os.path.join(os.getcwd(), filename)
    if os.path.exists(audio_path) and filename.endswith('.wav'):
        from fastapi.responses import FileResponse
        return FileResponse(audio_path, media_type="audio/wav")
    raise HTTPException(status_code=404, detail="Audio file not found")

# --- Pydantic Models ---
class ChatRequest(BaseModel):
    user_id: str
    message: str
    email: str | None = None  # Optional update for profile

class ChatResponse(BaseModel):
    response: str
    thought_process: str | None = None
    grounding: str | None = None  # For RAG content
    session_ended: bool = False
    summary: str | None = None    # Only present if session ended
    toxicity_detected: bool = False  # Flag for toxic content detection
    toxicity_warning: str | None = None  # Warning message if toxic
    audio_generated: bool = False  # Flag if audio was generated
    audio_url: str | None = None  # URL to audio file if generated

# --- Helper Functions ---
def parse_agent_output(content):
    """Extracts XML tags from the raw agent response."""
    if isinstance(content, list):
        text_parts = [b.get("text", "") for b in content if isinstance(b, dict)]
        content = "".join(text_parts)
    content = str(content)

    thought_match = re.search(r'<THOUGHT_PROCESS>(.*?)</THOUGHT_PROCESS>', content, re.DOTALL)
    response_match = re.search(r'<RESPONSE>(.*?)</RESPONSE>', content, re.DOTALL)

    thought = thought_match.group(1).strip() if thought_match else None
    response = response_match.group(1).strip() if response_match else content

    # Clean HTML-ish artifacts for Markdown clients
    response = response.replace("<ul>", "").replace("</ul>", "").replace("<li>", "\n• ").replace("</li>", "").replace("<p>", "").replace("</p>", "\n")

    return thought, response

def handle_end_session(user_id: str, pm: ProfileManager):
    """Background task to summarize and email the session."""
    # 1. Reconstruct session messages from file/memory logic if possible
    # Note: In API statelessness, we rely on the file logs PM creates.
    # Since PM.save_session expects a list of messages, for the API version,
    # we might need to rely on what's already in the graph state or
    # simply trigger the 'essence' generation from the latest log file.

    # For this implementation, we will rely on the graph's persistent state
    # to get the message history for the summary.
    config = {"configurable": {"thread_id": user_id}}
    snapshot = graph.get_state(config)
    messages = snapshot.values.get("messages", [])

    if messages:
        essence, email_addr = pm.save_session(user_id, messages)

        if email_addr:
            subject = f"Session Summary - {datetime.now().strftime('%Y-%m-%d')}"
            body = f"Hello,\n\nHere is the summary of your recent session:\n\n{essence}\n\nTake care,\nCompassionate Listener AI"
            try:
                send_email.invoke({"recipient": email_addr, "subject": subject, "body": body})
                print(f"📧 Background Email Sent to {email_addr}")
            except Exception as e:
                print(f"❌ Background Email Failed: {e}")
        return essence
    return None

# --- Endpoints ---

@app.post("/chat", response_model=ChatResponse)
async def chat_endpoint(req: ChatRequest, background_tasks: BackgroundTasks):
    """
    Main interaction endpoint.
    """
    try:
        # 1. Initialize Profile Manager
        pm = ProfileManager()
        user_data = pm.get_or_create_user(req.user_id, email = req.email, interactive=False)

        # Update email if provided
        if req.email and req.email != user_data.get("email"):
            pm.profiles[req.user_id]["email"] = req.email
            pm._save_profiles()

        user_profile = user_data["profile_summary"]
        user_email = user_data.get("email", "")
        recent_context = pm.get_recent_context(req.user_id, k=3)

        # 2. Check for toxicity in user input
        toxicity_detected = False
        toxicity_warning = None
        try:
            from safety.guardrails import check_toxicity
            is_toxic, warning = check_toxicity(req.message)
            if is_toxic:
                toxicity_detected = True
                toxicity_warning = warning
                print(f"[SERVER] ⚠️ TOXICITY DETECTED in user input")
        except Exception as e:
            print(f"[SERVER] Error checking toxicity: {str(e)}")

        # 3. Check for "Exit" Command
        if req.message.lower() in ["quit", "exit", "q", "end"]:
            # Trigger summary workflow
            summary = handle_end_session(req.user_id, pm)
            return ChatResponse(
                response="I've saved our session and sent a summary to your email. Take care!",
                session_ended=True,
                summary=summary,
                toxicity_detected=toxicity_detected,
                toxicity_warning=toxicity_warning
            )

        # 4. Prepare Graph Input
        config = {"configurable": {"thread_id": req.user_id}}
        inputs = {
            "messages": [HumanMessage(content=req.message)],
            "user_profile": user_profile,
            "user_context": recent_context,
            "user_email": user_email
        }

        # 5. Run Graph
        final_response = None
        grounding_info = None
        audio_generated = False

        # We use invoke here for simplicity in API (vs stream)
        # But to capture ToolMessages (Grounding), we iterate the output steps
        events = graph.stream(inputs, config, stream_mode="values")

        for event in events:
            last_msg = event["messages"][-1]

            # Capture RAG Grounding
            if isinstance(last_msg, ToolMessage):
                grounding_info = last_msg.content
                # Check if TTS tool was called (audio generation)
                if "temp.wav" in str(last_msg.content) or "Audio generated" in str(last_msg.content):
                    audio_generated = True

            # Capture Final Response
            if isinstance(last_msg, AIMessage) and last_msg.content:
                final_response = last_msg.content

        # 6. Process Output
        if final_response:
            thought, response_text = parse_agent_output(final_response)

            # If toxicity was detected, prepend warning to the parsed response text
            # (This needs to be done after parsing because the warning in builder.py
            # is outside the <RESPONSE> tags and gets lost during XML extraction)
            if toxicity_detected and toxicity_warning:
                # Prepend warning with proper markdown formatting
                response_text = f"⚠️ {toxicity_warning}\n\n{response_text}"

            # Check if the tool generated a file path (PDF)
            # If the response contains a path to 'user_worksheets', convert it to a URL
            if WORKSHEET_DIR in response_text:
                # Simple heuristic: replace local path with download URL
                # Assuming the agent outputs the path like "user_worksheets/file.pdf"
                filename = os.path.basename(response_text.split(WORKSHEET_DIR)[1].split()[0].strip(".,\"'"))
                download_url = f"http://localhost:8001/downloads/{filename}"
                response_text += f"\n\n[Download Worksheet PDF]({download_url})"

            # Add audio URL if generated (only for this specific request)
            audio_url = None
            temp_wav_path = os.path.join(os.getcwd(), "temp.wav")
            if audio_generated:
                audio_url = "http://localhost:8001/audio/temp.wav"
                # Schedule deletion of temp.wav after a longer delay
                # This gives the user time to listen to the audio (5 minutes)
                # The file will also be overwritten when a new audio is generated
                def delete_audio_file():
                    import time
                    time.sleep(300)  # 5 minutes - gives user plenty of time to listen
                    if os.path.exists(temp_wav_path):
                        try:
                            os.remove(temp_wav_path)
                            print(f"[SERVER] Deleted temp.wav after timeout")
                        except Exception as e:
                            print(f"[SERVER] Error deleting temp.wav: {e}")

                background_tasks.add_task(delete_audio_file)

            return ChatResponse(
                response=response_text,
                thought_process=thought,
                grounding=grounding_info,
                toxicity_detected=toxicity_detected,
                toxicity_warning=toxicity_warning,
                audio_generated=audio_generated,
                audio_url=audio_url
            )

        raise HTTPException(status_code=500, detail="No response generated from Agent.")

    except Exception as e:
        print(f"Error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/profile/{user_id}")
async def get_profile(user_id: str):
    """Debug endpoint to check a user's psychological profile."""
    pm = ProfileManager()
    if user_id in pm.profiles:
        return pm.profiles[user_id]
    raise HTTPException(status_code=404, detail="User not found")

if __name__ == "__main__":
    import sys
    # Allow port to be specified via command line: python server.py 8001
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8001
    uvicorn.run("server:app", host="0.0.0.0", port=port, reload=True)