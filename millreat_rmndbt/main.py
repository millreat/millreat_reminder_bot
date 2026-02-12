import os
import re
from dotenv import load_dotenv
from datetime import datetime, timezone, timedelta
import db

from telegram import Update, ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
    CallbackQueryHandler,
)
LOCAL_TZ = datetime.now().astimezone().tzinfo
AFTER_KB = ReplyKeyboardMarkup(
    keyboard=[
        ["Create another one"],
        ["Menu"],
    ],
    resize_keyboard=True,
    is_persistent=True,
)
MENU_KB = ReplyKeyboardMarkup(
    keyboard=[
        ["Menu"],
    ],
    resize_keyboard=True,
    is_persistent=True,
)
ARCHIVE_KB = ReplyKeyboardMarkup(
    keyboard=[
        ["♻️Active"],
        ["📄Archive"],
        ["⬅️", "➡️"],
        ["🔙Back"],
    ],
    resize_keyboard=True,
    is_persistent=True,
)
ACTIVE_KB = ReplyKeyboardMarkup(
    keyboard=[
        ["♻️Active"],
        ["📄Archive"],
        ["⬅️", "➡️"],
        ["🔙Back"],
    ],
    resize_keyboard=True,
    is_persistent=True,
)

keyboard = [
    ["♻️Active"],
    ["📄Archive"],
    ["🔙Back"],
]

LIST_MENU_KB = ReplyKeyboardMarkup(
    keyboard=keyboard,
    resize_keyboard=True,
    is_persistent=True,
)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["state"] = "menu"
    keyboard = [
        ["Create reminder"],
        ["List of reminders"],
        ["Help"],
    ]

    reply_markup = ReplyKeyboardMarkup(
        keyboard=keyboard,
        resize_keyboard=True,
        one_time_keyboard=False,
        is_persistent=True,
    )

    await update.message.reply_text(
        "Use buttons below 👇",
        reply_markup=reply_markup,
    )


def parse_datetime_reminder(text: str):
    parts = re.match(
        r"^([\d\s/.\-]+)\s+(\d{1,2}:\d{2}(?::\d{2})?)\s+(.+)$", text.strip()
    )
    if not parts:

        return None
    date_part, time_part, reminder_text = parts.groups()

    formats = [
        "%d/%m/%Y %H:%M",      # 15/01/2024 14:30
        "%d/%m/%y %H:%M",      # 15/01/24 14:30
        "%d.%m.%Y %H:%M",      # 15.01.2024 14:30
        "%d.%m.%y %H:%M",      # 15.01.24 14:30
        "%d-%m-%Y %H:%M",      # 15-01-2024 14:30
        "%d-%m-%y %H:%M",      # 15-01-24 14:30
        "%d %m %Y %H:%M",      # 15 01 2024 14:30
        "%d %m %y %H:%M",      # 15 01 24 14:30
        "%d/%m/%Y %H.%M",      # 15/01/2024 14.30
        "%d.%m.%Y %H.%M",      # 15.01.2024 14.30
        "%d/%m/%Y %H:%M:%S",   # 15/01/2024 14:30:00
        "%d.%m.%Y %H:%M:%S",   # 15.01.2024 14:30:00
        "%d-%m-%Y %H:%M:%S",   # 15-01-2024 14:30:00
    ]
    for frmt in formats:
        try:
            dt = datetime.strptime(f"{date_part} {time_part}", frmt)
            break
        except ValueError:
            continue
    else:

        return None

    return dt, reminder_text


def parse_timer(text):

    m = re.match(r"^\s*([0-9hmsHMS\s]+)\s+(.+?)\s*$", text)
    if not m:
        return None

    timer_len, reminder_text = m.group(1), m.group(2)
    total_seconds = 0
    for number, unit in re.findall(r"(\d+)\s*([hmsHMS])", timer_len):
        unit = unit.lower()
        n = int(number)
        if unit == "s":
            total_seconds += n
        elif unit == "m":
            total_seconds += (n*60)
        elif unit == "h":
            total_seconds += (n*3600)
    if total_seconds <= 0:
        return None
    return total_seconds, reminder_text


async def send_reminder(context: ContextTypes.DEFAULT_TYPE):
    job = context.job
    reminder_id = job.data["reminder_id"]
    conn = context.application.bot_data["conn"]
    row = db.get_reminder(conn, reminder_id)
    if not row:
        return
    due_utc = datetime.fromisoformat(row["due_at"])
    due_local = due_utc.astimezone(LOCAL_TZ)
    nice_due = due_local.strftime("%d.%m.%Y\t%H:%M")
    await context.bot.send_message(chat_id=row["chat_id"], text=f" \n⏰ Reminder: {row['text']} \n Date and time: {nice_due}")
    db.mark_sent(conn, reminder_id)


async def handle_user_input(update: Update, context: ContextTypes.DEFAULT_TYPE):

    state = context.user_data.get("state", "menu")
    text = update.message.text

    if state == "list_menu":
        if text == "🔙Back":
            context.user_data["list_mode"] = None
            await start(update, context)
            return
        conn = context.application.bot_data["conn"]

        if text == "♻️Active":
            context.user_data["list_mode"] = "active"
            context.user_data["active_page"] = 0
            await update.message.reply_text("Active: pages ⬅️ ➡️", reply_markup=ACTIVE_KB)
            await show_active_page(update, context)
            return

        if text == "📄Archive":
            context.user_data["list_mode"] = "archive"
            context.user_data["archive_page"] = 0
            await update.message.reply_text("Archive: pages ⬅️ ➡️", reply_markup=ARCHIVE_KB)
            await show_archive_page(update, context)
            return

        if text in ("⬅️", "➡️"):
            mode = context.user_data.get("list_mode")
            if mode == "archive":
                page = context.user_data.get("archive_page", 0)
                if text == "➡️":
                    context.user_data["archive_page"] = page + 1
                else:
                    context.user_data["archive_page"] = max(0, page - 1)
                await show_archive_page(update, context)
                return
            if mode == "active":
                page = context.user_data.get("active_page", 0)
                context.user_data["active_page"] = page + \
                    1 if text == "➡️" else max(0, page - 1)
                await show_active_page(update, context)
                return

            await update.message.reply_text("Choose: Active / Archive / Back")
            return
    if state == "waiting_timer":
        if text in ("Menu", "Back", "🔙Back"):
            context.user_data["state"] = "menu"
            await start(update, context)
            return
        if text in ("Create another one"):
            context.user_data["state"] = "waiting_timer"
            await update.message.reply_text(
                "Enter timer and text (examples: 10m text / 2h text / 1h30m text)\n"
                "Press Menu to exit.",)
            return
        parsed = parse_timer(text)
        if not parsed:
            await update.message.reply_text("Incorrect format. Example: 10m text / 2h text / 1h30m text", reply_markup=MENU_KB)
            return

        delay, reminder_text = parsed
        now_utc = datetime.now(timezone.utc)
        dt_utc = now_utc + timedelta(seconds=delay)

        conn = context.application.bot_data["conn"]
        reminder_id = db.add_reminder(
            conn=conn,
            chat_id=update.message.chat_id,
            text=reminder_text,
            due_at=dt_utc.isoformat(),
        )

        context.job_queue.run_once(
            send_reminder,
            when=delay,
            data={"reminder_id": reminder_id},
            name=f"reminder:{reminder_id}",

        )

        dt_local = dt_utc.astimezone(LOCAL_TZ)
        nice_due = dt_local.strftime("%d.%m.%Y %H:%M:%S")

        await update.message.reply_text(
            f"Timer is set up. Reminder №{reminder_id}\nTime: {nice_due}",
            reply_markup=AFTER_KB
        )
        return

    if state == "waiting_datetime":
        if text in ("Menu", "Back", "🔙Back"):
            context.user_data["state"] = "menu"
            await start(update, context)
            return
        if text in ("Create another one"):
            context.user_data["state"] = "waiting_datetime"
            await update.message.reply_text("Enter date, format: \n"
                                            "DD/MM/YY HH:MM Text")
            return

        conn = context.application.bot_data["conn"]
        now_utc = datetime.now(timezone.utc)

        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        if not lines:
            await update.message.reply_text(
                "Incorrect format.\nExamples:\n"
                "10m text\n2h text\n1h30m text\n\n"
                "Press Menu to exit.",
                reply_markup=MENU_KB,
            )
            return

        created = []
        bad = []
        past = []

        for line in lines:
            parsed = parse_datetime_reminder(line)
            if not parsed:
                bad.append(line)
                continue

            dt_naive, reminder_text = parsed

            dt_local = dt_naive.replace(tzinfo=LOCAL_TZ)
            dt_utc = dt_local.astimezone(timezone.utc)
            delay = (dt_utc - now_utc).total_seconds()

            if delay <= 0:
                past.append(
                    f"{dt_local.strftime('%d.%m.%Y %H:%M:%S')}")
                continue
            if not parsed:
                bad.append(line)
                continue

            reminder_id = db.add_reminder(
                conn=conn,
                chat_id=update.message.chat_id,
                text=reminder_text,
                due_at=dt_utc.isoformat(),
            )

            context.job_queue.run_once(
                send_reminder,
                when=delay,
                data={"reminder_id": reminder_id},
                name=f"reminder:{reminder_id}",

            )

            created.append((reminder_id, dt_local))
        if created:
            lines_out = ["Created reminders:"]
            for rid, dtloc in created:
                lines_out.append(
                    f"#{rid} at {dtloc.strftime('%d.%m.%Y %H:%M')}")
            await update.message.reply_text("\n".join(lines_out), reply_markup=AFTER_KB)

        if bad:
            await update.message.reply_text(
                "Incorrect format. Try again."
                "Incorrect lines:\n"
                + "\n".join(bad)
                + "\nPress Menu to exit.",
                reply_markup=MENU_KB
            )

        if past:
            await update.message.reply_text("Try again. Past times skipped:\n" + "\n".join(past) + "\nPress Menu to exit.", reply_markup=MENU_KB)

        return

    if state == "editing":
        if text in ("Menu", "Back", "🔙Back"):
            context.user_data["state"] = "menu"
            context.user_data.pop("edit_id", None)
            await start(update, context)
            return

        reminder_id = context.user_data.get("edit_id")
        if not reminder_id:
            context.user_data["state"] = "menu"
            await start(update, context)
            return

        conn = context.application.bot_data["conn"]
        chat_id = update.message.chat_id
        now_utc = datetime.now(timezone.utc)

        # timer?
        parsed_timer = parse_timer(text)
        if parsed_timer:
            delay, new_text = parsed_timer
            new_due_utc = now_utc + timedelta(seconds=delay)
            new_due_local = new_due_utc.astimezone(LOCAL_TZ)

        else:
            # datetime?
            parsed_dt = parse_datetime_reminder(text)
            if not parsed_dt:
                await update.message.reply_text("Incorrect format. Try again.", reply_markup=MENU_KB)
                return

            dt_naive, new_text = parsed_dt
            dt_local = dt_naive.replace(tzinfo=LOCAL_TZ)
            new_due_utc = dt_local.astimezone(timezone.utc)
            delay = (new_due_utc - now_utc).total_seconds()

            if delay <= 0:
                await update.message.reply_text("Time is in the past. Try again.", reply_markup=MENU_KB)
                return

            new_due_local = dt_local

        for j in context.job_queue.get_jobs_by_name(f"reminder:{reminder_id}"):
            j.schedule_removal()

        ok = db.update_reminder(
            conn,
            reminder_id,
            chat_id,
            text=new_text,
            due_at=new_due_utc.isoformat(),
        )
        if not ok:
            await update.message.reply_text("Not found / not active.", reply_markup=MENU_KB)
            return

        context.job_queue.run_once(
            send_reminder,
            when=delay,
            data={"reminder_id": reminder_id},
            name=f"reminder:{reminder_id}",
        )

        context.user_data["state"] = "menu"
        context.user_data.pop("edit_id", None)

        await update.message.reply_text(
            f"Updated #{reminder_id}\nTime: {new_due_local.strftime('%d.%m.%Y %H:%M:%S')}\nText: {new_text}",
            reply_markup=MENU_KB,
        )
        return
    if text == "Create reminder":
        context.user_data["state"] = "create_menu"
        back_keyboard = [["Back"]]
        back_markup = ReplyKeyboardMarkup(
            keyboard=back_keyboard,
            resize_keyboard=True,
            one_time_keyboard=False,
            is_persistent=True,
        )

        inline_keyboard = [
            [InlineKeyboardButton("⏱ Timer (After N seconds)",
                                  callback_data="create_timer")],
            [InlineKeyboardButton(
                "📅 Date and time", callback_data="create_datetime")],
        ]
        inline_markup = InlineKeyboardMarkup(inline_keyboard)

        await update.message.reply_text("Choose creation type", reply_markup=inline_markup,)
        await update.message.reply_text('Press "Back" to leave', reply_markup=back_markup)
    elif text == "Back":
        await start(update, context)
    elif text == "Menu":
        await start(update, context)

    elif text == "List of reminders":
        context.user_data["state"] = "list_menu"
        context.user_data["list_mode"] = None
        await update.message.reply_text(
            "Choose an option",
            reply_markup=LIST_MENU_KB,
        )
        return

    elif text == "Help":
        await update.message.reply_text("!discord: millreat\n!tg: millreat")
    else:
        back_keyboard = [["Menu"]]
        back_markup = ReplyKeyboardMarkup(
            keyboard=back_keyboard,
            resize_keyboard=True,
            one_time_keyboard=False,
            is_persistent=True,
        )
        await update.message.reply_text("Use buttons", reply_markup=back_markup)


ACTIVE_LIMIT = 10


async def show_active_page(update: Update, context: ContextTypes.DEFAULT_TYPE):
    conn = context.application.bot_data["conn"]
    chat_id = update.message.chat_id

    page = context.user_data.get("active_page", 0)
    offset = page * ACTIVE_LIMIT

    rows = db.list_active_reminders(
        conn, chat_id, limit=ACTIVE_LIMIT, offset=offset)

    if not rows:
        await update.message.reply_text("There are no active reminders" if page == 0 else "it is the last page")
        return

    for r in rows:
        reminder_id = r["id"]
        kb = InlineKeyboardMarkup([
            [
                InlineKeyboardButton(
                    "❌ Delete", callback_data=f"del:{reminder_id}"),
                InlineKeyboardButton(
                    "⚪️ Change", callback_data=f"chg:{reminder_id}"),
            ]
        ])

        due_utc = datetime.fromisoformat(r["due_at"])
        due_local = due_utc.astimezone(LOCAL_TZ)
        nice_due = due_local.strftime("%d.%m.%Y\t%H:%M")
        await update.message.reply_text(f"Reminder: {r['text']} \nTime: {nice_due}", reply_markup=kb)

ARCHIVE_LIMIT = 30


async def show_archive_page(update: Update, context: ContextTypes.DEFAULT_TYPE):
    conn = context.application.bot_data["conn"]
    chat_id = update.message.chat_id

    page = context.user_data.get("archive_page", 0)
    offset = page * ARCHIVE_LIMIT

    rows = db.list_archive_reminders(
        conn, chat_id, limit=ARCHIVE_LIMIT, offset=offset)

    if not rows:
        await update.message.reply_text("Arhive is empty" if page == 0 else "It is the last page")
        return

    lines = [f"📄 Archive — page {page + 1}", ""]
    for r in rows:
        due_utc = datetime.fromisoformat(r["due_at"])
        due_local = due_utc.astimezone(LOCAL_TZ)
        nice_due = due_local.strftime("%d.%m.%Y %H:%M")
        lines.append(
            f"#{r['id']} | {nice_due} | status: {r['status']} | {r['text']}")

    await update.message.reply_text("\n".join(lines))


async def inline_delete_change(update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data

    if data.startswith("del:"):
        reminder_id = int(data.split(":")[1])
        kb = InlineKeyboardMarkup([[
            InlineKeyboardButton(
                "✅ Yes", callback_data=f"del_yes:{reminder_id}"),
            InlineKeyboardButton(
                "❌ No", callback_data=f"del_no:{reminder_id}"),
        ]])
        await query.edit_message_reply_markup(reply_markup=kb)
        return

    if data.startswith("del_no:"):
        await query.edit_message_reply_markup(reply_markup=None)
        await query.message.reply_text("Cancelled.")
        return

    if data.startswith("del_yes:"):
        reminder_id = int(data.split(":")[1])

        for j in context.job_queue.get_jobs_by_name(f"reminder:{reminder_id}"):
            j.schedule_removal()

        conn = context.application.bot_data["conn"]
        chat_id = query.message.chat.id
        ok = db.delete_reminder(conn, reminder_id, chat_id)

        await query.edit_message_text(
            f"Deleted #{reminder_id}" if ok else "Not found / not active."
        )
        return

    if data.startswith("chg:"):
        reminder_id = int(data.split(":")[1])

        context.user_data["state"] = "editing"
        context.user_data["edit_id"] = reminder_id

        await query.message.reply_text(
            f"Editing #{reminder_id}\n"
            "Send new date/time or timer + text:\n"
            "DD/MM/YY HH:MM Text\n"
            "or: 10m Text / 2h Text / 1h30m Text\n"
            "Menu to cancel.",
            reply_markup=MENU_KB,
        )
        return


async def on_create_choice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if context.user_data.get("state") != "create_menu":
        back_keyboard = [["Menu"]]
        back_markup = ReplyKeyboardMarkup(
            keyboard=back_keyboard,
            resize_keyboard=True,
            one_time_keyboard=False,
            is_persistent=True,
        )
        await query.message.reply_text("First open menu using buttons",
                                       reply_markup=back_markup
                                       )
        return
    if query.data == "create_timer":
        context.user_data["state"] = "waiting_timer"
        await query.message.reply_text(
            "Enter timer and text (examples: 10m text / 2h text / 1h30m text)\n"
            "Press Menu to exit.",
            reply_markup=MENU_KB,
        )
        return

    elif query.data == "create_datetime":
        context.user_data["state"] = "waiting_datetime"
        await query.message.reply_text("Enter date, format: \n"
                                       "DD/MM/YY HH:MM Text")


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    import traceback
    traceback.print_exception(context.error)


def main():
    load_dotenv()
    token = os.getenv("BOT_TOKEN")

    app = Application.builder().token(token).build()
    conn = db.connect()
    db.init_db(conn)
    db.mark_overdue_as_sent(conn)
    app.add_handler(CallbackQueryHandler(
        inline_delete_change, pattern=r"^(del|del_yes|del_no|chg):\d+$"))

    app.bot_data["conn"] = conn
    if not token:
        raise RuntimeError("BOT_TOKEN not found. Check your .env file")

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(
        on_create_choice, pattern=r"^create_"))
    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, handle_user_input
                       )
    )
    app.add_error_handler(error_handler)
    app.run_polling()


if __name__ == "__main__":
    main()
