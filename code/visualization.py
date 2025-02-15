def visualize_clusters(topic_model, titles, reduced_embeddings):
    print("titles, reduced embeddings shape", len(titles), reduced_embeddings.shape[0])

    import json
    # Get topic information
    topic_info = topic_model.get_topic_info()
    # Convert to dictionary (since topic_info is likely a Pandas DataFrame)
    topic_info_dict = topic_info.to_dict(orient="records")
    # Save to a JSON file
    with open("topic_info.json", "w", encoding="utf-8") as f:
        json.dump(topic_info_dict, f, indent=4, ensure_ascii=False)
    print("Topic information saved to topic_info.json")

    # Assuming `reduced_embeddings` is a NumPy array and `titles` is a list
    data = [{"title": title, "embedding": embedding.tolist()} for title, embedding in zip(titles, reduced_embeddings)]
    # Save to a JSON file
    with open("reduced_embeddings.json", "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)
    print("Reduced embeddings and titles saved to reduced_embeddings.json")

    # Visualize topics and documents
    fig = topic_model.visualize_documents(
        titles,
        reduced_embeddings=reduced_embeddings,
        width=1200,
        hide_annotations=True
    )
    # Save to HTML
    output_file = 'visualizations.html'
    fig.write_html(output_file)
    print(f"Visualization saved to {output_file}. Open it in a browser.")
    fig.show()