def visualize_clusters(topic_model, titles, reduced_embeddings):
    print("titles, reduced embeddings shape", len(titles), reduced_embeddings.shape[0])
    # topic_info = topic_model.get_topic_info()
    # Convert to dictionary (since topic_info is likely a Pandas DataFrame)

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