-- Table: public.CLUSTER

-- DROP TABLE IF EXISTS public."CLUSTER";

CREATE TABLE IF NOT EXISTS public."CLUSTER"
(
    "G_CLUSTER" character varying(80) COLLATE pg_catalog."default" NOT NULL,
    "T_KEYWORDS" character varying(200)[] COLLATE pg_catalog."default",
    "T_GEN_NM" character varying(200) COLLATE pg_catalog."default",
    "T_DESC" text COLLATE pg_catalog."default",
    "P_CENTROID" point,
    "D_LAST_UPDT" timestamp without time zone,
    "B_DEL" boolean,
    "G_TXN_ID" character varying(40) COLLATE pg_catalog."default",
    CONSTRAINT "CLUSTER_pkey" PRIMARY KEY ("G_CLUSTER")
)

TABLESPACE pg_default;

ALTER TABLE IF EXISTS public."CLUSTER"
    OWNER to postgres;