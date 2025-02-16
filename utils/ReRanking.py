from bertopic import BERTopic
from bertopic.representation import KeyBERTInspired
from bertopic.representation import MaximalMarginalRelevance

def perform_topic_modelling(abstracts, embeddings, embedding_model, umap_model, hdbscan_model):

    # Train our model with our previously defined models
    topic_model = BERTopic(
        embedding_model=embedding_model,
        umap_model=umap_model,
        hdbscan_model=hdbscan_model,
        verbose=True
    ).fit(abstracts, embeddings)

    clusters = hdbscan_model.labels_
    print("no. of clusters:",len(set(clusters)))
    # Update our topic representations using KeyBERTInspired
    representation_model = KeyBERTInspired()
    topic_model.update_topics(abstracts, representation_model=representation_model)
    # Update our topic representations to MaximalMarginalRelevance
    representation_model = MaximalMarginalRelevance(diversity=0.5)
    topic_model.update_topics(abstracts, representation_model=representation_model)

    return topic_model
