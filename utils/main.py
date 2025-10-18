from utils.data_loading import load_data
from utils.umap_hdbsc import perform_clustering
from utils.store_2d_embeddings import upload_embeddings
from utils.ReRanking import perform_topic_modelling
# from utils.llm_labels import perform_labelling
from utils.mistralLLM import perform_labelling
from utils.store_cluster import upload_cluster
from utils.visualization import visualize_clusters

def main():
    # Step 1: Load data
    embedding_model, embeddings, titles, abstracts, paper_id = load_data()
    print("Loading data...DONE")
    print("no. of embeddings:", len(embeddings))

    # Step 2: UMAP ^ HDBSCAN
    # OPTIONAL Force a band parameter: target_range=(120, 180)
    hdbscan_model, umap_model, reduced_embeddings = perform_clustering(embeddings, auto=True)
    print("Clustering...DONE")

    # Step 3: embeddings ->DB
    upload_embeddings(embeddings, paper_id)
    print("Uploading (embeddings)...DONE")

    # Step 4: Perform topic modelling
    topic_model = perform_topic_modelling(abstracts, reduced_embeddings, embedding_model, umap_model, hdbscan_model)
    print("ReRanking...DONE")

    # Step 5: Generate labels using llm
    topic_model, labels = perform_labelling(topic_model, abstracts)
    print("Labelling...DONE")

    # Step 6: Generate labels using llm
    upload_cluster(topic_model, paper_id, embeddings, labels)
    print("Uploading (clusters)...DONE")

    # Step 7: Visualize results
    # visualize_clusters(topic_model, titles, reduced_embeddings)
    print("Visualization...READY")


if __name__ == "__main__":
    main()