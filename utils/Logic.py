# Import
from datetime import datetime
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


def GetPapersByCluster(clusterID):
    """
    Fetch all papers from a specific cluster, ordered by citation count.
    """
    tables = ["PAPER"]
    columns = [
        '"G_PAPER"',
        '"T_URL"',
        '"N_YEAR"',
        '"T_TITLE"',
        '"N_CITN"',
        '"G_CLUSTER"',
        '"P_COORD"[0] AS "X_COORD"',
        '"P_COORD"[1] AS "Y_COORD"'
    ]
    join_column = None
    filters = {"G_CLUSTER": clusterID}
    order_by = {'"N_CITN"': 'DESC'}  # Highest citations first
    limit = None  # Return all papers in cluster

    df = da.GetData(
        tables=tables,
        columns=columns,
        join_column=join_column,
        filters=filters,
        search_query=None,
        group_by=None,
        order_by=order_by,
        limit=limit
    )
    return df


def GetPaperDetails(paperID):
    tables = ["PAPER"]
    columns = [
        '"G_PAPER"',
        '"T_URL"',
        '"N_YEAR"',
        '"D_PUB"',
        '"T_VENUE"',
        '"T_TITLE"',
        '"T_ABSTRACT"',
        '"N_CITN"',
        '"T_PUBTYP"',
        '"J_FOS"',
        '(SELECT string_agg(author->>\'name\', \'; \') FROM jsonb_array_elements("J_AUTHOR") AS author) AS "J_AUTHOR"',
        '"J_JOURNAL"',
        '"G_CLUSTER"',
        '"P_COORD"[0] AS "X_COORD"',
        '"P_COORD"[1] AS "Y_COORD"'
    ]
    join_column = None
    filters = {"G_PAPER": paperID}
    df = da.GetData(tables, columns, join_column, filters)
    return df


def GetCoOrdinates(level, clusterIDs, bbox, minyear=None, maxyear=None):
    df = None
    # Build year filter as raw SQL condition
    year_conditions = []
    if minyear is not None:
        year_conditions.append(f'P."N_YEAR" >= {int(minyear)}')
    if maxyear is not None:
        year_conditions.append(f'P."N_YEAR" <= {int(maxyear)}')

    year_filter = " AND ".join(year_conditions)
    filters = {}

    # Add year filter only if present
    if year_filter:
        filters["__raw__YEAR_FILTER"] = year_filter

    if level == '0':
        tables = ["CLUSTER", "PAPER"]
        columns = [
            'C."P_CENTROID"[0] AS "X_COORD"',
            'C."P_CENTROID"[1] AS "Y_COORD"',
            'C."T_GEN_NM"',
            'COUNT(P."G_PAPER") AS "PAPER_COUNT"'
        ]
        join_column = "G_CLUSTER"
        group_by = [
            'C."G_CLUSTER"',
            'C."T_GEN_NM"',
            'C."P_CENTROID"[0]',
            'C."P_CENTROID"[1]'
        ]
        order_by = {'C."G_CLUSTER"': 'ASC'}

        df = da.GetData(
            tables=tables,
            columns=columns,
            join_column=join_column,
            filters=filters,
            search_query=None,
            group_by=group_by,
            order_by=order_by
        )

    elif level == '1':
        tables = ["PAPER", "CLUSTER"]
        columns = [
            'P."G_PAPER"',
            'P."T_TITLE"',
            'P."P_COORD"[0] AS "X_COORD"',  # x coordinate
            'P."P_COORD"[1] AS "Y_COORD"',  # y coordinate
            'C."T_GEN_NM"',  #cluster name
            'C."G_CLUSTER"',  #clusterID
            'P."P_COORD" <-> C."P_CENTROID" AS "DISTANCE"'  # 2D distance
        ]

        join_column = "G_CLUSTER"
        # Add cluster filter if provided
        if clusterIDs:
            filters["P.G_CLUSTER"] = clusterIDs
        order_by = {'DISTANCE': 'ASC'}

        raw_data = da.GetData(
            tables=tables,
            columns=columns,
            join_column=join_column,
            filters=filters,
            search_query=None,
            group_by=None,
            order_by=order_by,
            limit=None  # Let Python handle 200 per cluster
        )

        # Limit to 200 per cluster
        from collections import defaultdict
        limited = defaultdict(list)
        for row in raw_data:
            cid = row["G_CLUSTER"]
            if len(limited[cid]) < 200:
                limited[cid].append(row)
        df = [item for sublist in limited.values() for item in sublist]

    elif level == '2':
        tables = ["PAPER", "CLUSTER"]

        columns = [
            'P."G_PAPER"',
            'P."T_TITLE"',
            'P."P_COORD"[0] AS "X_COORD"',
            'P."P_COORD"[1] AS "Y_COORD"',
            'C."T_GEN_NM"',
            'C."G_CLUSTER"'
        ]
        join_column = "G_CLUSTER"
        # Optional: filter by cluster
        if clusterIDs:
            filters["P.G_CLUSTER"] = clusterIDs

        if bbox:
            filters["SPATIAL_BBOX"] = bbox
        # Fetch up to 10k points
        df = da.GetData(
            tables=tables,
            columns=columns,
            join_column=join_column,
            filters=filters,
            search_query=None,
            group_by=None,
            order_by=None,
            limit=10000
        )
    return df


def GetSystemStats():
    """
    Fetches system-level statistics by calling the PostgreSQL function "SYSTEM_STATS()".

    Returns:
        dict: A dictionary containing system stats like total_papers, total_clusters, etc.
              Returns None if no data is found or an error occurs.
    """
    try:
        # Call the SYSTEM_STATS() function and get result as a dictionary
        stats = da.ExecuteFunction(
            func_name='"SYSTEM_STATS"',
            func_args=None,
            return_row=True  # Critical: tells ExecuteFunction to return a dict
        )

        if stats is None:
            print("Warning: No system stats returned from database.")
            return {}

        return stats  # Returns dict with keys: total_papers, total_clusters, etc.

    except Exception as e:
        print(f"Error fetching system stats: {e}")
        return {}

def GetClusterSummary(cluster_id: str) -> dict:
    try:

        summary_text = da.ExecuteFunction(
            func_name='"CLUSTER_SUMMARY"',
            func_args=[cluster_id]
        )

        # Ensure we have a string
        if not summary_text or not isinstance(summary_text, str) or len(summary_text.strip()) == 0:
            summary_text = f"No summary available for cluster {cluster_id}."

        # Always return a clean dictionary
        return {
            "T_DESC": summary_text.strip(),
            "G_CLUSTER": cluster_id
        }

    except Exception as e:
        return {
            "T_DESC": f"Error retrieving summary: {e}",
            "G_CLUSTER": cluster_id
        }

def GetFilteredPapers(paperIDs, minyear=None, maxyear=None):
    tables = ["PAPER", "CLUSTER"]
    columns = [
        '"G_PAPER"',
        '"T_TITLE"',
        '"P_COORD"[0] AS "X_COORD"',
        '"P_COORD"[1] AS "Y_COORD"',
        '"T_GEN_NM"'
    ]
    join_column = "G_CLUSTER"

    filters = {
        "P_COORD": "IS NOT NULL",
        "V_ABSTRACT": "IS NOT NULL",
        "G_PAPER": paperIDs
    }

    # Handle year range safely
    if minyear is not None and maxyear is not None:
        filters["__raw__N_YEAR"] = f""""N_YEAR" BETWEEN {minyear} AND {maxyear}"""
    elif minyear is not None:
        filters["N_YEAR"] = f">={minyear}"
    elif maxyear is not None:
        filters["N_YEAR"] = f"<={maxyear}"

    df = da.GetData(tables, columns, join_column, filters)
    return df


def GetEmbeddings():
    tables = ["PAPER"]
    columns = ['"G_PAPER"', '"G_CLUSTER"', '"T_TITLE"', '"T_ABSTRACT"', '"V_ABSTRACT"', '"P_COORD"']
    join_column = None
    filters = {"V_ABSTRACT": "IS NOT NULL"}
    df = da.GetData(tables, columns, join_column, filters)
    return df


def GetClusters():
    tables = ["CLUSTER"]
    columns = ['"G_CLUSTER"', '"P_CENTROID"', '"T_KEYWORDS"', '"T_GEN_NM"', '"T_DESC"']
    join_column = None
    filters = None
    df = da.GetData(tables, columns, join_column, filters)
    return df


def GetNewAbstracts():
    tables = ["PAPER"]
    columns = [
        '"G_PAPER"',
        '"T_TITLE"',
        '"T_ABSTRACT"'
    ]
    filters = {"V_ABSTRACT": "IS NULL"}
    df = da.GetData(tables, columns, join_column=None, filters=filters)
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

    now = datetime.now()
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
    """
    Bulk update PAPER table with G_CLUSTER, P_COORD, D_LAST_UPDT, G_TXN_ID.
    Uses new UpdateTable with bulk VALUES and proper point handling.
    """
    current_time = datetime.now()  # Or datetime.now(), but UTC recommended
    transactionID = 'DUMMYid'

    def _prepare_row(row):
        coords = row['CoOrdinates']
        if isinstance(coords, (list, tuple)) and len(coords) >= 2:
            x = float(coords[0])
            y = float(coords[1])

            point_str = f"({x},{y})"
        else:
            point_str = None

        values_row = [
            row['clusterID'],
            current_time,
            transactionID,
            point_str,
            row['paperId']
        ]

        return {
            "table": "PAPER",
            "columns": ["G_CLUSTER", "D_LAST_UPDT", "G_TXN_ID", "P_COORD"],
            "values": [values_row],
            "where": {"G_PAPER": "%s"}
        }

    # Apply transformation
    batch_data = df.swifter.progress_bar(False).apply(_prepare_row, axis=1).tolist()

    # Perform bulk update (auto-chunked inside UpdateTable)
    updated_count = da.UpdateTable(batch_data, chunk_size=50_000)

    print(f"[UpdatePapers] Successfully updated {updated_count} papers "
          f"with cluster ID and coordinates.")

    unique_clusters = df.drop_duplicates(subset=['clusterID'], keep='first')

    values = [
        [
            row['clusterID'] if Arch.is_valid(row['clusterID']) else None,
            list(set(filter(None, [k.strip() if isinstance(k, str) else "" for k in (row['keywords'] or [])]))) or None,
            row['generatedName'] if Arch.is_valid(row['generatedName']) else None,
            row['clusterDescription'] if Arch.is_valid(row['clusterDescription']) else None,
            None,
            current_time,
            False,
            transactionID
        ]
        for _, row in unique_clusters.iterrows()
    ]

    data = {
        "table": "CLUSTER",
        "columns": [
            "G_CLUSTER", "T_KEYWORDS", "T_GEN_NM", "T_DESC", "P_CENTROID", "D_LAST_UPDT", "B_DEL", "G_TXN_ID"
        ],
        "values": values
    }

    da.InsertIntoTable(data, conflict_column="G_CLUSTER")

    da.CallStoredProcedure("UPDATE_CLUSTER_CENTROIDS")


def UpdateEmbeddingData(df, chunkSize):
    """
    Updated to work with new bulk UpdateTable.
    """
    current_time = datetime.now()
    transactionID = "DUMMYid"
    # Example row
    print("DataFrame dtypes:")
    print(df.dtypes)

    print("\nSample abstractVector type and length:")
    vec_sample = df.iloc[0]['abstractVector']
    print(type(vec_sample), len(vec_sample) if hasattr(vec_sample, '__len__') else 'N/A')

    print("\nSample paperId:")
    print(repr(df.iloc[0]['paperId']))

    print("\nCurrent_time type in _prepare_row:")
    print(repr(datetime.now()), type(datetime.now()))

    # Extract data as list of lists
    values = []
    for _, row in df.iterrows():
        vec = row['abstractVector']
        paper_id = row['paperId']

        # Each row: [V_ABSTRACT, D_LAST_UPDT, G_TXN_ID, G_PAPER]
        values.append([vec, current_time, transactionID, paper_id])

    data = {
        "table": "PAPER",
        "columns": ["V_ABSTRACT", "D_LAST_UPDT", "G_TXN_ID"],
        "values": values,
        "where": {
            "G_PAPER": "%s",  # ← dynamic (from values)
            "B_DEL": False  # ← static (added to WHERE)
        }
    }

    updated = da.UpdateTable(data, chunkSize)
    print(f"Updated {updated} papers with embeddings.")


def KeywordSearch(searchInput):
    # Build year filter as raw SQL condition
    year_conditions = []
    if hasattr(searchInput, 'minyear') and searchInput.minyear is not None:
        year_conditions.append(f'"N_YEAR" >= {int(searchInput.minyear)}')
    if hasattr(searchInput, 'maxyear') and searchInput.maxyear is not None:
        year_conditions.append(f'"N_YEAR" <= {int(searchInput.maxyear)}')

    year_filter = " AND ".join(year_conditions)
    filters = {"G_CLUSTER": "IS NOT NULL"}

    if year_filter:
        filters["__raw__YEAR_FILTER"] = year_filter

    if searchInput.submit:
        df = da.GetData(
            tables=["PAPER"],
            columns=['"G_PAPER"', '"T_TITLE"', '"T_VENUE"', '"N_YEAR"', '"T_URL"',
                     'ts_rank("TSV_SEARCH", query) AS rank'],
            join_column=None,
            filters=filters,
            search_query=searchInput.keyword,
            group_by=None,
            order_by={"rank": "DESC"},
            limit=None)
    else:
        df = da.GetData(
            tables=["PAPER"],
            columns=['"G_PAPER"', '"T_TITLE"', 'ts_rank("TSV_SEARCH", query) AS rank'],
            join_column=None,
            filters=filters,
            search_query=searchInput.keyword + ':*',
            group_by=None,
            order_by={"rank": "DESC"},
            limit=10)

    return df
