from bertopic import BERTopic
from bertopic.representation import KeyBERTInspired
from bertopic.representation import MaximalMarginalRelevance
import time

def perform_topic_modelling(abstracts, embeddings, embedding_model, umap_model, hdbscan_model):
    start_time = time.time()

    # Train our model with our previously defined models
    topic_model = BERTopic(
        embedding_model=embedding_model,
        umap_model=umap_model,
        hdbscan_model=hdbscan_model,
        calculate_probabilities=True,
        verbose=True
    )
    topic_model.fit(abstracts, embeddings)
    document_info = topic_model.get_document_info(abstracts)
    clusters = document_info["Topic"]
    print("no. of clusters:",len(set(clusters)))

    # Update our topic representations using KeyBERTInspired
    representation_model = KeyBERTInspired()
    topic_model.update_topics(abstracts, representation_model=representation_model)
    # Update our topic representations to MaximalMarginalRelevance
    representation_model = MaximalMarginalRelevance(diversity=0.5)
    topic_model.update_topics(abstracts, representation_model=representation_model)

    end_time = time.time()
    print(f"BERTopic + KeyBERT time: {end_time - start_time:.4f} seconds")

    return topic_model
