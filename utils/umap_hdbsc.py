from umap import UMAP
from hdbscan import HDBSCAN
from sklearn.preprocessing import normalize
import time

def perform_clustering(embeddings):
    start_time = time.time()

    # We reduce the input embeddings from 384 dimenions to 5 dimenions
    umap_model = UMAP(
        n_components=5, min_dist=0.0, metric='cosine', random_state=42
    )
    # normalization + euclidean = cosine for Bertopic
    normalized_embeddings = normalize(embeddings, norm='l2')  # shape: (n_samples, 768)
    reduced_embeddings = umap_model.fit_transform(normalized_embeddings)

    # We fit the model and extract the clusters
    hdbscan_model = HDBSCAN(
        min_cluster_size=30, metric='euclidean', cluster_selection_method='eom', prediction_data=True
    )
    end_time = time.time()
    print(f"UMAP + HDBSCAN time: {end_time - start_time:.4f} seconds")

    return hdbscan_model, umap_model, reduced_embeddings