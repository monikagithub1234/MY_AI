# 🤖 MY AI — Personal AI Assistant

### Your AI. Your Voice. Your World.

<p align="center">
  <strong>A Personal AI Assistant with a Customizable Humanoid Avatar, Voice Interaction, Live Web Search, and Multi-Provider AI Intelligence.</strong>
</p>

<p align="center">
  <a href="https://my-ai-vcji.onrender.com/"><strong>🌐 LIVE DEMO</strong></a>
  &nbsp; | &nbsp;
  <a href="https://github.com/monikagithub1234/MY_AI">GitHub</a>
  &nbsp; | &nbsp;
  <a href="https://linkedin.com/in/monika-priya-nagam">LinkedIn</a>
</p>

---

## ✨ Overview

**MY AI** is a full-stack personal AI assistant designed to provide a natural, interactive, and personalized AI experience.

It combines intelligent conversations, voice communication, a customizable humanoid avatar, live web research, and multiple AI providers into one application.

Built using Python and Flask, MY AI offers a futuristic interface with two interaction modes: **Split Deck** and **Live Humanoid Call Mode**.

The project is designed around a ₹0-budget approach using free services and APIs, subject to their respective usage limits.

## 🚀 Live Application

**Try MY AI here:**

🌐 https://my-ai-vcji.onrender.com/

*Note: The free hosting tier may take some time to wake up after inactivity.*

---

## 🌟 Key Features

### 🤖 Personal AI Assistant
- Intelligent AI-powered conversations.
- Multiple AI provider support.
- Automatic provider failover.
- Conversation history and context management.

### 🎙️ Voice Interaction
- Microphone-based speech input.
- AI-generated spoken responses.
- Multiple neural voice options.
- Voice selection, speed and pitch controls.
- Browser-based speech recognition and synthesis.

### 👩 Avatar Studio
- Customizable humanoid avatar.
- Upload and change profile images.
- Reset to the default avatar.
- Secure image validation and optimization.

### 🧠 AI Brain
- Gemini API integration.
- Groq integration.
- OpenRouter integration.
- Automatic switching between configured providers.

### 🌐 Live Web Research
- DuckDuckGo search integration.
- Wikipedia REST API fallback.
- Source citations in responses.

### 💻 Code & Debugging
- Programming assistance.
- Code generation.
- Code explanations.
- Debugging support.

### 🎨 Futuristic Interface
- Split Deck interface.
- Live Humanoid Call Mode.
- Dark Holographic theme.
- Light Futuristic theme.
- Responsive layout.

### 💾 Conversation Management
- SQLite-based conversation storage.
- Persistent conversation history.
- Regenerate and rollback support.
- User preference storage.

---

## 🛠️ Technology Stack

| Category | Technologies |
|---|---|
| Backend | Python, Flask |
| Frontend | HTML, CSS, JavaScript |
| Database | SQLite |
| AI Providers | Google Gemini, Groq, OpenRouter |
| Voice | Edge TTS, Web Speech API |
| Speech Input | Browser SpeechRecognition |
| Web Search | DuckDuckGo, Wikipedia API |
| Image Processing | Pillow |
| Deployment | Render, Gunicorn |
| Testing | Python unittest |

---

## 🏗️ Project Architecture

```text
MY_AI/
│
├── app.py
├── requirements.txt
├── Procfile
├── render.yaml
├── Dockerfile
├── .env.example
├── .gitignore
│
├── config/
│   └── settings.py
│
├── database/
│   └── db.py
│
├── backend/
│   ├── ai_service.py
│   ├── chat_service.py
│   ├── search_service.py
│   ├── voice_service.py
│   └── avatar_service.py
│
├── frontend/
│   ├── templates/
│   │   └── index.html
│   │
│   └── static/
│       ├── css/
│       │   └── styles.css
│       ├── js/
│       ├── images/
│       └── uploads/
│
└── tests/
    └── test_app.py
```

---

## 🔑 AI Providers & Free Services

MY AI integrates multiple free-tier services to provide AI intelligence and voice functionality.

| Service | Purpose |
|---|---|
| Google Gemini | AI conversations |
| Groq | Alternative AI provider |
| OpenRouter | Additional AI provider |
| DuckDuckGo | Live web search |
| Wikipedia API | Search fallback |
| Edge TTS | Neural voice synthesis |
| Web Speech API | Browser voice support |
| SQLite | Conversation storage |

**Automatic AI Failover:** When a configured provider encounters a quota limit or outage, MY AI can switch to another configured provider.

*All external services are subject to their own free-tier quotas, availability, and terms.*

---

## 💻 Installation & Setup

### 1. Clone the Repository

```bash
git clone https://github.com/monikagithub1234/MY_AI.git
cd MY_AI
```

### 2. Create a Virtual Environment

**Windows:**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

**macOS / Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Create a `.env` file from `.env.example`.

**Windows:**

```powershell
Copy-Item .env.example .env
```

Add at least one AI provider API key:

```env
GEMINI_API_KEY=your_gemini_api_key
GROQ_API_KEY=your_groq_api_key
OPENROUTER_API_KEY=your_openrouter_api_key
SECRET_KEY=your_secret_key
ENABLE_WEB_SEARCH=true
ENABLE_EDGE_TTS=true
```

Use only the API keys you have configured. Never commit your `.env` file.

### 5. Run Tests

```bash
python -m unittest discover -s tests -v
```

### 6. Start the Application

```bash
python app.py
```

Open your browser:

```text
http://localhost:5000
```

**Recommended browsers:** Google Chrome and Microsoft Edge for microphone and voice functionality.

---

## ☁️ Deployment

MY AI is deployed using **Render**.

Deployment configuration is included through:

- `render.yaml`
- `Procfile`
- `requirements.txt`

### Live Deployment

https://my-ai-vcji.onrender.com/

The application can also be configured for Docker-based deployment on Hugging Face Spaces.

---
### Screenshots & Interface Preview section
<img width="1920" height="956" alt="image" src="https://github.com/user-attachments/assets/1ea2b981-ea58-45bb-97f1-b25ed74a1051" />
<img width="1920" height="934" alt="{84FA574C-5429-4F19-B21F-C2230E2467C3}" src="https://github.com/user-attachments/assets/63ed846a-bb6a-4e68-84e5-28c6ad463e48" />
<img width="1920" height="953" alt="{A0156A9E-588C-4CF2-9A10-029EF5ECCC4F}" src="https://github.com/user-attachments/assets/04bc38da-2347-49d0-8f6f-b8fb36871612" />
<img width="1098" height="821" alt="{F6DCB2A0-5824-40D8-B160-D4D4661ABB75}" src="https://github.com/user-attachments/assets/8e8ea09c-a881-46f6-b1b5-e4d086275041" />
<img width="1920" height="926" alt="{992966F2-2CB7-4CCE-974D-50439E7FDCA3}" src="https://github.com/user-attachments/assets/13d17783-d221-4d18-a902-9ea260132dd7" />
<img width="1920" height="913" alt="{1B61692F-2B54-47ED-B434-34CF759AF0C4}" src="https://github.com/user-attachments/assets/69ee1c0a-1580-42e8-a87d-a70c267e7946" />

## 🔒 Security & Privacy

- API keys are stored in server-side environment variables.
- Uploaded images undergo file validation and optimization.
- EXIF metadata is removed from uploaded images.
- Random UUID filenames are used for uploaded avatars.
- Chat content is HTML-escaped before rendering.
- Only HTTP and HTTPS links are permitted.
- Voice cloning features require consent.

---

## 🧪 Testing

The project includes automated unit and API integration tests using Python's `unittest` framework.

Run the test suite:

```bash
python -m unittest discover -s tests -v
```

---

## 📌 Important Notes

- Free AI providers have request and usage limits.
- Render's free hosting may experience cold starts.
- Local SQLite storage on free Render instances is not persistent across certain redeployments.
- Voice and microphone functionality depend on browser support and permissions.
- External APIs may occasionally be unavailable.

---

## 👩‍💻 Developed By

**Nagam Monika Priya**

B.Tech — Computer Science and Engineering (AI & ML)

<p>
  🌐 Portfolio: <a href="https://portfoliolive-rosy.vercel.app/">Visit Portfolio</a><br>
  💻 GitHub: <a href="https://github.com/monikagithub1234">GitHub Profile</a><br>
  💼 LinkedIn: <a href="https://linkedin.com/in/monika-priya-nagam">LinkedIn Profile</a>
</p>

---

<p align="center">
  <strong>MY AI — Your AI. Your Voice. Your World. 🤖</strong>
  <br>
  Built with ❤️ using Python, Flask, and AI.
</p>
