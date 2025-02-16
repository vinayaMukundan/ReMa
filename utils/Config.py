# Import 
import os

# Define folder directories
dir_current = os.path.dirname(os.path.abspath(__file__))
DIR_FOLDER = os.path.join(os.path.abspath(os.path.join(dir_current, "..", "..")), "")

# Data
DIR_DATA = DIR_FOLDER + 'data/'
DIR_RAW_DATA = DIR_DATA + 'raw_data/'
DIR_PREPROC_DATA = DIR_DATA + 'preproc_data/'
DIR_NLTK_DATA = DIR_DATA + 'nltk_data/'

# API keys
DIR_API_KEYS = DIR_FOLDER + 'api_keys/'

# Code
DIR_CODE = DIR_FOLDER + 'utils/'
DIR_UTILS = DIR_CODE + 'utils/'

# Results
DIR_RESULTS = DIR_FOLDER + 'results/'
DIR_LOGS = DIR_RESULTS + 'logs/'

DIR_LDA = DIR_RESULTS + 'lda/'
DIR_LDA_MODEL = DIR_LDA + 'model/'
DIR_LDA_TRAIN_LOG = DIR_LDA + 'train_log/'
DIR_LDA_TRAIN_RESULTS = DIR_LDA + 'train_results/'
DIR_LDA_TRAIN_RESULTS_INTERIM = DIR_LDA_TRAIN_RESULTS + 'interim/'

DIR_EMBEDDINGS = DIR_RESULTS + 'embeddings/'
DIR_EMBEDDINGS_INTERIM = DIR_EMBEDDINGS + 'interim/'
DIR_EMBEDDINGS_2D = DIR_RESULTS + 'embeddings_2d/'

DIR_RESULTS_TOPICS = DIR_RESULTS + 'topics/'

DIR_FIGURES = DIR_FOLDER + 'figures/'

# Fonts
DIR_FONTS = DIR_FOLDER + 'fonts/'
FN_FONT = 'RobotoCondensed-Regular.ttf'

# Check and create missing directories
current_globals = globals().copy()
for var_name, var_value in current_globals.items():
    if var_name.startswith("DIR"):
        dir = var_value
        if not os.path.exists(dir):
            os.makedirs(dir)


def create_query_directories(query):
    # Logging
    dir_log = DIR_LOGS + f'{query}/'

    # Preprocessing
    dir_preproc_data = DIR_PREPROC_DATA + f'{query}/'

    # Figures
    dir_fig = DIR_FIGURES + f'{query}/'
    dir_fig_svg = dir_fig + 'svg/'

    # LDA modeling
    dir_lda_log = DIR_LDA_TRAIN_LOG + f'{query}/'
    dir_lda_model = DIR_LDA_MODEL + f'{query}/'
    dir_lda_results = DIR_LDA_TRAIN_RESULTS_INTERIM + f'{query}/'

    # Check and create directories
    directories = [dir_log, dir_preproc_data, dir_fig, dir_fig_svg, dir_lda_log, dir_lda_model, dir_lda_results]
    for directory in directories:
        if not os.path.exists(directory):
            os.makedirs(directory)