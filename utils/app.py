from flask import Flask, jsonify, request
from flask_cors import CORS
import logging
import Logic

# Import your existing methods
from Logic import GetCoOrdinates, GetPaperDetails, GetFilteredPapers

app = Flask(__name__)
CORS(app)  # Enable CORS for the entire app

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Define the SearchInputObject class
class SearchInputObject:
    def __init__(self, searchMode, keyword, submit):
        self.searchMode = searchMode
        self.keyword = keyword
        self.submit = submit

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
        #logger.info("Fetching coordinates data")
        json_response = GetCoOrdinates()

        # Transform keys in the response
        transformed_response = transform_keys(json_response, key_mapping)

        return jsonify(transformed_response), 200
    except Exception as e:
        logger.error(f"Error fetching coordinates: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/paper/filtered-papers', methods=['POST'])
def get_filtered_papers():
    try:
        # Get paper IDs from request body
        data = request.get_json()
        paperIDs = data.get('paper_ids', [])

        # Validate input
        if not paperIDs:
            return jsonify({"error": "No paper_ids provided"}), 400
        try:
            #logger.info("Fetching coordinates data")
            json_response = GetFilteredPapers(paperIDs)

            # Transform keys in the response
            transformed_response = transform_keys(json_response, key_mapping)

            return jsonify(transformed_response), 200
        except Exception as e:
            logger.error(f"Error fetching coordinates: {e}")
            return jsonify({"error": str(e)}), 500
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

@app.route('/api/search', methods=['POST'])
def SearchPapersByKeyword():
    try:
        # Get the JSON data sent in the request
        data = request.get_json()

        # Ensure the input data contains all required fields
        if not all(key in data for key in ['searchMode', 'keyword', 'submit']):
            return jsonify({'message': 'Missing required fields'}), 400

        # Create the SearchInputObject from the incoming JSON data
        search_input = SearchInputObject(
            searchMode=data['searchMode'],
            keyword=data['keyword'],
            submit=data['submit']
        )

        # Process the search with the provided input (example placeholder)
        # Call the GetPaperDetails method
        json_response = Logic.SearchPapersByKeyword(search_input)

        # Transform keys in the response
        transformed_response = transform_keys(json_response, key_mapping)

        return jsonify(transformed_response), 200
    except Exception as e:
        logger.error(f"Error fetching paper details: {e}")
        return jsonify({"error": str(e)}), 500

# Run the Flask app
if __name__ == '__main__':
    app.run(debug=True)