# 🦷 Dental Diagnostic AI Assistant — Telegram Bot

A **production-ready AI-powered dental diagnostic assistant** delivered via Telegram.  
Dentists describe patient symptoms, upload radiographs, and receive structured provisional  
diagnoses, differential diagnoses, and clinical recommendations — all powered by **free AI APIs**.

<div align="center">
<img src="https://user-images.githubusercontent.com/74038190/212284100-561aa473-3905-4a80-b561-0d28506553ee.gif" width="100%">
</div>

# Bot Interface
## Start Screen
**Overview**
- New Patient / Old Patient session flow
- Inline keyboard navigation
- Role-aware session management

<div align="center">
<img src="https://user-images.githubusercontent.com/74038190/212284100-561aa473-3905-4a80-b561-0d28506553ee.gif" width="100%">
</div>

##  Active Session
**Features**
- Real-time symptom intake via text
- Dental radiograph analysis (OPG, periapical, bitewing)
- Voice message transcription
- Document/PDF report upload
- Follow-up question detection
- End Session + Session Info keyboard

**Capabilities**
- Structured provisional diagnosis
- Differential diagnosis listing
- Confidence scoring (High / Medium / Low)
- Clinical reasoning narrative
- Recommendations and next steps

<div align="center">
<img src="https://user-images.githubusercontent.com/74038190/212284100-561aa473-3905-4a80-b561-0d28506553ee.gif" width="100%">
</div>

##  Image Analysis
**Radiograph Upload Flow**
- Upload image with or without a caption question
- Intelligent question detection from caption keywords
- Structured output: Image Findings → Answer → Clinical Reasoning → Recommendations
- Automatic emoji-enhanced section formatting

<div align="center">
<img src="https://user-images.githubusercontent.com/74038190/212284100-561aa473-3905-4a80-b561-0d28506553ee.gif" width="100%">
</div>

#  System Architecture

## Layered Design

### Telegram Bot Layer (python-telegram-bot)
- Handler routing (text, photo, document, voice, commands)
- Session keyboard management
- Long message splitting (4000 char chunks)
- Plain-text output (no markdown parse errors)

### AI Pipeline Layer
- LLM Client (Groq API — Llama / Mixtral)
- Vision Client (Groq Vision — image analysis)
- RAG Engine (FAISS + sentence-transformers)
- Diagnostic Chain (provisional + final diagnosis)
- Summary Generator (session-end clinical summaries)
- Speech Client (Groq Whisper — voice transcription)

### Data Layer (SQLite + SQLAlchemy)
- Patient management
- Conversation & message history
- Diagnosis records (provisional / final)
- Uploaded file metadata + analysis cache
- Session summaries

> All AI inference uses free-tier Groq API. No OpenAI or paid services required.

<div align="center">
<img src="https://user-images.githubusercontent.com/74038190/212284100-561aa473-3905-4a80-b561-0d28506553ee.gif" width="100%">
</div>

#  Backend Stack
- **python-telegram-bot** — Telegram bot framework
- **Groq API** — LLM inference (Llama 3 / Mixtral)
- **Groq Vision** — Dental radiograph analysis
- **Groq Whisper** — Voice-to-text transcription
- **FAISS** — Vector similarity search (RAG)
- **sentence-transformers** — Local text embeddings
- **SQLAlchemy + SQLite** — Persistent storage
- **Railway** — Cloud deployment

<div align="center">
<img src="https://user-images.githubusercontent.com/74038190/212284100-561aa473-3905-4a80-b561-0d28506553ee.gif" width="100%">
</div>

#  Core Workflows

##  Symptom Diagnostic Flow
1. Dentist starts session (New / Old Patient)
2. Describes patient symptoms via text or voice
3. Follow-up detector classifies message type
4. If follow-up → conversational response via RAG
5. If new symptoms → provisional diagnosis generated
6. Diagnosis saved with confidence score
7. Session keyboard shown after every response

**Output Structure**
- Provisional Diagnosis (primary + differential)
- Confidence Score
- Supporting Evidence
- Recommended Tests / Next Steps

<div align="center">
<img src="https://user-images.githubusercontent.com/74038190/212284100-561aa473-3905-4a80-b561-0d28506553ee.gif" width="100%">
</div>

##  Image Analysis Flow
1. Dentist uploads radiograph (with optional caption)
2. Caption scanned for question keywords
3. If question detected → `analyze_dental_image_with_question()`
4. Else → `analyze_dental_image()` standard analysis
5. Result cleaned through hybrid Telegram formatter
6. Sent as plain text with session buttons

**Output Structure**
- Image Findings
- Answer to Question (if asked)
- Clinical Reasoning
- Recommendations

<div align="center">
<img src="https://user-images.githubusercontent.com/74038190/212284100-561aa473-3905-4a80-b561-0d28506553ee.gif" width="100%">
</div>

##  Final Diagnosis Flow
1. Dentist types `/final`
2. All uploaded images + documents retrieved
3. Documents extracted (PDF / DOCX / TXT)
4. Image analyses + document text compiled
5. Final comprehensive diagnosis generated
6. Sent as formatted multi-chunk message

<div align="center">
<img src="https://user-images.githubusercontent.com/74038190/212284100-561aa473-3905-4a80-b561-0d28506553ee.gif" width="100%">
</div>

##  End Session Flow
1. Dentist clicks End Session button
2. Full conversation history fetched
3. All diagnoses compiled
4. LLM generates clinical summary (≤200 words)
5. Summary formatted and saved to database
6. Session closed, start keyboard shown

<div align="center">
<img src="https://user-images.githubusercontent.com/74038190/212284100-561aa473-3905-4a80-b561-0d28506553ee.gif" width="100%">
</div>

#  AI Components

## Diagnostic Chain
- Provisional diagnosis with RAG context injection
- Conversational follow-up responses
- Final multi-modal diagnosis (text + image + document)
- Prompt-level RAG — knowledge never mentioned in output

## RAG Engine
- FAISS index from dental knowledge base
- Top-5 document retrieval per query
- Context injected as system-level reference
- Graceful fallback if RAG unavailable

## Telegram Formatter (Hybrid)
- `clean_markdown_fast()` — strips all `**`, `__`, `` ` ``
- `format_diagnosis_smart()` — header-only emoji injection
- `split_long_message()` — 4000-char chunking
- `format_for_telegram_hybrid()` — main entry point
- ~3ms average processing time

<div align="center">
<img src="https://user-images.githubusercontent.com/74038190/212284100-561aa473-3905-4a80-b561-0d28506553ee.gif" width="100%">
</div>

#  Dentist Workflow
1. Start bot → select New Patient or Old Patient
2. Enter patient name / search existing patient
3. Describe symptoms (text or voice)
4. Upload radiographs with clinical question as caption
5. Upload reports/documents if available
6. Type `/final` for comprehensive diagnosis
7. Click End Session → receive clinical summary

<div align="center">
<img src="https://user-images.githubusercontent.com/74038190/212284100-561aa473-3905-4a80-b561-0d28506553ee.gif" width="100%">
</div>

#  Data Persistence
- Patient records with mobile number lookup
- Full conversation message history
- Provisional and final diagnosis records
- Uploaded file metadata + extracted analysis
- Session summaries (LLM-generated + fallback)

<div align="center">
<img src="https://user-images.githubusercontent.com/74038190/212284100-561aa473-3905-4a80-b561-0d28506553ee.gif" width="100%">
</div>

#  Implemented Features
- New and returning patient session management
- Text symptom intake with follow-up detection
- Voice message transcription (Groq Whisper)
- Dental radiograph analysis (Groq Vision)
- PDF / DOCX document processing
- RAG-enhanced diagnosis (FAISS + embeddings)
- Provisional + final diagnosis generation
- Confidence scoring and differential diagnosis
- Clinical session summaries
- Hybrid Telegram formatter (zero markdown errors)
- Long message auto-splitting
- Railway cloud deployment

<div align="center">
<img src="https://user-images.githubusercontent.com/74038190/212284100-561aa473-3905-4a80-b561-0d28506553ee.gif" width="100%">
</div>

#  Planned Enhancements
- Web dashboard for patient records
- Multi-dentist / clinic support
- CBCT and periapical specific analysis prompts
- Export session as PDF report
- WhatsApp bot interface

<div align="center">
<img src="https://user-images.githubusercontent.com/74038190/212284100-561aa473-3905-4a80-b561-0d28506553ee.gif" width="100%">
</div>

#  Demo Scenario
1. Start bot → New Patient → enter name
2. Type: *"Patient has pain on mastication, history of implants in 37-47"*
3. Upload OPG radiograph with caption: *"Report any signs of peri-implantitis"*
4. Receive structured image analysis with clinical reasoning
5. Ask follow-up: *"What dosage of amoxicillin is recommended?"*
6. Type `/final` → comprehensive diagnosis from all inputs
7. Click End Session → formatted clinical summary

<div align="center">
<img src="https://user-images.githubusercontent.com/74038190/212284100-561aa473-3905-4a80-b561-0d28506553ee.gif" width="100%">
</div>

#  Deployment

## Environment Variables
```env
TELEGRAM_BOT_TOKEN=your_bot_token
GROQ_API_KEY=your_groq_api_key
DATABASE_URL=sqlite:///./data/dental_ai.db
```

## Local Setup
```bash
git clone https://github.com/ItsKrishna-dev/dental-diagnostic-ai
cd dental-diagnostic-ai
pip install -r requirements.txt
python src/ai/init_knowledge_base.py  # Build RAG index
python src/telegram_main.py
```

## Railway Deploy
- Push to GitHub → connect to Railway
- Set environment variables
- Nixpacks auto-detects Python + installs deps
- Bot starts on `railway up`

<div align="center">
<img src="https://user-images.githubusercontent.com/74038190/212284100-561aa473-3905-4a80-b561-0d28506553ee.gif" width="100%">
</div>

# 📌 Project Status
- End-to-end Telegram bot with AI diagnostics
- Multi-modal input (text + image + voice + document)
- RAG-enhanced knowledge base
- Production deployed on Railway
- Web dashboard (planned)
- Multi-clinic support (planned)

---
