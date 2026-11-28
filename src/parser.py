"""
Document Parsing and Question Atomization Module
Extracts text, metadata, points, and discrete question units from exam PDFs.
Includes automated fallback to local ONNX-based RapidOCR for scanned/image-only exams.
"""

import os
import re
from typing import List, Dict, Any, Optional
import pymupdf as fitz
import pdfplumber

# Lazy load OCR engine to avoid startup latency if text is digitally encoded
_ocr_engine = None

def get_ocr_engine():
    global _ocr_engine
    if _ocr_engine is None:
        try:
            from rapidocr_onnxruntime import RapidOCR
            _ocr_engine = RapidOCR()
        except Exception as e:
            print(f"[!] RapidOCR initialization note: {e}")
            _ocr_engine = False
    return _ocr_engine if _ocr_engine is not False else None

def ocr_page(page: fitz.Page) -> str:
    """Renders a PDF page to image pixmap and runs OCR."""
    engine = get_ocr_engine()
    if not engine:
        return ""
    try:
        pix = page.get_pixmap(dpi=150)
        img_bytes = pix.tobytes("png")
        result, _ = engine(img_bytes)
        if result:
            lines = [line[1] for line in result if line and len(line) > 1]
            return "\n".join(lines)
    except Exception as e:
        print(f"[!] OCR failed on page: {e}")
    return ""

def extract_pdf_text_fitz(file_path: str) -> str:
    """Extract full structured text from PDF using PyMuPDF with OCR fallback."""
    text_chunks = []
    try:
        doc = fitz.open(file_path)
        for page_num in range(len(doc)):
            page = doc[page_num]
            text = page.get_text("text")
            
            # If page contains virtually no extractable digital text, run OCR
            if len(text.strip()) < 25:
                print(f"      [OCR] Scanned page detected (page {page_num + 1}/{len(doc)}). Running RapidOCR...")
                ocr_text = ocr_page(page)
                if ocr_text.strip():
                    text = ocr_text

            if text.strip():
                text_chunks.append(f"\n--- PAGE {page_num + 1} ---\n" + text)
        doc.close()
        return "\n".join(text_chunks)
    except Exception as e:
        print(f"[!] PyMuPDF failed on {file_path}: {e}. Trying pdfplumber...")
        return extract_pdf_text_pdfplumber(file_path)

def extract_pdf_text_pdfplumber(file_path: str) -> str:
    """Extract text from PDF using pdfplumber as fallback."""
    text_chunks = []
    try:
        with pdfplumber.open(file_path) as pdf:
            for page_num, page in enumerate(pdf.pages):
                text = page.extract_text()
                if text and text.strip():
                    text_chunks.append(f"\n--- PAGE {page_num + 1} ---\n" + text)
        return "\n".join(text_chunks)
    except Exception as e:
        print(f"[!] pdfplumber failed on {file_path}: {e}")
        return ""

def infer_exam_metadata_from_text_and_name(file_path: str, raw_text: str) -> Dict[str, Any]:
    """Infers Year, Semester, and Exam Type from file name and exam header text."""
    filename = os.path.basename(file_path)
    combined = (filename + "\n" + raw_text[:1200]).lower()

    # Detect Year
    year = None
    year_match = re.search(r'\b(20[12]\d)\b', combined)
    if year_match:
        year = int(year_match.group(1))

    # Detect Semester/Term
    term = "Fall"
    if "summer" in combined:
        term = "Summer"
    elif "spring" in combined or "second semester" in combined:
        term = "Spring"
    elif "fall" in combined or "first semester" in combined or "autumn" in combined:
        term = "Fall"

    # Detect Exam Type
    exam_type = "Exam"
    if "final" in combined:
        exam_type = "Final"
    elif "midterm" in combined or "mid exam" in combined or "mid-term" in combined or "mid" in filename.lower():
        exam_type = "Midterm"
    elif "first" in combined:
        exam_type = "First"
    elif "second" in combined:
        exam_type = "Second"
    elif "quiz" in combined:
        exam_type = "Quiz"

    return {
        "year": year or 2023,
        "term": term,
        "exam_type": exam_type,
        "filename": filename
    }

def extract_points(text: str) -> Optional[float]:
    """Extract point value from question text if present."""
    point_patterns = [
        r'[\[\(]\s*(\d+(?:\.\d+)?)\s*(?:marks?|pts?|points?)\s*[\]\)]',
        r'(\d+(?:\.\d+)?)\s*(?:marks?|pts?|points?)\b',
        r'points?\s*:\s*(\d+(?:\.\d+)?)'
    ]
    for pattern in point_patterns:
        m = re.search(pattern, text, re.IGNORECASE)
        if m:
            try:
                return float(m.group(1))
            except ValueError:
                pass
    return None

def atomize_exam_questions(file_path: str, file_meta: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """
    Parses an exam document and breaks it down into discrete question units
    tagged with [Year, Term, Exam_Type, Question_ID, Text, Max_Points].
    """
    raw_text = extract_pdf_text_fitz(file_path)
    if not raw_text.strip():
        return []

    inferred_meta = infer_exam_metadata_from_text_and_name(file_path, raw_text)
    year = file_meta.get("year") if file_meta and file_meta.get("year") else inferred_meta["year"]
    term = file_meta.get("semester") if file_meta and file_meta.get("semester") else inferred_meta["term"]
    exam_type = file_meta.get("exam_type") if file_meta and file_meta.get("exam_type") else inferred_meta["exam_type"]

    # Patterns for question headers
    question_regex = re.compile(
        r'(?m)^(?:\s*(?:--- PAGE \d+ ---\s*)?)'
        r'(?:'
        r'(?:Question|Problem|Part)\s*(?:[0-9]+|[A-Z]+)\b[^\n]*|'
        r'Q\s*[0-9]+[.:\)\]][^\n]*|'
        r'(?:(?:\d{1,2}|[I|V|X]+)[\.\)]\s+[A-Z][^\n]+)'
        r')',
        re.IGNORECASE
    )

    matches = list(question_regex.finditer(raw_text))
    questions: List[Dict[str, Any]] = []

    if not matches:
        # Fallback: Split by double newlines or page markers
        blocks = [b.strip() for b in re.split(r'\n--- PAGE \d+ ---\n|\n\n+', raw_text) if len(b.strip()) > 35]
        for idx, block in enumerate(blocks[:15]):
            pts = extract_points(block)
            questions.append({
                "year": year,
                "term": term,
                "exam_type": exam_type,
                "question_id": f"Q{idx + 1}",
                "text": block,
                "max_points": pts or 10.0,
                "source_file": os.path.basename(file_path)
            })
        return questions

    for i in range(len(matches)):
        start = matches[i].start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(raw_text)
        chunk = raw_text[start:end].strip()
        
        clean_text = re.sub(r'--- PAGE \d+ ---\s*', '', chunk).strip()
        
        first_line = clean_text.splitlines()[0] if clean_text.splitlines() else f"Question {i + 1}"
        q_label_match = re.search(r'(?:Question|Problem|Part|Q)?\s*([0-9]+|[A-Z]+)', first_line, re.IGNORECASE)
        q_id = f"Q{q_label_match.group(1)}" if q_label_match else f"Q{i + 1}"
        
        points = extract_points(chunk)

        # Discard exam cover headers or grade summary tables
        lower_clean = clean_text.lower()
        if any(marker in lower_clean for marker in ["your mark", "max mark", "marks obtained", "signature", "seat no", "registration number"]):
            continue
        if "multiple choice questions" in lower_clean and len(clean_text) < 150 and not any(opt in lower_clean for opt in ["a.", "b.", "c."]):
            # Skip empty MCQ grid placeholder header
            continue

        if len(clean_text) > 35:
            questions.append({
                "year": year,
                "term": term,
                "exam_type": exam_type,
                "question_id": q_id,
                "text": clean_text,
                "max_points": points or 10.0,
                "source_file": os.path.basename(file_path)
            })

    return questions
