# Kaveri Exports AI Assistant

A Python assistant for sales data, internal policy documents, and source-backed external research.

## Components

- **P3 SQL Chain:** conversational, read-only SQL over the Kaveri sales database, with schema retrieval and follow-up memory.
- **P4 RAG Pipeline:** FAISS document retrieval with source and page metadata, plus citation-validated answers.
- **P5 Research Agent:** SerpAPI and Wikipedia research with preserved R1, R2, and R3 traces.

## Setup

1. Create and activate a Python virtual environment.
2. Install dependencies with `pip install -r requirements.txt`.
3. Copy `.env.example` to `.env` and fill in local provider, model, database, SerpAPI, and student-number settings. Keep `.env` private.
4. Build the sales database from `data/raw/` with `python load_db.py`.

The FAISS and Chroma indexes are included under `indexes/`. The SQLite databases and credentials are local runtime files and are not committed.

## MIDSTONE 7 commands

```sh
python run_g07.py sql
python run_g07.py rag
python run_g07.py research
python -m pytest -v
```

The research command writes the three trace files and research history database. The SQL and RAG commands use the configured chat model.
