"""
Comprehensive Exam Prediction & Syllabus Alignment Report Generator
Produces rich Markdown reports with ranked archetypes, variant mechanics, and syllabus deltas.
"""

import os
from datetime import datetime
from typing import List, Dict, Any

def generate_markdown_report(
    course_name: str,
    target_assessment_type: str,
    clusters: List[Dict[str, Any]],
    syllabus_delta: Dict[str, Any],
    total_papers_analyzed: int,
    output_dir: str = "./output"
) -> str:
    """Generates a complete, publication-grade prediction report in Markdown."""
    os.makedirs(output_dir, exist_ok=True)
    clean_course = course_name.replace(" ", "_").lower()
    clean_type = target_assessment_type.lower()
    report_filename = f"exam_prediction_report_{clean_course}_{clean_type}.md"
    report_path = os.path.join(output_dir, report_filename)

    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")

    lines = []
    lines.append(f"# 🎯 Autonomous Exam Prediction & Syllabus Alignment Report")
    lines.append(f"**Course:** `{course_name}`  ")
    lines.append(f"**Target Assessment:** `{target_assessment_type.upper()}`  ")
    lines.append(f"**Generated:** {timestamp} | **Papers Analyzed:** {total_papers_analyzed}  ")
    lines.append(f"**Engine:** Antigravity Autonomous Exam Prediction Agent  \n")
    lines.append("---\n")

    # Section 1: Executive Summary
    lines.append("## 1. Executive Summary & Probability Landscape\n")
    lines.append(f"Our recurrence and recency modeling analyzed **{len(clusters)} unique concept clusters** across historical exam papers. ")
    high_prob_count = sum(1 for c in clusters if c["predicted_probability_pct"] >= 75.0)
    med_prob_count = sum(1 for c in clusters if 50.0 <= c["predicted_probability_pct"] < 75.0)
    lines.append(f"There are **{high_prob_count} high-certainty core archetypes (≥ 75% probability)** that recur almost every semester, ")
    lines.append(f"and **{med_prob_count} moderate-probability rotation questions (50% – 74%)** that circulate cyclically.\n")

    # Section 2: Top Predicted Question Archetypes (Table)
    lines.append("## 2. 🏆 Top Predicted Question Archetypes\n")
    lines.append("| Rank | Concept / Mechanism | Predicted Probability | Historical Recurrence | Slide Alignment | Representative Archetype Question |")
    lines.append("| :---: | :--- | :---: | :---: | :--- | :--- |")

    for idx, c in enumerate(clusters[:10], start=1):
        concept = c["concept"].replace("|", "/")
        prob = f"**{c['predicted_probability_pct']}%**"
        years_str = f"{c['recurrence_count']}x ({', '.join(map(str, c['years_seen'][:3]))})"
        matched_mat = c.get("matched_material", {})
        slide_align = matched_mat.get("chapter_or_slide", "Direct")[:28]
        
        rep_text = c["representative_question"]["text"].replace("\n", " ").replace("|", "\\|")
        if len(rep_text) > 130:
            rep_text = rep_text[:127] + "..."
        rep_q_snippet = f"`{c['representative_question']['question_id']}`: {rep_text}"

        lines.append(f"| #{idx} | **{concept}** | {prob} | {years_str} | {slide_align} | {rep_q_snippet} |")

    lines.append("\n---\n")

    # Section 3: Deep Dive & Variant Breakdown
    lines.append("## 3. 🔍 Deep Dive: Archetype Profiles & Variant Breakdowns\n")
    for idx, c in enumerate(clusters[:6], start=1):
        lines.append(f"### Archetype #{idx}: {c['concept']}")
        lines.append(f"- **Predicted Probability:** `{c['predicted_probability_pct']}%` | **Historical Recurrence:** `{c['recurrence_count']} appearances`")
        lines.append(f"- **Average Point Weight:** `{c.get('average_points', 10.0)} marks`")
        if "matched_material" in c:
            lines.append(f"- **Syllabus / Slide Reference:** `{c['matched_material'].get('chapter_or_slide', 'General')}` (Confidence: {c['matched_material'].get('alignment_confidence', 0)}%)")
        lines.append("\n**Representative Question Formulation:**")
        lines.append("```text")
        lines.append(c["representative_question"]["text"].strip()[:600])
        if len(c["representative_question"]["text"].strip()) > 600:
            lines.append("... [truncated for display]")
        lines.append("```")
        lines.append(f"\n**🛠 Variant Mechanics & Shift Pattern:**\n{c['variant_analysis']}\n")
        lines.append("---\n")

    # Section 4: Syllabus Delta Analysis
    lines.append("## 4. ⚖️ Syllabus Delta Analysis\n")
    if syllabus_delta.get("status") == "aligned":
        untested = syllabus_delta.get("untested_topics", [])
        obsolete = syllabus_delta.get("obsolete_topics", [])

        lines.append("### 🚨 Untested New Curriculum Topics (High Risk Surprise Questions)")
        lines.append("These topics appear in current slide decks/notes but have **zero or minimal precedent** in historical exams. Instructors frequently introduce new questions from these sections to refresh exam pools:\n")
        if untested:
            lines.append("| New Topic / Chapter | Source File | Risk Level | Rationale |")
            lines.append("| :--- | :--- | :---: | :--- |")
            for u in untested[:5]:
                sub = ", ".join(u.get("key_subtopics", []))[:30]
                lines.append(f"| **{u['chapter_title']}** | `{u['filename']}` | `HIGH` | {u['rationale']} |")
        else:
            lines.append("*All current syllabus materials have strong historical exam coverage.*")

        lines.append("\n### 🗑️ Deprecated / Obsolete Historical Topics")
        lines.append("Topics that appeared on older past exams but are **omitted from current slides** and should not be prioritized:\n")
        if obsolete:
            lines.append("| Historical Concept | Seen In | Observation |")
            lines.append("| :--- | :--- | :--- |")
            for o in obsolete[:5]:
                years = ", ".join(map(str, o.get("years_seen", [])))
                lines.append(f"| **{o['concept']}** | {years} | {o['reason']} |")
        else:
            lines.append("*No obsolete topics detected; course syllabus remains tightly aligned with historical exam pools.*")
    else:
        lines.append("> [!NOTE]\n> *Course materials directory was empty or not provided. To enable the Syllabus Delta (detecting brand-new untested topics vs. pruned historical chapters), place current semester slides/notes in `./course_materials/` and re-run.*")

    lines.append("\n---\n")

    # Section 5: Recommended Exam Strategy
    lines.append("## 5. 🎯 High-Yield Preparation Strategy")
    lines.append("1. **Master Archetypes #1–#3 First:** They represent high-probability guaranteed points. Practice their variations under time constraints.")
    lines.append("2. **Study Variant Mechanics:** Instructors alter schema table relationships, edge boundary values, or negative conditions rather than inventing new mechanics.")
    lines.append("3. **Review Untested Chapters:** If new slide decks were flagged in Section 4, dedicate at least 30 minutes to conceptual review as professors frequently convert new slides into first-time questions.")

    content = "\n".join(lines)
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(content)

    return report_path
