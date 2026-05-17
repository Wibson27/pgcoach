# target-db: Postgres 16 with hypopg + pg_stat_statements + seeded schema.
# pg_stat_statements ships in postgres-contrib; hypopg is a separate apt package.
FROM postgres:16

RUN apt-get update \
 && apt-get install -y --no-install-recommends postgresql-16-hypopg \
 && rm -rf /var/lib/apt/lists/*

COPY init/01_extensions.sql /docker-entrypoint-initdb.d/01_extensions.sql
COPY init/02_schema.sql     /docker-entrypoint-initdb.d/02_schema.sql
COPY init/03_seed.sql       /docker-entrypoint-initdb.d/03_seed.sql
COPY init/04_reader_role.sql /docker-entrypoint-initdb.d/04_reader_role.sql
