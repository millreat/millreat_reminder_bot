import db
import os


def main():
    conn = db.connect()
    row = conn.execute(
        "SELECT id, due_at, status, datetime(due_at) as parsed, datetime('now') as now "
        "FROM reminders "
        "WHERE text = ? "
        "ORDER BY id DESC LIMIT 1",
        ("min",)
    ).fetchone()
    print(dict(row))


if __name__ == "__main__":
    main()
