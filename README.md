<div align="center">

# 🤗 Compassionate Listener AI

### Agentic Mental Health Support System with Long-Term Memory & CBT Framework

[![Python](https://img.shields.io/badge/Python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![LangChain](https://img.shields.io/badge/LangChain-Enabled-green.svg)](https://langchain.com/)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

</div>

---

> **⚠️ Important Notice**  
> This is an AI-driven support tool designed for educational and supportive purposes. It is **not a replacement** for professional medical advice, diagnosis, or treatment. In a crisis, always contact emergency services.

---

## 📖 Overview

**Compassionate Listener AI** is an advanced agentic system designed to provide mental health support using **Cognitive Behavioral Therapy (CBT)** principles. It implements a **LangGraph-based agentic state machine**, **long-term memory**, **hybrid RAG retrieval**, and **deterministic safety guardrails**.

The system acts as a proactive companion, maintaining persistent psychological summaries ("**User Essence**") to support personalized interactions while guiding users through a structured **5-step CBT flow**.

---

## ✨ Key Features

<table>
<tr>
<td width="50%">

### 🧠 Agentic Workflow
Powered by **LangGraph** to orchestrate workflows, manage state transitions, and autonomously execute tools.

### 🗣️ 5-Step CBT Framework
1. **Situation** - Identify the context
2. **Affect Labeling** - Name the emotions
3. **Context** - Explore the background
4. **Cognitive Exploration** - Examine thought patterns
5. **Suggestions** - Provide actionable guidance

### 💾 Long-Term Memory ("User Essence")
A recursive summarization engine that updates user psychology profiles based on recurring patterns rather than raw conversation logs.

</td>
<td width="50%">

### 📚 Hybrid RAG Pipeline
- ✅ FAISS dense vector search
- ✅ BM25 sparse keyword search
- ✅ Cross-Encoder reranking

Delivers precise therapeutic guidance and resources.

### 🛡️ Robust Safety Layer
- 🚨 Zero-latency keyword crisis detection
- 🔒 Perspective API toxicity filtering

### 🛠️ Multi-Modal Tools
- 📄 PDF Worksheets (Thought Records)
- 🎵 Audio Response (Kokoro TTS)
- 🏥 Treatment Finder (SAMHSA API)
- 🎬 Video Generation (Manim)
- 📧 Email Support (SMTP)

</td>
</tr>
</table>

---

## 🏗️ System Architecture

```mermaid
graph LR
    A[User Input] --> B[Safety Router]
    B --> C[LLM Decision Layer]
    C --> D[Direct Response]
    C --> E[Tool Execution]
    E --> F[RAG/Worksheets/TTS]
    F --> G[Response Generation]
    D --> G
    G --> H[Memory Update]
    H --> I[User Output]
```

### 🔄 The Agentic Loop

| Component | Function |
|-----------|----------|
| **State Management** | Holds conversation history, user profile, memory, and context |
| **Safety Router** | Crisis keyword detection before any LLM inference |
| **LLM Decision Layer** | Gemini 2.5 Flash chooses between direct response or invoking tools |
| **Tool Execution** | RAG, worksheets, TTS, email, and more |
| **Memory Persistence** | Stores session state in SQLite and updates long-term JSON profile |

---

## 🛠️ Tech Stack

| Category | Technologies |
|----------|-------------|
| **Core Frameworks** | Python 3.10+, LangChain, LangGraph |
| **LLM** | Google Gemini 2.5 Flash |
| **Backend** | FastAPI, SQLite |
| **Frontend** | Streamlit |
| **Vector Store** | FAISS + BM25 |
| **Tools** | ReportLab, Kokoro TTS, Manim, SMTP |

---

## 📂 Project Structure

```
Main/
├── 📊 graph/                  # LangGraph logic
│   ├── builder.py          # Graph construction & routing
│   ├── state.py            # AgentState definition
│   └── prompts.py          # System prompts & CBT definitions
│
├── 🔧 tools/                  # Agent capabilities
│   ├── rag.py              # Hybrid search (FAISS + BM25)
│   ├── worksheet.py        # PDF generation
│   ├── tts.py              # Audio synthesis
│   ├── video_gen.py        # Video creation pipeline
│   ├── email.py            # SMTP emailer
│   └── treatment_finder.py # SAMHSA API integration
│
├── 🛡️ safety/                 # Guardrails
│   ├── guardrails.py       # Keyword crisis detection
│   └── perspective_api.py  # Toxicity detection
│
├── 🚀 server.py               # FastAPI backend
├── 💻 frontend.py             # Streamlit UI
├── 🧠 profile_manager.py      # Long-term memory engine
├── 🎯 main.py                 # CLI Chat entry point
└── 📋 requirements.txt        # Dependencies
```

---

## 🚀 Getting Started

### Prerequisites
- Python 3.10+
- Google Cloud API Keys (Gemini + Perspective API)
- SMTP credentials

### Installation

**1. Clone the repository**
```bash
git clone https://github.com/yourusername/compassionate-listener.git
cd compassionate-listener
```

**2. Install dependencies**
```bash
pip install -r requirements.txt
```

**3. Create `.env` file**
```bash
GOOGLE_API_KEY=your_gemini_key
PERSPECTIVE_API_KEY=your_perspective_key
EMAIL_SENDER=your_email@gmail.com
EMAIL_PASSWORD=your_app_password
```

---

## ▶️ Running the Application

### Option 1: Web Interface (Recommended)

**Start the FastAPI backend**
```bash
python server.py
```
🌐 Runs at: `http://localhost:8001`

**Start the Streamlit frontend**
```bash
streamlit run frontend.py
```
🖥️ Interface at: `http://localhost:8501`

### Option 2: CLI Mode
```bash
python main.py
```

---

## 🔒 Safety & Ethics

- **Crisis Detection:** Immediate escalation and crisis response when terms like "suicide" or "hurt myself" appear.
- **Toxicity Filtering:** Perspective API monitors harmful or abusive inputs.
- **Data Privacy:** Stores only distilled psychological summaries, not raw sensitive conversations.

---

<div align="center">

**Made with ❤️ for mental health support**

</div>
