import asyncio
import html
import logging
import os
import re
from collections import defaultdict

from dotenv import load_dotenv

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import ChatMemberUpdated, Message

from profile import (
    BOT_NAME,
    DESCRIPTION,
    TAGS_PER_MESSAGE,
    BATCH_DELAY,
    HEADER,
    DIVIDER,
    FOOTER,
    WALL,
)


load_dotenv()

TOKEN = os.getenv("BOT_TOKEN")

if not TOKEN:
    raise RuntimeError(
        "BOT_TOKEN missing. Put BOT_TOKEN=your_token in .env"
    )


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)


bot = Bot(TOKEN)
dp = Dispatcher()


# chat_id -> {user_id: user_information}
members = defaultdict(dict)


# --------------------------------------------------
# MEMBER TRACKING
# --------------------------------------------------

def save_user(chat_id, user):
    if not user:
        return

    # Ignore bots completely.
    if user.is_bot:
        return

    members[chat_id][user.id] = {
        "id": user.id,
        "name": user.first_name or "Member",
        "username": user.username,
    }


def remove_user(chat_id, user_id):
    members[chat_id].pop(user_id, None)


# --------------------------------------------------
# CLICKABLE TELEGRAM MENTION
# --------------------------------------------------

def mention(user):
    name = html.escape(
        user["name"].strip() or "Member"
    )

    return (
        f'<a href="tg://user?id={user["id"]}">'
        f'{name}'
        f'</a>'
    )


# --------------------------------------------------
# SPLIT INTO 20-MEMBER BATCHES
# --------------------------------------------------

def make_batches(items):
    return [
        items[i:i + TAGS_PER_MESSAGE]
        for i in range(
            0,
            len(items),
            TAGS_PER_MESSAGE,
        )
    ]


# --------------------------------------------------
# BUILD STYLISH TAG MESSAGE
# --------------------------------------------------

def build_tag_message(
    batch,
    batch_number,
    total_batches,
):
    lines = [
        HEADER,
        f"{WALL} 📢 <b>MEMBER TAG</b> • "
        f"{batch_number:02d}/{total_batches:02d}",
        DIVIDER,
    ]

    for user in batch:
        lines.append(
            f"{WALL} {mention(user)}"
        )

    lines.extend(
        [
            FOOTER,
        ]
    )

    return "\n".join(lines)


# --------------------------------------------------
# TAG EVERY KNOWN HUMAN MEMBER
# --------------------------------------------------

async def tag_everyone(message: Message):

    if message.chat.type not in {
        "group",
        "supergroup",
    }:
        await message.answer(
            "⚠️ This command only works inside groups."
        )
        return

    # Make sure command sender is tracked.
    save_user(
        message.chat.id,
        message.from_user,
    )

    user_list = list(
        members[message.chat.id].values()
    )

    # Safety: never tag bots.
    user_list = [
        user
        for user in user_list
        if user["id"] != (await bot.get_me()).id
    ]

    if not user_list:
        await message.answer(
            "⚠️ <b>No members are available to tag yet.</b>\n\n"
            "The bot needs to receive member activity "
            "before it can create its tag list.",
            parse_mode="HTML",
        )
        return

    batches = make_batches(user_list)

    total = len(batches)

    for number, batch in enumerate(
        batches,
        start=1,
    ):

        text = build_tag_message(
            batch,
            number,
            total,
        )

                try:

            if number == 1:
                if message.reply_to_message:
                    # If command is a reply, reply to the original message.
                    await message.reply_to_message.reply(
                        text,
                        parse_mode="HTML",
                        disable_web_page_preview=True,
                    )
                else:
                    # If command is not a reply, reply to the command itself.
                    await message.reply(
                        text,
                        parse_mode="HTML",
                        disable_web_page_preview=True,
                    )

            else:
                # Additional batches are sent normally.
                await message.answer(
                    text,
                    parse_mode="HTML",
                    disable_web_page_preview=True,
                )

        except Exception as error:

            logging.warning(
                "Could not send tag batch %s: %s",
                number,
                error,
            )

        if number < total:
            await asyncio.sleep(
                BATCH_DELAY
            )


# --------------------------------------------------
# START
# --------------------------------------------------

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
        f"│ Reply to a message with any tag\n"
        f"│ command to tag while replying.\n"
        f"│\n"
        f"╰────────────────────╯",
        parse_mode="HTML",
    )


# --------------------------------------------------
# HELP
# --------------------------------------------------

@dp.message(Command("help"))
async def help_command(message: Message):

    await message.answer(
        "╭─「 <b>𝗡𝗘𝗫𝗔 𝗧𝗔𝗚𝗚𝗘𝗥</b> 」─╮\n"
        "│\n"
        "│ 📢 <b>/tag</b> — Tag members\n"
        "│ 📢 <b>/all</b> — Tag members\n"
        "│ 📢 <b>@all</b> — Tag members\n"
        "│\n"
        "│ ↩️ Reply to any message with\n"
        "│ /tag or /all to tag in reply.\n"
        "│\n"
        "│ 👤 Humans only\n"
        "│ 🤖 Bots are automatically skipped\n"
        "│ 📦 20 members per message\n"
        "│\n"
        "╰────────────────────╯",
        parse_mode="HTML",
    )


# --------------------------------------------------
# /TAG
# --------------------------------------------------

@dp.message(Command("tag"))
async def tag_command(message: Message):

    await tag_everyone(message)


# --------------------------------------------------
# /ALL
# --------------------------------------------------

@dp.message(Command("all"))
async def all_command(message: Message):

    await tag_everyone(message)


# --------------------------------------------------
# @ALL
# --------------------------------------------------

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


# --------------------------------------------------
# TRACK NORMAL GROUP MESSAGES
# --------------------------------------------------

@dp.message(
    F.chat.type.in_({
        "group",
        "supergroup",
    })
)
async def track_group_user(message: Message):

    save_user(
        message.chat.id,
        message.from_user,
    )

    # Also track people who join through this message.
    if message.new_chat_members:

        for user in message.new_chat_members:

            save_user(
                message.chat.id,
                user,
            )


# --------------------------------------------------
# TRACK JOIN / LEAVE / KICK EVENTS
# --------------------------------------------------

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


# --------------------------------------------------
# RUN
# --------------------------------------------------

async def main():

    logging.info(
        "%s is starting...",
        BOT_NAME,
    )

    await dp.start_polling(
        bot,
        allowed_updates=dp.resolve_used_update_types(),
    )


if __name__ == "__main__":

    try:
        asyncio.run(main())

    except KeyboardInterrupt:

        logging.info(
            "Bot stopped."
        )