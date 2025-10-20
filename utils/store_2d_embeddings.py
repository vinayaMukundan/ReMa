import pandas as pd
from umap import UMAP
from utils import Logic

def upload_embeddings(embeddings, paper_id):
    # We reduce the input embeddings from 768 dimenions to 384 dimenions
    # umap_model = UMAP(
    #     n_components=384, min_dist=0.0, metric='cosine', random_state=42
    # )
    #
    # embeddings = umap_model.fit_transform(embeddings)

    # Create DataFrame
    df = pd.DataFrame({"paperId": paper_id, "abstractVector": embeddings.tolist()})

    # Call the function to upload
    Logic.UpdateEmbeddingData(df, chunkSize=1000)

    print("Embeddings(768-dim) uploaded successfully to database!")