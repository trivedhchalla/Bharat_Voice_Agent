# 🎙️ Bharat Voice Agent

**Bharat Voice Agent** is an AI-powered voice assistant designed to bridge the digital divide for rural India. Built specifically for government scheme discovery and application drafting, this project enables citizens to verbally interact in multiple Indian languages to discover their eligibility, check requirements, and auto-fill complex forms without needing to navigate digital portals manually.

---

## 🌟 Key Features

1. **Multilingual Voice Interaction**: 
   - Uses **Sarvam AI** for high-accuracy Speech-to-Text (STT) and Text-to-Speech (TTS) in regional Indian languages (Hindi, Telugu, Tamil, Bengali, etc.).
   - Communicates conversationally with users to extract details like name, age, income, and caste.

2. **Automated Profile Extraction (Gemini LLM)**: 
   - Dynamically parses the user's conversational transcript using **Google Gemini**.
   - Identifies entities and builds a persistent user profile in **MongoDB**.
   - Analyzes uploaded documents (e.g., Aadhaar Card) via Gemini to auto-extract missing profile information.

3. **Intelligent Scheme Discovery (RAG)**: 
   - Scrapes real-time government schemes using **BeautifulSoup**.
   - Embeds scheme criteria using **Groq** and searches for eligible schemes based on the user's profile.
   - Matches the citizen to the most relevant schemes (e.g., PM-Kisan, Scholarships).

4. **Automated Form Filling (Selenium)**: 
   - Seamlessly transitions from voice-assistance to automated action. 
   - Uses **Selenium** to automatically navigate to the official portal, enter the extracted details, and draft the application for the user.
   - Employs **n8n** webhooks for extended workflow automation and event dispatching.

---

## 🏗️ Architecture Stack

### Backend
- **Framework:** FastAPI (Python)
- **Database:** MongoDB (Motor Async Driver)
- **AI / LLMs:** Google Gemini (Profile Extraction & Translation), Groq (Embeddings & RAG)
- **Voice APIs:** Sarvam AI (STT / TTS)
- **Automation:** Selenium WebDriver, n8n (Webhooks)
- **Scraper:** BeautifulSoup & HTTPX

### Frontend
- **Framework:** Next.js (React)
- **Styling:** Tailwind CSS
- **State Management:** Zustand
- **Audio Processing:** Web Audio API (MediaRecorder)

---

## 🚀 Getting Started

### Prerequisites
- Python 3.10+
- Node.js 18+
- MongoDB Instance (Local or Atlas URI)
- API Keys: `SARVAM_API_KEY`, `GEMINI_API_KEY`, `GROQ_API_KEY`

### 1. Backend Setup

```bash
cd backend
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt

# Create .env file based on the required API keys
echo "MONGO_URI=mongodb://localhost:27017" > .env
echo "SARVAM_API_KEY=your_key" >> .env
echo "GEMINI_API_KEY=your_key" >> .env
echo "GROQ_API_KEY=your_key" >> .env

# Run the FastAPI server
uvicorn main:app --reload
```

### 2. Frontend Setup

```bash
cd frontend
npm install

# Run the Next.js app
npm run dev
```

Visit `http://localhost:3000` to interact with the Bharat Voice Agent!

---

## 💡 How It Works

1. **Speak:** User clicks the microphone and speaks in Hindi/Telugu (e.g., "My name is Trivedi, I am an 18-year-old student...").
2. **Process:** Sarvam transcribes the audio. Gemini extracts "Name: Trivedi, Age: 18, Occupation: Student".
3. **Discover:** The RAG system queries the database and suggests schemes the user is eligible for.
4. **Draft & Apply:** User confirms the scheme. Selenium launches the actual portal, navigates the forms, and autofills the user's data.

---

## 🛠️ Built For Hackathons
This project was built to address the **Digital Inclusion** theme, showcasing how Generative AI, Voice Tech, and Web Automation can completely remove the friction of digital literacy barriers for citizens in rural India.
