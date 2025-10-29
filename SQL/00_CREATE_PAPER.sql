-- Table: public.PAPER

-- DROP TABLE IF EXISTS public."PAPER";

CREATE TABLE IF NOT EXISTS public."PAPER"
(
    "G_PAPER" character varying(80) COLLATE pg_catalog."default" NOT NULL,
	"TSV_SEARCH" tsvector,
    "T_URL" character varying(255) COLLATE pg_catalog."default",
    "N_YEAR" integer,
    "D_PUB" date,
    "T_VENUE" character varying COLLATE pg_catalog."default",
    "T_TITLE" text COLLATE pg_catalog."default",
    "T_ABSTRACT" text COLLATE pg_catalog."default",
    "N_CITN" integer,
    "T_PUBTYP" character varying(100)[] COLLATE pg_catalog."default",
    "J_FOS" jsonb,
    "J_AUTHOR" jsonb,
    "J_JOURNAL" jsonb,
    "G_CLUSTER" character varying(80) COLLATE pg_catalog."default",
    "P_COORD" point,
	--"V_TITLE" vector(384),
    "V_ABSTRACT" vector(768),
    "D_LAST_UPDT" timestamp without time zone,
    "B_DEL" boolean,
    "G_TXN_ID" character varying(40) COLLATE pg_catalog."default",
    CONSTRAINT "PAPER_pkey" PRIMARY KEY ("G_PAPER")
)

TABLESPACE pg_default;

ALTER TABLE IF EXISTS public."PAPER"
    OWNER to postgres;
-- Index: IDX_PAPER_SEARCH

-- DROP INDEX IF EXISTS public."IDX_PAPER_SEARCH";

CREATE INDEX IF NOT EXISTS "IDX_PAPER_SEARCH"
    ON public."PAPER" USING gin
    ("TSV_SEARCH")
    WITH (fastupdate=True)
    TABLESPACE pg_default;

CREATE INDEX IF NOT EXISTS "IDX_PAPER_PCOORD_SPATIAL"
ON public."PAPER" USING gist ("P_COORD" point_ops)
WHERE "B_DEL" = false;

CREATE INDEX IF NOT EXISTS "IDX_PAPER_G_CLUSTER" ON "PAPER"("G_CLUSTER")
WHERE "B_DEL" = false AND "G_CLUSTER" IS NOT NULL;

/* -- Index: IDX_PAPER_VABSTRACT

-- DROP INDEX IF EXISTS public."IDX_PAPER_VABSTRACT";

CREATE INDEX IF NOT EXISTS "IDX_PAPER_VABSTRACT"
    ON public."PAPER" USING hnsw
    ("V_ABSTRACT" vector_l2_ops)
    TABLESPACE pg_default;
-- Index: IDX_PAPER_VTITLE

-- DROP INDEX IF EXISTS public."IDX_PAPER_VTITLE";
--CREATE INDEX IF NOT EXISTS "IDX_PAPER_VTITLE"
--    ON public."PAPER" USING hnsw
--    ("V_TITLE" vector_l2_ops)
--    TABLESPACE pg_default; */

CREATE INDEX IF NOT EXISTS "IDX_PAPER_NYEAR" ON "PAPER"("N_YEAR")
WHERE "B_DEL" = false;

CREATE UNIQUE INDEX IF NOT EXISTS "IDX_PAPER_GPAPER" ON "PAPER"("G_PAPER");

-- FUNCTION: public.PAPER_SEARCH_UPDATE()

-- DROP FUNCTION IF EXISTS public."PAPER_SEARCH_UPDATE"();
CREATE OR REPLACE FUNCTION public."PAPER_SEARCH_UPDATE"()
    RETURNS trigger
    LANGUAGE 'plpgsql'
    COST 100
    VOLATILE NOT LEAKPROOF
AS $BODY$
BEGIN
    NEW."TSV_SEARCH" =
        setweight(to_tsvector('english', COALESCE(NEW."T_TITLE", '')), 'A') ||
        setweight(to_tsvector('english', COALESCE(NEW."T_ABSTRACT", '')), 'B');
    RETURN NEW;
END;
$BODY$;

ALTER FUNCTION public."PAPER_SEARCH_UPDATE"()
    OWNER TO postgres;

COMMENT ON FUNCTION public."PAPER_SEARCH_UPDATE"()
    IS 'null';

-- Trigger: PAPER_SEARCH_UPDATE_TRIGGER

-- DROP TRIGGER IF EXISTS "PAPER_SEARCH_UPDATE_TRIGGER" ON public."PAPER";

CREATE OR REPLACE TRIGGER "PAPER_SEARCH_UPDATE_TRIGGER"
    BEFORE INSERT OR UPDATE OF "T_TITLE", "T_ABSTRACT"
    ON public."PAPER"
    FOR EACH ROW
    EXECUTE FUNCTION public."PAPER_SEARCH_UPDATE"();