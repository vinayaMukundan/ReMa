CREATE OR REPLACE FUNCTION "CLUSTER_SUMMARY"(target_cluster TEXT)
RETURNS TEXT
LANGUAGE plpgsql
STABLE
AS $$
DECLARE
    summary_text TEXT;
    current_year INT := EXTRACT(YEAR FROM CURRENT_DATE)::INT;
    recent_start_year INT := current_year - 3; -- e.g., 2022 in 2025 → covers 2022, 2023, 2024 (3 full years)
BEGIN
    SELECT
        'Cluster: "' || agg."T_GEN_NM" || '" contains ' || agg.paper_count || ' papers published from ' ||
        agg.first_year || ' to ' || agg.last_year || ', with median year ' || agg.median_year || '. ' ||
        CASE
            WHEN agg.avg_citations > 0 THEN
                'It has an average of ' || agg.avg_citations || ' citations per paper, '
            ELSE ''
        END ||
        'averaging ' || COALESCE(agg.papers_per_year::text, '0') || ' papers per year. ' ||
        agg.trend_interpretation || ' ' ||
        'Covering key topics like ' || COALESCE(tf.list, 'general research') || '. ' ||
        'Key papers were published in ' || COALESCE(tv.list, 'various journals') || '. ' ||
        'Prominent authors include ' || COALESCE(ta.list, 'notable researchers') || '. ' ||
        'Key terms: ' || COALESCE(kw.list, 'not specified') || '. ' ||
        'The most central paper is "' || COALESCE(cp."T_TITLE", 'a representative work') || '".'
    INTO summary_text
    FROM (
        -- Main aggregation per cluster
        SELECT
            c."T_GEN_NM",
            COUNT(p."G_PAPER") AS paper_count,
            MIN(p."N_YEAR") AS first_year,
            MAX(p."N_YEAR") AS last_year,
            PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY p."N_YEAR") AS median_year,
            ROUND(AVG(p."N_CITN"), 1) AS avg_citations,
            ROUND(
                COUNT(p."G_PAPER")::NUMERIC /
                NULLIF(MAX(p."N_YEAR") - MIN(p."N_YEAR") + 1, 0), 2
            ) AS papers_per_year,

            -- Raw counts for trend
            COUNT(*) FILTER (WHERE p."N_YEAR" BETWEEN recent_start_year AND current_year - 1) AS recent_count,
            COUNT(*) FILTER (WHERE p."N_YEAR" < recent_start_year) AS older_count,

            -- Trend interpretation (computed after aggregation)
            CASE
                WHEN COUNT(p."G_PAPER") = 0 THEN ''
                WHEN MAX(p."N_YEAR") - MIN(p."N_YEAR") < 3 THEN 'Trend: insufficient data for trend.'
                WHEN COUNT(*) FILTER (WHERE p."N_YEAR" < recent_start_year) = 0 THEN '→ Emerging research area.'
                ELSE
                    -- Compute annual rates
                    CASE
                        WHEN
                            (COUNT(*) FILTER (WHERE p."N_YEAR" BETWEEN recent_start_year AND current_year - 1))::FLOAT / 3.0
                            >
                            (
                                (COUNT(*) FILTER (WHERE p."N_YEAR" < recent_start_year))::FLOAT /
                                NULLIF(GREATEST(recent_start_year - MIN(p."N_YEAR"), 1), 0)
                            ) * 1.5
                            THEN '↑ Research activity is growing.'
                        WHEN
                            (COUNT(*) FILTER (WHERE p."N_YEAR" BETWEEN recent_start_year AND current_year - 1))::FLOAT / 3.0
                            <
                            (
                                (COUNT(*) FILTER (WHERE p."N_YEAR" < recent_start_year))::FLOAT /
                                NULLIF(GREATEST(recent_start_year - MIN(p."N_YEAR"), 1), 0)
                            ) * 0.5
                            THEN '↓ Research activity is declining.'
                        ELSE '→ Research activity is stable.'
                    END
            END AS trend_interpretation
        FROM "CLUSTER" c
        JOIN "PAPER" p
            ON p."G_CLUSTER" = c."G_CLUSTER"
        WHERE
            c."G_CLUSTER" = target_cluster
            AND c."B_DEL" = false
            AND p."B_DEL" = false
            AND p."P_COORD" IS NOT NULL
        GROUP BY c."G_CLUSTER", c."T_GEN_NM"
    ) agg
    -- Topic fields (unchanged, safe)
    LEFT JOIN (
        SELECT STRING_AGG(category, ', ') AS list
        FROM (
            SELECT DISTINCT
                COALESCE(fos_elem->>'category', fos_elem::text) AS category
            FROM "PAPER",
                 LATERAL jsonb_array_elements("J_FOS") AS fos_elem
            WHERE "G_CLUSTER" = target_cluster
              AND "J_FOS" IS NOT NULL
            ORDER BY category
            LIMIT 3
        ) t
    ) tf ON true
    LEFT JOIN (
        SELECT STRING_AGG(author_name, ', ') AS list
        FROM (
            SELECT 
                jsonb_array_elements("J_AUTHOR")->>'name' AS author_name
            FROM "PAPER"
            WHERE "G_CLUSTER" = target_cluster
              AND "J_AUTHOR" IS NOT NULL
            GROUP BY author_name
            ORDER BY COUNT(*) DESC
            LIMIT 5
        ) t
    ) ta ON true
    LEFT JOIN (
        SELECT STRING_AGG("T_VENUE", ', ') AS list
        FROM (
            SELECT "T_VENUE"
            FROM "PAPER"
            WHERE "G_CLUSTER" = target_cluster
              AND "T_VENUE" IS NOT NULL
            GROUP BY "T_VENUE"
            ORDER BY COUNT(*) DESC
            LIMIT 3
        ) t
    ) tv ON true
    LEFT JOIN (
        SELECT STRING_AGG(DISTINCT kw, ', ') AS list
        FROM (
            SELECT UNNEST("T_KEYWORDS") AS kw
            FROM "CLUSTER"
            WHERE "G_CLUSTER" = target_cluster
              AND "T_KEYWORDS" IS NOT NULL
        ) t
    ) kw ON true
    LEFT JOIN (
        SELECT p."T_TITLE"
        FROM "PAPER" p
        JOIN "CLUSTER" c ON p."G_CLUSTER" = c."G_CLUSTER"
        WHERE p."G_CLUSTER" = target_cluster
          AND p."B_DEL" = false
          AND p."P_COORD" IS NOT NULL
        ORDER BY (p."P_COORD" <-> c."P_CENTROID")
        LIMIT 1
    ) cp ON true;

    RETURN summary_text;
END;
$$;
