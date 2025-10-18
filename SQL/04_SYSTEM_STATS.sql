CREATE OR REPLACE FUNCTION "SYSTEM_STATS"()
RETURNS TABLE (
    total_papers BIGINT,
    total_clusters BIGINT,
    min_year INT,
    max_year INT,
    avg_papers_per_cluster NUMERIC,
    unique_fos_domains BIGINT
)
LANGUAGE plpgsql
STABLE
AS $$
BEGIN
    RETURN QUERY
    WITH paper_stats AS (
        SELECT 
            COUNT(*) AS paper_count,
            MIN("N_YEAR") AS min_yr,
            MAX("N_YEAR") AS max_yr
        FROM "PAPER"
        WHERE "B_DEL" = false
          AND "N_YEAR" IS NOT NULL
    ),
    cluster_stats AS (
        SELECT COUNT(*) AS cluster_count
        FROM "CLUSTER"
        WHERE "B_DEL" = false
    ),
    fos_stats AS (
        SELECT COUNT(DISTINCT category) AS fos_count
        FROM (
            SELECT jsonb_array_elements("J_FOS")->>'category' AS category
            FROM "PAPER"
            WHERE "J_FOS" IS NOT NULL
              AND "B_DEL" = false
        ) t
    )
    SELECT 
        ps.paper_count::BIGINT AS total_papers,
        cs.cluster_count::BIGINT AS total_clusters,
        ps.min_yr AS min_year,
        ps.max_yr AS max_year,
        ROUND(
            ps.paper_count::NUMERIC / NULLIF(cs.cluster_count, 0), 2
        ) AS avg_papers_per_cluster,
        fs.fos_count::BIGINT AS unique_fos_domains
    FROM paper_stats ps
    CROSS JOIN cluster_stats cs
    CROSS JOIN fos_stats fs;
END;
$$;