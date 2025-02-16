-- Table: public.PAPER

-- DROP TABLE IF EXISTS public."PAPER";

CREATE TABLE IF NOT EXISTS public."PAPER"
(
    "G_PAPER" character varying(80) COLLATE pg_catalog."default" NOT NULL,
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
    "V_EMBED" vector(384),
    "D_LAST_UPDT" timestamp without time zone,
    "B_DEL" boolean,
    "G_TXN_ID" character varying(40) COLLATE pg_catalog."default",
    CONSTRAINT "PAPER_pkey" PRIMARY KEY ("G_PAPER")
)

TABLESPACE pg_default;

ALTER TABLE IF EXISTS public."PAPER"
    OWNER to postgres;