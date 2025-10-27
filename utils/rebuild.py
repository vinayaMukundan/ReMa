#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Daily rebuild + merge pipeline using topic embedding similarity to preserve cluster IDs.
Relabels all clusters with LLM (perform_labelling) after merge.
"""

from utils.data_loading import load_data
from utils.umap_hdbsc import perform_clustering
from utils.store_embeddings import upload_embeddings
from utils.reranking import perform_topic_modelling
from utils.llm_labels import perform_labelling
from utils.store_cluster import upload_cluster

import json, time, logging
import numpy as np

from Logic import GetEmbeddings

# ---------------- MAIN ----------------
def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    t0 = time.time()

    # 1️⃣ Load base data
    logging.info("Fetching existing embeddings...")
    df_emb = GetEmbeddings()  # expects G_PAPER, T_ABSTRACT, V_ABSTRACT
    if df_emb is None:
        logging.error("No embeddings found in DB. Aborting.")
        return

    ids_base = [record['G_PAPER'] for record in df_emb]
    docs_base = [record['T_ABSTRACT'] for record in df_emb]
    titles_base = [record['T_TITLE'] for record in df_emb]
    emb_base = np.array([np.array(record['V_ABSTRACT']) for record in df_emb])
    logging.info(f"Base docs: {len(docs_base)}")

    # 3️⃣ Get new papers & Embed new docs
    logging.info("Fetching new abstracts...")
    embedding_model, emb_new, titles_new, docs_new, ids_new = load_data()
    logging.info(f"Embedding {len(emb_new)} new papers...")
    upload_embeddings(embeddings=emb_new, paper_id=ids_new)

    # Combine old+new and recluster
    # OPTIONAL Force a band parameter: target_range=(120, 180)
    embeddings = np.vstack([emb_base, emb_new]).astype(np.float32)
    hdbscan_model, umap_model, reduced_embeddings = perform_clustering(embeddings, auto=True)
    print("Clustering...DONE")

    # Step 4: Perform topic modelling
    abstracts = docs_base + docs_new
    topic_model = perform_topic_modelling(abstracts, reduced_embeddings, embedding_model, umap_model, hdbscan_model)
    print("ReRanking...DONE")

    # 8️⃣ Relabel all clusters with LLM
    logging.info("Relabelling all clusters with LLM...")
    titles = titles_base + titles_new
    topic_model = perform_labelling(topic_model, titles)

    logging.info(f"✅ Completed merge + relabel in {time.time() - t0:.1f}s")

    # Step 6: Generate labels using llm
    paper_id = ids_base + ids_new
    upload_cluster(topic_model, paper_id, embeddings)
    print("Uploading (clusters)...DONE")


if __name__ == "__main__":
    main()