# Kaveri Exports AI assistant

## About

The Kaveri Exports AI Assistant is a planned tool for sales teams to find reliable answers from company sales data, internal policy documents, and external research. Its three parts are a read-only SQL assistant, a document assistant that cites its sources, and a research agent that returns linked references.

## Setup

1. `python -m venv .venv` and activate it.
2. `pip install -r requirements.txt`
3. Copy `.env.example` to `.env` and fill in your own values. `.env` is never committed.
4. `python load_db.py` builds the database from `data/raw/`.

## Project layout

| Folder | What is in it |
|---|---|
| `src/` | Application code for the assistant and its components. |
| `prompts/` | Prompt templates used by the language model. |
| `eval/` | Evaluation inputs and result artifacts. |
| `docs/` | Project documentation and design notes. |
| `tests/` | Automated checks for project behavior. |
| `data/` | Project data; `data/raw/` holds the original Midstone 2 CSV files and data dictionary. |