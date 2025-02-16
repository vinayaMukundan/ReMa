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

def upload_cluster(topic_model, paper_id, embeddings):

    cluster_info = topic_model.get_topic_info()
    # Get document-to-cluster mappings
    document_info = topic_model.get_document_info(paper_id)

    # We reduce the input embeddings from 384 dimenions to 2 dimenions
    umap_model = UMAP(
        n_components=2, min_dist=0.0, metric='cosine', random_state=42
    )

    reduced_embeddings = umap_model.fit_transform(embeddings)

    # Initialize cluster data structure
    cluster_map = {}

    # Iterate over clusters to initialize metadata
    for _, cluster in cluster_info.iterrows():
        clusterID = generate_cluster_id()
        cluster_map[cluster['Topic']] = {
            "clusterID": clusterID,
            "keywords": cluster['Representation'],
            "generatedName": cluster['Name'],
            "paperIds": []  # Store associated paper IDs
        }

    # Assign paper IDs to their respective clusters
    for idx, row in document_info.iterrows():
        topic = row['Topic']
        if topic in cluster_map:
            cluster_map[topic]["paperIds"].append(row['Document'])  # Associate paper ID

    # Prepare DataFrame
    rows = []
    for topic, data in cluster_map.items():
        for paper_id in data["paperIds"]:
            rows.append({
                    "paperId": paper_id,
                    "clusterID": data["clusterID"],
                    "keywords": data["keywords"],
                    "generatedName": data["generatedName"],
                    "CoOrdinates": reduced_embeddings[paper_id.index(paper_id)].tolist()
            })

    df = pd.DataFrame(rows)

    # Upload data
    Logic.RefreshClusterData(df)
    print("Cluster data uploaded successfully!")