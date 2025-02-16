from flask import Flask, jsonify, request
from flask_cors import CORS
import logging

# Import your existing methods
from utils.Logic import GetCoOrdinates, GetPaperDetails

app = Flask(__name__)
CORS(app)  # Enable CORS for the entire app

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Key mapping dictionary
key_mapping = {
    "G_PAPER": "PaperID",
    "T_URL": "URL",
    "N_YEAR": "Year",
    "D_PUB": "DateOfPublication",
    "T_VENUE": "Venue",
    "T_TITLE": "Title",
    "T_ABSTRACT": "Abstract",
    "N_CITN": "CitationCount",
    "T_PUBTYP": "PublicationType",
    "J_FOS": "FieldsOfStudy",
    "J_AUTHOR": "Authors",
    "J_JOURNAL": "Journal",
    "G_CLUSTER": "ClusterID",
    "P_COORD": "CoOrdinates",
    "X_COORD": "XCoOrd",
    "Y_COORD": "YCoOrd",
    "T_GEN_NM": "GeneratedName"
}

def transform_keys(data, mapping):
    """
    Transform the keys in the data according to the provided mapping.

    :param data: List of dictionaries (JSON response).
    :param mapping: Dictionary mapping old keys to new keys.
    :return: List of dictionaries with transformed keys.
    """
    transformed_data = []
    for item in data:
        transformed_item = {mapping.get(key, key): value for key, value in item.items()}
        transformed_data.append(transformed_item)
    return transformed_data


@app.route('/api/coordinates', methods=['GET'])
def get_coordinates():
    try:
        logger.info("Fetching coordinates data")
        json_response = GetCoOrdinates()

        # Transform keys in the response
        transformed_response = transform_keys(json_response, key_mapping)

        return jsonify(transformed_response), 200
    except Exception as e:
        logger.error(f"Error fetching coordinates: {e}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/paper-details', methods=['GET'])
def get_paper_details():
    try:
        # Get the paperID from the query parameters
        paper_id = request.args.get('paperID')
        if not paper_id:
            return jsonify({"error": "paperID is required"}), 400

        # Call the GetPaperDetails method
        json_response = GetPaperDetails(paper_id)

        # Transform keys in the response
        transformed_response = transform_keys(json_response, key_mapping)

        return jsonify(transformed_response), 200
    except Exception as e:
        logger.error(f"Error fetching paper details: {e}")
        return jsonify({"error": str(e)}), 500


# Run the Flask app
if __name__ == '__main__':
    app.run(debug=True)