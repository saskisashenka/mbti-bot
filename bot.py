import json
import logging
import urllib.parse
import os
import html
from dotenv import load_dotenv

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
)
from telegram.constants import ParseMode
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
    ConversationHandler,
)

import utils  # Pastikan utils.py ada dan berisi fungsi calculate_mbti

# Enable logging to console and file
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO,
    handlers=[
        logging.FileHandler("bot.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Load questions and results with validation
def validate_json(data, required_keys, file_name):
    """Validate JSON structure."""
    for item in data:
        for key in required_keys:
            if key not in item:
                logger.error(f"Key '{key}' tidak ditemukan di {file_name}.")
                raise KeyError(f"Key '{key}' tidak ditemukan di {file_name}.")

try:
    with open('questions.json', encoding='utf-8') as f:
        QUESTIONS = json.load(f)
    validate_json(QUESTIONS, ['question', 'dimension', 'direction'], 'questions.json')
except FileNotFoundError:
    logger.error("File questions.json tidak ditemukan.")
    raise
except (json.JSONDecodeError, KeyError) as e:
    logger.error(f"Format questions.json tidak valid: {e}")
    raise

try:
    with open('results.json', encoding='utf-8') as f:
        RESULTS = json.load(f)
except FileNotFoundError:
    logger.error("File results.json tidak ditemukan.")
    raise
except json.JSONDecodeError:
    logger.error("Format results.json tidak valid.")
    raise

# States for ConversationHandler
ASKING = 0

# Reply keyboard for answers
ANSWER_KEYBOARD = [['Setuju', 'Netral', 'Tidak Setuju']]
ANSWER_MARKUP = ReplyKeyboardMarkup(ANSWER_KEYBOARD, one_time_keyboard=True, resize_keyboard=True)

# User data keys
USER_ANSWERS = 'answers'
USER_Q_INDEX = 'q_index'

# Map user reply to score
SCORE_MAP = {
    'Setuju': 2,
    'Netral': 1,
    'Tidak Setuju': 0
}

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Start command handler, initialize user data and ask first question."""
    context.user_data[USER_ANSWERS] = []
    context.user_data[USER_Q_INDEX] = 0

    await update.message.reply_text(
        f"Selamat datang di Tes MBTI!\n"
        f"Anda akan menjawab {len(QUESTIONS)} pertanyaan.\n"
        f"Silakan jawab dengan memilih salah satu: Setuju, Netral, atau Tidak Setuju.\n\n"
        f"Ketik /cancel untuk membatalkan tes kapan saja.\n\n"
        f"Mari kita mulai!"
    )
    return await ask_question(update, context)

async def ask_question(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Tampilkan pertanyaan berikutnya berdasarkan indeks."""
    q_index = context.user_data.get(USER_Q_INDEX, 0)

    if q_index >= len(QUESTIONS):
        return await show_result(update, context)

    question = QUESTIONS[q_index]['question']
    await update.message.reply_text(
        f"Pertanyaan {q_index + 1} dari {len(QUESTIONS)}:\n{question}",
        reply_markup=ANSWER_MARKUP
    )
    return ASKING

async def handle_answer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Terima jawaban user, simpan, dan lanjut ke pertanyaan berikutnya."""
    user_reply = update.message.text
    if user_reply not in SCORE_MAP:
        await update.message.reply_text(
            "Mohon jawab dengan memilih salah satu: Setuju, Netral, atau Tidak Setuju.",
            reply_markup=ANSWER_MARKUP
        )
        return ASKING

    q_index = context.user_data.get(USER_Q_INDEX, 0)
    answer_score = SCORE_MAP[user_reply]
    question = QUESTIONS[q_index]

    try:
        # Simpan jawaban
        answers = context.user_data.get(USER_ANSWERS, [])
        answers.append({
            'dimension': question['dimension'],
            'direction': question['direction'],
            'score': answer_score
        })
        context.user_data[USER_ANSWERS] = answers

        # Update indeks pertanyaan
        context.user_data[USER_Q_INDEX] = q_index + 1

        # Tanyakan pertanyaan berikutnya atau tampilkan hasil
        if context.user_data[USER_Q_INDEX] >= len(QUESTIONS):
            return await show_result(update, context)
        else:
            return await ask_question(update, context)
    except Exception as e:
        logger.error(f"Error saat menyimpan jawaban: {e}")
        await update.message.reply_text("Terjadi kesalahan saat memproses jawaban. Silakan coba lagi.")
        return ASKING

def build_share_buttons(mbti_type: str, result_text: str) -> InlineKeyboardMarkup:
    """Buat tombol share hasil ke media sosial."""
    # Escape HTML untuk share ke platform lain
    plain_text = html.escape(result_text.replace('<b>', '').replace('</b>', ''))
    encoded_text = urllib.parse.quote(plain_text)

    buttons = [
        [
            InlineKeyboardButton("Bagikan ke WhatsApp", url=f"https://wa.me/?text={encoded_text}"),
            InlineKeyboardButton("Bagikan ke Twitter", url=f"https://twitter.com/intent/tweet?text={encoded_text}")
        ],
        [
            InlineKeyboardButton("Bagikan ke Facebook", url=f"https://www.facebook.com/sharer/sharer.php?u=&quote={encoded_text}"),
            InlineKeyboardButton("Bagikan ke Telegram", url=f"https://t.me/share/url?url=&text={encoded_text}")
        ]
    ]
    return InlineKeyboardMarkup(buttons)

async def show_result(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Hitung tipe MBTI dan tampilkan hasil lengkap dengan tombol share dan join group."""
    answers = context.user_data.get(USER_ANSWERS, [])
    if not answers:
        await update.message.reply_text("Data jawaban tidak ditemukan. Silakan mulai ulang dengan /start.")
        return ConversationHandler.END

    try:
        mbti_type = utils.calculate_mbti(answers)
    except Exception as e:
        logger.error(f"Error saat menghitung MBTI: {e}")
        await update.message.reply_text("Terjadi kesalahan saat menghitung hasil MBTI. Silakan coba lagi dengan /start.")
        return ConversationHandler.END

    result = RESULTS.get(mbti_type)
    if not result:
        text = f"Hasil MBTI Anda: <b>{mbti_type}</b>\n\nData hasil untuk tipe ini belum tersedia."
        logger.warning(f"Tipe MBTI {mbti_type} tidak ditemukan di results.json.")
    else:
        text = (
            f"<b>Hasil MBTI Anda: {mbti_type}</b>\n\n"
            f"<b>Deskripsi:</b>\n{result['description']}\n\n"
            f"<b>Kelebihan:</b>\n{result['strengths']}\n\n"
            f"<b>Kekurangan:</b>\n{result['weaknesses']}\n\n"
            f"<b>Karir:</b>\n{result['career']}\n\n"
            f"<b>Keuangan:</b>\n{result['finance']}\n\n"
            f"<b>Asmara:</b>\n{result['romance']}\n\n"
        )

    # Kirim hasil dengan tombol share
    share_markup = build_share_buttons(mbti_type, text)
    await update.message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=share_markup)

    # Kirim tombol join group Telegram
    join_group_markup = InlineKeyboardMarkup(
        [[InlineKeyboardButton("Join Group Insomnia Vibes", url="https://t.me/Insomnia_Vibes")]]
    )
    await update.message.reply_text(
        "Bergabunglah dengan komunitas kami untuk diskusi lebih lanjut:",
        reply_markup=join_group_markup
    )

    # Hapus data user untuk tes baru
    context.user_data.clear()
    return ConversationHandler.END

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Batalkan tes dan bersihkan data."""
    await update.message.reply_text(
        "Tes MBTI dibatalkan. Anda dapat memulai ulang kapan saja dengan /start.",
        reply_markup=ReplyKeyboardRemove()
    )
    context.user_data.clear()
    return ConversationHandler.END

async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Tangani error yang terjadi selama interaksi dengan bot."""
    logger.error(f"Update {update} menyebabkan error: {context.error}")
    if update:
        await update.message.reply_text("Terjadi kesalahan. Silakan coba lagi atau hubungi admin.")

def main():
    """Main function to run the bot."""
    load_dotenv()
    logger.info(f"Attempting to load .env from: {os.path.abspath('.env')}")
    TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
    if not TOKEN:
        logger.error("TELEGRAM_BOT_TOKEN tidak diset di file .env atau variabel lingkungan.")
        print("Error: TELEGRAM_BOT_TOKEN tidak diset di file .env atau variabel lingkungan.")
        return

    try:
        application = ApplicationBuilder().token(TOKEN).build()
    except Exception as e:
        logger.error(f"Gagal membuat aplikasi bot: {e}")
        print(f"Error: Gagal membuat aplikasi bot: {e}")
        return

    conv_handler = ConversationHandler(
        entry_points=[CommandHandler('start', start)],
        states={
            ASKING: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_answer)],
        },
        fallbacks=[CommandHandler('cancel', cancel)],
        allow_reentry=True,
    )

    # Tambahkan handler untuk error
    application.add_handler(conv_handler)
    application.add_handler(CommandHandler('cancel', cancel))
    application.add_error_handler(error_handler)

    print("Bot berjalan... Tekan Ctrl+C untuk berhenti.")
    application.run_polling()

if __name__ == '__main__':
    main()
