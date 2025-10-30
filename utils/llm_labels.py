from transformers import pipeline
from bertopic.representation import TextGeneration
import time

def perform_labelling(topic_model, abstracts):
    start = time.time()

    prompt = """I have a topic that contains the following documents:
    [DOCUMENTS]

    The topic is described by the following keywords: '[KEYWORDS]'.

    Based on the documents and keywords, what is this topic about?"""

    # Update our topic representations using Flan-T5
    generator = pipeline('text2text-generation', model='google/flan-t5-small')
    representation_model = TextGeneration(
        generator, prompt=prompt, doc_length=50, tokenizer="whitespace"
    )
    topic_model.update_topics(abstracts, representation_model=representation_model)

    end = time.time()
    print(f"Time taken to perform labelling:  + {end - start:.4f} seconds")

    labels = {}
    cluster_info = topic_model.get_topic_info()
    for _, cluster in cluster_info.iterrows():
        tid = int(cluster["Topic"])
        labels[tid] = cluster["Name"]

    return topic_model, labels