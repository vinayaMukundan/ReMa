# Import
import numpy as np
import Arch as Arch
import pandas as pd
import DataAccess as da
from Config import DIR_RAW_DATA, DIR_PREPROC_DATA, DIR_LOGS
import re
import time
import warnings
import swifter
import langid
from tqdm import tqdm
from tqdm.contrib.itertools import product
from collections import Counter

# Enable tqdm for pandas apply
tqdm.pandas(desc="Pandas Apply", ncols=80)

# -----------------------------
# Helper Functions
# -----------------------------
def resolve_ambiguous_caps(input_list):
    """
    Resolve ambiguous capitalizations of the same string.
    Returns most frequent casing per unique lowercase form.
    """
    resolved = []
    mapping = {}

    for word in input_list:
        if isinstance(word, str):
            lower = word.lower()
            mapping.setdefault(lower, Counter())
            mapping[lower][word] += 1

    for word in input_list:
        if isinstance(word, str):
            lower = word.lower()
            resolved.append(mapping[lower].most_common(1)[0][0])
        else:
            resolved.append(None)

    return resolved

def clean_journal(journal_entry):
    """
    Cleans only the 'name' field inside a journal dict.
    Leaves other fields unchanged.
    Returns {'name': None} if input is not a dict.
    """
    if isinstance(journal_entry, dict):
        entry = journal_entry.copy()
        name = entry.get('name')
        if name is not None:
            entry['name'] = resolve_ambiguous_caps([name])[0]
        else:
            entry['name'] = None
        return entry
    else:
        return {'name': None}

# -----------------------------
# Main Preprocessing Function
# -----------------------------
def PreProcessData(df):
    """
    Clean and filter paper data based on quality and completeness criteria.
    """

    def _remove_duplicates(df):
        """Remove duplicate papers by paperId"""
        print("Removing duplicate papers...")
        num_duplicates = df.duplicated(subset='paperId').sum()
        print(f"Found {num_duplicates} duplicate papers")
        return df.drop_duplicates(subset='paperId', keep='first')

    def _clean_journal_names(df):
        """Clean journal names while preserving full dict structure"""
        print("Cleaning journal names...")
        df['journal'] = df['journal'].progress_apply(clean_journal)
        return df

    def _convert_dates(df):
        """Convert publicationDate to datetime format"""
        print("Converting publicationDate to datetime...")
        df = df.copy()
        df.loc[:, 'publicationDate'] = pd.to_datetime(df['publicationDate'], errors='coerce').replace(pd.NaT, None)
        return df

    def _filter_missing_data(df):
        """Remove rows with missing or empty key fields"""
        print("Filtering out missing/empty fields...")
        mask = (
            df['abstract'].isna() |
            (df['abstract'] == '') |
            df['year'].isna() |
            (df['year'] == '') |
            df['s2FieldsOfStudy'].isna() |
            (df['s2FieldsOfStudy'] == '') |
            df['journal'].apply(lambda x: not (isinstance(x, dict) and 'name' in x))
        )
        return df[~mask]

    def _filter_abstract_length(df):
        """Remove abstracts too short or too long"""
        print("Filtering abstracts by length...")
        abstract_len = df['abstract'].str.len()
        mask = ~abstract_len.between(250, 4000)
        return df[~mask]

    def _batch_language_filter(df, batch_size=1000):
        """Batched language detection using langid.py"""
        print("Detecting non-English abstracts in batches...")
        n = len(df)
        is_non_english = []

        with tqdm(total=n, desc="LangDetect Progress", ncols=80, unit="text") as pbar:
            for i in range(0, n, batch_size):
                batch = df['abstract'].iloc[i:i + batch_size].tolist()
                results = [langid.classify(text)[0] != 'en' for text in batch if isinstance(text, str)]
                is_non_english.extend(results)
                pbar.update(len(batch))

        if len(is_non_english) < n:
            is_non_english += [True] * (n - len(is_non_english))

        df['is_non_english'] = is_non_english
        return df[~df['is_non_english']].drop(columns=['is_non_english'])

    def _filter_unfinished_abstracts(df):
        """Remove abstracts that don't end with proper punctuation"""
        print("Filtering unfinished abstracts...")
        ends_with = df['abstract'].str[-2:]
        mask = ~ends_with.str.contains(r'[.?!]', regex=True, na=False)
        return df[~mask]

    def _filter_pattern(df):
        """Combined pattern filtering using vectorized .str.contains()"""
        print("Filtering abstracts by pattern...")

        patterns = {
            'url': r'https?://|www\.',
            'dots': r'(?:\.{4,}|\s*\.\s*){4,}',
            'copyright': r'copyright ©'
        }

        for label, pattern in patterns.items():
            mask = df['abstract'].str.contains(pattern, case=False, regex=True, na=False)
            print(f"{label}: {mask.sum()} matches found")
            df = df[~mask]

        return df

    # -----------------------------
    # Chained Pipeline Using .pipe()
    # -----------------------------
    df_cleaned = (
        df.pipe(_remove_duplicates)
           .pipe(_convert_dates)
           .pipe(_filter_missing_data)
           .pipe(_filter_abstract_length)
           .pipe(_batch_language_filter)
           .pipe(_filter_unfinished_abstracts)
           .pipe(_filter_pattern)
           .pipe(_clean_journal_names)
    )

    # -----------------------------
    # Final Cleanup
    # -----------------------------
    df_cleaned = df_cleaned.reset_index(drop=True)

    InsertPapers(df_cleaned)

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

def GetFilteredPapers(paperIDs):
    tables = ["PAPER", "CLUSTER"]
    columns = ["G_PAPER", "T_TITLE", "P_COORD[0] AS X_COORD", "P_COORD[1] AS Y_COORD", "T_GEN_NM"]
    join_column = "G_CLUSTER"
    filters = {"P_COORD": "IS NOT NULL", "V_ABSTRACT": "IS NOT NULL", "G_PAPER": paperIDs}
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

def InsertPapers(df) -> None:
    """
    Prepares and inserts paper data into the PostgreSQL database.
    Cleans data, serializes JSON fields, and inserts in row-wise format.
    """

    columns = [
        "G_PAPER", "T_URL", "N_YEAR", "D_PUB", "T_VENUE", "T_TITLE", "T_ABSTRACT",
        "N_CITN", "T_PUBTYP", "J_FOS", "J_AUTHOR", "J_JOURNAL",
        "D_LAST_UPDT", "B_DEL", "G_TXN_ID"
    ]

    now = time.ctime()
    dummy_id = 'DUMMYid'
    row_count = len(df)

    values = [
        [
            df.at[i, 'paperId'] if Arch.is_valid(df.at[i, 'paperId']) else None,
            df.at[i, 'url'] if Arch.is_valid(df.at[i, 'url']) else None,
            int(df.at[i, 'year']) if Arch.is_valid(df.at[i, 'year']) else None,
            df.at[i, 'publicationDate'] if Arch.is_valid(df.at[i, 'publicationDate']) else None,
            df.at[i, 'venue'] if Arch.is_valid(df.at[i, 'venue']) else None,
            df.at[i, 'title'] if Arch.is_valid(df.at[i, 'title']) else None,
            df.at[i, 'abstract'] if Arch.is_valid(df.at[i, 'abstract']) else None,
            int(df.at[i, 'citationCount']) if Arch.is_valid(df.at[i, 'citationCount']) else None,
            df.at[i, 'publicationTypes'] if Arch.is_valid(df.at[i, 'publicationTypes']) else None,
            Arch.safe_json(df.at[i, 's2FieldsOfStudy']),
            Arch.safe_json(df.at[i, 'authors']),
            Arch.safe_json(df.at[i, 'journal']),
            now,
            False,
            dummy_id
        ]
        for i in range(row_count)
    ]

    data = {
        "table": "PAPER",
        "columns": columns,
        "values": values
    }

    da.InsertIntoTable(data, conflict_column="G_PAPER")

def RefreshClusterData(df):
    data = {
        "table": "CLUSTER",
        "where":
            {
                "B_DEL": False
            }
    }
    da.DeleteFromTable(data)

    current_time = time.ctime()
    transactionID = 'DUMMYid'

    def _prepare_row(row):
        # Ensure CoOrdinates is tuple or list of two floats
        coords = row['CoOrdinates']
        if isinstance(coords, (list, tuple)) and len(coords) == 2:
            coord_str = f"({coords[0]}, {coords[1]})"
        else:
            coord_str = None  # Or raise ValueError if you prefer strict handling

        return {
            "table": "PAPER",
            "columns": ["G_CLUSTER", "D_LAST_UPDT", "G_TXN_ID", "P_COORD"],
            "values": [
                row['clusterID'],
                current_time,
                transactionID,
                coord_str  # Pass as string like '(x, y)'
            ],
            "where": {
                "G_PAPER": row['paperId'],
                "B_DEL": False
            }
        }

    # Apply function to all rows using swifter for speed
    batch_data = df.swifter.progress_bar(False).apply(_prepare_row, axis=1).tolist()

    # Send to your generic UpdateTable method
    da.UpdateTable(batch_data)

    unique_clusters = df.drop_duplicates(subset=['clusterID'], keep='first')

    values = [
        [
            row['clusterID'] if Arch.is_valid(row['clusterID']) else None,
            list(set(filter(None, [k.strip() if isinstance(k, str) else "" for k in (row['keywords'] or [])]))) or None,
            row['generatedName'] if Arch.is_valid(row['generatedName']) else None,
            current_time,
            False,
            transactionID
        ]
        for _, row in unique_clusters.iterrows()
    ]

    data = {
        "table": "CLUSTER",
        "columns": [
            "G_CLUSTER", "T_KEYWORDS", "T_GEN_NM",
            "D_LAST_UPDT", "B_DEL", "G_TXN_ID"
        ],
        "values": values
    }

    da.InsertIntoTable(data, conflict_column="G_CLUSTER")

def UpdateEmbeddingData(df):
    """
    Optimized version using swifter to prepare batch_data quickly.

    Args:
        df: DataFrame containing at least 'paperId' and 'abstractVector'
    """
    current_time = time.ctime()
    transactionID = "DUMMYid"

    # Define a row-wise function
    def _prepare_row(row):
        return {
            "table": "PAPER",
            "columns": ["V_ABSTRACT", "D_LAST_UPDT", "G_TXN_ID"],
            "values": [row['abstractVector'], current_time, transactionID],
            "where": {
                "G_PAPER": row['paperId'],
                "B_DEL": False
            }
        }

    # Apply row-wise transformation in parallel
    batch_data = df.swifter.progress_bar(False).apply(_prepare_row, axis=1).tolist()

    # Pass to UpdateTable
    da.UpdateTable(batch_data)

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
            search_query=searchInput.keyword + ':*',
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