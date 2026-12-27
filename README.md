# MY AI — Personal AI Assistant
### *Your AI. Your Voice. Your World.*

A full-stack, futuristic, **₹0 zero-budget** Personal AI Assistant featuring a customizable face avatar, dual-mode interface (**Split Deck** & **Live Humanoid Call Mode**), real-time audio-reactive waveform & lip-sync bar, dual-engine free voice synthesis, speech-to-text microphone input, SQLite conversation history, free live web search with citations, and automatic multi-provider free LLM failover.

---

## Architecture Overview

```text
MY_AI/
├── app.py                     # Production Flask entry point & REST API
├── requirements.txt           # Lightweight, deployment-safe dependencies
├── Procfile                   # Gunicorn start command (Render / Railway)
├── render.yaml                # One-click Render Blueprint (Free tier)
├── Dockerfile                 # Container build (Hugging Face Spaces / Docker)
├── .env.example               # Environment variables template (no secrets!)
├── .gitignore                 # Excludes .env, SQLite DB, and uploaded photos
├── config/
│   └── settings.py            # Environment config & safe provider metadata
├── database/
│   └── db.py                  # Thread-safe SQLite storage (conversations, messages, prefs)
├── backend/
│   ├── ai_service.py          # Provider-independent LLM layer (Gemini / Groq / OpenRouter)
│   ├── chat_service.py        # Context windowing, live web search, regenerate & rollback
│   ├── search_service.py      # Free DuckDuckGo (ddgs) + Wikipedia REST fallback
│   ├── voice_service.py       # Free neural TTS (edge-tts) + curated multi-accent catalog
│   └── avatar_service.py      # Secure image upload validation, EXIF strip & optimization
├── frontend/
│   ├── templates/index.html   # Futuristic Deck + Live Call UI & Settings Studio
│   └── static/
│       ├── css/styles.css     # Dark Holographic + Light Futuristic responsive system
│       ├── js/                # Modular markdown, avatar, voice, chat & app scripts
│       ├── images/            # Custom SVG brand logo & default humanoid avatar
│       └── uploads/           # Runtime custom avatar uploads (.gitkeep preserved)
└── tests/
    └── test_app.py            # Unit & API integration tests
```

---

## Zero-Budget (₹0) Free Services Verified

None of these services require a credit card or paid subscription. **None are unlimited** — quotas and terms apply:

| Layer | Free Service | Key / Card Needed? | Key Limitations |
| :--- | :--- | :--- | :--- |
| **AI Brain 1** | [Google Gemini API (AI Studio)](https://aistudio.google.com/app/apikey) | Free key, **no card** | Per-project RPM/RPD limits; free-tier prompts may be used by Google to improve models. |
| **AI Brain 2** | [Groq Cloud](https://console.groq.com/keys) | Free key, **no card** | Dynamic RPM/TPM/RPD caps per open model (`openai/gpt-oss-120b`, `openai/gpt-oss-20b`, etc.). |
| **AI Brain 3** | [OpenRouter (`:free`)](https://openrouter.ai/keys) | Free key, **no card** | Shared daily limit (~50 req/day without credits; 20 RPM); free model roster rotates (`openrouter/free` auto-routes). |
| **Live Search** | `ddgs` (DuckDuckGo) + Wikipedia REST API | **No key, no card** | Unofficial search endpoint; occasional rate-limiting (falls back to Wikipedia automatically). |
| **Neural TTS** | `edge-tts` (Microsoft Read Aloud) | **No key, no card** | Unofficial endpoint; some shared cloud IPs may face rate limits (auto-falls back to browser Web Speech API). |
| **Voice Cloning (Optional)** | Free Gradio / HF Space (`gradio_client` → `ResembleAI/Chatterbox-Multilingual-TTS` or `mrfakename/E2-F5-TTS`) | **No card** (optional free `HF_TOKEN`) | Shared ZeroGPU queues & daily quotas; sleeps/times out under load (auto-falls back to `edge-tts`). Consent required. |
| **Browser Voice** | Web Speech API (`SpeechRecognition` & `speechSynthesis`) | Built-in, **₹0** | Mic STT works best in Chrome/Edge; Firefox has limited SpeechRecognition support. |
| **Database** | SQLite (built into Python) | None | Local file; on Render's free tier, filesystem resets on redeploy (avatar backup also cached in browser `localStorage`). |

> **Auto-Failover:** Configure 2 or 3 free API keys at once in `.env` (or your host's Environment Variables panel). In **Auto Failover** mode, if one provider hits a 429 quota or outage, MY AI automatically switches to the next configured provider and notifies you.

---

## Free Hosting Comparison & Real Uptime Expectations

No free platform guarantees 24/7 uninterrupted uptime without cold starts. Here are the realistic ₹0 options:

| Platform | Best Setup | Free Tier Limits & Cold Starts |
| :--- | :--- | :--- |
| **Render (Recommended)** | Native Python (`render.yaml` included) | Spins down after **15 min idle** (~50–60s wake-up cold start); 512 MB RAM / 0.1 CPU; 750 free instance hours/month; ephemeral local disk on redeploy. |
| **Hugging Face Spaces** | Docker SDK (`Dockerfile` included) | Public repo/app by default; 2 vCPU / 16 GB RAM; sleeps after **48 hr inactivity**; cold start on next visit. |
| **PythonAnywhere** | WSGI Flask | Free outbound API calls are restricted to a **whitelist** (may block Groq/OpenRouter/edge-tts); requires periodic manual renewal. |

> **Why Render + `render.yaml` is recommended:** Supports Flask + Gunicorn cleanly, allows outbound HTTPS calls to Gemini, Groq, OpenRouter, DuckDuckGo, and edge-tts, and deploys directly from GitHub with zero credit card.

---

## Run Locally (Windows / macOS / Linux)

1. **Open a terminal in the project folder** (`MY_AI`).
2. **Create and activate a virtual environment:**
   - Windows PowerShell:
     ```powershell
     python -m venv .venv
     .\.venv\Scripts\Activate.ps1
     ```
   - macOS / Linux:
     ```bash
     python3 -m venv .venv
     source .venv/bin/activate
     ```
3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```
4. **Create `.env` from `.env.example`:**
   - Windows PowerShell: `Copy-Item .env.example .env`
   - macOS / Linux: `cp .env.example .env`
   - Edit `.env` and add **at least one** free API key (`GEMINI_API_KEY`, `GROQ_API_KEY`, or `OPENROUTER_API_KEY`).
5. **Run automated tests:**
   ```bash
   python -m unittest discover -s tests -v
   ```
6. **Start MY AI:**
   ```bash
   python app.py
   ```
   Open **http://localhost:5000** in Chrome or Edge (for best microphone + voice support).

---

## Deploy to GitHub & Render (Free Public URL)

### Step 1: Push to GitHub
```bash
git init
git add .
git commit -m "Initial MY AI personal assistant"
git branch -M main
git remote add origin https://github.com/<YOUR_USERNAME>/<YOUR_REPO>.git
git push -u origin main
```
*(Verify `.env` is NOT committed — `.gitignore` blocks it automatically.)*

### Step 2: Deploy on Render (Free Tier)
1. Sign up / log in at [https://render.com](https://render.com) using GitHub (no credit card required for free Web Services).
2. Click **New + → Blueprint** (or **New + → Web Service** and connect your repo).
3. If using **Web Service** manually:
   - **Runtime:** Python 3
   - **Build Command:** `pip install --upgrade pip && pip install -r requirements.txt`
   - **Start Command:** `gunicorn app:app --workers 1 --threads 8 --timeout 120 --bind 0.0.0.0:$PORT`
   - **Instance Type:** Free
4. Under **Environment Variables**, add:
   - `GEMINI_API_KEY` (and/or `GROQ_API_KEY`, `OPENROUTER_API_KEY`)
   - `SECRET_KEY` (click **Generate**)
   - `ENABLE_WEB_SEARCH=true`
   - `ENABLE_EDGE_TTS=true`
5. Click **Create Web Service** and wait for the build to complete.
6. Test your public URL:
   - Check `https://<your-app>.onrender.com/api/health` → should return `{"status": "ok", ...}`
   - Open `https://<your-app>.onrender.com` and run through the verification checklist below.

### Alternative: Deploy on Hugging Face Spaces (Docker)
1. Create a new Space at [https://huggingface.co/new-space](https://huggingface.co/new-space) with **SDK: Docker**.
2. Push this repository (the included `Dockerfile` binds to port `7860` automatically).
3. In **Settings → Variables and secrets**, add `GEMINI_API_KEY`, `GROQ_API_KEY`, `OPENROUTER_API_KEY`, and `SECRET_KEY` as **Secrets**.

---

## Security & Ethics Notes
- **API Keys:** Kept strictly server-side in environment variables. The frontend only receives boolean `configured: true/false` status.
- **Custom Avatar Identity:** Uploaded photos (PNG/JPG/WEBP/GIF, max 5 MB) are verified by magic bytes, stripped of EXIF metadata, resized safely, and stored under random UUID filenames. Uploaded photos are strictly visual avatars — MY AI never claims to be the real person shown in an image.
- **Voice Cloning Honesty:** Under the strict ₹0 budget, paid voice-cloning APIs are forbidden, and 512 MB free servers cannot run neural cloning models locally. MY AI includes 15 free neural voices (multiple genders, accents, styles) + all browser/OS voices + a consent-gated local voice reference recorder.
- **XSS Protection:** All chat messages and Markdown code blocks are HTML-escaped before rendering; only `http://` and `https://` links are permitted.

---

## End-to-End Verification Checklist
- [ ] Open MY AI (`/` loads cleanly, logo & default humanoid avatar appear)
- [ ] Upload a custom photo → preserves face, change photo, reset to default
- [ ] Toggle **Deck** ↔ **Live Call** modes
- [ ] Ask a text question (Python code + general knowledge + follow-up)
- [ ] Toggle **Web** search and verify live source citation chips appear
- [ ] Click microphone button, speak a question, receive spoken reply
- [ ] Open **Voice Studio**: switch male/female/accent voices, preview, adjust speed & pitch
- [ ] Test Mute/Unmute, CC toggle, and Stop Speaking button
- [ ] Refresh browser and verify conversation history & preferences persist
- [ ] Test API failure handling (e.g., invalid key or empty key shows clear message + Retry)
- [ ] Resize to mobile width and verify responsive layout + slide-out drawer
- [ ] Verify public deployed URL `/api/health` and live chat flow
