import random
import string
from umap import UMAP
import pandas as pd
from code import Logic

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

    # We reduce the input embeddings from 384 dimenions to 2 dimenions
    umap_model = UMAP(
        n_components=2, min_dist=0.0, metric='cosine', random_state=42
    )

    reduced_embeddings = umap_model.fit_transform(embeddings)

    # Initialize lists to hold the values for each paper
    clusterIDs = []
    keywords_list = []
    generatedNames = []
    coords = reduced_embeddings.tolist()

    # Iterate over the paper_ids and generate corresponding data
    for paper in paper_id:
        # Generate a unique clusterID for each paper
        clusterID = generate_cluster_id()
        clusterIDs.append(clusterID)

        # Assuming each paper's keywords and generatedName come from the cluster_info
        # This should be tailored to your model's actual structure
        keywords_list.append(cluster_info['Representation'])  # Add appropriate logic if per-paper keywords are available
        generatedNames.append(cluster_info['Name'])  # Same for generatedName

    # Create DataFrame with the generated lists
    df = pd.DataFrame({
        "paperId": paper_id,
        "clusterID": clusterIDs,
        "keywords": keywords_list,
        "generatedName": generatedNames,
        "CoOrdinates": coords
    })

    # Call the function to upload the data
    Logic.RefreshClusterData(df)

    print("Clusters uploaded successfully to database!")