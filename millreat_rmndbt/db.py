import sqlite3
import os

DB_PATH = os.getenv("DB_PATH", "/opt/reminder_bot/bot.db")


def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(conn):
    conn.execute("""
    CREATE TABLE IF NOT EXISTS reminders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        chat_id INTEGER,
        text TEXT,
        due_at TEXT,
        status TEXT NOT NULL DEFAULT 'scheduled'
    )
    """)
    conn.commit()


def add_reminder(conn, chat_id: int, text: str, due_at: str) -> int:
    cur = conn.execute(
        "INSERT INTO reminders(chat_id, text, due_at, status) VALUES (?, ?, ?,'scheduled')",
        (chat_id, text, due_at),
    )
    conn.commit()
    return cur.lastrowid


def list_reminders(conn, chat_id: int):
    cur = conn.execute(
        "SELECT id, due_at, text FROM reminders WHERE chat_id = ? ORDER BY due_at",
        (chat_id,),
    )
    return cur.fetchall()


def list_active_reminders(conn, chat_id: int, limit: int = 10, offset: int = 0):
    cur = conn.execute(
        "SELECT id, due_at, text, status FROM reminders "
        "WHERE chat_id = ? AND status = 'scheduled' "
        "ORDER BY due_at "
        "LIMIT ? OFFSET ?",
        (chat_id, limit, offset),
    )
    return cur.fetchall()


def list_archive_reminders(conn, chat_id: int, limit: int = 30, offset: int = 0):
    cur = conn.execute(
        "SELECT id, due_at, text, status FROM reminders "
        "WHERE chat_id = ? AND status IN ('sent','deleted') "
        "ORDER BY due_at DESC "
        "LIMIT ? OFFSET ?",
        (chat_id, limit, offset),
    )
    return cur.fetchall()


def mark_sent(conn, reminder_id: int):
    conn.execute(
        "UPDATE reminders SET status='sent' WHERE id = ?",
        (reminder_id,),
    )
    conn.commit()


def get_reminder(conn, reminder_id: int):
    cur = conn.execute(
        "SELECT id, chat_id, text, due_at, status "
        "FROM reminders WHERE id = ?",
        (reminder_id,),
    )
    return cur.fetchone()


def mark_overdue_as_sent(conn):
    conn.execute(
        "UPDATE reminders "
        "SET status='sent' "
        "WHERE status='scheduled' "
        "AND datetime(due_at) < datetime('now')"
    )
    conn.commit()


def delete_reminder(conn, reminder_id: int, chat_id: int) -> bool:
    cur = conn.execute(
        "UPDATE reminders SET status='deleted' "
        "WHERE id=? AND chat_id=? AND status='scheduled'",
        (reminder_id, chat_id),
    )
    conn.commit()
    return cur.rowcount > 0


def update_reminder(conn, reminder_id: int, chat_id: int, *, text: str, due_at: str) -> bool:
    cur = conn.execute(
        "UPDATE reminders SET text=?, due_at=? "
        "WHERE id=? AND chat_id=? AND status='scheduled'",
        (text, due_at, reminder_id, chat_id),
    )
    conn.commit()
    return cur.rowcount > 0


def get_active_reminder(conn, reminder_id: int, chat_id: int):
    cur = conn.execute(
        "SELECT id, chat_id, text, due_at, status "
        "FROM reminders "
        "WHERE id=? AND chat_id=? AND status='scheduled'",
        (reminder_id, chat_id),
    )
    return cur.fetchone()
