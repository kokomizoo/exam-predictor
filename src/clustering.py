"""
Semantic Clustering Module (Upgraded)
Clusters questions testing the same underlying mechanics/concepts across exam years
using FastEmbed dense vector embeddings (BAAI/bge-small-en-v1.5) and NetworkX +
Louvain graph-based community detection algorithm.
"""

import re
from typing import List, Dict, Any, Optional
import numpy as np
import networkx as nx
import community as community_louvain
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from fastembed import TextEmbedding

# Global singleton to keep embedding model warm in memory
_fastembed_model: Optional[TextEmbedding] = None

def get_embedding_model() -> TextEmbedding:
    global _fastembed_model
    if _fastembed_model is None:
        print("[*] Initializing FastEmbed model 'BAAI/bge-small-en-v1.5'...")
        _fastembed_model = TextEmbedding(model_name="BAAI/bge-small-en-v1.5")
    return _fastembed_model

# Common stop words & academic boilerplate to strip
BOILERPLATE = {
    "question", "marks", "points", "page", "exam", "answer", "university",
    "technology", "psut", "student", "name", "id", "section", "instructor",
    "time", "minutes", "fall", "spring", "summer", "following", "given", "write",
    "explain", "find", "consider", "assume", "show", "table", "below", "true", "false",
    "date", "saturday", "sunday", "pm", "am", "total", "mark", "form", "dr", "point",
    "score", "test", "choice", "multiple", "sheet", "key", "solution", "sol"
}

def preprocess_question_text(text: str) -> str:
    """Cleans text for semantic vectorization while retaining technical symbols."""
    lines = [
        l for l in text.splitlines()
        if not any(w in l.lower() for w in ["student name", "student id", "dr.", "total marks", "time:", "date:"])
    ]
    clean = " ".join(lines)
    clean = re.sub(r'\b\d+\b', '', clean)
    clean = re.sub(r'[^\w\s\+\-\*\/\=\<\>]', ' ', clean)
    return clean.strip().lower()

def extract_concept_label(texts: List[str], top_n: int = 3) -> str:
    """Extracts dominant domain keywords to form a human-readable concept label."""
    try:
        vec = TfidfVectorizer(stop_words='english', max_features=120, ngram_range=(1, 2))
        tfidf = vec.fit_transform(texts)
        scores = np.asarray(tfidf.sum(axis=0)).ravel()
        features = np.array(vec.get_feature_names_out())
        
        valid_indices = [
            i for i, f in enumerate(features)
            if not any(b in f.split() for b in BOILERPLATE)
            and not re.search(r'\d', f)
            and len(f.strip()) > 2
        ]
        if valid_indices:
            top_indices = sorted(valid_indices, key=lambda i: scores[i], reverse=True)[:top_n]
            keywords = [features[i].title() for i in top_indices]
            return " / ".join(keywords)
    except Exception:
        pass
    
    words = re.findall(r'\b[a-zA-Z]{4,}\b', " ".join(texts).lower())
    freq = {}
    for w in words:
        if w not in BOILERPLATE and not re.search(r'\d', w):
            freq[w] = freq.get(w, 0) + 1
    sorted_words = sorted(freq.keys(), key=lambda w: freq[w], reverse=True)[:top_n]
    return " / ".join([w.title() for w in sorted_words]) if sorted_words else "Core Assessment Mechanics"

def analyze_variants(questions: List[Dict[str, Any]]) -> str:
    """Analyzes how questions in this cluster vary over the years."""
    if len(questions) <= 1:
        return "Single historical occurrence observed. Standard foundational format expected."

    years = sorted(list(set(q.get("year", 2023) for q in questions)))
    observations = []
    
    has_code = any("select" in q["text"].lower() or "create" in q["text"].lower() or "def " in q["text"].lower() for q in questions)
    has_math = any(re.search(r'[\=\+\-\*\/\^]\s*\d+', q["text"]) for q in questions)
    has_mcq = any(re.search(r'\([a-d]\)|\b[A-D]\.\s', q["text"]) for q in questions)

    if has_code:
        observations.append("Mutates relational schemas, table attributes, and algorithmic definitions across semesters.")
    if has_math:
        observations.append("Alternates input values, recurrence constants, and cost bounds.")
    if has_mcq:
        observations.append("Shifts distractor choices and negative phrasing.")
    
    diff_note = f"Tracked across {len(questions)} exams spanning {min(years)}–{max(years)}. "
    if observations:
        diff_note += " ".join(observations)
    else:
        diff_note += "Phrasing and scenario context are updated while maintaining the underlying theoretical mechanic."

    return diff_note

def cluster_questions_fastembed_louvain(
    questions: List[Dict[str, Any]],
    similarity_threshold: float = 0.75
) -> List[Dict[str, Any]]:
    """
    State-of-the-art semantic clustering:
    1. Embeds questions using FastEmbed BAAI/bge-small-en-v1.5.
    2. Constructs a NetworkX graph with similarity edges >= similarity_threshold.
    3. Detects communities using Louvain community detection.
    """
    if not questions:
        return []

    if len(questions) == 1:
        q = questions[0]
        return [{
            "cluster_id": 1,
            "concept": extract_concept_label([q["text"]]),
            "questions": [q],
            "years_seen": [q.get("year", 2023)],
            "recurrence_count": 1,
            "representative_question": q,
            "variant_analysis": "Initial benchmark exam problem.",
            "average_points": q.get("max_points", 10.0)
        }]

    # 1. Dense vector embeddings via FastEmbed
    model = get_embedding_model()
    corpus = [preprocess_question_text(q["text"]) for q in questions]
    print(f"[*] Generating FastEmbed dense embeddings for {len(corpus)} question units...")
    raw_embeddings = list(model.embed(corpus))
    embeddings = np.array(raw_embeddings)

    # 2. Pairwise Cosine Similarity
    sim_matrix = cosine_similarity(embeddings)

    # 3. Construct NetworkX graph
    n = len(questions)
    G = nx.Graph()
    for i in range(n):
        G.add_node(i)

    edge_count = 0
    for i in range(n):
        for j in range(i + 1, n):
            sim = float(sim_matrix[i, j])
            if sim >= similarity_threshold:
                G.add_edge(i, j, weight=sim)
                edge_count += 1

    print(f"[*] Graph constructed: {n} nodes, {edge_count} edges (threshold >= {similarity_threshold})")

    # 4. Louvain Community Detection
    partition = community_louvain.best_partition(G, weight='weight', random_state=42)

    # Group nodes by community ID
    communities_dict: Dict[int, List[int]] = {}
    for node_idx, comm_id in partition.items():
        communities_dict.setdefault(comm_id, []).append(node_idx)

    # 5. Build rich cluster metadata
    result_clusters = []
    for c_id, member_indices in communities_dict.items():
        cluster_qs = [questions[idx] for idx in member_indices]
        texts = [q["text"] for q in cluster_qs]
        concept_label = extract_concept_label(texts)

        # Select representative question: highest internal centrality
        if len(member_indices) == 1:
            rep_q = cluster_qs[0]
        else:
            sub_sims = [sum(sim_matrix[idx, other] for other in member_indices) for idx in member_indices]
            best_local_idx = int(np.argmax(sub_sims))
            rep_q = cluster_qs[best_local_idx]

        years_seen = sorted(list(set(q.get("year", 2023) for q in cluster_qs)))
        avg_pts = float(np.mean([q.get("max_points", 10.0) for q in cluster_qs]))

        result_clusters.append({
            "cluster_id": c_id + 1,
            "concept": concept_label,
            "questions": cluster_qs,
            "years_seen": years_seen,
            "recurrence_count": len(cluster_qs),
            "representative_question": rep_q,
            "variant_analysis": analyze_variants(cluster_qs),
            "average_points": round(avg_pts, 1)
        })

    # Sort descending by question recurrence
    result_clusters.sort(key=lambda c: len(c["questions"]), reverse=True)
    return result_clusters

def cluster_questions_tfidf(
    questions: List[Dict[str, Any]],
    similarity_threshold: float = 0.28
) -> List[Dict[str, Any]]:
    """Legacy TF-IDF based clustering for comparison benchmarking."""
    if not questions:
        return []

    corpus = [preprocess_question_text(q["text"]) for q in questions]
    vectorizer = TfidfVectorizer(max_features=500, stop_words='english', ngram_range=(1, 2))
    tfidf_matrix = vectorizer.fit_transform(corpus)
    sim_matrix = cosine_similarity(tfidf_matrix)

    n = len(questions)
    visited = [False] * n
    clusters_raw: List[List[int]] = []

    for i in range(n):
        if not visited[i]:
            cluster = [i]
            visited[i] = True
            for j in range(i + 1, n):
                if not visited[j] and sim_matrix[i, j] >= similarity_threshold:
                    cluster.append(j)
                    visited[j] = True
            clusters_raw.append(cluster)

    result_clusters = []
    for c_idx, member_indices in enumerate(clusters_raw):
        cluster_qs = [questions[idx] for idx in member_indices]
        texts = [q["text"] for q in cluster_qs]
        concept_label = extract_concept_label(texts)
        rep_q = cluster_qs[0]

        years_seen = sorted(list(set(q.get("year", 2023) for q in cluster_qs)))
        avg_pts = float(np.mean([q.get("max_points", 10.0) for q in cluster_qs]))

        result_clusters.append({
            "cluster_id": c_idx + 1,
            "concept": concept_label,
            "questions": cluster_qs,
            "years_seen": years_seen,
            "recurrence_count": len(cluster_qs),
            "representative_question": rep_q,
            "variant_analysis": analyze_variants(cluster_qs),
            "average_points": round(avg_pts, 1)
        })

    result_clusters.sort(key=lambda c: len(c["questions"]), reverse=True)
    return result_clusters

def cluster_questions(
    questions: List[Dict[str, Any]],
    similarity_threshold: float = 0.75
) -> List[Dict[str, Any]]:
    """
    Default entry point: uses FastEmbed + NetworkX Louvain Community Detection.
    """
    return cluster_questions_fastembed_louvain(questions, similarity_threshold=similarity_threshold)
