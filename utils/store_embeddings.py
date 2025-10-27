import pandas as pd
from utils import Logic

def upload_embeddings(embeddings, paper_id):

    # Create DataFrame
    df = pd.DataFrame({"paperId": paper_id, "abstractVector": embeddings.tolist()})

    # Call the function to upload
    Logic.UpdateEmbeddingData(df, chunkSize=1000)

    print("Embeddings(768-dim) uploaded successfully to database!")