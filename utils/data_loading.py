"""
data_loading.py
"""
from sentence_transformers import SentenceTransformer
from utils import Logic
import numpy as np
import pandas as pd
import time

def load_data():
    """
    Loads new paper data, computes & uploads sentence embeddings for their abstracts.

    Returns:
        tuple: A 5-element tuple containing:
            - embedding_model (SentenceTransformer): The embedding model used.
            - embeddings (np.ndarray): 768D embeddings for each abstract.
            - titles (list of str): Titles of the papers.
            - abstracts (list of str): Abstract texts.
            - paper_id (list of str): Unique identifiers for each paper.

    Notes:
        - Uses 'all-mpnet-base-v2' from sentence-transformers.
        - Logs embedding time and number of abstracts loaded.
    """
    start_time = time.time()

    # Fetch new abstracts from the database
    data = Logic.GetNewAbstracts()

    # Extract metadata from raw data
    abstracts = [record['T_ABSTRACT'] for record in data]
    titles = [record['T_TITLE'] for record in data]
    paper_id = [record['G_PAPER'] for record in data]
    # embeddings = np.array([np.array(record['V_EMBED']) for record in data])

    print("no. of abstracts: ", len(abstracts))
    if len(abstracts) == 0:
        print("no abstracts")
        return

    # Generate sentence embeddings (768D) using transformer model
    embedding_model = SentenceTransformer('sentence-transformers/all-mpnet-base-v2')
    embeddings = embedding_model.encode(
        abstracts,
        show_progress_bar=True,
        convert_to_numpy=True).astype(np.float32)

    end_time = time.time()
    print(f"Embedding time: {end_time - start_time:.4f} seconds")

    df = pd.DataFrame({"paperId": paper_id, "abstractVector": embeddings.tolist()})
    Logic.UpdateEmbeddingData(df, chunkSize=1000)

    print(f"Embeddings({len(embeddings)} * {len(embeddings[0])}d) uploaded successfully to database!")

    return embedding_model, embeddings, titles, abstracts, paper_id