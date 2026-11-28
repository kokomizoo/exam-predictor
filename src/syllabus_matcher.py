"""
Syllabus Alignment and Delta Detection Module
Cross-references question clusters against course materials (slides, syllabus, notes)
and detects new untested topics vs. obsolete historical topics.
"""

import os
import re
from typing import List, Dict, Any, Tuple
import pymupdf as fitz
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

def extract_material_text(file_path: str) -> Dict[str, Any]:
    """Extracts text content and chapters from course material documents."""
    filename = os.path.basename(file_path)
    title = os.path.splitext(filename)[0]
    full_text = ""
    
    if filename.lower().endswith(".pdf"):
        try:
            doc = fitz.open(file_path)
            pages_text = [page.get_text("text") for page in doc]
            full_text = " ".join(pages_text)
            doc.close()
        except Exception as e:
            print(f"[!] Could not extract PDF {filename}: {e}")
    elif filename.lower().endswith(".docx"):
        try:
            import zipfile
            import xml.etree.ElementTree as ET
            with zipfile.ZipFile(file_path) as z:
                xml_content = z.read("word/document.xml")
            tree = ET.fromstring(xml_content)
            # Find all text tags w:t
            texts = [node.text for node in tree.iter() if node.tag.endswith('}t') and node.text]
            full_text = " ".join(texts)
        except Exception as e:
            print(f"[!] Could not extract DOCX {filename}: {e}")
    else:
        # For txt, markdown, or other text formats
        try:
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                full_text = f.read()
        except Exception as e:
            print(f"[!] Could not read text file {filename}: {e}")

    # Extract clean chapter/topic outline headings if identifiable
    headings = re.findall(r'(?m)^(?:\d+[\.\)]|[A-Z\s]{4,}:?|Chapter\s+\d+|Topic\s+\d+)\s+([^\n]+)', full_text[:4000])
    clean_headings = [h.strip() for h in headings if len(h.strip()) > 3][:6]

    return {
        "file_path": file_path,
        "filename": filename,
        "title": title,
        "text": full_text,
        "length": len(full_text),
        "headings": clean_headings
    }

def cross_reference_syllabus(
    clusters: List[Dict[str, Any]],
    materials_dir: str = "./course_materials"
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    Maps clusters to course materials and generates the Syllabus Delta.
    """
    if not os.path.exists(materials_dir):
        return clusters, {"status": "no_materials_dir", "untested_topics": [], "obsolete_topics": []}

    files = [os.path.join(materials_dir, f) for f in os.listdir(materials_dir) if os.path.isfile(os.path.join(materials_dir, f))]
    if not files:
        return clusters, {"status": "no_materials_found", "untested_topics": [], "obsolete_topics": []}

    materials = [extract_material_text(f) for f in files]
    materials = [m for m in materials if len(m["text"].strip()) > 50]

    if not materials:
        return clusters, {"status": "empty_materials", "untested_topics": [], "obsolete_topics": []}

    # Vectorize materials and clusters
    material_corpus = [m["title"] + " " + m["text"][:8000] for m in materials]
    cluster_corpus = [c["concept"] + " " + " ".join([q["text"] for q in c["questions"][:3]]) for c in clusters]

    vectorizer = TfidfVectorizer(max_features=600, stop_words="english", ngram_range=(1, 2))
    all_texts = material_corpus + cluster_corpus
    tfidf_all = vectorizer.fit_transform(all_texts)

    n_mat = len(materials)
    mat_vectors = tfidf_all[:n_mat]
    cluster_vectors = tfidf_all[n_mat:]

    sim_matrix = cosine_similarity(cluster_vectors, mat_vectors)

    # Map clusters to top matching material
    obsolete_topics = []
    matched_material_indices = set()

    for c_i, cluster in enumerate(clusters):
        best_m_idx = int(sim_matrix[c_i].argmax())
        best_score = float(sim_matrix[c_i][best_m_idx])

        if best_score > 0.12:
            matched_mat = materials[best_m_idx]
            cluster["matched_material"] = {
                "chapter_or_slide": matched_mat["title"],
                "filename": matched_mat["filename"],
                "alignment_confidence": round(best_score * 100, 1)
            }
            matched_material_indices.add(best_m_idx)
        else:
            cluster["matched_material"] = {
                "chapter_or_slide": "No Direct Slide Match (Historical/Pruned)",
                "filename": "N/A",
                "alignment_confidence": 0.0
            }
            # If questions are old and not in slides, mark obsolete candidate
            recent_years = [y for y in cluster["years_seen"] if y >= 2022]
            if not recent_years:
                obsolete_topics.append({
                    "concept": cluster["concept"],
                    "years_seen": cluster["years_seen"],
                    "last_seen": max(cluster["years_seen"]) if cluster["years_seen"] else "Unknown",
                    "reason": "Topic absent from current lecture slides and not tested in recent 2+ years."
                })

    # Find untested topics in slides that have zero past questions
    untested_topics = []
    for m_i, mat in enumerate(materials):
        if m_i not in matched_material_indices:
            untested_topics.append({
                "chapter_title": mat["title"],
                "filename": mat["filename"],
                "key_subtopics": mat["headings"] if mat["headings"] else ["Contemporary course addition"],
                "risk_level": "HIGH",
                "rationale": "Appears in current semester materials but has no precedent in historical past papers. High likelihood of being tested as a novel exam question."
            })

    syllabus_delta = {
        "status": "aligned",
        "total_materials_processed": len(materials),
        "untested_topics": untested_topics,
        "obsolete_topics": obsolete_topics
    }

    return clusters, syllabus_delta
