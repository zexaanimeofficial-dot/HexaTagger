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

# Render Environment Variable se Bot Token fetch karein
BOT_TOKEN = os.environ.get("BOT_TOKEN")

# ------------------- FLASK WEB SERVER (Render/UptimeRobot Ke Liye) -------------------
app = Flask(__name__)

@app.route('/')
def home():
    return "Tagger Bot Alive hai aur 24/7 chal raha hai!", 200

def run_flask():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)

# ------------------- TELEGRAM TAGGER BOT LOGIC -------------------
async def tag_members(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Command send karne wale user ke message ka reply deke members ko tag karta hai."""
    chat = update.effective_chat
    message = update.effective_message

    if not message:
        return

    # Check karein ki command group ya supergroup me aayi hai
    if chat.type not in ["group", "supergroup"]:
        await message.reply_text("Ye command sirf groups me kaam karti hai.")
        return

    try:
        # Chat admins/members extract karein
        admins = await chat.get_administrators()
        mentions = []
        
        for admin in admins:
            user = admin.user
            # Bot users ko ignore karein
            if not user.is_bot:
                display_name = user.first_name
                # Inline mention syntax (Bina username walon ko bhi tag karta hai)
                mentions.append(f"[{display_name}](tg://user?id={user.id})")

        if not mentions:
            await message.reply_text("Tag karne ke liye koi users nahi mile.")
            return

        tag_text = "📢 **Attention Everyone!**\n\n" + " ".join(mentions)

        # Message sender ko reply karke sabhi ko tag karein
        await message.reply_text(
            text=tag_text,
            parse_mode="Markdown",
            reply_to_message_id=message.message_id
        )

    except Exception as e:
        logging.error(f"Error while tagging members: {e}")
        await message.reply_text("Members ko tag nahi kar paya. Make sure ki bot group me Admin hai!")

def run_bot():
    if not BOT_TOKEN:
        raise ValueError("BOT_TOKEN missing hai! Render Environment Variables check karein.")

    application = ApplicationBuilder().token(BOT_TOKEN).build()

    # 1. '/tag' aur '/all' slash commands register karein
    application.add_handler(CommandHandler(["tag", "all"], tag_members))

    # 2. '@all' text message command register karein
    application.add_handler(MessageHandler(filters.Regex(r'(?i)^@all(\s+|$)'), tag_members))

    print("Telegram Tagger Bot chalu ho gaya hai...")
    application.run_polling(drop_pending_updates=True)

# ------------------- MAIN EXECUTION ENTRYPOINT -------------------
if __name__ == "__main__":
    # Flask server ko daemon thread me start karein taaki UptimeRobot/Render ko HTTP response milta rahe
    server_thread = Thread(target=run_flask, daemon=True)
    server_thread.start()

    # Telegram Bot ko start karein
    run_bot()
