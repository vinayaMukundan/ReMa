import pandas as pd
from umap import UMAP
from code import Logic

def upload_embeddings(embeddings, paper_id):
    # We reduce the input embeddings from 384 dimenions to 2 dimenions
    # umap_model = UMAP(
    #     n_components=2, min_dist=0.0, metric='cosine', random_state=42
    # )
    #
    # reduced_embeddings = umap_model.fit_transform(embeddings)

    # Create DataFrame
    df = pd.DataFrame({"paperId": paper_id, "embedding": embeddings.tolist()})

    # Call the function to upload
    Logic.UpdateEmbeddingData(df)

    print("Embeddings uploaded successfully to database!")