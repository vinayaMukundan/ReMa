import time
import spacy
from bertopic import BERTopic
from bertopic.representation import KeyBERTInspired, MaximalMarginalRelevance
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS
from bertopic.vectorizers import ClassTfidfTransformer

EXTRA = {"et", "and", "to", "for", "as", "of", "to", "is", "were", "al", "this", "was", "are", "is", "be", "been", "being", 'using', 'based', "mg", "ci", "95", "sd", "pm", "hz", "mm", "min", "max"}

STOPS = ENGLISH_STOP_WORDS.union(EXTRA)
STOPS_LIST = list(STOPS)

nlp = spacy.load("en_core_web_sm", disable=["ner","parser","lemmatizer"])
ALLOWED = {"NOUN", "PROPN", "ADJ", "VERB"}



def perform_topic_modelling(abstracts, embeddings, embedding_model, umap_model, hdbscan_model):
    """
    Perform topic modeling and reranking on the abstracts and embeddings.

    Args:
        abstracts (List[str]): List of document abstracts.
        embeddings (np.ndarray): Precomputed sentence embeddings.
        embedding_model: SentenceTransformer
        umap_model: UMAP model used for dimensionality reduction.
        hdbscan_model: HDBSCAN clustering model.

    Returns:
        BERTopic: Fitted topic model with reranked topics.
    """
    start_time = time.time()

    # Vectorizer with stricter stopword filtering
    vectorizer = CountVectorizer(
        stop_words=STOPS_LIST,
        ngram_range=(1, 2),
        token_pattern=r"(?u)\b[a-zA-Z]{3,}\b",
        min_df=5,
        max_df=0.5,
        lowercase=True,
        strip_accents='ascii'
    )


    # c-TF-IDF to drop very frequent terms automatically
    ctfidf = ClassTfidfTransformer(reduce_frequent_words=True)

    # We filter abstract texts by POS tags
    def pos_filter_text(s: str) -> str:
        doc = nlp(s or "")
        toks = [t.text for t in doc if t.is_alpha and len(t.text) >= 3 and t.pos_ in ALLOWED]
        return " ".join(toks)

    repr_texts = [pos_filter_text(x) for x in abstracts]

    topic_model = BERTopic(
        vectorizer_model=vectorizer,
        ctfidf_model=ctfidf,
        embedding_model=embedding_model,
        umap_model=umap_model,
        hdbscan_model=hdbscan_model,
        calculate_probabilities=True,
        verbose=True
    )
    topic_model.fit_transform(abstracts, embeddings)

    document_info = topic_model.get_document_info(abstracts)
    clusters = document_info["Topic"]
    print("no. of clusters:", len(set(clusters)))

    # KeyBERT-inspired representation to get strong candidates
    topic_model.update_topics(repr_texts, representation_model=KeyBERTInspired())

    # Increase diversity among the top words with MMR
    topic_model.update_topics(repr_texts, representation_model=MaximalMarginalRelevance(diversity=0.7))

    end_time = time.time()
    print(f"BERTopic + KeyBERT time: {end_time - start_time:.2f}s")

    return topic_model
