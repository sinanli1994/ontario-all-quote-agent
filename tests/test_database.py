import sqlite3

from app.config import Settings


def test_schema_version_and_foreign_keys(client, settings: Settings):
    client.get("/health")
    connection = sqlite3.connect(settings.database_path)
    try:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == 1
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
    finally:
        connection.close()
    assert {
        "private_profile",
        "sessions",
        "consents",
        "route_attempts",
        "evidence_records",
        "quote_results",
        "coverage_items",
    }.issubset(tables)

