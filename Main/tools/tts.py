"""
Text-to-Speech tool using Kokoro TTS model.
Converts text responses to audio for users who want to hear the response.
"""

import os
from langchain_core.tools import tool
from kokoro import KPipeline
import soundfile as sf

# Initialize pipeline once (singleton pattern)
_pipeline = None

def get_tts_pipeline():
    """Get or create the Kokoro TTS pipeline (singleton)."""
    global _pipeline
    if _pipeline is None:
        try:
            _pipeline = KPipeline(lang_code='a')  # 'a' for auto-detect language
            print("[TTS] Kokoro pipeline initialized successfully")
        except Exception as e:
            print(f"[TTS] Error initializing pipeline: {str(e)}")
            return None
    return _pipeline

@tool
def generate_audio_response(text: str, voice: str = "af_heart") -> str:
    """
    Converts text to speech audio using Kokoro TTS model.
    Use this tool when the user asks to hear the response in audio/voice format.
    Triggers: "I want to hear a real voice", "can you speak that", "read it to me", "audio version", "voice output", etc.
    Saves the audio as temp.wav in the project root.

    Args:
        text: The text response to convert to speech (usually the agent's response text)
        voice: Voice to use (default: "af_heart"). Other options: "af_bella", "af_sarah", "af_sky", etc.

    Returns:
        Path to the generated audio file (temp.wav) or error message
    """
    if not text or not text.strip():
        return "Error: No text provided for audio generation."

    # Clean text - remove markdown formatting and special characters that might break TTS
    import re
    # Remove markdown links, bold, etc.
    text = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', text)  # Remove markdown links
    text = re.sub(r'\*\*([^\*]+)\*\*', r'\1', text)  # Remove bold
    text = re.sub(r'\*([^\*]+)\*', r'\1', text)  # Remove italic
    text = re.sub(r'<[^>]+>', '', text)  # Remove HTML tags
    text = text.strip()

    if not text:
        return "Error: Text is empty after cleaning."

    pipeline = get_tts_pipeline()
    if pipeline is None:
        return "Error: TTS pipeline not available. Please check Kokoro installation."

    try:
        # Get project root directory (parent of tools directory)
        current_dir = os.path.dirname(os.path.abspath(__file__))
        project_root = os.path.dirname(current_dir)
        output_path = os.path.join(project_root, "temp.wav")

        # Delete any existing temp.wav file before generating new audio
        # This ensures old audio files don't persist across requests
        if os.path.exists(output_path):
            try:
                os.remove(output_path)
                print(f"[TTS] Deleted existing temp.wav before generating new audio")
            except Exception as e:
                print(f"[TTS] Warning: Could not delete existing temp.wav: {e}")

        print(f"[TTS] Generating audio for text (length: {len(text)} chars)")
        print(f"[TTS] Using voice: {voice}")

        # Generate audio
        generator = pipeline(text, voice=voice)
        audio_data = None

        # Collect all audio chunks
        audio_chunks = []
        for i, (gs, ps, audio) in enumerate(generator):
            print(f"[TTS] Generated chunk {i}: {gs} -> {ps}")
            audio_chunks.append(audio)

        # Concatenate all chunks if multiple
        if audio_chunks:
            try:
                import numpy as np
                # Convert to numpy array if needed
                if len(audio_chunks) == 1:
                    audio_data = audio_chunks[0]
                else:
                    audio_data = np.concatenate(audio_chunks)
            except ImportError:
                # Fallback if numpy not available - use first chunk
                audio_data = audio_chunks[0] if audio_chunks else None
        else:
            return "Error: No audio generated."

        if audio_data is None:
            return "Error: Failed to process audio data."

        # Save audio file
        sf.write(output_path, audio_data, 24000)
        print(f"[TTS] Audio saved to: {output_path}")

        return f"Audio generated successfully. File saved at: {output_path}"

    except Exception as e:
        error_msg = f"Error generating audio: {str(e)}"
        print(f"[TTS] {error_msg}")
        import traceback
        traceback.print_exc()
        return error_msg

