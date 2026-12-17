
import os
import sqlite3
import logging

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup
)
from telegram.error import TelegramError
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes
)

BOT_TOKEN = os.getenv("9215178326:AAFHxA_sN2SKCtoV1llkP9Vcb3_e08sVWrs")
ADMIN_ID = int(os.getenv("9278865521", "0"))
DB_NAME = "@DARK_KING6T9"

logging.basicConfig(level=logging.INFO)


def db():
    return sqlite3.connect(DB_NAME)


def setup_database():
    with db() as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                referrer_id INTEGER,
                completed INTEGER DEFAULT 0,
                referrals INTEGER DEFAULT 0
            )
        """)
        con.execute("""
            CREATE TABLE IF NOT EXISTS channels (
                username TEXT PRIMARY KEY
            )
        """)
        con.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                name TEXT PRIMARY KEY,
                value TEXT
            )
        """)
        con.execute("""
            INSERT OR IGNORE INTO settings
            VALUES ('target', '100')
        """)


def get_channels():
    with db() as con:
        return con.execute(
            "SELECT username FROM channels"
        ).fetchall()


def is_admin(user_id):
    return user_id == ADMIN_ID


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    referrer = None

    if context.args:
        try:
            referrer = int(context.args[0].replace("ref_", ""))
            if referrer == user.id:
                referrer = None
        except ValueError:
            referrer = None

    with db() as con:
        con.execute(
            "INSERT OR IGNORE INTO users (user_id, referrer_id) VALUES (?, ?)",
            (user.id, referrer)
        )

    await show_missions(update, context)


async def show_missions(update, context):
    channels = get_channels()

    keyboard = []

    for (username,) in channels:
        keyboard.append([
            InlineKeyboardButton(
                f"Join {username}",
                url=f"https://t.me/{username}"
            )
        ])

    keyboard.append([
        InlineKeyboardButton(
            "✅ VERIFY ALL",
            callback_data="verify"
        )
    ])

    text = (
        "👑 DARK AUTO REFERRAL MANAGER\n\n"
        "📢 Join all required channels.\n"
        "Then press VERIFY ALL."
    )

    markup = InlineKeyboardMarkup(keyboard)

    if update.callback_query:
        await update.callback_query.message.reply_text(
            text, reply_markup=markup
        )
    else:
        await update.message.reply_text(
            text, reply_markup=markup
        )


async def verify(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    channels = get_channels()
    bot_id = context.bot.id

    missing = []

    for (username,) in channels:
        try:
            member = await context.bot.get_chat_member(
                chat_id=f"@{username}",
                user_id=user_id
            )

            joined = (
                member.status in ("member", "administrator", "creator")
                or (
                    member.status == "restricted"
                    and member.is_member
                )
            )

            if not joined:
                missing.append(username)

        except TelegramError:
            await query.message.reply_text(
                f"⚠️ Cannot verify @{username}.\n"
                "Please contact the admin."
            )
            return

    if missing:
        await query.message.reply_text(
            "❌ You have not joined all channels:\n"
            + "\n".join(f"@{c}" for c in missing)
        )
        return

    with db() as con:
        row = con.execute(
            "SELECT referrer_id, completed FROM users WHERE user_id=?",
            (user_id,)
        ).fetchone()

        if not row:
            return

        referrer_id, completed = row

        if not completed:
            con.execute(
                "UPDATE users SET completed=1 WHERE user_id=?",
                (user_id,)
            )

            if referrer_id and referrer_id != user_id:
                con.execute(
                    "UPDATE users SET referrals=referrals+1 WHERE user_id=?",
                    (referrer_id,)
                )

    await query.message.reply_text(
        "✅ All missions verified!\n"
        "🎉 Your referral registration is complete."
    )


async def refer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    me = await context.bot.get_me()

    link = f"https://t.me/{me.username}?start=ref_{update.effective_user.id}"

    await update.message.reply_text(
        f"🔗 YOUR REFERRAL LINK\n\n{link}\n\n"
        "Share this link with real users."
    )


async def addchannel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return

    if not context.args:
        await update.message.reply_text(
            "Usage: /addchannel @channelusername"
        )
        return

    username = context.args[0].replace("@", "").strip()

    try:
        chat = await context.bot.get_chat(f"@{username}")
        bot_member = await context.bot.get_chat_member(
            chat.id, context.bot.id
        )

        if bot_member.status not in ("administrator", "creator"):
            await update.message.reply_text(
                "❌ Make the bot an admin of this channel first."
            )
            return

        with db() as con:
            con.execute(
                "INSERT OR IGNORE INTO channels VALUES (?)",
                (username,)
            )

        await update.message.reply_text(
            f"✅ Channel added: @{username}"
        )

    except TelegramError:
        await update.message.reply_text(
            "❌ Channel not found or bot has no access."
        )


async def removechannel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return

    if not context.args:
        await update.message.reply_text(
            "Usage: /removechannel @channelusername"
        )
        return

    username = context.args[0].replace("@", "").strip()

    with db() as con:
        con.execute(
            "DELETE FROM channels WHERE username=?",
            (username,)
        )

    await update.message.reply_text(
        f"✅ Removed @{username}"
    )


async def settarget(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return

    if not context.args:
        await update.message.reply_text(
            "Usage: /settarget 100"
        )
        return

    try:
        target = int(context.args[0])
        if target < 1:
            raise ValueError

        with db() as con:
            con.execute(
                "UPDATE settings SET value=? WHERE name='target'",
                (str(target),)
            )

        await update.message.reply_text(
            f"🎯 Referral target set to {target}"
        )

    except ValueError:
        await update.message.reply_text(
            "Enter a valid positive number."
        )


async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id

    with db() as con:
        row = con.execute(
            "SELECT referrals FROM users WHERE user_id=?",
            (user_id,)
        ).fetchone()

        target_row = con.execute(
            "SELECT value FROM settings WHERE name='target'"
        ).fetchone()

    referrals = row[0] if row else 0
    target = int(target_row[0]) if target_row else 100

    progress = min(referrals / target * 100, 100)

    await update.message.reply_text(
        "📊 REFERRAL STATISTICS\n\n"
        f"🎯 Target: {target}\n"
        f"✅ Completed: {referrals}\n"
        f"📈 Progress: {progress:.1f}%"
    )


async def admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return

    channels = get_channels()

    channel_list = (
        "\n".join(f"• @{c[0]}" for c in channels)
        if channels else "No channels added"
    )

    await update.message.reply_text(
        "👑 ADMIN PANEL\n\n"
        "/addchannel @username\n"
        "/removechannel @username\n"
        "/settarget 100\n"
        "/stats\n\n"
        "📢 CHANNELS:\n" + channel_list
    )


def main():
    if not BOT_TOKEN or not ADMIN_ID:
        raise RuntimeError(
            "Set BOT_TOKEN and ADMIN_ID in hosting environment."
        )

    setup_database()

    app = ApplicationBuilder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("refer", refer))
    app.add_handler(CommandHandler("stats", stats))
    app.add_handler(CommandHandler("admin", admin))
    app.add_handler(CommandHandler("addchannel", addchannel))
    app.add_handler(CommandHandler("removechannel", removechannel))
    app.add_handler(CommandHandler("settarget", settarget))

    app.add_handler(
        CallbackQueryHandler(verify, pattern="^verify$")
    )

    print("DARK AUTO REFERRAL MANAGER IS RUNNING")

    app.run_polling()


if __name__ == "__main__":
    main()

