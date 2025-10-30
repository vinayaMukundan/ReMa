#!/usr/bin/env python3
"""
Generate ONE PNG chart (stacked area by default) for the entire dataset (all years)

Examples:
    python utils/chart.py --outdir ./charts_out
  python generate_single_chart.py --outdir ./charts_out
  python generate_single_chart.py --chart lines --top-n 30 --outdir ./charts_out
"""

import argparse, os, datetime as dt, hashlib
from typing import Dict, Tuple
import pandas as pd
import matplotlib
matplotlib.use("agg")
import matplotlib.pyplot as plt
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTDIR = PROJECT_ROOT / "front_end" / "src" / "assets"

# Optional fallback to direct DB if needed
try:
    import psycopg
except Exception:
    psycopg = None

Logic = None
DataAccess = None
try:
    import Logic as _Logic
    Logic = _Logic
except Exception:
    pass

try:
    import DataAccess as _DA
    DataAccess = _DA
except Exception:
    pass

DEFAULT_TOP_N = 50
DEFAULT_WIDTH, DEFAULT_HEIGHT, DEFAULT_DPI = 16, 9, 180

def ensure_dir(path: str) -> None:
    os.makedirs(path, exist_ok=True)

def stable_color_for_id(cluster_id: str) -> Tuple[float, float, float]:
    h = int(hashlib.sha1(str(cluster_id).encode("utf-8")).hexdigest(), 16) % 360
    s, v = 0.65, 0.85
    c = v * s
    x = c * (1 - abs(((h / 60) % 2) - 1))
    m = v - c
    if   0 <= h < 60:   r,g,b = c,x,0
    elif 60 <= h < 120: r,g,b = x,c,0
    elif 120 <= h < 180:r,g,b = 0,c,x
    elif 180 <= h < 240:r,g,b = 0,x,c
    elif 240 <= h < 300:r,g,b = x,0,c
    else:               r,g,b = c,0,x
    return (r+m, g+m, b+m)

def sql_text_all_years():
    return """
        WITH base AS (
          SELECT
            p."N_YEAR"::int         AS year,
            p."G_CLUSTER"           AS cluster_id,
            COALESCE(c."T_GEN_NM",'(unlabeled)') AS cluster_name
          FROM public."PAPER" p
          LEFT JOIN public."CLUSTER" c
            ON c."G_CLUSTER" = p."G_CLUSTER"
          WHERE COALESCE(p."B_DEL", false) = false
            AND p."N_YEAR" IS NOT NULL
        )
        SELECT year, cluster_id, cluster_name, COUNT(*)::int AS paper_count
        FROM base
        GROUP BY year, cluster_id, cluster_name
        ORDER BY year, cluster_id;
    """

def fetch_counts_df_all_years() -> pd.DataFrame:
    sql = sql_text_all_years()

    # 1) Try DataAccess SQL->DF helpers
    sql_df_candidates = [
        ("DataAccess", DataAccess, ["run_sql_to_df", "QueryDF", "GetDataFrame", "execute_df", "query_df"]),
        ("Logic.da", getattr(Logic, "da", None), ["run_sql_to_df", "QueryDF", "GetDataFrame", "execute_df", "query_df"]),
    ]
    for _, obj, methods in sql_df_candidates:
        if obj:
            for m in methods:
                fn = getattr(obj, m, None)
                if callable(fn):
                    df = fn(sql, None)
                    if df is not None and len(df) > 0:
                        return normalize(df)

    # 2) Try structured GetData (PAPER+CLUSTER with GROUP BY)
    da = getattr(Logic, "da", None) or getattr(DataAccess, "da", None)
    if da and hasattr(da, "GetData"):
        df = da.GetData(
            tables=["PAPER", "CLUSTER"],
            columns=[
                'P."N_YEAR"::int AS "year"',
                'P."G_CLUSTER"   AS "cluster_id"',
                'C."T_GEN_NM"    AS "cluster_name"',
                'COUNT(*)::int   AS "paper_count"',
            ],
            join_column="G_CLUSTER",
            filters={
                'P."N_YEAR"': 'IS NOT NULL',  # don't pass bare B_DEL; GetData auto-adds table-qualified ones
            },
            search_query=None,
            group_by=['P."N_YEAR"', 'P."G_CLUSTER"', 'C."T_GEN_NM"'],
            order_by={'P."N_YEAR"': 'ASC'},  # dict, not list
            limit=None
        )

        # NEW: adapt non-DataFrame return types
        import pandas as pd
        if isinstance(df, list):
            df = pd.DataFrame(df)  # list of dicts -> df
        elif isinstance(df, tuple) and len(df) == 2:
            rows, cols = df  # (rows, columns) shape
            df = pd.DataFrame(rows, columns=cols)

        if df is not None and len(df) > 0:
            return normalize(df)

    # 3) Fallback: direct DB (requires psycopg + DATABASE_URL)
    if psycopg is None:
        raise SystemExit("No DataAccess/Logic SQL method found and psycopg is unavailable.")
    db_url = os.getenv("DATABASE_URL")
    if not db_url:
        raise SystemExit("Set DATABASE_URL or expose a SQL->DataFrame method.")
    with psycopg.connect(db_url) as conn:
        df = pd.read_sql(sql, conn)
    return normalize(df)

def normalize(df):
    import pandas as pd
    # Accept list/tuple as well
    if isinstance(df, list):
        df = pd.DataFrame(df)
    elif isinstance(df, tuple) and len(df) == 2:
        rows, cols = df
        df = pd.DataFrame(rows, columns=cols)

    need = {"year", "cluster_id", "cluster_name", "paper_count"}
    missing = need - set(df.columns)
    if missing:
        raise SystemExit(f"Counts DataFrame missing columns: {missing}")

    # dtypes
    df = df.copy()
    df["year"] = df["year"].astype(int)
    df["paper_count"] = df["paper_count"].astype(int)
    df["cluster_id"] = df["cluster_id"].astype(str)
    df["cluster_name"] = df["cluster_name"].astype(str)
    return df


def build_aggregates(df_counts: pd.DataFrame, top_n: int):
    # Determine full year span present
    y_min, y_max = int(df_counts["year"].min()), int(df_counts["year"].max())
    full_years = list(range(y_min, y_max + 1))

    # Rank clusters by total across all years
    rank = (
        df_counts.groupby(["cluster_id", "cluster_name"])["paper_count"]
        .sum()
        .reset_index(name="total")
        .sort_values("total", ascending=False)
    )
    top = rank.head(top_n)
    top_ids = set(top["cluster_id"].tolist())

    # Pivot for Top-N
    df_top = df_counts[df_counts["cluster_id"].isin(top_ids)].copy()
    pivot_top = df_top.pivot_table(
        index="year", columns="cluster_name", values="paper_count",
        aggfunc="sum", fill_value=0
    ).sort_index()

    # Others
    df_other = df_counts[~df_counts["cluster_id"].isin(top_ids)]
    if not df_other.empty:
        others = df_other.groupby("year")["paper_count"].sum().rename("Others")
        all_years = sorted(set(pivot_top.index).union(set(others.index)))
        pivot_top = pivot_top.reindex(all_years, fill_value=0)
        others = others.reindex(all_years, fill_value=0)
        pivot = pd.concat([pivot_top, others], axis=1)
    else:
        pivot = pivot_top

    # Ensure continuous years across the full dataset span
    pivot = pivot.reindex(full_years, fill_value=0)

    # Totals for overlay (optional)
    totals = (
        df_counts.groupby("year")["paper_count"].sum()
        .reindex(full_years, fill_value=0)
        .astype(int)
    )

    # Stable colors by original cluster_id; Others gray
    id_by_name = (
        df_top[["cluster_name", "cluster_id"]]
        .drop_duplicates("cluster_name")
        .set_index("cluster_name")["cluster_id"]
        .to_dict()
    )
    color_map: Dict[str, Tuple[float, float, float]] = {}
    for name in pivot.columns:
        color_map[name] = (0.6, 0.6, 0.6) if name == "Others" else stable_color_for_id(id_by_name.get(name, name))

    return pivot, totals, color_map, y_min, y_max, len(top_ids), ("Others" in pivot.columns)

def plot_stacked_one(pivot, totals, color_map, out_path, title, w, h, dpi):
    fig, ax = plt.subplots(figsize=(w, h), dpi=dpi)
    years = pivot.index.values
    labels = list(pivot.columns)
    colors = [color_map[n] for n in labels]
    ax.stackplot(years, pivot.values.T, labels=labels, colors=colors)
    ax.plot(totals.index.values, totals.values, linestyle="--", linewidth=1.2, color="black", label="Total")
    ax.set_xlabel("Year"); ax.set_ylabel("No. of papers"); ax.set_title(title)
    ax.grid(axis="y", linewidth=0.3, alpha=0.4)
    ax.legend(loc="upper left", bbox_to_anchor=(1.02, 1.0), framealpha=0.9, fontsize=8, borderaxespad=0.0)
    plt.tight_layout(rect=[0, 0, 0.8, 1])
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)

def plot_lines_one(pivot, totals, color_map, out_path, title, w, h, dpi):
    fig, ax = plt.subplots(figsize=(w, h), dpi=dpi)
    years = pivot.index.values
    for name in pivot.columns:
        ax.plot(years, pivot[name].values, linewidth=0.9, label=name, color=color_map[name])
    ax.fill_between(totals.index.values, totals.values, alpha=0.15, color="black", linewidth=0)
    ax.set_xlabel("Year"); ax.set_ylabel("No. of papers"); ax.set_title(title)
    ax.grid(True, linewidth=0.3, alpha=0.4)
    ax.legend(loc="upper left", bbox_to_anchor=(1.02, 1.0), framealpha=0.9, fontsize=8, borderaxespad=0.0)
    plt.tight_layout(rect=[0, 0, 0.8, 1])
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)

def main():
    ap = argparse.ArgumentParser(description="Generate ONE PNG chart for the whole dataset (all years).")
    ap.add_argument("--chart", choices=["stacked", "lines"], default="stacked", help="Chart type to render")
    ap.add_argument("--top-n", type=int, default=DEFAULT_TOP_N, help="Top N clusters to plot; rest go to 'Others'")
    ap.add_argument("--outdir", default=str(DEFAULT_OUTDIR), help="Directory to save the image")
    ap.add_argument("--width", type=float, default=DEFAULT_WIDTH, help="Figure width (inches)")
    ap.add_argument("--height", type=float, default=DEFAULT_HEIGHT, help="Figure height (inches)")
    ap.add_argument("--dpi", type=int, default=DEFAULT_DPI, help="Figure DPI")
    ap.add_argument("--prefix", default="", help="Optional filename prefix")
    args = ap.parse_args()

    df_counts = fetch_counts_df_all_years()
    if df_counts.empty:
        raise SystemExit("No data available.")

    pivot, totals, color_map, y_min, y_max, n_top, has_others = build_aggregates(df_counts, args.top_n)

    # today = dt.datetime.utcnow().strftime("%Y-%m-%d")
    # ensure_dir(os.path.join(args.outdir, today))
    base = f"{args.prefix}years_{y_min}-{y_max}_top{n_top}{'_withOthers' if has_others else ''}"
    out_path = os.path.join(args.outdir, "publication_trend_chart.png")

    suffix = f"({y_min}–{y_max}, Top {n_top}{' + Others' if has_others else ''})"
    title = f"Publication Trends — {'Stacked by Cluster' if args.chart=='stacked' else 'Lines per Cluster'} {suffix}"

    if args.chart == "stacked":
        plot_stacked_one(pivot, totals, color_map, out_path, title, args.width, args.height, args.dpi)
    else:
        plot_lines_one(pivot, totals, color_map, out_path, title, args.width, args.height, args.dpi)

    print("Saved:", out_path)

if __name__ == "__main__":
    main()
