import os
import logging
import sqlite3
import re
from dotenv import load_dotenv
from telegram import Update, ReplyKeyboardMarkup, KeyboardButton, Bot
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    filters,
    ContextTypes,
)

# Load environment variables from .env file
load_dotenv()

# Enable logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)

# --- Configuration (Read from .env) ---
BOT_TOKEN = os.getenv("BOT_TOKEN")
TARGET_GROUP_CHAT_ID = int(os.getenv("TARGET_GROUP_CHAT_ID")) # It must be an integer

# --- Database functions (from Phase 2) ---
DATABASE_FILE = "users.db"

def init_db():
    conn = sqlite3.connect(DATABASE_FILE)
    cursor = conn.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            full_phone_number TEXT,
            masked_phone_number TEXT,
            registration_time TEXT
        );
    """
    )
    conn.commit()
    conn.close()
    logger.info("Database initialized successfully.")

def insert_user(user_id, full_number, masked_number):
    conn = sqlite3.connect(DATABASE_FILE)
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT INTO users (user_id, full_phone_number, masked_phone_number, registration_time) VALUES (?, ?, ?, datetime('now'))",
            (user_id, full_number, masked_number),
        )
        conn.commit()
        logger.info(f"User {user_id} added to the database.")
        return True
    except sqlite3.IntegrityError:
        logger.warning(f"User {user_id} already exists in the database.")
        return False
    finally:
        conn.close()

# --- New Bot Handlers ---

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    logger.info(f"Received /start from user {user.id}")

    keyboard = [[KeyboardButton("Share My Phone Number", request_contact=True)]]
    reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True, one_time_keyboard=True)
    
    await update.message.reply_html(
        f"Hello {user.mention_html()}! Please tap the button below to share your phone number.",
        reply_markup=reply_markup,
    )

async def handle_contact(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    contact = update.message.contact
    user_id = contact.user_id
    full_phone_number = contact.phone_number
    
    logger.info(f"Received contact from user {user_id} with number {full_phone_number}")

    if user_id != update.effective_user.id:
        await update.message.reply_text("This is not your contact. Please share your own contact.")
        return

    masked_number = re.sub(r'(.{2})$', 'XX', full_phone_number)
    
    if insert_user(user_id, full_phone_number, masked_number):
        await update.message.reply_text("Thank you! Your number has been registered.")
        
        await post_to_group(context, user_id, masked_number)
    else:
        await update.message.reply_text("You have already registered your phone number.")
        logger.warning(f"Registration attempt by user {user_id} failed, user already exists.")


async def post_to_group(context: ContextTypes.DEFAULT_TYPE, user_id: int, masked_number: str):
    try:
        message_text = f"New user {user_id} registered with masked number: {masked_number}"
        await context.bot.send_message(
            chat_id=TARGET_GROUP_CHAT_ID,
            text=message_text,
        )
        logger.info(f"Posted masked number to group: {masked_number}")
    except Exception as e:
        logger.error(f"Failed to post to group {TARGET_GROUP_CHAT_ID}: {e}")

def main() -> None:
    # Check if a token is available
    if not BOT_TOKEN:
        logger.error("BOT_TOKEN not found. Please set it in your .env file.")
        return
        
    init_db()
    
    application = Application.builder().token(BOT_TOKEN).build()

    application.add_handler(CommandHandler("start", start))
    application.add_handler(MessageHandler(filters.CONTACT, handle_contact))

    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()