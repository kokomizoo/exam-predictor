"""
Autonomous Exam Prediction & Syllabus Alignment Pipeline Orchestrator
Connects fetcher, parser, clustering, syllabus matcher, and probability model.
"""

import os
import sys
import shutil
import argparse
from typing import List, Dict, Any

# Ensure Windows terminal handles UTF-8 smoothly
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

from src.fetcher import (
    search_courses,
    get_course_details,
    fetch_exam_papers,
    fetch_course_materials,
    normalize_exam_type
)
from src.parser import atomize_exam_questions
from src.clustering import cluster_questions, cluster_questions_tfidf
from src.syllabus_matcher import cross_reference_syllabus
from src.probability_model import model_cluster_probabilities
from src.reporter import generate_markdown_report
from src.mock_generator import generate_mock_exam_and_revision

def clear_workspace(
    past_papers_dir: str = "./past_papers",
    course_materials_dir: str = "./course_materials"
) -> None:
    """
    Recursively deletes all files and folders inside past_papers and course_materials directories
    to prevent cross-contamination across different course prediction runs.
    """
    print(f"[*] Workspace Wipe: clearing '{past_papers_dir}' and '{course_materials_dir}'...")
    for directory in [past_papers_dir, course_materials_dir]:
        if os.path.exists(directory):
            for filename in os.listdir(directory):
                file_path = os.path.join(directory, filename)
                try:
                    if os.path.isfile(file_path) or os.path.islink(file_path):
                        os.unlink(file_path)
                    elif os.path.isdir(file_path):
                        shutil.rmtree(file_path)
                except Exception as e:
                    print(f"[!] Warning: failed to delete {file_path}: {e}")
        else:
            os.makedirs(directory, exist_ok=True)
    print("[+] Workspace wiped cleanly. Cross-contamination prevented.")

def run_pipeline(
    course_name_query: str,
    target_assessment_type: str = "midterm",
    data_source_mode: str = "A",
    years_back: int = 5,
    fetch_online_materials: bool = True,
    past_papers_dir: str = "./past_papers",
    course_materials_dir: str = "./course_materials",
    output_dir: str = "./output",
    wipe_workspace: bool = False
) -> Dict[str, Any]:
    print("\n" + "="*70)
    print("[*] EXAM PREDICTION & SYLLABUS ALIGNMENT AGENT PIPELINE")
    print("="*70)
    print(f"[*] Target Course Query:  {course_name_query}")
    print(f"[*] Assessment Type:      {target_assessment_type.upper()}")
    print(f"[*] Data Source Mode:     Mode {data_source_mode.upper()}")
    print(f"[*] Recurrence Horizon:   {years_back} years")
    print(f"[*] Output Directory:     {output_dir}")
    print("="*70 + "\n")

    if wipe_workspace:
        clear_workspace(past_papers_dir, course_materials_dir)

    os.makedirs(past_papers_dir, exist_ok=True)
    os.makedirs(course_materials_dir, exist_ok=True)
    os.makedirs(output_dir, exist_ok=True)

    selected_course_info = None

    # Step 1: Data Sourcing
    if data_source_mode.upper() in ["A", "C"]:
        print(f"[1/5] Searching psutarchive.com for '{course_name_query}'...")
        search_results = search_courses(course_name_query)
        if not search_results:
            print(f"[!] No courses found matching '{course_name_query}'. Switching to local files only.")
        else:
            print(f"[+] Found {len(search_results)} matching course(s):")
            for idx, c in enumerate(search_results[:5], 1):
                print(f"    {idx}. [{c.get('course_id', 'N/A')}] {c.get('name_en')} ({c.get('name_ar', '')})")
            
            chosen_course = search_results[0]
            print(f"[+] Selecting primary match: '{chosen_course.get('name_en')}' (ID: {chosen_course.get('course_id')})")
            
            full_details = get_course_details(chosen_course.get("course_id") or chosen_course.get("id"))
            if full_details:
                selected_course_info = full_details
                print(f"[*] Fetching exam papers from psutarchive.com (Type: {target_assessment_type}, Years: last {years_back})...")
                downloaded_exams = fetch_exam_papers(
                    course_data=full_details,
                    target_exam_type=target_assessment_type,
                    years_back=years_back,
                    dest_dir=past_papers_dir
                )
                print(f"[+] Downloaded {len(downloaded_exams)} exam asset(s) to {past_papers_dir}")

                if fetch_online_materials:
                    print("[*] Fetching available course lecture slides & notes...")
                    downloaded_notes = fetch_course_materials(
                        course_data=full_details,
                        dest_dir=course_materials_dir
                    )
                    print(f"[+] Downloaded {len(downloaded_notes)} course material asset(s) to {course_materials_dir}")

    # PRE-FLIGHT DATA CHECK
    exam_files = [
        os.path.join(past_papers_dir, f) for f in os.listdir(past_papers_dir)
        if f.lower().endswith(('.pdf', '.png', '.jpg', '.jpeg'))
    ] if os.path.exists(past_papers_dir) else []

    material_files = [
        os.path.join(course_materials_dir, f) for f in os.listdir(course_materials_dir)
        if os.path.isfile(os.path.join(course_materials_dir, f)) and not f.startswith('.')
    ] if os.path.exists(course_materials_dir) else []

    num_past_papers = len(exam_files)
    num_materials = len(material_files)

    print("\n" + "="*70)
    print("[*] PRE-FLIGHT DATA CHECK")
    print(f"    • Valid Past Exam Papers Found:    {num_past_papers}")
    print(f"    • Slide Decks / Notes Found:       {num_materials}")
    print("="*70)

    resolved_course_name = (
        selected_course_info.get("name_en")
        if selected_course_info
        else course_name_query
    )

    # STATE 3: Hard Stop if past_papers == 0 and course_materials == 0
    if num_past_papers == 0 and num_materials == 0:
        print("\nCRITICAL HALT: No past papers and no course materials found. The engine cannot proceed blind. Please upload PDFs to the workspace or verify the course code on PSUT Archive.\n")
        sys.exit(1)

    # STATE 2: Graceful Fallback if past_papers == 0 and course_materials > 0
    elif num_past_papers == 0 and num_materials > 0:
        print("\nWARNING: 0 past papers found. Halting prediction engine. Pivoting to Syllabus-Based Mock Exam Generation.")
        print("[*] Bypassing clustering module entirely (preventing recurrence hallucination).")
        print(f"[*] Extracting key concepts from {num_materials} slide deck(s) in '{course_materials_dir}'...")
        
        mock_report_file = generate_mock_exam_and_revision(
            course_name=resolved_course_name,
            target_assessment_type=target_assessment_type,
            materials_dir=course_materials_dir,
            output_dir=output_dir
        )
        print("\n" + "="*70)
        print(f"[SUCCESS] SYLLABUS REVISION SHEET & MOCK EXAM GENERATED!")
        print(f"-> {os.path.abspath(mock_report_file)}")
        print("="*70 + "\n")
        return {
            "status": "fallback_mock_generated",
            "state": "STATE_2",
            "course_name": resolved_course_name,
            "report_file": mock_report_file
        }

    # STATE 1: Normal Execution (past_papers > 0)
    print("\n[*] STATE 1 VERIFIED: Proceeding with Document Parsing, FastEmbed + Louvain Clustering, and Recurrence Modeling...")

    # Step 2: Document Parsing & Question Atomization
    print("\n[2/5] Parsing documents and atomizing discrete exam questions...")

    all_questions = []
    eval_years = set()

    for ef in exam_files:
        print(f"    -> Parsing {os.path.basename(ef)}...")
        qs = atomize_exam_questions(ef)
        print(f"       Extracted {len(qs)} discrete question units.")
        for q in qs:
            all_questions.append(q)
            if q.get("year"):
                eval_years.add(q["year"])

    print(f"\n[+] Total Questions Atomized: {len(all_questions)}")
    print(f"[+] Exam Years Covered:      {sorted(list(eval_years)) if eval_years else 'Recent'}")

    if not all_questions:
        print("[!] No questions could be parsed from the files. Check PDF formatting.")
        return {"status": "error", "message": "Parsing yielded 0 questions"}

    # Step 3: Semantic Clustering
    print("\n[3/5] Running Semantic Clustering & Variant Mechanics Analysis...")
    legacy_tfidf_clusters = cluster_questions_tfidf(all_questions)
    clusters = cluster_questions(all_questions)
    
    print("\n" + "-"*55)
    print("🔬 CLUSTERING ARCHITECTURAL BENCHMARK")
    print(f"  • Old TF-IDF Method:              {len(legacy_tfidf_clusters)} clusters (keyword fragmentation)")
    print(f"  • New FastEmbed + Louvain Method: {len(clusters)} archetypes (dense semantic cohesion)")
    diff_clusters = len(legacy_tfidf_clusters) - len(clusters)
    print(f"  • Consolidation Shift:            {diff_clusters:+d} clusters consolidated")
    print("-" * 55 + "\n")

    # Step 4: Material Alignment & Syllabus Delta
    print("\n[4/5] Cross-referencing against Course Materials & Computing Syllabus Delta...")
    clusters, syllabus_delta = cross_reference_syllabus(clusters, materials_dir=course_materials_dir)
    if syllabus_delta.get("status") == "aligned":
        print(f"[+] Aligned across {syllabus_delta['total_materials_processed']} course slide/note file(s).")
        print(f"[!] Detected {len(syllabus_delta['untested_topics'])} untested new topic(s) [SURPRISE QUESTION CANDIDATES].")
        print(f"[!] Detected {len(syllabus_delta['obsolete_topics'])} obsolete historical topic(s).")
    else:
        print(f"[*] Note: {syllabus_delta.get('status')} - proceed with exam recurrence baseline.")

    # Step 5: Probability & Recurrence Modeling
    print("\n[5/5] Computing Base Frequency, Recency Weighting & Probability Modeling...")
    ranked_clusters = model_cluster_probabilities(
        clusters=clusters,
        all_exam_years=eval_years if eval_years else {2021, 2022, 2023},
        target_assessment_type=target_assessment_type
    )

    resolved_course_name = (
        selected_course_info.get("name_en")
        if selected_course_info
        else course_name_query
    )

    # Step 6: Generate Deliverables
    report_file = generate_markdown_report(
        course_name=resolved_course_name,
        target_assessment_type=target_assessment_type,
        clusters=ranked_clusters,
        syllabus_delta=syllabus_delta,
        total_papers_analyzed=len(exam_files),
        output_dir=output_dir
    )

    print("\n" + "="*70)
    print(f"[SUCCESS] PREDICTION COMPLETE! Report saved to:")
    print(f"-> {os.path.abspath(report_file)}")
    print("="*70)
    print("\nTOP 5 PREDICTED QUESTION ARCHETYPES:")
    for i, c in enumerate(ranked_clusters[:5], 1):
        print(f"  #{i} [{c['predicted_probability_pct']}%] {c['concept']} (Recurrence: {c['recurrence_count']}x)")

    return {
        "status": "success",
        "state": "STATE_1",
        "course_name": resolved_course_name,
        "target_exam": target_assessment_type,
        "report_file": report_file,
        "clusters": ranked_clusters,
        "syllabus_delta": syllabus_delta
    }

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Exam Prediction & Syllabus Alignment Agent")
    parser.add_argument("--course", type=str, default="", help="Course Name or Code (e.g. 'Database Systems', 'Algorithms')")
    parser.add_argument("--exam-type", type=str, default="midterm", choices=["quiz", "midterm", "final", "all"], help="Target exam type")
    parser.add_argument("--mode", type=str, default="A", choices=["A", "B", "C"], help="A: Directus/Web, B: Local Upload, C: Hybrid")
    parser.add_argument("--years", type=int, default=5, help="Years of past exams to analyze")
    parser.add_argument("--fetch-materials", action="store_true", default=True, help="Fetch course slides/notes from web")
    parser.add_argument("--wipe", action="store_true", default=None, help="Wipe past_papers and course_materials before run")
    
    args = parser.parse_args()

    course_input = args.course
    if not course_input:
        print("="*60)
        print("🎓 Autonomous Exam Prediction & Syllabus Alignment Agent")
        print("="*60)
        course_input = input("Enter Subject / Course Name (e.g. Database Systems): ").strip()
        if not course_input:
            course_input = "Database Systems"
            
    should_wipe = args.wipe if args.wipe is not None else (args.mode.upper() == "A")
    run_pipeline(
        course_name_query=course_input,
        target_assessment_type=args.exam_type,
        data_source_mode=args.mode,
        years_back=args.years,
        fetch_online_materials=args.fetch_materials,
        wipe_workspace=should_wipe
    )
