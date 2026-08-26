import asyncio
import html
import logging
import os
import re
from collections import defaultdict

from aiohttp import web
from dotenv import load_dotenv

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import ChatMemberUpdated, Message

from config import (
    BOT_NAME,
    DESCRIPTION,
    TAGS_PER_MESSAGE,
    BATCH_DELAY,
    HEADER,
    DIVIDER,
    FOOTER,
    WALL,
)


# ==================================================
# CONFIGURATION
# ==================================================

load_dotenv()

TOKEN = os.getenv("BOT_TOKEN")
PORT = int(os.getenv("PORT", "10000"))

if not TOKEN:
    raise RuntimeError(
        "BOT_TOKEN is missing. Add it in Render Environment Variables."
    )


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)


bot = Bot(TOKEN)
dp = Dispatcher()


# ==================================================
# IN-MEMORY MEMBER STORAGE
# ==================================================

# chat_id -> {user_id: user_data}
members = defaultdict(dict)


# ==================================================
# MEMBER MANAGEMENT
# ==================================================

def save_user(chat_id, user):
    """Save genuine human users only."""

    if not user:
        return

    # Never store bots.
    if user.is_bot:
        return

    members[chat_id][user.id] = {
        "id": user.id,
        "name": user.first_name or "Member",
        "username": user.username,
    }


def remove_user(chat_id, user_id):
    """Remove a member who left or was kicked."""

    members[chat_id].pop(user_id, None)


# ==================================================
# TELEGRAM CLICKABLE MENTION
# ==================================================

def mention(user):
    name = html.escape(
        user["name"].strip() or "Member"
    )

    return (
        f'<a href="tg://user?id={user["id"]}">'
        f'{name}'
        f'</a>'
    )


# ==================================================
# CREATE 20-MEMBER BATCHES
# ==================================================

def make_batches(items):
    return [
        items[i:i + TAGS_PER_MESSAGE]
        for i in range(
            0,
            len(items),
            TAGS_PER_MESSAGE,
        )
    ]


# ==================================================
# BUILD STYLISH TAG MESSAGE
# ==================================================

def build_tag_message(
    batch,
    batch_number,
    total_batches,
):
    lines = [
        HEADER,
        (
            f"{WALL} 📢 <b>MEMBER TAG</b> • "
            f"{batch_number:02d}/{total_batches:02d}"
        ),
        DIVIDER,
    ]

    for user in batch:
        lines.append(
            f"{WALL} {mention(user)}"
        )

    lines.append(FOOTER)

    return "\n".join(lines)


# ==================================================
# TAG EVERY KNOWN HUMAN MEMBER
# ==================================================

async def tag_everyone(message: Message):

    if message.chat.type not in {
        "group",
        "supergroup",
    }:
        await message.answer(
            "⚠️ <b>This command only works inside groups.</b>",
            parse_mode="HTML",
        )
        return

    # Save command sender.
    save_user(
        message.chat.id,
        message.from_user,
    )

    user_list = list(
        members[message.chat.id].values()
    )

    # Extra protection:
    # Never tag the bot itself.
    me = await bot.get_me()

    user_list = [
        user
        for user in user_list
        if user["id"] != me.id
    ]

    if not user_list:
        await message.answer(
            "⚠️ <b>No members are available to tag yet.</b>\n\n"
            "The bot needs to receive member activity "
            "before it can build its member list.",
            parse_mode="HTML",
        )
        return

    batches = make_batches(user_list)

    total_batches = len(batches)

    for number, batch in enumerate(
        batches,
        start=1,
    ):

        text = build_tag_message(
            batch,
            number,
            total_batches,
        )

        try:

            # ==================================================
            # REPLY BEHAVIOUR
            # ==================================================
            #
            # If the command itself is a reply:
            #   -> reply to the original message.
            #
            # If the command is NOT a reply:
            #   -> reply to the command message itself.
            #
            # This makes it obvious who triggered the tagging.
            # ==================================================

            if message.reply_to_message:

                await message.reply_to_message.reply(
                    text,
                    parse_mode="HTML",
                    disable_web_page_preview=True,
                )

            else:

                await message.reply(
                    text,
                    parse_mode="HTML",
                    disable_web_page_preview=True,
                )

        except Exception as error:

            logging.warning(
                "Failed to send batch %s: %s",
                number,
                error,
            )

        # Small delay between messages.
        if number < total_batches:
            await asyncio.sleep(
                BATCH_DELAY
            )


# ==================================================
# START COMMAND
# ==================================================

@dp.message(Command("start"))
async def start(message: Message):

    await message.answer(
        f"╭─「 <b>{BOT_NAME}</b> 」─╮\n"
        f"│\n"
        f"│ 🤖 {DESCRIPTION}\n"
        f"│\n"
        f"│ <b>Commands</b>\n"
        f"│ /tag\n"
        f"│ /all\n"
        f"│ @all\n"
        f"│\n"
        f"│ Reply to a message with a tag command\n"
        f"│ to make the tag appear as a reply.\n"
        f"│\n"
        f"╰────────────────────╯",
        parse_mode="HTML",
    )


# ==================================================
# HELP COMMAND
# ==================================================

@dp.message(Command("help"))
async def help_command(message: Message):

    await message.answer(
        "╭─「 <b>𝗛𝗘𝗫𝗔 𝗧𝗔𝗚𝗚𝗘𝗥</b> 」─╮\n"
        "│\n"
        "│ 📢 <b>/tag</b> — Tag members\n"
        "│ 📢 <b>/all</b> — Tag members\n"
        "│ 📢 <b>@all</b> — Tag members\n"
        "│\n"
        "│ ↩️ Reply to any message with\n"
        "│ /tag or /all to tag in reply.\n"
        "│\n"
        "│ 👤 Human users only\n"
        "│ 🤖 Bots are skipped\n"
        "│ 📦 20 members per message\n"
        "│\n"
        "╰────────────────────╯",
        parse_mode="HTML",
    )


# ==================================================
# /TAG
# ==================================================

@dp.message(Command("tag"))
async def tag_command(message: Message):

    await tag_everyone(message)


# ==================================================
# /ALL
# ==================================================

@dp.message(Command("all"))
async def all_command(message: Message):

    await tag_everyone(message)


# ==================================================
# @ALL
# ==================================================

@dp.message(
    F.chat.type.in_({
        "group",
        "supergroup",
    }),
    F.text.regexp(
        re.compile(
            r"^\s*@all\s*$",
            re.IGNORECASE,
        )
    ),
)
async def at_all_command(message: Message):

    await tag_everyone(message)


# ==================================================
# TRACK NORMAL GROUP MESSAGES
# ==================================================

@dp.message(
    F.chat.type.in_({
        "group",
        "supergroup",
    })
)
async def track_group_user(message: Message):

    # Track sender.
    save_user(
        message.chat.id,
        message.from_user,
    )

    # Track newly joined members.
    if message.new_chat_members:

        for user in message.new_chat_members:

            save_user(
                message.chat.id,
                user,
            )


# ==================================================
# TRACK JOIN / LEAVE / KICK EVENTS
# ==================================================

@dp.chat_member()
async def member_status_update(
    event: ChatMemberUpdated,
):

    user = event.new_chat_member.user

    status = event.new_chat_member.status

    if status in {
        "member",
        "administrator",
        "creator",
        "restricted",
    }:

        save_user(
            event.chat.id,
            user,
        )

    elif status in {
        "left",
        "kicked",
    }:

        remove_user(
            event.chat.id,
            user.id,
        )


# ==================================================
# HEALTH CHECK SERVER
# ==================================================

async def health(request):
    return web.Response(
        text="Nexa Tagger is online.",
        status=200,
    )


async def start_web_server():

    app = web.Application()

    app.router.add_get(
        "/",
        health,
    )

    app.router.add_get(
        "/health",
        health,
    )

    runner = web.AppRunner(app)

    await runner.setup()

    site = web.TCPSite(
        runner,
        "0.0.0.0",
        PORT,
    )

    await site.start()

    logging.info(
        "Health server running on port %s",
        PORT,
    )

    return runner


# ==================================================
# MAIN
# ==================================================

async def main():

    logging.info(
        "%s is starting...",
        BOT_NAME,
    )

    # Start Render health server.
    web_runner = await start_web_server()

    try:

        # Start Telegram polling.
        await dp.start_polling(
            bot,
            allowed_updates=dp.resolve_used_update_types(),
        )

    finally:

        await web_runner.cleanup()

        await bot.session.close()


# ==================================================
# RUN
# ==================================================

if __name__ == "__main__":

    try:
        asyncio.run(main())

    except KeyboardInterrupt:

        logging.info(
            "Bot stopped."
        )