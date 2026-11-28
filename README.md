# 🎓 Autonomous Exam Prediction & Syllabus Alignment Engine

An autonomous, full-stack intelligence system that parses historical university exams, cross-references active course syllabi and lecture slides, applies dense vector embeddings and Louvain community clustering, and predicts recurring assessment archetypes with syllabus delta tracking.

Built with a decoupled **FastAPI** backend and a calming, responsive **React + Tailwind CSS** frontend, featuring direct integration with **Google NotebookLM** for active recall study.

---

## 🌟 Key Features

- **Pre-Flight Data Check & 3-State Routing Engine**:
  - **State 1 (Normal Prediction)**: Detected past papers $\rightarrow$ Dense vector embedding (`FastEmbed bge-small-en-v1.5`) $\rightarrow$ Louvain modularity clustering $\rightarrow$ Quantitative probability estimation and syllabus delta report.
  - **State 2 (Graceful Fallback)**: 0 past papers, lecture slides available $\rightarrow$ Bypasses speculative clustering $\rightarrow$ Synthesizes a syllabus revision guide and 5 curriculum-grounded mock exam questions.
  - **State 3 (Hard Halt)**: 0 past papers, 0 course materials $\rightarrow$ Refuses to hallucinate speculative predictions; guides the user to supply course documents.
- **Dual Drag-and-Drop Ingestion**:
  - Separate ingestion pipelines for **Historical Exam Papers** (PDF / scanned images via PyMuPDF and RapidOCR) and **Lecture Slides & Notes** (PDF / PPT / DOCX).
- **Anti-Blocking Archive Harvester**:
  - Integrated scraper for direct connection to university directus archives (e.g. PSUT Archive) featuring user-agent rotation, randomized pacing, and exponential backoff retry.
- **Autonomous Workspace Isolation**:
  - Auto-wipe mechanisms to prevent course cross-contamination across sequential runs.
- **🧠 1-Click Scientific Study Mode (NotebookLM)**:
  - Exports highest-probability topics directly into Google NotebookLM with active recall instructions and the Feynman technique.
  - Resilient clipboard fallback for local HTTP environments (`navigator.clipboard` with hidden DOM `execCommand` fallback).
- **Relaxing Modern UI**:
  - Minimalist theme with full dark/light mode toggle, collapsible archetype cards, and probability meters.

---

## 🏗️ Architecture

```
exam-predictor/
├── main.py                     # FastAPI server & static bundle provider
├── pipeline.py                 # Core prediction orchestrator & pre-flight router
├── requirements.txt            # Python dependencies
├── src/
│   ├── fetcher.py              # Paced, resilient university archive downloader
│   ├── parser.py               # Document text extractor (PyMuPDF / OCR)
│   ├── clustering.py           # FastEmbed + Louvain community clustering
│   ├── probability_model.py    # Recurrence & archetype frequency calculations
│   ├── syllabus_matcher.py     # Slide comparison & obsolete concept detector
│   ├── mock_generator.py       # Syllabus-grounded mock test generator
│   └── reporter.py             # Markdown report formatting engine
├── frontend/
│   ├── src/
│   │   ├── App.jsx             # Dual-dropzone React application & NotebookLM exporter
│   │   └── main.jsx
│   ├── package.json
│   ├── vite.config.js
│   └── dist/                   # Production-compiled assets served by FastAPI
├── past_papers/                # Ingestion buffer for exams
├── course_materials/           # Ingestion buffer for slides/notes
└── output/                     # Generated markdown reports
```

---

## 🚀 Getting Started

### 1. Prerequisites
- Python 3.10+
- Node.js 18+ (optional, only needed if rebuilding the frontend)

### 2. Python Setup
```bash
# Clone the repository
git clone https://github.com/<your-username>/exam-predictor.git
cd exam-predictor

# Install dependencies
pip install -r requirements.txt
```

### 3. Running the Application

#### Production Mode (Single Port):
```bash
uvicorn main:app --reload --host 127.0.0.1 --port 8000
```
Open your browser at **`http://localhost:8000`**. The FastAPI backend automatically serves the pre-built React frontend.

#### Development Mode (Frontend Hot-Reload):
```bash
# Terminal 1 - Backend
uvicorn main:app --reload --port 8000

# Terminal 2 - Frontend
cd frontend
npm install
npm run dev
```
Open **`http://localhost:5173`** for real-time frontend editing.

---

## 📄 License
MIT License. Created for autonomous academic preparation.
