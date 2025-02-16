from umap import UMAP
from hdbscan import HDBSCAN

def perform_clustering(embeddings):
    # We reduce the input embeddings from 384 dimenions to 5 dimenions
    umap_model = UMAP(
        n_components=5, min_dist=0.0, metric='cosine', random_state=42
    )

    reduced_embeddings = umap_model.fit_transform(embeddings)

    # We fit the model and extract the clusters
    hdbscan_model = HDBSCAN(
        min_cluster_size=50, metric='euclidean', cluster_selection_method='eom'
    ).fit(reduced_embeddings)

    return hdbscan_model, umap_model, reduced_embeddings