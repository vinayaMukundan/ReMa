import random
import string
from umap import UMAP
import pandas as pd
from utils import Logic

# Set to keep track of generated cluster IDs to ensure uniqueness
generated_cluster_ids = set()

def generate_cluster_id():
    # Generate a new unique cluster ID
    while True:
        cluster_id = ''.join(random.choices(string.ascii_uppercase + string.digits, k=32))
        if cluster_id not in generated_cluster_ids:
            generated_cluster_ids.add(cluster_id)
            return cluster_id

def clean_topic_labels(label):
    # Remove leading topic ID and trailing underscores
    if '_' in label:
        # Remove numeric prefix
        label = label.split('_', 1)[-1]
        # Remove trailing underscores
        label = label.strip('_').strip()
        # Capitalize first letter
        label = label[0].upper() + label[1:] if label else label
    return label


def upload_cluster(topic_model, paper_ids, embeddings, topic_labels):
    """Processes topic clusters, assigns unique IDs, and stores document associations."""

    cluster_info = topic_model.get_topic_info()
    document_info = topic_model.get_document_info(paper_ids)

    # Reduce embeddings from 384 to 2 dimensions using UMAP
    umap_model = UMAP(n_components=2, min_dist=0.0, metric='cosine', random_state=42)
    reduced_embeddings = umap_model.fit_transform(embeddings)

    # normalize topic_labels -> dict[int,str]

    llm_labels = {int(k): str(v) for k, v in topic_labels.items()}


    # Initialize cluster metadata dictionary
    cluster_map = {}

    # Assign unique cluster IDs and metadata
    for _, cluster in cluster_info.iterrows():
        tid = int(cluster["Topic"])
        clusterID = generate_cluster_id()
        cluster_map[cluster['Topic']] = {
            "clusterID": clusterID,
            "keywords": cluster['Representation'],
            # "generatedName": clean_topic_labels(cluster['Name']), #for google-t5-models
            "generatedName": llm_labels.get(tid, clean_topic_labels(str(cluster.get("Name", "")) or f"Topic {tid}")), #for Mistral:instruct
            "paperIds": []  # Will store associated paper IDs
        }

    # Map each document to its corresponding cluster
    for idx, row in document_info.iterrows():
        topic = row['Topic']
        if topic in cluster_map:
            cluster_map[topic]["paperIds"].append((row['Document'], idx))  # Store paper ID with index

    # Prepare DataFrame with correct coordinates
    rows = []
    for topic, data in cluster_map.items():
        for paper_id, idx in data["paperIds"]:
            rows.append({
                "paperId": paper_id,
                "clusterID": data["clusterID"],
                "keywords": data["keywords"],
                "generatedName": data["generatedName"],
                "clusterDescription": "placeholder for cluster description",
                "CoOrdinates": reduced_embeddings[idx].tolist()  # Correct coordinate mapping
            })

    df = pd.DataFrame(rows)

    # Upload processed data
    Logic.RefreshClusterData(df)
    print("Cluster data uploaded successfully!")