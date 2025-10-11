CREATE OR REPLACE PROCEDURE public."UPDATE_CLUSTER_CENTROIDS"()
LANGUAGE plpgsql
AS $$
BEGIN
    WITH ClusterCentroids AS (
        SELECT 
            "G_CLUSTER",
            POINT(
                AVG("P_COORD"[0]), 
                AVG("P_COORD"[1])  
            ) AS centroid
        FROM "PAPER"
        WHERE 
            "G_CLUSTER" IS NOT NULL
            AND "B_DEL" = false
            AND "P_COORD" IS NOT NULL
        GROUP BY "G_CLUSTER"
    )
    UPDATE "CLUSTER" AS c
    SET 
        "P_CENTROID" = cc.centroid,
        "D_LAST_UPDT" = CURRENT_TIMESTAMP,
        "G_TXN_ID" = 'AUTO_CENTROID'
    FROM ClusterCentroids cc
    WHERE c."G_CLUSTER" = cc."G_CLUSTER"
      AND c."B_DEL" = false;

    RAISE NOTICE 'Updated % cluster centroids.', FOUND;
END;
$$;
