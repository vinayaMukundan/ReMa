# evaluation.py
import os
import re
import json
import numpy as np
from typing import Dict, List, Any, Union, Optional
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

EXTRA = {"et", "and", "to", "for", "as", "of", "to", "is", "were", "al", "this", "was", "are", "is", "be", "been", "being", 'using', 'based', "mg", "ci", "95", "sd", "pm", "hz", "mm", "min", "max"}
STOPS = ENGLISH_STOP_WORDS.union(EXTRA)

from sklearn.metrics import (
    silhouette_score,
    davies_bouldin_score,
    calinski_harabasz_score,
)

# if gensim missing
try:
    from gensim.corpora import Dictionary
    from gensim.models.coherencemodel import CoherenceModel
    _HAS_GENSIM = True
except Exception:
    _HAS_GENSIM = False


# ---- Intrinsic clustering metrics --------------------------------------------------

def clustering_metrics(X: np.ndarray, labels: np.ndarray, ignore_noise: bool = True) -> dict:
    """
    X: (n_docs, d) embeddings
    labels: (n_docs,) labels; noise is -1
    """
    X = np.asarray(X)
    labels = np.asarray(labels)

    if ignore_noise:
        mask = labels != -1
        Xm, lm = X[mask], labels[mask]
    else:
        Xm, lm = X, labels

    unique = np.unique(lm)
    if len(unique) < 2 or len(Xm) < 3:
        return {
            "silhouette": float("nan"),
            "davies_bouldin": float("nan"),
            "calinski_harabasz": float("nan"),
            "n_clusters": int(len(unique)),
            "n_points_used": int(len(Xm)),
        }

    return {
        "silhouette": float(silhouette_score(Xm, lm, random_state=42)),
        "davies_bouldin": float(davies_bouldin_score(Xm, lm)),
        "calinski_harabasz": float(calinski_harabasz_score(Xm, lm)),
        "n_clusters": int(len(unique)),
        "n_points_used": int(len(Xm)),
    }


# ---- HDBSCAN stability -------------------------------------------------------------

def hdbscan_stability(clusterer) -> Dict[Union[int, str], float]:
    """
    Returns {cluster_label: persistence}
    """
    if clusterer is None or not hasattr(clusterer, "labels_"):
        return {}

    labels = np.unique(clusterer.labels_)
    labels = labels[labels != -1]  # exclude noise

    persistence = getattr(clusterer, "cluster_persistence_", None)
    if persistence is None:
        return {}

    # HDBSCAN orders clusters by non-negative label; align index->label
    return {int(lbl): float(persistence[i]) for i, lbl in enumerate(labels)}


# ---- Topic helpers (coherence & diversity) ----------------------------------------

def _normalize_topic_words(raw_topics: Dict[Any, Any]) -> Dict[Union[int, str], List[str]]:
    """
    Accepts BERTopic-style topics in either form:
      {tid: [(word, score), ...]}  OR  {tid: [word1, word2, ...]}
    Returns {tid: [word1, word2, ...]} keeping the original key type (int or str).
    """
    norm: Dict[Union[int, str], List[str]] = {}
    for tid, words in (raw_topics or {}).items():
        if not words:
            norm[tid] = []
            continue
        first = words[0]
        if isinstance(first, (list, tuple)) and len(first) >= 1:
            norm[tid] = [w for (w, *_rest) in words]
        else:
            norm[tid] = list(words)
    return norm

def simple_tokenize(text: str) -> List[str]:
    return [t for t in re.findall(r"[a-zA-Z]+", (text or "").lower()) if len(t) > 2]

def topic_diversity(topic_words: Dict[Union[int, str], List[str]], top_n: int = 10) -> float:
    all_words = []
    for words in topic_words.values():
        all_words.extend(words[:top_n])
    if not all_words or not topic_words:
        return float("nan")
    unique = len(set(all_words))
    return unique / (len(topic_words) * top_n)
# def topic_diversity(topic_words, top_n=10):
#     used = []
#     denom = 0
#     for words in topic_words.values():
#         take = words[:top_n]
#         used.extend(take)
#         denom += len(take)
#     if denom == 0:
#         return np.nan
#     return len(set(used)) / denom

def topic_coherence_cv(topic_words: Dict[Union[int, str], List[str]],
                       docs_tokens: List[List[str]],
                       top_n: int = 10) -> Dict[str, Any]:
    """
    Computes c_v coherence per topic and mean.
    Requires gensim. If gensim is not available, returns NaNs
    """
    per_topic: Dict[Union[int, str], float] = {}
    if not _HAS_GENSIM:
        return {"c_v_mean": float("nan"), "per_topic": per_topic}

    dictionary = Dictionary(docs_tokens)
    corpus = [dictionary.doc2bow(doc) for doc in docs_tokens]

    for tid, words in topic_words.items():
        top = [w for w in words[:top_n] if w in dictionary.token2id]
        if len(top) < 2:
            per_topic[tid] = float("nan")
            continue
        cm = CoherenceModel(
            topics=[top], texts=docs_tokens, corpus=corpus, dictionary=dictionary, coherence="c_v"
        )
        per_topic[tid] = float(cm.get_coherence())

    vals = [v for v in per_topic.values() if not (isinstance(v, float) and np.isnan(v))]
    mean_val = float(np.mean(vals)) if vals else float("nan")
    return {"c_v_mean": mean_val, "per_topic": per_topic}


# ---- One-call evaluator ------------------------------------------------------------
def tok(s: str):
    """Tokenize and remove stopwords for abstracts."""
    toks = re.findall(r"[a-zA-Z]{3,}", (s or "").lower())
    return [t for t in toks if t not in STOPS]

def evaluate_pipeline(
    X_umap: np.ndarray,       # pass your emb2d here
    hdbscan_model,
    topic_model,
    abstracts: List[str],
    top_n_words: int = 10,
    ignore_noise: bool = True,
    save_json_path: str = "./eval_out/evaluation_results.json",
    topic_labels: Optional[Dict[Union[int, str], str]] = None,   # <-- NEW
) -> Dict[str, Any]:
    """
    'topic_labels' maps topic_id -> human-readable name (LLM labels).
    """
    # Ensure the output folder exists
    out_dir = os.path.dirname(save_json_path) or "."
    os.makedirs(out_dir, exist_ok=True)

    # 1) Intrinsic clustering metrics (exclude noise by default)
    labels = getattr(hdbscan_model, "labels_", None)
    print("Calculating clustering_metrics")
    clustering_res = clustering_metrics(X_umap, labels, ignore_noise=ignore_noise) if labels is not None else {}

    # 2) HDBSCAN stability
    print("Calculating hdbscan_stability")
    stability_map = hdbscan_stability(hdbscan_model)
    stab_vals = list(stability_map.values())
    stability_summary = (
        {
            "mean_persistence": float(np.mean(stab_vals)),
            "median_persistence": float(np.median(stab_vals)),
            "min_persistence": float(np.min(stab_vals)),
            "max_persistence": float(np.max(stab_vals)),
            "n_clusters": len(stability_map),
        }
        if stab_vals else {}
    )

    # 3) Topics to words
    raw_topics = topic_model.get_topics() if hasattr(topic_model, "get_topics") else {}
    topic_words = _normalize_topic_words(raw_topics)

    # 4) Tokenize abstracts
    # docs_tokens = [simple_tokenize(ab) for ab in abstracts]
    print("Tokenizing abstracts...")
    docs_tokens = [tok(ab) for ab in abstracts]
    # 5) Coherence + Diversity
    print("Calculating Coherence & Diversity")
    coh = topic_coherence_cv(topic_words, docs_tokens, top_n=top_n_words)
    diversity = topic_diversity(topic_words, top_n=top_n_words)

    # ---------- name mapping for readability ----------
    def _name_for_tid(tid):
        if topic_labels is None:
            return str(tid)
        # try exact, then str/int fallback
        if tid in topic_labels:
            return topic_labels[tid]
        s = str(tid)
        if s in topic_labels:
            return topic_labels[s]
        try:
            i = int(tid)
            if i in topic_labels:
                return topic_labels[i]
        except Exception:
            pass
        return s

    # Create name-keyed views
    per_topic_id = coh.get("per_topic", {})
    per_topic_name = { _name_for_tid(tid): score for tid, score in per_topic_id.items() }

    # Keep words per topic as both id and name keyed
    topic_words_by_name = { _name_for_tid(tid): words for tid, words in topic_words.items() }

    results = {
        "clustering": clustering_res,
        "stability_summary": stability_summary,
        "stability_per_cluster": stability_map,  # HDBSCAN cluster ids; separate from topic ids
        "topic_coherence_cv_mean": coh.get("c_v_mean", float("nan")),
        "topic_coherence_per_topic_id": per_topic_id,
        "topic_coherence_per_topic_name": per_topic_name,
        f"topic_diversity@{top_n_words}": diversity,
        "topics_words_by_id": topic_words,                 # id-keyed keywords
        "topics_words_by_name": topic_words_by_name,       # name-keyed keywords
        "topic_id_to_name": { str(tid): _name_for_tid(tid) for tid in topic_words.keys() },  # mapping snapshot
        "meta": {
            "ignore_noise": ignore_noise,
            "top_n_words": top_n_words,
            "n_docs": int(len(abstracts) if abstracts is not None else 0),
            "umap_dim": int(X_umap.shape[1]) if hasattr(X_umap, "shape") else None,
        },
    }

    # Save JSON
    try:
        with open(save_json_path, "w") as f:
            json.dump(results, f, indent=2)
    except Exception:
        pass

    # Console output (short & human-readable)
    print("[Eval] Clustering:", results.get("clustering"))
    print("[Eval] HDBSCAN stability summary:", results.get("stability_summary"))
    print("[Eval] Topic coherence (c_v mean):", results.get("topic_coherence_cv_mean"))
    print(f"[Eval] Topic diversity@{top_n_words}:", results.get(f"topic_diversity@{top_n_words}"))
    # Show a few named topics for sanity
    sample_named = list(results["topic_coherence_per_topic_name"].items())[:5]
    print("[Eval] Sample named topics (c_v):", sample_named)

    return results
