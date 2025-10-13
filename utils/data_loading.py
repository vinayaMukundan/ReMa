# Load data from huggingface
from datasets import load_dataset
from sentence_transformers import SentenceTransformer
from utils import Logic
import numpy as np
import time

def load_data():
    start_time = time.time()
    # ArXiv
    # dataset = load_dataset("maartengr/arxiv_nlp")["train"]
    # abstracts = dataset["Abstracts"][:2000]
    # titles = dataset["Titles"][:2000]

    # Semantic Scholar
    data = Logic.GetNewAbstracts()
    # data = data[:2000]
    # Extract metadata
    # Extract lists of abstracts and titles
    abstracts = [record['T_ABSTRACT'] for record in data]
    titles = [record['T_TITLE'] for record in data]
    paper_id = [record['G_PAPER'] for record in data]
    # embeddings = np.array([np.array(record['V_EMBED']) for record in data])

    print("no. of abstracts: ", len(abstracts))
    if len(abstracts) == 0:
        print("no abstracts")
        return
    # Create an embedding for each abstract
    embedding_model = SentenceTransformer('sentence-transformers/all-mpnet-base-v2')
    embeddings = embedding_model.encode(abstracts, show_progress_bar=True, convert_to_numpy=True).astype(np.float32)
    end_time = time.time()
    print(f"Embedding time: {end_time - start_time:.4f} seconds")

    return embedding_model, embeddings, titles, abstracts, paper_id