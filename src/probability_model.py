"""
Probability and Recurrence Modeling Module
Computes base historical frequency, recency weighting, assessment-type specificity,
and syllabus adjustments to predict probability of question appearance on target exam.
"""

from typing import List, Dict, Any, Set

def calculate_recency_weight(year: int, max_year: int) -> float:
    """Assigns exponential-decay recency weights prioritizing recent 2-3 years."""
    delta = max_year - year
    if delta <= 1:
        return 1.00
    elif delta == 2:
        return 0.85
    elif delta == 3:
        return 0.65
    elif delta == 4:
        return 0.45
    else:
        return 0.30

def model_cluster_probabilities(
    clusters: List[Dict[str, Any]],
    all_exam_years: Set[int],
    target_assessment_type: str = "midterm"
) -> List[Dict[str, Any]]:
    """
    Computes rigorous estimated probability scores for each concept cluster.
    """
    if not all_exam_years:
        all_exam_years = {2021, 2022, 2023}
    
    max_year = max(all_exam_years)
    total_years_count = len(all_exam_years)
    
    # Calculate sum of all weights across available years
    total_weights_denom = sum(calculate_recency_weight(y, max_year) for y in all_exam_years)
    if total_weights_denom == 0:
        total_weights_denom = 1.0

    target_norm = target_assessment_type.lower()

    for cluster in clusters:
        years_seen = set(cluster.get("years_seen", []))
        
        # 1. Base historical frequency P_base
        p_base = len(years_seen.intersection(all_exam_years)) / max(total_years_count, 1)

        # 2. Recency-weighted frequency P_recency
        cluster_weight_sum = sum(calculate_recency_weight(y, max_year) for y in years_seen)
        p_recency = cluster_weight_sum / total_weights_denom

        # 3. Assessment-type match ratio
        type_matches = sum(
            1 for q in cluster["questions"]
            if target_norm in q.get("exam_type", "").lower()
        )
        s_type = type_matches / max(len(cluster["questions"]), 1)

        # 4. Material alignment bonus/penalty
        m_syllabus = 0.0
        mat_info = cluster.get("matched_material", {})
        if mat_info:
            conf = mat_info.get("alignment_confidence", 0.0)
            if conf > 15.0:
                m_syllabus = 0.10  # Confirmed in current lecture slides
            elif mat_info.get("chapter_or_slide") == "No Direct Slide Match (Historical/Pruned)":
                m_syllabus = -0.15  # Pruned from active curriculum

        # 5. Combined probability score
        # Recency dominates (0.45), Base frequency (0.25), Type match (0.20), Syllabus modifier (0.10)
        raw_prob = (0.45 * p_recency) + (0.25 * p_base) + (0.20 * s_type) + m_syllabus
        
        # Keep probability in realistic bounded range [0.05, 0.98]
        bounded_prob = max(0.05, min(0.98, raw_prob))
        prob_percentage = round(bounded_prob * 100, 1)

        cluster["probability_score"] = bounded_prob
        cluster["predicted_probability_pct"] = prob_percentage
        cluster["metrics"] = {
            "p_base": round(p_base, 3),
            "p_recency": round(p_recency, 3),
            "s_type_match": round(s_type, 3),
            "syllabus_mod": round(m_syllabus, 2),
            "distinct_years_seen": len(years_seen),
            "total_eval_years": total_years_count
        }

    # Rank clusters by predicted probability descending
    clusters.sort(key=lambda c: c["predicted_probability_pct"], reverse=True)
    return clusters
