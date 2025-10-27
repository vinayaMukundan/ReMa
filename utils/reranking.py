from bertopic import BERTopic
from bertopic.representation import PartOfSpeech, KeyBERTInspired, MaximalMarginalRelevance
import time
import spacy
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS
from bertopic.vectorizers import ClassTfidfTransformer

EXTRA = {"et", "and", "to", "for", "as", "of", "to", "is", "were", "al", "this", "was", "are", "is", "be", "been", "being", 'using', 'based', "mg", "ci", "95", "sd", "pm", "hz", "mm", "min", "max"}
STOPS = ENGLISH_STOP_WORDS.union(EXTRA)

# 👇 convert to list (or tuple) before giving it to CountVectorizer
STOPS_LIST = list(STOPS)
nlp = spacy.load("en_core_web_sm", disable=["ner","parser","lemmatizer"])
ALLOWED = {"NOUN", "PROPN", "ADJ", "VERB"}  # include verbs as you requested



def perform_topic_modelling(abstracts, embeddings, embedding_model, umap_model, hdbscan_model):
    start_time = time.time()

    # Vectorizer used by BERTopic's c-TF-IDF step
    vectorizer = CountVectorizer(
        stop_words=STOPS_LIST,
        ngram_range=(1, 2),
        token_pattern=r"(?u)\b[a-zA-Z]{3,}\b",
        min_df=5,
        max_df=0.5,
        lowercase=True,
        strip_accents='ascii'
    )


    # Optional: make c-TF-IDF drop very frequent terms automatically
    # from bertopic.vectorizers import ClassTfidfTransformer
    ctfidf = ClassTfidfTransformer(reduce_frequent_words=True)
    # topic_model = BERTopic(
    #     vectorizer_model=vectorizer,
    #     ctfidf_model=ctfidf,
    #     embedding_model=embedding_model,
    #     umap_model=umap_model,
    #     hdbscan_model=hdbscan_model,
    #     calculate_probabilities=True,
    #     verbose=True
    # )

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

    # 1) KeyBERT-inspired representation to get strong candidates
    topic_model.update_topics(repr_texts, representation_model=KeyBERTInspired())

    # 2) Increase diversity among the top words with MMR
    topic_model.update_topics(repr_texts, representation_model=MaximalMarginalRelevance(diversity=0.7))

    end_time = time.time()
    print(f"BERTopic + KeyBERT time: {end_time - start_time:.2f}s")

    return topic_model
