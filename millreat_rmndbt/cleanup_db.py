import sqlite3
from datetime import datetime, timedelta

DB_PATH = r"C:\Users\millr\Documents\code\projects\reminder_bot\millreat_rmndbt\bot.db"


DELETE_DELETED = True        # удалить status='deleted'
# удалить sent старше N дней (None = не трогать)
DELETE_SENT_OLDER_THAN_DAYS = 7
VACUUM_DB = False             # сжать файл БД после очистки


def main():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    print("DB cleanup started")

    # 1) удалить deleted
    if DELETE_DELETED:
        cur.execute("DELETE FROM reminders WHERE status='deleted'")
        print(f"deleted rows: {cur.rowcount}")

    # 2) удалить sent старше N дней
    if DELETE_SENT_OLDER_THAN_DAYS is not None:
        cutoff = datetime.utcnow() - timedelta(days=DELETE_SENT_OLDER_THAN_DAYS)
        cur.execute(
            "DELETE FROM reminders "
            "WHERE status='sent' AND datetime(due_at) < datetime(?)",
            (cutoff.isoformat(),),
        )
        print(f"old sent rows deleted: {cur.rowcount}")

    conn.commit()

    # 3) vacuum
    if VACUUM_DB:
        cur.execute("VACUUM")
        print("VACUUM done")

    conn.close()
    print("DB cleanup finished")


if __name__ == "__main__":
    main()
