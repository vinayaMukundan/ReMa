# Import
import time
import pandas as pd
import requests
from ResearchMap.code.Config import DIR_API_KEYS, DIR_RAW_DATA, DIR_LOGS, create_query_directories
from ResearchMap.code.Logic import PreProcessData

def ImportDataFromAPI():
    # Semantic Scholar API key
    fn = 'api_key_semantic_scholar.txt'
    # with open(DIR_API_KEYS + fn, 'r') as file:
    #     api_key = file.read()

    # Search query
    query = 'schizophrenia'
    query = query.replace(" ", "_")

    # Initialize directories
    create_query_directories(query)

    # Initialize log file
    dir_log = DIR_LOGS + f'{query}/'
    fn = f'log_00-download_data_{query}.txt'
    log_file = open(dir_log + fn, 'w')

    # API search specification
    fields = ['paperId',
              'url',
              'title',
              'year',
              'publicationDate',
              'journal',
              'venue',
              'authors',
              'abstract',
              'citationCount',
              's2FieldsOfStudy',
              'publicationTypes'
              ]
    fields = ','.join(fields)
    publicationTypes = ['JournalArticle', 'MetaAnalysis', 'Review']
    publicationTypes = ','.join(publicationTypes)
    year_start = 2022
    year_end = 2022
    years = f'{year_start}-{year_end}'

    # Get the total number of documents found
    search = f"query={query}&publicationTypes={publicationTypes}&fields={fields}&year={years}"
    url = f"https://api.semanticscholar.org/graph/v1/paper/search/bulk?{search}"
    r = requests.get(url).json()
    print(f"Search yielded {r['total']} documents", file=log_file)
    
    # Retrieve the data
    data = []
    retrieved = 0
    while True:
        if "data" in r:
            retrieved += len(r["data"])
            print(f"Retrieved {retrieved} papers...", file=log_file)
            for paper in r["data"]:
                data.append(paper)
        if "token" not in r:
            break
        time.sleep(0.001)
        r = requests.get(f"{url}&token={r['token']}").json()
    print(f"Done! Retrieved {retrieved} documents", file=log_file)

    # Convert data to df
    df = pd.DataFrame(data)
    # fn = f'df_{query}.pkl'
    # df.to_pickle(DIR_RAW_DATA + fn)
    PreProcessData(df)

ImportDataFromAPI()
