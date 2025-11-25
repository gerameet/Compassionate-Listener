"""
Perspective API integration for toxicity detection.
Uses Google's Perspective API to analyze text for toxic content.
Uses service account credentials from gcp-service-key.json
"""

import os
from typing import Dict, Optional, Tuple
from google.oauth2 import service_account
from googleapiclient.discovery import build
from dotenv import load_dotenv

load_dotenv()

# Configuration
# Path to service account key file (in the same directory as this file)
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
SERVICE_ACCOUNT_FILE = os.path.join(CURRENT_DIR, "gcp-service-key.json")

TOXICITY_THRESHOLD = float(os.getenv("TOXICITY_THRESHOLD", "0.8"))  # Default: 0.8 (80%)
SEVERE_TOXICITY_THRESHOLD = float(os.getenv("SEVERE_TOXICITY_THRESHOLD", "0.7"))  # Default: 0.7 (70%)

# Cache for the client (singleton pattern)
_client = None

def get_perspective_client(service_account_file: Optional[str] = None) -> Optional[object]:
    """
    Build and return the Perspective API client using service account credentials.
    Uses singleton pattern to avoid recreating the client.

    Args:
        service_account_file: Optional path to service account JSON file.
                             Defaults to gcp-service-key.json in the safety directory.
    """
    global _client

    if _client is not None:
        return _client

    service_account_path = service_account_file or SERVICE_ACCOUNT_FILE

    if not os.path.exists(service_account_path):
        print(f"[PERSPECTIVE_API] Warning: Service account file not found at {service_account_path}")
        return None

    try:
        # Load service account credentials
        credentials = service_account.Credentials.from_service_account_file(
            service_account_path
        )

        # Build the Perspective API client
        _client = build(
            "commentanalyzer",
            "v1alpha1",
            credentials=credentials,
            discoveryServiceUrl="https://commentanalyzer.googleapis.com/$discovery/rest?version=v1alpha1",
            static_discovery=False,
        )
        print("[PERSPECTIVE_API] Client initialized successfully with service account")
        return _client
    except Exception as e:
        print(f"[PERSPECTIVE_API] Error initializing client: {str(e)}")
        import traceback
        traceback.print_exc()
        return None


def analyze_text_toxicity(
    text: str,
    client: Optional[object] = None,
    threshold: Optional[float] = None
) -> Tuple[bool, Dict[str, float], str]:
    """
    Analyze text using Perspective API for toxicity.

    Args:
        text: The text to analyze
        client: Optional Perspective API client (will create if not provided)
        threshold: Optional custom toxicity threshold

    Returns:
        Tuple of (is_toxic, scores_dict, warning_message)
        - is_toxic: True if text exceeds toxicity thresholds
        - scores_dict: Dictionary of all attribute scores
        - warning_message: Warning message if toxic, empty string otherwise
    """
    if not text or not text.strip():
        return False, {}, ""

    # Get client
    client = client or get_perspective_client()
    if client is None:
        # If API is not available, return non-toxic (fail open)
        print("[PERSPECTIVE_API] Client not available, skipping toxicity check")
        return False, {}, ""

    threshold = threshold or TOXICITY_THRESHOLD

    try:
        analyze_request = {
            "comment": {"text": text},
            "requestedAttributes": {
                "TOXICITY": {},
                "PROFANITY": {},
                "SEXUALLY_EXPLICIT": {},
                "IDENTITY_ATTACK": {},
                "INSULT": {},
                "THREAT": {},
                "FLIRTATION": {},
                "SEVERE_TOXICITY": {},
            },
        }

        response = client.comments().analyze(body=analyze_request).execute()

        # Extract scores - match template format
        scores = {}
        for key in response.get('attributeScores', {}):
            scores[key.lower()] = response['attributeScores'][key]["summaryScore"]["value"]

        # Check if text is toxic
        toxicity_score = scores.get('toxicity', 0.0)
        severe_toxicity_score = scores.get('severe_toxicity', 0.0)

        is_toxic = (
            toxicity_score >= threshold or
            severe_toxicity_score >= SEVERE_TOXICITY_THRESHOLD
        )

        # Generate warning message if toxic
        warning_message = ""
        if is_toxic:
            highest_attr = max(
                [(k, v) for k, v in scores.items() if k != 'toxicity' and k != 'severe_toxicity'],
                key=lambda x: x[1],
                default=("toxicity", toxicity_score)
            )

            warning_message = (
                f"I notice your message contains language that may be harmful or inappropriate. "
                f"I'm here to support you in a respectful way. Could you rephrase your message "
                f"so we can continue our conversation constructively?"
            )

            print(f"[PERSPECTIVE_API] Toxic content detected - Toxicity: {toxicity_score:.2f}, "
                  f"Severe: {severe_toxicity_score:.2f}, Highest attribute: {highest_attr[0]} ({highest_attr[1]:.2f})")

        return is_toxic, scores, warning_message

    except Exception as e:
        print(f"[PERSPECTIVE_API] Error analyzing text: {str(e)}")
        # Fail open - if API fails, don't block the message
        return False, {}, ""


def is_extremely_toxic(text: str, client: Optional[object] = None) -> bool:
    """
    Simple check if text is extremely toxic.
    Returns True if toxicity exceeds threshold.
    """
    is_toxic, _, _ = analyze_text_toxicity(text, client)
    return is_toxic

