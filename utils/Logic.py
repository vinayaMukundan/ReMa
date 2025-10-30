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

# ---------------------------------------------------------------------
# build_tsquery_safe(user_input: str) -> str
# Converts user input into a valid PostgreSQL tsquery expression string.
# Handles prefix mode, logic, phrases, negation, hyphenated words.
# Safe for paper titles.
# ---------------------------------------------------------------------
def build_tsquery_safe(user_input: str) -> str:
    """
    Converts user input into a valid PostgreSQL tsquery expression string.
    Applies :* to all terms by default for robust matching (including full search).
    Handles:
      - "phrases" → ('a' <-> 'b')
      - -term, !term → !'term'
      - !!term → treated as term (double negation)
      - || → |
      - Long inputs → converted to phrase-like proximity search
    """
    if not user_input or not user_input.strip():
        return "'dummy'"

    text = user_input.strip()

    # Detect and strip prefix mode marker (for live search only)
    is_prefix_mode = False
    if text.startswith("__PREFIX_MODE__"):
        is_prefix_mode = True
        text = text.replace("__PREFIX_MODE__", "", 1).strip()
        if not text:
            return "'dummy'"

    # Replace || with | early
    text = re.sub(r'\|\|', '|', text)

    # Check balanced parentheses
    def is_balanced(s):
        count = 0
        for char in s:
            if char == '(':
                count += 1
            elif char == ')':
                count -= 1
                if count < 0:
                    return False
        return count == 0

    has_unbalanced_parens = not is_balanced(text)

    # Detect structured intent
    has_logic = bool(re.search(r'[&|!-]', text))
    has_quotes = '"' in text
    has_prefix = ':*' in text
    has_grouping = '(' in text or ')' in text

    # If unbalanced → fallback to plain text (no logic)
    if has_unbalanced_parens:
        has_logic = False
        has_grouping = False

    # 🔍 Fallback: If long input and no operators, treat as phrase
    words = re.findall(r'\w+(?:-\w+)*', text)
    if len(words) > 4 and not (has_logic or has_quotes or has_grouping):
        inner = " <-> ".join(f"'{word.lower()}'" for word in words)
        return f"({inner})"

    # Extract quoted phrases
    phrases = []
    def phrase_repl(match):
        phrases.append(match.group(1))
        return f"__PHRASE_{len(phrases)-1}__"
    text_with_placeholders = re.sub(r'"([^"]+)"', phrase_repl, text)

    # Tokenize
    tokens = re.findall(
        r'''
        \w+(?:-\w+)*:\* |           # word:* (prefix)
        \w+(?:-\w+)* |              # word, multi-word
        "[^"]*" |                   # "quoted phrase" (should be replaced)
        [()] |                      # single paren
        [&|!] |                     # &, |, !
        -\w+ |                      # -term
        __PHRASE_\d+__              # phrase placeholder
        '''.strip(), text_with_placeholders, re.VERBOSE
    )

    processed = []

    i = 0
    while i < len(tokens):
        token = tokens[i].strip()

        # Handle phrases
        if token.startswith('__PHRASE_'):
            match = re.match(r'__PHRASE_(\d+)__', token)
            if not match:
                i += 1
                continue
            try:
                idx = int(match.group(1))
                if 0 <= idx < len(phrases):
                    words_in_phrase = phrases[idx].split()
                    if words_in_phrase:
                        inner = " <-> ".join(f"'{w.lower()}'" for w in words_in_phrase)
                        processed.append(f"({inner})")
            except Exception:
                pass
            i += 1
            continue

        # Handle prefix
        if ':*' in token:
            base = re.sub(r':*\*+$', '', token)
            processed.append(f"'{base.lower()}':*")

        # Handle double negation: !!term
        elif token == '!!' and i + 1 < len(tokens):
            next_token = tokens[i + 1].strip()
            if next_token not in ['&', '|', '!', '(', ')'] and not next_token.startswith('-'):
                processed.append(f"'{next_token.lower()}':*")  # treat as positive
                i += 1
            else:
                processed.append("'dummy'")
        elif token == '!':
            if i + 1 < len(tokens):
                next_token = tokens[i + 1].strip()
                if next_token not in ['&', '|', '!', '(', ')'] and not next_token.startswith('-'):
                    processed.append(f"!'{next_token.lower()}'")
                    i += 1
                else:
                    processed.append('!')
            else:
                processed.append('!')
        elif token == '&':
            processed.append('&')
        elif token == '|':
            processed.append('|')
        elif token == '(':
            processed.append('(')
        elif token == ')':
            processed.append(')')
        elif token.startswith('-') and len(token) > 1:
            word = token[1:]
            processed.append(f"!'{word.lower()}'")
        else:
            # All other words get :* by default — even in full search
            processed.append(f"'{token.lower()}':*")

        i += 1

    if not processed:
        return "'dummy'"

    # Join with & where no operator exists
    cleaned = []
    prev = None
    for item in processed:
        if item in ['&', '|', '!']:
            cleaned.append(item)
        elif prev and prev not in ['&', '|', '!', '('] and item != ')':
            cleaned.append('&')
            cleaned.append(item)
        else:
            cleaned.append(item)
        prev = item

    expr = " ".join(cleaned)

    # Balance parentheses
    open_count = expr.count('(') - expr.count(')')
    if open_count > 0:
        expr += ')' * open_count
    elif open_count < 0:
        expr = '(' * (-open_count) + expr

    return expr

def UpsertInChunks(df, chunk_size=2000):
    for start in range(0, len(df), chunk_size):
        df_chunk = df.iloc[start:start + chunk_size]
        # Control ceiling on transaction for upsert.
        InsertPapers(df_chunk)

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

def PreProcessData(df):
    """
    Clean and filter paper data with detailed logging of removals at each step.
    Emojis have been removed for compatibility.
    """
    initial_count = len(df)
    current_df = df.copy()

    print(f"Starting preprocessing with {initial_count:,} papers\n")

    def _remove_duplicates(df):
        """Remove duplicate papers by paperId"""
        print("Step: Removing duplicate papers...")
        n_before = len(df)
        result = df.drop_duplicates(subset='paperId', keep='first')
        n_after = len(result)
        removed = n_before - n_after
        print(f"   → Removed {removed:,} duplicate{'s' if removed != 1 else ''}")
        print(f"   → Remaining: {n_after:,}\n")
        return result

    def _clean_journal_names(df):
        """Clean journal names while preserving full dict structure"""
        print("Step: Cleaning journal names...")
        n_before = len(df)
        df['journal'] = df['journal'].progress_apply(clean_journal)
        n_after = len(df)
        print(f"   → Cleaned journal entries (no removal)")
        print(f"   → Remaining: {n_after:,}\n")
        return df

    def _convert_dates(df):
        """Convert publicationDate to datetime format"""
        print("Step: Converting publication dates to datetime...")
        n_before = len(df)
        df = df.copy()
        df.loc[:, 'publicationDate'] = pd.to_datetime(df['publicationDate'], errors='coerce').replace(pd.NaT, None)
        n_after = len(df)
        print(f"   → Converted dates (invalid → None)")
        print(f"   → Remaining: {n_after:,}\n")
        return df

    def _filter_missing_data(df):
        """Remove rows with missing or empty key fields — with detailed logging"""
        print("Step: Filtering out missing/empty key fields...")
        n_before = len(df)

        # Check each condition separately
        abstract_missing = df['abstract'].isna() | (df['abstract'] == '')
        year_missing = df['year'].isna() | (df['year'] == '')
        fos_missing = df['s2FieldsOfStudy'].isna() | (df['s2FieldsOfStudy'] == '')
        journal_invalid = df['journal'].apply(lambda x: not (isinstance(x, dict) and 'name' in x))

        # Log breakdown
        print(f"   → Abstract missing/empty: {abstract_missing.sum():,}")
        print(f"   → Year missing/empty: {year_missing.sum():,}")
        print(f"   → Fields of Study missing: {fos_missing.sum():,}")
        print(f"   → Journal info invalid: {journal_invalid.sum():,}")

        # Combine all conditions
        mask = abstract_missing | year_missing | fos_missing | journal_invalid
        removed_total = mask.sum()
        result = df[~mask]
        n_after = len(result)

        print(f"   → Total removed: {removed_total:,}")
        print(f"   → Remaining: {n_after:,}\n")

        return result

    def _filter_abstract_length(df):
        """Remove abstracts too short or too long"""
        print("Step: Filtering abstracts by length (250–4000 chars)...")
        n_before = len(df)
        abstract_len = df['abstract'].str.len()
        mask = ~abstract_len.between(250, 4000)
        result = df[~mask]
        n_after = len(result)
        removed = n_before - n_after
        print(f"   → Removed {removed:,} with invalid abstract length")
        print(f"   → Remaining: {n_after:,}\n")
        return result

    def _batch_language_filter(df, batch_size=1000):
        """Batched language detection using langid.py"""
        print("Step: Detecting non-English abstracts...")
        n_before = len(df)
        is_non_english = []

        with tqdm(total=n_before, desc="LangDetect", ncols=80, unit="paper") as pbar:
            for i in range(0, n_before, batch_size):
                batch = df['abstract'].iloc[i:i + batch_size].tolist()
                results = [langid.classify(text)[0] != 'en' for text in batch if isinstance(text, str)]
                results += [True] * (len(batch) - len(results))  # pad
                is_non_english.extend(results)
                pbar.update(len(batch))

        df = df.copy()
        df['is_non_english'] = is_non_english
        result = df[~df['is_non_english']].drop(columns=['is_non_english'])
        n_after = len(result)
        removed = n_before - n_after
        print(f"   → Removed {removed:,} non-English abstracts")
        print(f"   → Remaining: {n_after:,}\n")
        return result

    def _filter_unfinished_abstracts(df):
        """Remove abstracts that don't end with proper punctuation"""
        print("Step: Filtering unfinished abstracts (no ending punctuation)...")
        n_before = len(df)
        ends_with = df['abstract'].str[-2:]
        mask = ~ends_with.str.contains(r'[.?!]', regex=True, na=False)
        result = df[~mask]
        n_after = len(result)
        removed = n_before - n_after
        print(f"   → Removed {removed:,} with unfinished abstracts")
        print(f"   → Remaining: {n_after:,}\n")
        return result

    def _filter_pattern(df):
        """Combined pattern filtering using vectorized .str.contains()"""
        print("Step: Filtering abstracts by suspicious patterns...")
        n_before = len(df)

        patterns = {
            'URLs': r'https?://|www\.',
            'Excessive dots': r'(?:\.{4,}|\s*\.\s*){4,}',
            'Copyright': r'copyright ©'
        }

        total_removed_mask = pd.Series([False] * len(df), index=df.index)

        for label, pattern in patterns.items():
            mask = df['abstract'].str.contains(pattern, case=False, regex=True, na=False)
            matched_count = mask.sum()
            if matched_count > 0:
                print(f"   → {label}: {matched_count:,} matches found")
            total_removed_mask |= mask

        result = df[~total_removed_mask]
        n_after = len(result)
        removed = n_before - n_after
        print(f"   → Total removed by patterns: {removed:,}")
        print(f"   → Remaining: {n_after:,}\n")
        return result

    # -----------------------------
    # Chained Pipeline Using .pipe()
    # -----------------------------
    df_cleaned = (
        current_df.pipe(_remove_duplicates)
        .pipe(_convert_dates)
        .pipe(_filter_missing_data)
        .pipe(_filter_abstract_length)
        .pipe(_batch_language_filter)
        .pipe(_filter_unfinished_abstracts)
        .pipe(_filter_pattern)
        .pipe(_clean_journal_names)
    )

    # -----------------------------
    # Final Summary
    # -----------------------------
    final_count = len(df_cleaned)
    print(f"Preprocessing complete.")
    print(
        f"Final count: {initial_count:,} → {final_count:,} papers kept ({((final_count / initial_count) * 100):.1f}% retention)")

    df_cleaned = df_cleaned.reset_index(drop=True)
    UpsertInChunks(df_cleaned,chunk_size=2000)

    return df_cleaned

def GetPapersByCluster(clusterID):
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
    tables = ["CLUSTER", "PAPER"]
    columns = [
        'P."G_PAPER"',
        'P."T_URL"',
        'P."N_YEAR"',
        'P."D_PUB"',
        'P."T_VENUE"',
        'P."T_TITLE"',
        'P."T_ABSTRACT"',
        'P."N_CITN"',
        'P."T_PUBTYP"',
        'P."J_FOS"',
        '(SELECT string_agg(author->>\'name\', \'; \') FROM jsonb_array_elements("J_AUTHOR") AS author) AS "J_AUTHOR"',
        'P."J_JOURNAL"',
        'P."G_CLUSTER"',
        'C."T_GEN_NM"',
        '"P_COORD"[0] AS "X_COORD"',
        '"P_COORD"[1] AS "Y_COORD"'
    ]
    join_column = "G_CLUSTER"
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
            'P."P_COORD"[0] AS "X_COORD"',
            'P."P_COORD"[1] AS "Y_COORD"',
            'C."T_GEN_NM"',
            'C."G_CLUSTER"',
            'P."P_COORD" <-> C."P_CENTROID" AS "DISTANCE"'
        ]

        join_column = "G_CLUSTER"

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
            limit=None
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

        if clusterIDs:
            filters["P.G_CLUSTER"] = clusterIDs

        if bbox:
            filters["SPATIAL_BBOX"] = bbox

        df = da.GetData(
            tables=tables,
            columns=columns,
            join_column=join_column,
            filters=filters,
            search_query=None,
            group_by=None,
            order_by=None,
            limit=None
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
        '"T_GEN_NM"',
        '"N_YEAR"'
    ]
    join_column = "G_CLUSTER"

    filters = {
        "P_COORD": "IS NOT NULL",
        "V_ABSTRACT": "IS NOT NULL",
        "G_PAPER": paperIDs
    }

    # Handle year range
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
    Prepares and inserts or upserts paper data into the PostgreSQL database.
    On conflict (G_PAPER), updates specified fields and sets G_TXN_ID to 'UPSERT'.
    """

    columns = [
        "G_PAPER", "T_URL", "N_YEAR", "D_PUB", "T_VENUE", "T_TITLE", "T_ABSTRACT",
        "N_CITN", "T_PUBTYP", "J_FOS", "J_AUTHOR", "J_JOURNAL", "P_COORD", "V_ABSTRACT",
        "D_LAST_UPDT", "B_DEL", "G_TXN_ID"
    ]

    now = datetime.now()

    txn_id = 'UPSERT'

    row_count = len(df)

    values = [
        [
            df.iloc[i]['paperId'] if Arch.is_valid(df.iloc[i]['paperId']) else None,
            df.iloc[i]['url'] if Arch.is_valid(df.iloc[i]['url']) else None,
            int(df.iloc[i]['year']) if Arch.is_valid(df.iloc[i]['year']) else None,
            df.iloc[i]['publicationDate'] if Arch.is_valid(df.iloc[i]['publicationDate']) else None,
            df.iloc[i]['venue'] if Arch.is_valid(df.iloc[i]['venue']) else None,
            df.iloc[i]['title'] if Arch.is_valid(df.iloc[i]['title']) else None,
            df.iloc[i]['abstract'] if Arch.is_valid(df.iloc[i]['abstract']) else None,
            int(df.iloc[i]['citationCount']) if Arch.is_valid(df.iloc[i]['citationCount']) else None,
            df.iloc[i]['publicationTypes'] if Arch.is_valid(df.iloc[i]['publicationTypes']) else None,
            Arch.safe_json(df.iloc[i]['s2FieldsOfStudy']),
            Arch.safe_json(df.iloc[i]['authors']),
            Arch.safe_json(df.iloc[i]['journal']),
            None,
            None,
            datetime.now(),
            False,
            txn_id
        ]
        for i in range(row_count)
    ]

    data = {
        "table": "PAPER",
        "columns": columns,
        "values": values
    }

    # Perform UPSERT
    da.InsertIntoTable(
        data,
        conflict_column="G_PAPER",
        update_columns=[
            "T_URL", "N_YEAR", "D_PUB", "T_VENUE", "T_TITLE", "T_ABSTRACT",
            "N_CITN", "T_PUBTYP", "J_FOS", "J_AUTHOR", "J_JOURNAL", "P_COORD", "V_ABSTRACT",
            "D_LAST_UPDT", "B_DEL", "G_TXN_ID"
        ],
        batch_size=1000
    )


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
    current_time = datetime.now()
    transactionID = 'UPDATECOORDS'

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

    # Perform bulk update auto-chunked
    updated_count = da.UpdateTable(batch_data, chunk_size=50_000)

    print(f"[UpdatePapers] Successfully updated {updated_count} papers "
          f"with cluster ID and coordinates.")

    unique_clusters = df.drop_duplicates(subset=['clusterID'], keep='first')
    transactionID = 'INSERTCLUSTER'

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

    da.InsertIntoTable(data, conflict_column="G_CLUSTER",batch_size=1000)

    da.CallStoredProcedure("UPDATE_CLUSTER_CENTROIDS")


def UpdateEmbeddingData(df, chunkSize):

    current_time = datetime.now()
    transactionID = "UPDATEEMBEDDING"

    print("DataFrame dtypes:")
    print(df.dtypes)

    print("\nSample abstractVector type and length:")
    vec_sample = df.iloc[0]['abstractVector']
    print(type(vec_sample), len(vec_sample) if hasattr(vec_sample, '__len__') else 'N/A')

    print("\nSample paperId:")
    print(repr(df.iloc[0]['paperId']))

    print("\nCurrent_time type in _prepare_row:")
    print(repr(datetime.now()), type(datetime.now()))

    values = []
    for _, row in df.iterrows():
        vec = row['abstractVector']
        paper_id = row['paperId']

        values.append([vec, current_time, transactionID, paper_id])

    data = {
        "table": "PAPER",
        "columns": ["V_ABSTRACT", "D_LAST_UPDT", "G_TXN_ID"],
        "values": values,
        "where": {
            "G_PAPER": "%s",
            "B_DEL": False
        }
    }

    updated = da.UpdateTable(data, chunkSize)
    print(f"Updated {updated} papers with embeddings.")


def KeywordSearch(searchInput):
    print(f"[INPUT] submit={searchInput.submit}, keyword={repr(searchInput.keyword)}")

    safe_keyword = searchInput.keyword.replace("'", "''").strip()

    if not searchInput.submit:
        final_input = f"__PREFIX_MODE__ {safe_keyword}"
        try:
            expr = build_tsquery_safe(final_input)
            search_query = ("param", expr)
            print(f"[DEBUG] tsquery expr: {repr(expr)}")
        except Exception as e:
            print(f"[ERROR] build_tsquery_safe failed: {e}")
            search_query = ("param", "'dummy'")
    else:
        try:
            expr = build_tsquery_safe(safe_keyword)
            search_query = ("raw", expr)
            print(f"[DEBUG] tsquery expr: {repr(expr)}")
        except Exception as e:
            print(f"[ERROR] build_tsquery_safe failed: {e}")
            search_query = ("raw", "'dummy'")

    # Filters
    filters = {"G_CLUSTER": "IS NOT NULL"}
    year_conditions = []
    if hasattr(searchInput, 'minyear') and searchInput.minyear is not None:
        year_conditions.append(f'"N_YEAR" >= {int(searchInput.minyear)}')
    if hasattr(searchInput, 'maxyear') and searchInput.maxyear is not None:
        year_conditions.append(f'"N_YEAR" <= {int(searchInput.maxyear)}')

    if year_conditions:
        filters["__raw__YEAR_FILTER"] = " AND ".join(year_conditions)

    # Columns and limit
    columns_rank = 'ts_rank("TSV_SEARCH", query) AS rank'
    if not searchInput.submit:
        columns = ['"G_PAPER"', '"T_TITLE"', columns_rank]
        limit = 10
    else:
        columns = [
            '"G_PAPER"', '"T_TITLE"', '"T_VENUE"', '"N_YEAR"', '"T_URL"',
            columns_rank
        ]
        limit = None

    df = da.GetData(
        tables=["PAPER"],
        columns=columns,
        join_column=None,
        filters=filters,
        search_query=search_query,
        group_by=None,
        order_by={"rank": "DESC"},
        limit=limit
    )
    return df
