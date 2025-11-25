import os
import sys
import json
import re
import subprocess
import traceback
from contextlib import contextmanager
from langchain_core.tools import tool
from .rag import rag_knowledge  # Importing your existing RAG tool

# --- PATH CONFIGURATION ---
# We calculate paths relative to this file (LMA/tools/video_gen.py)
# to ensure it works regardless of where you run the agent from.
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
LMA_ROOT = os.path.dirname(CURRENT_DIR)  # Go up one level
PROJECT_ROOT = os.path.dirname(LMA_ROOT) # Go up to 'combined_with_esell'

# Path to the external Esell project
ESELL_BACKEND = os.path.join(PROJECT_ROOT, "esell", "backend")
ESELL_VIDEO_DIR = os.path.join(ESELL_BACKEND, "video")
TEMPLATE_MAP_PATH = os.path.join(ESELL_VIDEO_DIR, "prompts", "template_map.json")

@contextmanager
def change_dir(destination):
    """Context manager to safely switch directories for external tool execution."""
    cwd = os.getcwd()
    abs_dest = os.path.abspath(destination)
    try:
        if not os.path.exists(abs_dest):
            raise FileNotFoundError(f"Directory not found: {abs_dest}")
        
        os.chdir(abs_dest)
        # Add to sys.path so imports inside that directory work
        if abs_dest not in sys.path:
            sys.path.insert(0, abs_dest)
        yield
    finally:
        # Cleanup
        if abs_dest in sys.path:
            sys.path.remove(abs_dest)
        os.chdir(cwd)

def clean_and_transform_llm_output():
    """Reads raw AI output, cleans Markdown, and maps IDs to Template Names."""
    ai_output_path = os.path.join(ESELL_VIDEO_DIR, "temp_files", "ai_output.json")
    clean_output_path = os.path.join(ESELL_VIDEO_DIR, "temp_files", "output_scenes.json")
    
    # Load Template Map (ID -> Name)
    template_map = {}
    if os.path.exists(TEMPLATE_MAP_PATH):
        with open(TEMPLATE_MAP_PATH, 'r') as f:
            template_map = json.load(f)

    if not os.path.exists(ai_output_path):
        return False

    try:
        with open(ai_output_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        raw_string = data.get("prompt", "")
        # Remove Markdown code blocks
        clean_string = re.sub(r'^```json\s*', '', raw_string)
        clean_string = re.sub(r'\s*```$', '', clean_string)
        
        scenes_list = json.loads(clean_string)
        
        transformed_scenes = []
        for scene in scenes_list:
            new_scene = scene.copy()
            
            # 1. Map ID to Template Name
            t_id = str(scene.get("template_id", ""))
            new_scene["template"] = template_map.get(t_id, "standardcontent_scene")
            
            # 2. Move content to params
            if "content" in scene:
                new_scene["params"] = scene["content"]
            
            transformed_scenes.append(new_scene)
        
        with open(clean_output_path, 'w', encoding='utf-8') as f:
            json.dump(transformed_scenes, f, indent=2)
        return True

    except Exception as e:
        print(f"Transformation Error: {e}")
        return False

def merge_clips_ffmpeg(clips_dir, output_filename):
    """Merges generated clips into one video using FFmpeg."""
    files = [f for f in os.listdir(clips_dir) if f.startswith("clip_") and f.endswith(".mp4")]
    if not files:
        return None

    # Sort numerically (clip_1, clip_2, ... clip_10)
    files.sort(key=lambda x: int(re.findall(r'\d+', x)[0]) if re.findall(r'\d+', x) else 0)

    list_path = os.path.join(clips_dir, "clips_list.txt")
    with open(list_path, "w") as f:
        for filename in files:
            abs_path = os.path.join(clips_dir, filename)
            f.write(f"file '{abs_path}'\n")

    output_path = os.path.join(LMA_ROOT, output_filename) # Save final video in LMA root
    
    cmd = [
        "ffmpeg", "-f", "concat", "-safe", "0",
        "-i", list_path, "-c", "copy", "-y", output_path
    ]
    
    try:
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return output_path
    except Exception:
        return None

@tool
def generate_mental_health_video(topic: str) -> str:
    """
    Generates an educational video on a mental health topic.
    
    Args:
        topic: The subject to create a video about (e.g. "CBT for Anxiety", "Stress Management").
        
    Returns:
        str: The file path to the generated video file.
    """
    if "GOOGLE_API_KEY" not in os.environ:
        return "Error: GOOGLE_API_KEY environment variable is not set."

    # 1. RAG Retrieval
    print(f"🎥 Tool: Retrieving knowledge for '{topic}'...")
    try:
        rag_content = rag_knowledge.invoke(topic)
        if "No relevant documents" in rag_content:
            return "Could not find enough information in the knowledge base to generate a video."
    except Exception as e:
        return f"Error during RAG retrieval: {e}"

    # 2. Format for Esell
    chunks = []
    segments = rag_content.split('\n\n')
    for i, segment in enumerate(segments):
        if not segment.strip(): continue
        clean_text = segment.replace("Source:", "").strip()
        chunks.append({"id": i, "text": clean_text, "page_number": 1, "bbox": []})
    
    json_data = {"chunks": chunks}

    # 3. Setup Esell Inputs
    try:
        os.makedirs(os.path.join(ESELL_VIDEO_DIR, "input"), exist_ok=True)
        os.makedirs(os.path.join(ESELL_VIDEO_DIR, "temp_files"), exist_ok=True)
        
        with open(os.path.join(ESELL_VIDEO_DIR, "input", "chunks.json"), "w") as f:
            json.dump(json_data, f, indent=2)
    except Exception as e:
        return f"Error setting up video workspace: {e}"

    # 4. Run Video Generation Pipeline
    print("🎥 Tool: Generating script and rendering scenes...")
    
    # A. Run LLM Script Writer
    with change_dir(ESELL_VIDEO_DIR):
        try:
            from core import run_llm
            run_llm.main()
        except Exception as e:
            return f"Error generating video script: {e}"

    # B. Fix Data Format
    if not clean_and_transform_llm_output():
        return "Error: Failed to process the AI script output."

    # C. Render Scenes (Manim)
    with change_dir(ESELL_VIDEO_DIR):
        try:
            from core import renderer
            # This generates clips in esell/backend/video/output/videos/1920p60/
            renderer.render_templates(os.path.join("temp_files", "output_scenes.json"))
        except Exception as e:
            return f"Error rendering video scenes: {e}"

    # 5. Merge Clips
    print("🎥 Tool: Merging clips...")
    clips_dir = os.path.join(ESELL_VIDEO_DIR, "output", "videos", "1920p60")
    sanitized_topic = "".join(c for c in topic if c.isalnum() or c in (' ','_')).rstrip().replace(" ", "_")
    final_filename = f"video_{sanitized_topic}.mp4"
    
    final_path = merge_clips_ffmpeg(clips_dir, final_filename)
    
    if final_path and os.path.exists(final_path):
        return f"Video generated successfully: {final_path}"
    else:
        return "Video generation finished, but merging failed. Check Esell output folder."