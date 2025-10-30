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
    def __init__(self, searchMode, keyword, submit, minyear=None, maxyear=None):
        self.searchMode = searchMode
        self.keyword = keyword
        self.submit = submit
        self.minyear = minyear
        self.maxyear = maxyear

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
    Handles both single dicts and lists of dicts.

    :param data: Dictionary or list of dictionaries (JSON response). Can be None.
    :param mapping: Dictionary mapping old keys to new keys.
    :return: Transformed data (dict or list) with remapped keys.
             Returns [] if input is None or unsupported type.
    """
    if data is None:
        return []

    if isinstance(data, dict):
        # Handle single dictionary
        return {
            mapping.get(key, key): value for key, value in data.items()
        }

    elif isinstance(data, list):
        # Handle list of dictionaries
        transformed_data = []
        for item in data:
            if isinstance(item, dict):
                transformed_item = {
                    mapping.get(key, key): value for key, value in item.items()
                }
                transformed_data.append(transformed_item)
            else:
                # Skip non-dict items
                continue
        return transformed_data

    else:
        # For strings, numbers, etc. — return empty list to match old behavior
        return []

@app.route('/api/splash', methods=['GET'])
def get_system_stats():
    """
    API endpoint to retrieve system-level statistics.

    Returns:
        JSON response with:
        - total_papers
        - total_clusters
        - min_year, max_year
        - avg_papers_per_cluster
        - unique_fos_domains
    """
    try:
        # Call your Logic method
        stats = Logic.GetSystemStats()

        if not stats:
            return jsonify({"error": "Could not retrieve system stats"}), 500

        # Convert numeric values to basic types for JSON serialization
        response = {
            "totalPapers": int(stats.get("total_papers", 0)),
            "totalClusters": int(stats.get("total_clusters", 0)),
            "yearRange": {
                "min": stats.get("min_year"),
                "max": stats.get("max_year")
            },
            "avgPapersPerCluster": float(stats.get("avg_papers_per_cluster") or 0.0),
            "uniqueFosDomains": int(stats.get("unique_fos_domains", 0))
        }

        return jsonify(response), 200

    except Exception as e:
        logger.error(f"Error in /api/system-stats: {e}")
        return jsonify({"error": "Internal server error"}), 500

@app.route('/api/coordinates', methods=['GET'])
def get_coordinates():
    try:
        # Get query parameters
        level = request.args.get('level')
        minyear = request.args.get('minyear')
        maxyear = request.args.get('maxyear')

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

        # Validate and convert year filters
        try:
            minyear = int(minyear) if minyear not in (None, '', 'null') else None
            maxyear = int(maxyear) if maxyear not in (None, '', 'null') else None
        except (ValueError, TypeError):
            return jsonify({"error": "minyear and maxyear must be integers"}), 400

        # Optional: Validate logical consistency
        if minyear is not None and maxyear is not None and minyear > maxyear:
            return jsonify({"error": "minyear cannot be greater than maxyear"}), 400

        # Extract bbox values only if bbox exists
        bbox_data = [bbox['x1'], bbox['y1'], bbox['x2'], bbox['y2']] if bbox else None

        # Call backend with years
        json_response = GetCoOrdinates(level, clusterIDs, bbox_data, minyear=minyear, maxyear=maxyear)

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
        # Parse and validate year filters as integers or None
        minyear = data.get('minyear')
        maxyear = data.get('maxyear')

        # Convert to int if present and valid, else None
        try:
            minyear = int(minyear) if minyear not in (None, '', 'null', 'undefined') else None
        except (ValueError, TypeError):
            return jsonify({"error": "Invalid value for minyear. Must be an integer."}), 400

        try:
            maxyear = int(maxyear) if maxyear not in (None, '', 'null', 'undefined') else None
        except (ValueError, TypeError):
            return jsonify({"error": "Invalid value for maxyear. Must be an integer."}), 400

        # Validate input
        if not paperIDs:
            return jsonify({"error": "No paper_ids provided"}), 400
        try:
            #logger.info("Fetching papers data")
            json_response = GetFilteredPapers(paperIDs, minyear=minyear, maxyear=maxyear)

            # Transform keys in the response
            transformed_response = transform_keys(json_response, key_mapping)

            return jsonify(transformed_response), 200
        except Exception as e:
            logger.error(f"Error fetching papers: {e}")
            return jsonify({"error": str(e)}), 500
    except Exception as e:
        logger.error(f"Error fetching papers: {e}")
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

# @app.route('/api/cluster-summary', methods=['GET'])
# def get_cluster_summary():
#     try:
#         # Get the paperID from the query parameters
#         clusterID = request.args.get('clusterID')
#         if not clusterID:
#             return jsonify({"error": "clusterID is required"}), 400
#
#         # Call the GetClusterSummary method
#         json_response = Logic.GetClusterSummary(clusterID)
#
#         # Transform keys in the response
#         transformed_response = transform_keys(json_response, key_mapping)
#
#         return jsonify(transformed_response), 200
#     except Exception as e:
#         logger.error(f"Error fetching cluster details: {e}")
#         return jsonify({"error": str(e)}), 500
@app.route('/api/cluster-summary', methods=['GET'])
def get_cluster_summary():
    try:
        clusterID = request.args.get('clusterID')
        if not clusterID:
            return jsonify({"error": "clusterID is required"}), 400

        json_response = Logic.GetClusterSummary(clusterID)

        transformed_response = transform_keys(json_response, key_mapping)

        return jsonify(transformed_response), 200

    except Exception as e:
        logger.error(f"Error fetching cluster details: {e}")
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

        # Extract year filters (optional)
        minyear = data.get('minyear')
        maxyear = data.get('maxyear')

        # Convert to int or None
        try:
            minyear = int(minyear) if minyear not in (None, '', 'null') else None
            maxyear = int(maxyear) if maxyear not in (None, '', 'null') else None
        except (ValueError, TypeError):
            return jsonify({"error": "minyear and maxyear must be integers"}), 400

            # Optional: Validate logical range
        if minyear is not None and maxyear is not None and minyear > maxyear:
            return jsonify({"error": "minyear cannot be greater than maxyear"}), 400

        # Create the SearchInputObject from the incoming JSON data
        search_input = SearchInputObject(
            searchMode=data['searchMode'],
            keyword=data['keyword'],
            submit=data['submit'],
            minyear=minyear,
            maxyear=maxyear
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