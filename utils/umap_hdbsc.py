"""
umap_hdbsc.py
"""
import numpy as np
import umap
import hdbscan
from sklearn.metrics import silhouette_score, davies_bouldin_score

def _quality_scores(X20, labels):
    """Calculate silhouette and Davies–Bouldin scores to evaluate clustering."""
    keep = labels >= 0
    if keep.sum() < 2 or len(set(labels[keep])) < 2:
        return None, None
    sil = silhouette_score(X20[keep], labels[keep], metric="euclidean")
    db  = davies_bouldin_score(X20[keep], labels[keep])
    return sil, db

def _pick_target_range(n_docs: int):
    """Size-aware (K_min, K_max) target range for cluster count K."""
    if n_docs <= 10_000:
        if n_docs > 40:
            return 40, 120
        else:
            return n_docs,120
    if n_docs <= 50_000:
        return 100, 180
    return 140, 220  # 50k–120k+

def _umap_params_by_size(n_docs: int):
    """ n_neighbors grows slowly with N; clip to a reasonable band"""
    n_neighbors = int(np.clip(10 + np.sqrt(n_docs) * 0.6, 15, 75))
    min_dist = 0.15  # good default to avoid ovefragmentation
    return n_neighbors, min_dist

def _min_samples_by_size(n_docs: int):
    """Return HDBSCAN min_samples based on corpus size."""
    return int(np.clip(np.log10(max(n_docs, 10)) * 12, 15, 80))

def _fit_umap_once(embeddings, n_neighbors, min_dist, metric="cosine", random_state=42):
    reducer = umap.UMAP(
        n_neighbors=n_neighbors,
        n_components=20,
        min_dist=min_dist,
        metric=metric,
        random_state=random_state,
        verbose=False,
    )
    emb2d = reducer.fit_transform(embeddings)
    return reducer, emb2d

def _fit_hdbscan(emb2d, min_cluster_size, min_samples, method="eom", epsilon=0.0):
    cl = hdbscan.HDBSCAN(
        min_cluster_size=int(min_cluster_size),
        min_samples=int(min_samples),
        cluster_selection_method=method,  # 'eom' yields fewer clusters than 'leaf'
        cluster_selection_epsilon=float(epsilon),
        metric="euclidean",
        prediction_data=True,
    ).fit(emb2d)
    labels = cl.labels_
    k = len(set(labels)) - (1 if -1 in labels else 0)
    return cl, k

def perform_clustering_auto(
    embeddings,
    target_range=None,                       # tuple (K_min, K_max) or None for auto by N
    umap_metric="cosine",
    hdb_method="eom",
    hdb_epsilon=0.0,
    random_state=42,
):
    """
    Size-aware clustering with UMAP and HDBSCAN:
      1) choose K range from N if not given
      2) fit UMAP once
      3) binary-search HDBSCAN min_cluster_size to land K in range

    Args:
        embeddings (np.ndarray): High-dimensional sentence embeddings.
        target_range (tuple): Desired (min, max) cluster count.
        umap_metric (str): Distance metric for UMAP.
        hdb_method (str): HDBSCAN cluster selection method ("eom" or "leaf").
        hdb_epsilon (float): Cluster selection epsilon.
        random_state (int): Random seed.

    Returns:
        tuple: (HDBSCAN model, UMAP reducer, reduced embeddings)
    """
    N = len(embeddings)
    if target_range is None:
        K_min, K_max = _pick_target_range(N)
    else:
        K_min, K_max = target_range

    # UMAP once
    umap_n_neighbors, umap_min_dist = _umap_params_by_size(N)
    reducer, emb2d = _fit_umap_once(
        embeddings, umap_n_neighbors, umap_min_dist, metric=umap_metric, random_state=random_state
    )

    # Search min_cluster_size to hit K in [K_min, K_max]
    k_target_mid = (K_min + K_max) // 2
    # initial guess
    mcs_low = max(20, N // (K_max * 2))
    mcs_high = max(30, N // max(K_min, 1))
    mcs_best = max(20, N // max(k_target_mid, 1))
    min_samples = _min_samples_by_size(N)

    best = None
    low, high = mcs_low, mcs_high

    for _ in range(14):
        mcs = int((low + high) // 2)
        cl, k = _fit_hdbscan(emb2d, mcs, min_samples, method=hdb_method, epsilon=hdb_epsilon)

        # store best guess so far
        if best is None or abs(k - k_target_mid) < abs(best[1] - k_target_mid):
            best = (cl, k, mcs)

        if K_min <= k <= K_max:
            sil, db = _quality_scores(emb2d, cl.labels_)
            if sil is not None and sil >= 0.30 and db <= 1.00:
                return cl, reducer, emb2d  # hit target range
            # best = (cl, k, mcs)

        if k > K_max:
            # too many clusters so increase min_cluster_size
            low = mcs + 1
        else:
            # too few clusters so decrease min_cluster_size
            high = max(20, mcs - 1)

    cl, k_best, mcs_best = best
    return cl, reducer, emb2d

def perform_clustering(
    embeddings,
    umap_n_neighbors=None,
    umap_min_dist=None,
    umap_metric="cosine",
    hdb_min_cluster_size=None,
    hdb_min_samples=None,
    hdb_cluster_selection_method="eom",
    hdb_cluster_selection_epsilon=0.0,
    random_state=42,
    auto=True,
    target_range=None
):
    """
    Entry point for performing clustering using UMAP and HDBSCAN.

    Args:
        embeddings (np.ndarray): Input embeddings.
        auto (bool): Whether to use automatic mode.
        target_range (tuple): Desired cluster count range (only for auto).
        umap_*: Manual UMAP parameters (ignored in auto mode).
        hdb_*: Manual HDBSCAN parameters (ignored in auto mode).

    Returns:
        tuple: (HDBSCAN model, UMAP reducer, reduced embeddings)
    """
    if auto:
        return perform_clustering_auto(
            embeddings,
            target_range=target_range,
            umap_metric=umap_metric,
            hdb_method=hdb_cluster_selection_method,
            hdb_epsilon=hdb_cluster_selection_epsilon,
            random_state=random_state,
        )
    # manual clustering mode
    N = len(embeddings)
    if umap_n_neighbors is None or umap_min_dist is None:
        umap_n_neighbors, umap_min_dist = _umap_params_by_size(N)
    if hdb_min_samples is None:
        hdb_min_samples = _min_samples_by_size(N)
    if hdb_min_cluster_size is None:
        K_min, K_max = _pick_target_range(N)
        hdb_min_cluster_size = max(20, N // ((K_min + K_max) // 2))

    reducer, emb2d = _fit_umap_once(embeddings, umap_n_neighbors, umap_min_dist, metric=umap_metric, random_state=random_state)
    clusterer, _ = _fit_hdbscan(emb2d, hdb_min_cluster_size, hdb_min_samples,
                                method=hdb_cluster_selection_method,
                                epsilon=hdb_cluster_selection_epsilon)
    return clusterer, reducer, emb2d
