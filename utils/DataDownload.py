import time
import pandas as pd
import asyncio
import aiohttp
from tqdm import tqdm  # For progress bar
from Config import DIR_API_KEYS, DIR_RAW_DATA, DIR_LOGS, create_query_directories
from Logic import PreProcessData


def ImportDataFromAPI():
    # Semantic Scholar API key - not used in this version
    #fn = 'api_key_semantic_scholar.txt'

    # Search query
    query = 'schizophrenia'
    query = query.replace(" ", "_")

    # Initialize directories
    #create_query_directories(query)

    # # Initialize log file
    # dir_log = DIR_LOGS + f'{query}/'
    # fn = f'log_00-download_data_{query}.txt'
    # log_file = open(dir_log + fn, 'w')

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
    year_start = 2020
    year_end = 2022
    years = f'{year_start}-{year_end}'

    # Build base URL
    search = f"query={query}&publicationTypes={publicationTypes}&fields={fields}&year={years}"
    base_url = f"https://api.semanticscholar.org/graph/v1/paper/search/bulk?{search}"

    print("Fetching initial data...")

    async def fetch_page(session, token, pbar):
        url = f"{base_url}&token={token}" if token else base_url
        try:
            async with session.get(url) as response:
                if response.status == 200:
                    result = await response.json()
                    pbar.update(1)
                    return result
                elif response.status == 429:
                    print("Rate limited. Retrying after 1 second...")
                    await asyncio.sleep(1)
                    return await fetch_page(session, token, pbar)
                else:
                    print(f"Error {response.status} fetching token: {token}")
                    pbar.update(1)
                    return {}
        except Exception as e:
            print(f"Error fetching token {token}: {e}")
            pbar.update(1)
            return {}

    async def get_all_data():
        data = []
        tokens = [None]  # Start without token
        seen_tokens = set()
        total_fetched = 0

        async with aiohttp.ClientSession() as session:
            with tqdm(desc="Pages fetched", unit="page") as pbar:
                while tokens:
                    tasks = [fetch_page(session, token, pbar) for token in tokens]
                    results = await asyncio.gather(*tasks)

                    new_tokens = []
                    for result in results:
                        if "data" in result:
                            data.extend(result["data"])
                            total_fetched += len(result["data"])
                            print(f"Retrieved {total_fetched} papers so far...")

                        if "token" in result and result["token"] not in seen_tokens:
                            new_tokens.append(result["token"])
                            seen_tokens.add(result["token"])

                    tokens = new_tokens
                    time.sleep(0.01)  # Small delay to avoid overwhelming server

        return pd.DataFrame(data)

    # Run async loop
    print("Starting asynchronous download...")
    start_time = time.time()
    loop = asyncio.get_event_loop()
    df = loop.run_until_complete(get_all_data())
    end_time = time.time()

    print(f"Download completed in {end_time - start_time:.2f} seconds.")
    print(f"Total records retrieved: {len(df)}")

    # Save raw data (optional)
    # fn = f'df_{query}.pkl'
    # df.to_pickle(DIR_RAW_DATA + fn)

    # Send to preprocessing
    PreProcessData(df)

ImportDataFromAPI()