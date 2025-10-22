from bertopic import BERTopic
from bertopic.representation import KeyBERTInspired, MaximalMarginalRelevance
import time
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

EXTRA = {'et', 'al', 'using', 'based'}
STOPS = ENGLISH_STOP_WORDS.union(EXTRA)

# 👇 convert to list (or tuple) before giving it to CountVectorizer
STOPS_LIST = list(STOPS)



def perform_topic_modelling(abstracts, embeddings, embedding_model, umap_model, hdbscan_model):
    start_time = time.time()

    # Vectorizer used by BERTopic's c-TF-IDF step
    vectorizer = CountVectorizer(
        stop_words=STOPS_LIST,
        ngram_range=(1, 2),
        token_pattern=r"(?u)\b[a-zA-Z]{3,}\b",
        min_df=5,
        max_df=0.5
    )

    # Optional: make c-TF-IDF drop very frequent terms automatically
    # from bertopic.vectorizers import ClassTfidfTransformer
    # ctfidf = ClassTfidfTransformer(reduce_frequent_words=True)
    # topic_model = BERTopic(
    #     vectorizer_model=vectorizer,
    #     ctfidf_model=ctfidf,
    #     embedding_model=embedding_model,
    #     umap_model=umap_model,
    #     hdbscan_model=hdbscan_model,
    #     calculate_probabilities=True,
    #     verbose=True
    # )

    topic_model = BERTopic(
        vectorizer_model=vectorizer,
        embedding_model=embedding_model,
        umap_model=umap_model,
        hdbscan_model=hdbscan_model,
        calculate_probabilities=True,
        verbose=True
    )
    topic_model.fit(abstracts, embeddings)
    document_info = topic_model.get_document_info(abstracts)
    clusters = document_info["Topic"]
    print("no. of clusters:", len(set(clusters)))

    # 1) KeyBERT-inspired representation to get strong candidates
    topic_model.update_topics(abstracts, representation_model=KeyBERTInspired())

    # 2) Increase diversity among the top words with MMR
    topic_model.update_topics(abstracts, representation_model=MaximalMarginalRelevance(diversity=0.7))

    end_time = time.time()
    print(f"BERTopic + KeyBERT time: {end_time - start_time:.2f}s")

    return topic_model
