"""
Main entry point to run the full ReMa pipeline.
Loads data, performs clustering, topic modeling, LLM-based labelling, uploads clusters, and runs evaluation.
"""
from utils.data_loading import load_data
from utils.umap_hdbsc import perform_clustering
from utils.reranking import perform_topic_modelling
# from utils.llm_labels import perform_labelling
from utils.mistral_llm import perform_labelling
from utils.store_cluster import upload_cluster
from evaluation import evaluate_pipeline
import sys, os, subprocess

def main():
    """
    Runs the full pipeline:
    - Load data and embeddings
    - Perform dimensionality reduction and clustering
    - Generate topic model and reranked keywords
    - Label topics with LLM
    - Upload clusters to database
    - Evaluate clustering quality
    """
    # Step 1: Load data
    embedding_model, embeddings, titles, abstracts, paper_id = load_data()
    print("Loading data...DONE")
    print("no. of embeddings:", len(embeddings))

    # Step 2: UMAP ^ HDBSCAN
    # OPTIONAL Force a band parameter: target_range=(120, 180)
    hdbscan_model, umap_model, reduced_embeddings = perform_clustering(embeddings, auto=True)
    print("Clustering...DONE")

    # Step 3: Perform topic modelling
    topic_model = perform_topic_modelling(abstracts, reduced_embeddings, embedding_model, umap_model, hdbscan_model)
    print("ReRanking...DONE")

    # Step 4: Generate labels using llm
    topic_model, labels = perform_labelling(topic_model, titles)
    print("Labelling...DONE")

    # Step 5: Upload cluster information and mappings to PostgreSQL
    upload_cluster(topic_model, paper_id, embeddings, labels)
    print("Uploading (clusters)...DONE")

    # Step 6: Visualize results
    print("Ready For Visualization...")

    # Step 7: Evaluation
    print("Starting Evaluation...")
    _ = evaluate_pipeline(
        X_umap=reduced_embeddings,
        hdbscan_model=hdbscan_model,
        topic_model=topic_model,
        abstracts=abstracts,
        top_n_words=10,
        ignore_noise=True,
        save_json_path="./eval_out/evaluation_results.json",
        topic_labels=labels,
    )
    print("Evaluation...DONE")


if __name__ == "__main__":
    main()