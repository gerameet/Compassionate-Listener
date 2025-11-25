# Perspective API Setup Guide

This system uses Google's Perspective API to detect toxic content in user inputs.

## Setup Instructions

### 1. Get a Perspective API Key

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project or select an existing one
3. Enable the **Perspective API**:
   - Navigate to "APIs & Services" > "Library"
   - Search for "Perspective API"
   - Click "Enable"
4. Create an API Key:
   - Go to "APIs & Services" > "Credentials"
   - Click "Create Credentials" > "API Key"
   - Copy the API key

### 2. Configure Environment Variables

Add the following to your `.env` file:

```bash
# Perspective API Configuration
PERSPECTIVE_API_KEY=your_api_key_here

# Optional: Adjust toxicity thresholds (0.0 to 1.0)
# Default: 0.8 (80% toxicity triggers warning)
TOXICITY_THRESHOLD=0.8

# Default: 0.7 (70% severe toxicity triggers warning)
SEVERE_TOXICITY_THRESHOLD=0.7
```

### 3. Install Dependencies

The required packages are already in `requirements.txt`:
- `google-api-python-client`
- `google-auth`

Install with:
```bash
pip install -r requirements.txt
```

## How It Works

1. **Input Detection**: Every user message is automatically checked for toxicity before processing
2. **Toxicity Analysis**: The API analyzes multiple attributes:
   - TOXICITY
   - PROFANITY
   - SEXUALLY_EXPLICIT
   - IDENTITY_ATTACK
   - INSULT
   - THREAT
   - SEVERE_TOXICITY

3. **Warning System**: If toxicity exceeds thresholds:
   - A warning is added to the system prompt
   - A warning message is prepended to the AI's response
   - The conversation continues (does not block the message)

## Configuration

### Thresholds

- **TOXICITY_THRESHOLD** (default: 0.8): General toxicity score threshold
- **SEVERE_TOXICITY_THRESHOLD** (default: 0.7): Severe toxicity threshold

If either threshold is exceeded, a warning is triggered.

### Fail-Safe Behavior

- If the API is unavailable or fails, the system **fails open** (allows the message through)
- This ensures the system remains functional even if the API is down
- Errors are logged but do not block user interactions

## Testing

To test the integration, try sending a message with toxic content. You should see:
1. A log message: `[TOXICITY_CHECK] Toxic content detected in user message`
2. A warning in the AI's response

## Troubleshooting

### API Key Not Working
- Verify the API key is correct in `.env`
- Check that Perspective API is enabled in Google Cloud Console
- Ensure billing is enabled (Perspective API requires a billing account)

### No Warnings Appearing
- Check that `PERSPECTIVE_API_KEY` is set in `.env`
- Verify the thresholds are appropriate (try lowering them for testing)
- Check console logs for error messages

### API Errors
- Check your Google Cloud quota/limits
- Verify network connectivity
- Check API key permissions

