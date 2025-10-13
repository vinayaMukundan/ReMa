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
    "T_GEN_NM": "GeneratedName",
    "T_DESC": "ClusterDescription"
}


def transform_keys(data, mapping):
    """
    Transform the keys in the data according to the provided mapping.

    :param data: List of dictionaries (JSON response). Can be None.
    :param mapping: Dictionary mapping old keys to new keys.
    :return: List of dictionaries with transformed keys. Returns [] if input is None or invalid.
    """
    if not isinstance(data, list):  # Handles None, [], and non-list inputs
        return []

    transformed_data = []
    for item in data:
        if isinstance(item, dict):
            transformed_item = {mapping.get(key, key): value for key, value in item.items()}
            transformed_data.append(transformed_item)
        else:
            # Skip non-dict items
            continue
    return transformed_data

@app.route('/api/coordinates', methods=['GET'])
def get_coordinates():
    try:
        # Get query parameters
        level = request.args.get('level')

        # Validate level exists and is valid
        if not level:
            return jsonify({"error": "Level is required"}), 400
        if level not in ['0', '1', '2']:
            return jsonify({"error": "level must be '0', '1', or '2'"}), 400

        # Parse clusterIDs (optional, but required for level 1)
        clusterIDs = request.args.get('clusterIDs')
        if clusterIDs:
            try:
                clusterIDs = [x.strip() for x in clusterIDs.split(',')]
                if not clusterIDs:
                    raise ValueError("Empty cluster list")
            except Exception:
                return jsonify({"error": "clusterIDs must be a non-empty, comma-separated list of cluster IDs"}), 400

        # Enforce clusterIDs for level 1
        if level == '1' and not clusterIDs:
            return jsonify({"error": "clusterIDs is required for level 1"}), 400

        # Parse bbox
        bbox_str = request.args.get('bbox')
        bbox = None
        if bbox_str:
            try:
                coords = [float(x) for x in bbox_str.split(',')]
                if len(coords) != 4:
                    raise ValueError("Exactly 4 values required")
                x1, y1, x2, y2 = coords
                if x1 > x2 or y1 > y2:
                    return jsonify({"error": "bbox must satisfy: minX <= maxX, minY <= maxY"}), 400
                bbox = {'x1': x1, 'y1': y1, 'x2': x2, 'y2': y2}
            except (ValueError, TypeError):
                return jsonify({"error": "bbox must be 4 comma-separated numbers: minX,minY,maxX,maxY"}), 400

        # Enforce bbox for level 2
        if level == '2' and not bbox:
            return jsonify({"error": "bbox is required for level 2"}), 400

        # Extract bbox values only if bbox exists
        bbox_data = [bbox['x1'], bbox['y1'], bbox['x2'], bbox['y2']] if bbox else None

        json_response = GetCoOrdinates(level, clusterIDs, bbox_data)

        # Transform keys (frontend mapping)
        transformed_response = transform_keys(json_response, key_mapping)

        return jsonify(transformed_response), 200

    except Exception as e:
        logger.error(f"Error fetching coordinates: {e}")
        return jsonify({"error": "Internal server error"}), 500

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

@app.route('/api/papers-bycluster', methods=['GET'])
def get_papers_by_cluster():
    try:
        # Get the clusterID from the query parameters
        clusterID = request.args.get('clusterID')
        if not clusterID:
            return jsonify({"error": "clusterID is required"}), 400

        # Call the GetPaperDetails method
        json_response = Logic.GetPapersByCluster(clusterID)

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
        json_response = Logic.KeywordSearch(search_input)

        # Transform keys in the response
        transformed_response = transform_keys(json_response, key_mapping)

        return jsonify(transformed_response), 200
    except Exception as e:
        logger.error(f"Error fetching paper details: {e}")
        return jsonify({"error": str(e)}), 500

# Run the Flask app
if __name__ == '__main__':
    app.run(debug=True)