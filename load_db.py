"""Clean the Kaveri Exports CSV files, load SQLite, and answer business questions."""

import json
import os
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError


BASE_DIR = Path(__file__).resolve().parent
RAW_DIR = BASE_DIR / "data" / "raw"
OUTPUT_PATH = BASE_DIR / "answers.json"
TABLE_FILES = {
    "regions": "regions.csv",
    "customers": "customers.csv",
    "products": "products.csv",
    "orders": "orders.csv",
    "order_items": "order_items.csv",
}

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///kaveri.db")
engine = create_engine(DATABASE_URL)

# Each query returns one value. Explicit secondary sorts make ties repeatable.
QUESTIONS = {
    "q1": "SELECT COUNT(*) FROM customers",
    "q2": "SELECT ROUND(COALESCE(SUM(total_amount), 0), 2) FROM orders WHERE order_date >= '2024-01-01' AND order_date < '2025-01-01'",
    "q3": """SELECT c.country FROM orders o JOIN customers c ON c.customer_id = o.customer_id
             GROUP BY c.country ORDER BY COUNT(*) DESC, c.country ASC LIMIT 1""",
    "q4": "SELECT ROUND(COALESCE(SUM(total_amount), 0), 2) FROM orders WHERE order_date >= '2023-01-01' AND order_date < '2024-01-01'",
    "q5": "SELECT COUNT(*) FROM orders WHERE LOWER(TRIM(status)) = 'cancelled'",
    "q6": """SELECT p.product_name FROM order_items oi
             JOIN orders o ON o.order_id = oi.order_id
             JOIN products p ON p.product_id = oi.product_id
             WHERE o.order_date >= '2024-01-01' AND o.order_date < '2025-01-01'
               AND LOWER(TRIM(o.status)) <> 'cancelled'
             GROUP BY p.product_id, p.product_name
             ORDER BY SUM(oi.line_total) DESC, p.product_name ASC, p.product_id ASC LIMIT 1""",
    "q7": """SELECT ROUND(COALESCE(AVG(total_amount), 0), 2) FROM orders
             WHERE order_date >= '2024-01-01' AND order_date < '2025-01-01'
               AND LOWER(TRIM(status)) <> 'cancelled'""",
    "q8": """SELECT r.region_name FROM orders o
             JOIN customers c ON c.customer_id = o.customer_id
             JOIN regions r ON r.region_id = c.region_id
             WHERE o.order_date >= '2024-01-01' AND o.order_date < '2025-01-01'
             GROUP BY r.region_id, r.region_name
             ORDER BY SUM(o.total_amount) DESC, r.region_name ASC, r.region_id ASC LIMIT 1""",
    "q9": """SELECT strftime('%Y-%m', order_date) AS month FROM orders
             WHERE order_date >= '2024-01-01' AND order_date < '2025-01-01'
             GROUP BY month ORDER BY SUM(total_amount) DESC, month ASC LIMIT 1""",
    "q10": """SELECT COUNT(*) FROM customers c WHERE NOT EXISTS
              (SELECT 1 FROM orders o WHERE o.customer_id = c.customer_id
               AND o.order_date >= '2025-01-01' AND o.order_date < '2026-01-01')""",
}


def load_and_clean_data():
    """Read all CSVs and apply only the three assignment cleaning rules."""
    frames = {}
    for table, filename in TABLE_FILES.items():
        path = RAW_DIR / filename
        if not path.is_file():
            raise FileNotFoundError(f"Required input file not found: {path}")
        frame = pd.read_csv(path)
        frame = frame.drop_duplicates()
        for column in frame.select_dtypes(include=["object", "string"]).columns:
            frame[column] = frame[column].str.strip()

        if table == "orders":
            dates_iso = pd.to_datetime(frame["order_date"], format="%Y-%m-%d", errors="coerce")
            dates_dmy = pd.to_datetime(frame["order_date"], format="%d/%m/%Y", errors="coerce")
            dates = dates_iso.fillna(dates_dmy)
            invalid = dates.isna()
            if invalid.any():
                examples = frame.loc[invalid, "order_date"].astype(str).unique()[:10]
                raise ValueError(f"Unparseable order_date values: {list(examples)}")
            frame["order_date"] = dates.dt.strftime("%Y-%m-%d")
        frames[table] = frame
    return frames


def save_tables(frames):
    """Replace database tables with the cleaned CSV data."""
    row_counts = {}
    for table, frame in frames.items():
        frame.to_sql(table, engine, if_exists="replace", index=False)
        row_counts[table] = len(frame)
        print(f"{table}: {len(frame)} cleaned rows")
    return row_counts


def run_queries():
    """Execute each business query through SQLAlchemy."""
    results = {}
    with engine.connect() as connection:
        for question, sql in QUESTIONS.items():
            result = connection.execute(text(sql)).scalar_one_or_none()
            results[question] = result
    return results


def python_value(value):
    """Convert SQLAlchemy/Pandas scalar types to JSON-friendly Python types."""
    if value is None or pd.isna(value):
        return None
    if hasattr(value, "item"):
        value = value.item()
    if isinstance(value, float):
        return round(value, 2)
    return value


def generate_answers(row_counts, answers):
    register = os.getenv("KAVERI_REGISTER_NUMBER", "TEST-0027").strip()
    document = {
        "register": register,
        "row_counts": {table: row_counts[table] for table in TABLE_FILES},
        "answers": {key: python_value(answers[key]) for key in QUESTIONS},
    }
    OUTPUT_PATH.write_text(json.dumps(document, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return document


def validate_database(row_counts, document):
    """Check tables, counts, answer completeness and generated JSON."""
    with engine.connect() as connection:
        actual_tables = set(connection.execute(text(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )).scalars())
        missing = set(TABLE_FILES) - actual_tables
        if missing:
            raise RuntimeError(f"Missing database tables: {sorted(missing)}")
        for table, expected in row_counts.items():
            actual = connection.execute(text(f'SELECT COUNT(*) FROM "{table}"')).scalar_one()
            if actual != expected:
                raise RuntimeError(f"Row count mismatch for {table}: expected {expected}, found {actual}")
        for key, sql in QUESTIONS.items():
            value = connection.execute(text(sql)).scalar_one_or_none()
            if value is None:
                raise RuntimeError(f"{key} returned NULL / no result")
    parsed = json.loads(OUTPUT_PATH.read_text(encoding="utf-8"))
    if parsed != document:
        raise RuntimeError("answers.json does not match generated results")
    if any(value is None for value in parsed["answers"].values()):
        raise RuntimeError("One or more answers are NULL")


def main():
    try:
        frames = load_and_clean_data()
        row_counts = save_tables(frames)
        answers = run_queries()
        document = generate_answers(row_counts, answers)
        validate_database(row_counts, document)
        print("All 10 SQL queries executed; database and answers.json validated.")
        for key, value in document["answers"].items():
            print(f"{key}: {value}")
    except (FileNotFoundError, ValueError, SQLAlchemyError, RuntimeError) as exc:
        raise SystemExit(f"Kaveri project failed: {exc}") from exc


if __name__ == "__main__":
    main()
