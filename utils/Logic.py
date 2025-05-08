# Import
import numpy as np
import pandas as pd
import DataAccess as da
from Config import DIR_RAW_DATA, DIR_PREPROC_DATA, DIR_LOGS
from langdetect import detect_langs
import json
import re
import time


def resolve_ambiguous_caps(input_list):
    """

    Resolve ambiguous capitalizations of the same string. Select the most frequent form.

    Input: List of strings
    Output: List of corrected strings

    """

    series = pd.Series(input_list)
    lowercase_series = series.str.lower()
    mapping = series.groupby(lowercase_series).agg(lambda x: x.value_counts().idxmax())
    resolved_series = lowercase_series.map(mapping)
    resolved_list = resolved_series.tolist()

    return resolved_list


def mask_docs_pattern(docs, pattern):
    pattern = re.compile(pattern, re.IGNORECASE)
    mask = [bool(pattern.search(doc)) for doc in docs]
    mask = np.array(mask)

    return mask


def mask_non_eng_docs(docs, threshold=0.9):
    """
    Detect non-English documents

    Input:
        docs: list of strings representing text documents
        threshold: probability threshold for masking (optional)

    Output:
        mask: list of booleans for selecting non-English documents
    """

    probs_eng = []

    for i, doc in enumerate(docs):
        results = detect_langs(doc)
        prob_eng = 0
        for r in results:
            if r.lang == 'en':
                prob_eng = r.prob
        probs_eng.append(prob_eng)

    mask = [p < threshold for p in probs_eng]

    return mask


def PreProcessData(df):
    # Query
    query = 'schizophrenia'

    # Directories
    dir_out = DIR_PREPROC_DATA + f'{query}/'

    # Initialize log file
    dir_log = DIR_LOGS + f'{query}/'
    fn = f'log_01_preprocess_data_{query}.txt'
    log_file = open(dir_log + fn, 'w')

    # # Load data
    # fn = f'df_{query}.pkl'
    # df = pd.read_pickle(DIR_RAW_DATA + fn)
    # print(f"Number of documents before cleaning: {len(df)}", file=log_file)

    # Add journal name
    df = df.rename(columns={'journal': 'journal_info'})
    journal = []
    for item in df['journal_info']:
        try:
            j = item['name']
            journal.append(j)
        except:
            journal.append(None)
    journal = resolve_ambiguous_caps(journal)
    df['journal'] = journal

    # Convert publication date to datetime format
    df['publicationDate'] = pd.to_datetime(df['publicationDate'])

    # Clean data

    # Remove duplicates
    num_duplicates = df.duplicated(subset='paperId').sum()
    print(f"Number of duplicates: {num_duplicates}", file=log_file)
    df = df.drop_duplicates(subset='paperId')
    print(f"Number of documents after removing duplicates: {len(df)}", file=log_file)

    # Remove documents with missing information
    mask_abstract = (df['abstract'].isna()) | (df['abstract'] == '')
    print(f"Number of documents missing abstract: {sum(mask_abstract)}", file=log_file)

    mask_year = (df['year'].isna()) | (df['year'] == '')
    print(f"Number of documents missing year: {sum(mask_year)}", file=log_file)

    mask_fos = (df['s2FieldsOfStudy'].isna()) | (df['s2FieldsOfStudy'] == '') | (
        [len(f) == 0 for f in df['s2FieldsOfStudy']])
    print(f"Number of documents missing s2FieldsOfStudy: {sum(mask_fos)}", file=log_file)

    mask_journal = (df['journal'].isna()) | (df['journal'] == '')
    print(f"Number of documents missing journal: {sum(mask_journal)}", file=log_file)
    mask = mask_abstract | mask_year | mask_fos | mask_journal
    print(f"Number of documents missing information:{sum(mask)}", file=log_file)
    df = df[~mask]
    print(f"Number of documents after removing documents with missing information: {len(df)}", file=log_file)

    # Remove documents with abstracts above cut off length
    cut_off = 4000
    mask = [len(abstract) > cut_off for abstract in df['abstract']]
    mask = np.array(mask)
    print(f"Number of documents with abstracts above cut off length: {sum(mask)}", file=log_file)
    df = df[~mask]
    print(f"Number of documents after removing documents with abstracts above cut off length: {len(df)}", file=log_file)

    # Remove documents with abstracts below threshold length
    threshold = 250
    mask = [len(abstract) < threshold for abstract in df['abstract']]
    mask = np.array(mask)
    print(f"Number of documents with abstracts below threshold: {sum(mask)}", file=log_file)
    df = df[~mask]
    print(f"Number of documents after removing documents with abstracts below threshold length: {len(df)}",
          file=log_file)

    # Remove documents with unfinished abstracts
    end_abstracts = [abstract[-2:] for abstract in df['abstract']]
    point_index = np.array([x.find(".") for x in end_abstracts])
    question_index = np.array([x.find("?") for x in end_abstracts])
    exclamation_index = np.array([x.find("!") for x in end_abstracts])
    mask = (point_index == -1) & (question_index == -1) & (exclamation_index == -1)
    mask = np.array(mask)
    print(f"Number of documents with unfinished abstracts: {sum(mask)}", file=log_file)
    df = df[~mask]
    print(f"Number of documents after removing documents with unfinished abstracts: {len(df)}", file=log_file)

    # Remove documents with abstracts containing urls
    url_pattern = r'https://|http://|www.'
    mask = mask_docs_pattern(df.abstract, url_pattern)
    print(f"Number of documents with urls: {sum(mask)}", file=log_file)
    df = df[~mask]
    print(f"Number of documents after removing documents with urls: {len(df)}", file=log_file)

    # Remove documents with dot pattern
    dot_pattern = r'(\.{4,}|\s*\.\s*){4,}'
    mask = mask_docs_pattern(df.abstract, dot_pattern)
    mask = np.array(mask)
    print(f"Number of documents with dots: {sum(mask)}", file=log_file)
    df = df[~mask]
    print(f"Number of documents after removing documents with dots: {len(df)}", file=log_file)

    # Remove documents with copyright expression
    copyright_pattern = r'copyright ©'
    mask = mask_docs_pattern(df.abstract, copyright_pattern)
    mask = np.array(mask)
    print(f"Number of documents with copyright expression: {sum(mask)}", file=log_file)
    df = df[~mask]
    print(f"Number of documents after removing documents with copyright expression: {len(df)}", file=log_file)

    # Remove documents with non-English abstracts
    mask = mask_non_eng_docs(df.abstract, threshold=0.9)
    mask = np.array(mask)
    print(f"Number of non-English documents: {sum(mask)}", file=log_file)
    df = df[~mask]
    print(f"Number of documents after removing non-English documents: {len(df)}", file=log_file)

    # Reset index
    df = df.reset_index(drop=True)

    # Save data
    # fn = f'df_{query}.pkl'
    # df.to_pickle(dir_out + fn)
    InsertPapers(df)

def GetPaperDetails(paperID):
    tables = ["PAPER"]
    columns = [
        "G_PAPER",
        "T_URL",
        "N_YEAR",
        "D_PUB",
        "T_VENUE",
        "T_TITLE",
        "T_ABSTRACT",
        "N_CITN",
        "T_PUBTYP",
        "J_FOS",
        "(SELECT string_agg(author->>'name', '; ') FROM jsonb_array_elements(\"J_AUTHOR\") AS author) AS J_AUTHOR",
        #"J_AUTHOR",
        "J_JOURNAL",
        "G_CLUSTER",
        "P_COORD[0] AS X_COORD",
        "P_COORD[1] AS Y_COORD"
    ]
    join_column = None
    filters = {"G_PAPER": paperID}
    df = da.GetData(tables, columns, join_column, filters)
    return df

def GetCoOrdinates():
    tables = ["PAPER", "CLUSTER"]
    columns = ["G_PAPER", "T_TITLE", "P_COORD[0] AS X_COORD", "P_COORD[1] AS Y_COORD", "T_GEN_NM"]
    join_column = "G_CLUSTER"
    filters = {"P_COORD": "IS NOT NULL", "V_ABSTRACT": "IS NOT NULL"}
    df = da.GetData(tables, columns, join_column, filters)
    return df

def GetEmbeddings():
    tables = ["PAPER"]
    columns = ["G_PAPER", "T_TITLE", "T_ABSTRACT", "V_ABSTRACT"]
    join_column = None
    filters = None
    df = da.GetData(tables, columns, join_column, filters)
    return df

def GetNewAbstracts():
    tables = ["PAPER"]
    columns = ["G_PAPER", "T_TITLE", "T_ABSTRACT"]
    join_column = None
    filters = {"V_ABSTRACT": "IS NULL"}
    df = da.GetData(tables, columns, join_column, filters)
    return df

def InsertPapers(df):
    for index, row in df.iterrows():
        data = {
            "table": "PAPER",
            "columns": [
                "G_PAPER", "T_URL", "N_YEAR", "D_PUB", "T_VENUE", "T_TITLE", "T_ABSTRACT",
                "N_CITN", "T_PUBTYP", "J_FOS", "J_AUTHOR", "J_JOURNAL",
                "D_LAST_UPDT", "B_DEL", "G_TXN_ID"
            ],
            "values": [
                row['paperId'],
                row['url'],
                row['year'],
                row['publicationDate'],
                row['venue'],
                row['title'],
                row['abstract'],
                row['citationCount'],
                row['publicationTypes'],
                json.dumps(row['s2FieldsOfStudy']),
                json.dumps(row['authors']),
                json.dumps(row['journal']),
                time.ctime(),
                False,
                'DUMMYid'
            ]
        }
        da.InsertIntoTable(data)

def RefreshClusterData(df):
    data = {
        "table": "CLUSTER",
        "where":
            {
                "B_DEL": False
            }
    }
    da.DeleteFromTable(data)

    for index, row in df.iterrows():
        data = {
            "table": "PAPER",
            "columns": [
                "G_CLUSTER",
                "D_LAST_UPDT",
                "G_TXN_ID",
                "P_COORD"
            ],
            "values": [
                row['clusterID'],
                time.ctime(),
                'DUMMYid',
                (row['CoOrdinates'][0], row['CoOrdinates'][1])  # Pass as a tuple (x, y)
            ],
            "where": {
                "G_PAPER": row['paperId'],
                "B_DEL": False
            }
        }
        da.UpdateTable(data)

        data = {
            "table": "CLUSTER",
            "columns": [
                "G_CLUSTER", "T_KEYWORDS", "T_GEN_NM",
                "D_LAST_UPDT", "B_DEL", "G_TXN_ID"
            ],
            "values": [
                row['clusterID'],
                None,
                row['generatedName'],
                time.ctime(),
                False,
                'DUMMYid'
            ]
        }

        da.InsertIntoTable(data)

def UpdateEmbeddingData(df):
    for index, row in df.iterrows():
        data = {
            "table": "PAPER",
            "columns": [
                "V_ABSTRACT",
                #"V_TITLE",
                "D_LAST_UPDT",
                "G_TXN_ID"
            ],
            "values": [
                row['abstractVector'],
                #row['titleVector'],
                time.ctime(),
                'DUMMYid'
            ],
            "where": {
                "G_PAPER": row['paperId'],
                "B_DEL": False
            }
        }
        da.UpdateTable(data)

def UpdateCoOrdinates(df):
    for index, row in df.iterrows():
        data = {
            "table": "PAPER",
            "columns": [
                "P_COORD",
                "D_LAST_UPDT",
                "G_TXN_ID"
            ],
            "values": [
                f"ST_SetSRID(ST_MakePoint({row['CoOrdinates'][0]}, {row['CoOrdinates'][1]}), 4326)",
                # Formatted POINT geometry
                time.ctime(),
                'DUMMYid'
            ],
            "where": {
                "G_PAPER": row['paperId'],
                "B_DEL": False
            }
        }
        da.UpdateTable(data)

def KeywordSearch(searchInput):
    if searchInput.submit:
        df = da.GetData(
            tables=["PAPER"],
            columns=["G_PAPER", "T_TITLE", "T_VENUE", "N_YEAR", "T_URL"],
            search_query=searchInput.keyword,
            filters={"B_DEL": "False"},
            order_by={"rank": "DESC"},
            limit=None)
    else:
        df = da.GetData(
            tables=["PAPER"],
            columns=["G_PAPER", "T_TITLE"],
            search_query=searchInput.keyword,
            filters={"B_DEL": "False"},
            order_by={"rank": "DESC"},
            limit=10)

    return df

def VectorSearch(searchInput):
    pass

def HybridSearch(searchInput):
    pass

def SearchPapersByKeyword(searchInput):
    if (searchInput.searchMode == 'H'):
        result = HybridSearch(searchInput)
    elif (searchInput.searchMode == 'V'):
        result = VectorSearch(searchInput)
    else:
        result = KeywordSearch(searchInput)
    return result
