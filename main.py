"""
FastAPI Backend for Autonomous Exam Prediction & Syllabus Alignment Engine
Provides REST API endpoints for file uploads, workspace inventory, wiping,
and running the prediction pipeline.
"""

import os
import sys
import shutil
from typing import List, Optional
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# Configure UTF-8 on Windows
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

from pipeline import run_pipeline, clear_workspace

PAST_PAPERS_DIR = "./past_papers"
MATERIALS_DIR = "./course_materials"
OUTPUT_DIR = "./output"

os.makedirs(PAST_PAPERS_DIR, exist_ok=True)
os.makedirs(MATERIALS_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)

app = FastAPI(
    title="Exam Predictor API",
    description="Backend API for Autonomous Exam Prediction & Syllabus Alignment",
    version="2.0.0"
)

# Enable CORS for local React development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class PredictRequest(BaseModel):
    course: str
    exam_type: str = "midterm"  # quiz, midterm, final, all
    mode: str = "A"             # A, B, C
    years: int = 5
    fetch_materials: bool = True
    wipe_first: bool = False


@app.get("/api/health")
def health_check():
    return {"status": "ok", "service": "exam-predictor-api"}


@app.get("/api/inventory")
def get_inventory():
    """Returns the current inventory of past exams and course materials."""
    exams = []
    if os.path.exists(PAST_PAPERS_DIR):
        exams = [
            f for f in os.listdir(PAST_PAPERS_DIR)
            if f.lower().endswith((".pdf", ".png", ".jpg", ".jpeg"))
        ]

    notes = []
    if os.path.exists(MATERIALS_DIR):
        notes = [
            f for f in os.listdir(MATERIALS_DIR)
            if not f.startswith(".") and os.path.isfile(os.path.join(MATERIALS_DIR, f))
        ]

    return {
        "past_papers_count": len(exams),
        "course_materials_count": len(notes),
        "past_papers": sorted(exams),
        "course_materials": sorted(notes)
    }


@app.post("/api/wipe")
def wipe_workspace_endpoint():
    """Wipes all files in past_papers and course_materials."""
    clear_workspace(PAST_PAPERS_DIR, MATERIALS_DIR)
    return {
        "status": "success",
        "message": "Workspace directories cleared successfully.",
        "past_papers_count": 0,
        "course_materials_count": 0
    }


@app.post("/api/upload/past-papers")
async def upload_past_papers(files: List[UploadFile] = File(...)):
    """Upload one or more historical exam papers (PDF/Image)."""
    saved = []
    for file in files:
        if not file.filename:
            continue
        dest_path = os.path.join(PAST_PAPERS_DIR, file.filename)
        with open(dest_path, "wb") as f:
            content = await file.read()
            f.write(content)
        saved.append(file.filename)

    return {
        "status": "success",
        "uploaded_count": len(saved),
        "files": saved
    }


@app.post("/api/upload/course-materials")
async def upload_course_materials(files: List[UploadFile] = File(...)):
    """Upload one or more course lecture slides/notes (PDF/DOCX/PPT)."""
    saved = []
    for file in files:
        if not file.filename:
            continue
        dest_path = os.path.join(MATERIALS_DIR, file.filename)
        with open(dest_path, "wb") as f:
            content = await file.read()
            f.write(content)
        saved.append(file.filename)

    return {
        "status": "success",
        "uploaded_count": len(saved),
        "files": saved
    }


@app.post("/api/predict")
def run_prediction(req: PredictRequest):
    """
    Executes the exam prediction and syllabus alignment pipeline.
    Handles STATE 1 (prediction report), STATE 2 (mock exam fallback), and STATE 3 (hard stop).
    """
    if not req.course.strip():
        raise HTTPException(status_code=400, detail="Course name or code is required.")

    if req.wipe_first:
        clear_workspace(PAST_PAPERS_DIR, MATERIALS_DIR)

    try:
        result = run_pipeline(
            course_name_query=req.course.strip(),
            target_assessment_type=req.exam_type.lower(),
            data_source_mode=req.mode.upper(),
            years_back=req.years,
            fetch_online_materials=req.fetch_materials,
            past_papers_dir=PAST_PAPERS_DIR,
            course_materials_dir=MATERIALS_DIR,
            output_dir=OUTPUT_DIR,
            wipe_workspace=False
        )

        # Attach markdown text content if a report file was generated
        report_file = result.get("report_file")
        markdown_content = ""
        if report_file and os.path.exists(report_file):
            with open(report_file, "r", encoding="utf-8") as f:
                markdown_content = f.read()

        if "state" not in result:
            result["state"] = "STATE_1" if result.get("status") == "success" else result.get("status", "STATE_1")

        result["report_markdown"] = markdown_content
        result["markdown_content"] = markdown_content
        result["report"] = markdown_content
        return result

    except SystemExit:
        # Pre-flight check triggered STATE 3: 0 past papers and 0 materials
        return {
            "status": "hard_stop",
            "state": "STATE_3",
            "message": "CRITICAL HALT: No past papers and no course materials found. Please upload exam PDFs or verify the course code."
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# Mount built React static files if dist exists (enables single-server deployment)
if os.path.exists("./frontend/dist"):
    from fastapi.staticfiles import StaticFiles
    app.mount("/", StaticFiles(directory="./frontend/dist", html=True), name="static")
