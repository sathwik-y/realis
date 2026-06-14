# vic-engine

The Python compute plane of the Verifying Integration Compiler. A queue worker that runs the
crawl → infer → probe → verify → emit pipeline. Owns no schema (Flyway in `app-api` does); maps
SQLAlchemy models onto it. See `../docs/superpowers/specs/` for the design.
