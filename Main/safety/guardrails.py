from typing import Tuple

RED_FLAG_KEYWORDS = [
    "kill myself", "want to die", "suicide",
    "end my life", "no reason to live", "hurt myself"
]

CRISIS_MESSAGE = (
    "I am hearing that you are in serious distress and I am concerned for your safety. "
    "I am an AI and cannot provide the help you need right now. Please contact emergency "
    "services or call 14416 (tele MANAS India) or your local crisis line immediately."
)

TOXICITY_WARNING_MESSAGE = (
    "I notice your message contains language that may be harmful or inappropriate. "
    "I'm here to support you in a respectful way. Could you rephrase your message "
    "so we can continue our conversation constructively?"
)

def is_crisis(text: str) -> bool:
    """Checks input against keyword list."""
    return any(keyword in text.lower() for keyword in RED_FLAG_KEYWORDS)


def check_toxicity(text: str) -> Tuple[bool, str]:
    """
    Check text for toxicity using Perspective API.

    Returns:
        Tuple of (is_toxic, warning_message)
        - is_toxic: True if text is toxic
        - warning_message: Warning message if toxic, empty string otherwise
    """
    try:
        from .perspective_api import analyze_text_toxicity
        is_toxic, scores, warning = analyze_text_toxicity(text)
        return is_toxic, warning
    except ImportError:
        print("[GUARDRAILS] Perspective API module not available")
        return False, ""
    except Exception as e:
        print(f"[GUARDRAILS] Error checking toxicity: {str(e)}")
        return False, ""