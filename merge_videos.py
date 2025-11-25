import os
import subprocess
import re

# --- CONFIGURATION ---
# Path where Manim saved the clips (based on your tree output)
CLIPS_DIR = os.path.join("esell", "backend", "video", "output", "videos", "1920p60")
OUTPUT_FILENAME = "final_mental_health_presentation.mp4"

def sort_key(filename):
    # Extract the number from "clip_12.mp4" to sort correctly (so clip_2 comes before clip_10)
    numbers = re.findall(r'\d+', filename)
    return int(numbers[0]) if numbers else 0

def merge_clips():
    if not os.path.exists(CLIPS_DIR):
        print(f"❌ Error: Directory not found: {CLIPS_DIR}")
        return

    # 1. Find all clip_X.mp4 files
    files = [f for f in os.listdir(CLIPS_DIR) if f.startswith("clip_") and f.endswith(".mp4")]
    
    if not files:
        print("❌ No clips found to merge.")
        return

    # 2. Sort them numerically (0, 1, 2 ... 10, 11)
    files.sort(key=sort_key)
    print(f"found {len(files)} clips: {files}")

    # 3. Create a temporary text file for FFmpeg
    # format: file 'path/to/clip_0.mp4'
    list_path = "clips_list.txt"
    with open(list_path, "w") as f:
        for filename in files:
            # Absolute path is safest for ffmpeg
            abs_path = os.path.abspath(os.path.join(CLIPS_DIR, filename))
            f.write(f"file '{abs_path}'\n")

    # 4. Run FFmpeg to concat
    output_path = os.path.abspath(OUTPUT_FILENAME)
    print(f"\n🎥 Merging into: {output_path} ...")
    
    # FFmpeg command: concat without re-encoding (fast)
    cmd = [
        "ffmpeg",
        "-f", "concat",
        "-safe", "0",
        "-i", list_path,
        "-c", "copy",
        "-y", # Overwrite if exists
        output_path
    ]
    
    try:
        subprocess.run(cmd, check=True)
        print("\n✅ SUCCESS! Final video created:")
        print(f"   👉 {output_path}")
    except subprocess.CalledProcessError as e:
        print(f"\n❌ FFmpeg failed. Ensure ffmpeg is installed (Manim requires it). Error: {e}")
    except FileNotFoundError:
         print("\n❌ FFmpeg not found. Please install FFmpeg to merge videos.")
    finally:
        # Cleanup
        if os.path.exists(list_path):
            os.remove(list_path)

if __name__ == "__main__":
    merge_clips()