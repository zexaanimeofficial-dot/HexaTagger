import os
import asyncio
import logging
from threading import Thread
from flask import Flask
from telegram import Update
from telegram.ext import (
    ApplicationBuilder, 
    CommandHandler, 
    MessageHandler, 
    filters, 
    ContextTypes
)

# Enable logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)

# Read token from environment variable on Render
BOT_TOKEN = os.environ.get("BOT_TOKEN")

# ------------------- FLASK WEB SERVER -------------------
app = Flask(__name__)

@app.route('/')
def home():
    return "Bot is alive and running!"

def run_flask():
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port)

# ------------------- TELEGRAM BOT LOGIC -------------------
async def tag_members(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat
    message = update.effective_message

    # Ensure command is run inside a group or supergroup
    if chat.type not in ["group", "supergroup"]:
        await message.reply_text("This command can only be used in groups.")
        return

    try:
        admins = await chat.get_administrators()
        mentions = []
        for admin in admins:
            user = admin.user
            if not user.is_bot:
                display_name = user.first_name
                mentions.append(f"[{display_name}](tg://user?id={user.id})")

        if not mentions:
            await message.reply_text("No users found to tag.")
            return

        tag_text = "📢 **Attention Everyone!**\n\n" + " ".join(mentions)

        await message.reply_text(
            text=tag_text,
            parse_mode="Markdown",
            reply_to_message_id=message.message_id
        )
    except Exception as e:
        logging.error(f"Error executing tag command: {e}")
        await message.reply_text("Failed to tag members. Make sure I am an Admin.")

def run_bot():
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    
    application = ApplicationBuilder().token(BOT_TOKEN).build()

    # 1. Handles /tag and /all slash commands
    application.add_handler(CommandHandler(["tag", "all"], tag_members))
    
    # 2. Handles text matching "@all" strictly
    application.add_handler(MessageHandler(filters.Regex(r'^@all(\s+|$)'), tag_members))
    
    application.run_polling(drop_pending_updates=True)

# ------------------- MAIN ENTRYPOINT -------------------
if __name__ == "__main__":
    # Start Flask server in background thread for Render & UptimeRobot
    server_thread = Thread(target=run_flask)
    server_thread.daemon = True
    server_thread.start()

    # Start Telegram Bot polling
    run_bot()
