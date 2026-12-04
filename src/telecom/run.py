"""Publish a validated session snapshot to DuckDB."""

import argparse
from pathlib import Path

import duckdb
import pandas as pd

from .analytics import aggregate, clean, segment


def publish(source: Path, database: Path) -> dict[str, int]:
    raw = pd.read_csv(source, dtype={"user_id": "string", "MSISDN/Number": "string"})
    sessions = clean(raw)
    users = segment(aggregate(sessions))
    database.parent.mkdir(exist_ok=True, parents=True)
    with duckdb.connect(str(database)) as conn:
        conn.register("incoming_users", users)
        conn.execute("BEGIN")
        try:
            conn.execute(
                "CREATE OR REPLACE TABLE users AS SELECT * FROM incoming_users"
            )
            conn.execute(
                "CREATE OR REPLACE VIEW overview AS SELECT count(*) AS users, "
                "sum(sessions) AS sessions, sum(traffic_bytes) AS traffic_bytes FROM users"
            )
        except Exception:
            conn.rollback()
            raise
        conn.commit()
    return {"sessions": len(sessions), "users": len(users)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input", dest="source", type=Path, default=Path("data/sample/sessions.csv")
    )
    parser.add_argument("--database", type=Path, default=Path("demo/telecom.duckdb"))
    arguments = parser.parse_args()
    counts = publish(arguments.source, arguments.database)
    print(f"Published {counts['users']} users from {counts['sessions']} sessions")


if __name__ == "__main__":
    main()
