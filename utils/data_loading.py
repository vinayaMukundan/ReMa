# Load data from huggingface
from datasets import load_dataset
from sentence_transformers import SentenceTransformer
from utils import Logic
import numpy as np

def load_data():
    # ArXiv
    # dataset = load_dataset("maartengr/arxiv_nlp")["train"]
    # abstracts = dataset["Abstracts"][:2000]
    # titles = dataset["Titles"][:2000]

    # Semantic Scholar
    data = Logic.GetNewAbstracts()
    # Extract metadata
    # Extract lists of abstracts and titles
    abstracts = [record['T_ABSTRACT'] for record in data]
    titles = [record['T_TITLE'] for record in data]
    paper_id = [record['G_PAPER'] for record in data]
    # embeddings = np.array([np.array(record['V_EMBED']) for record in data])

    print("no. of abstracts: ", len(abstracts))
    # Create an embedding for each abstract
    embedding_model = SentenceTransformer('thenlper/gte-small')
    embeddings = embedding_model.encode(abstracts, show_progress_bar=True)

    return embedding_model, embeddings, titles, abstracts, paper_id